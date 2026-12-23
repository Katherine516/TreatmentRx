"""Extend the original E5m unrestricted eight-node B diagnostic on rep zero."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from unittest.mock import patch

from e5j.run import stamp
from e5k.run import label, read
from e5m.feasibility import write
from e5m_analysis import bounds
from e5m_analysis.verify import table, require
from selection_timing.snapshots import SUB, sha, atomic, digest


def worker(root, folder, s, i, svc):
    dest = folder / (label(s, i, svc) + ".json")
    if dest.exists():
        saved = read(dest)
        require(digest(saved["records"]) == saved["digest"], "Checksum")
        return saved["records"]
    # Preserve the exact original integer call. Only a failed LP is retried,
    # with the same numerical repair as the main replay.
    original = bounds.milp

    def retry_lp(*args, **kwargs):
        answer = original(*args, **kwargs)
        if not kwargs["integrality"] and not answer.success:
            kwargs["options"] = dict(
                kwargs["options"],
                presolve=False,
                primal_feasibility_tolerance=1e-9,
                dual_feasibility_tolerance=1e-9,
            )
            answer = original(*args, **kwargs)
        return answer

    with patch.object(bounds, "milp", retry_lp):
        rows = bounds.task((root, s, i, svc))
    atomic(dest, dict(records=rows, digest=digest(rows)))
    return rows


def run(archives, cache, folder, out, jobs):
    pilot = SUB / "docs/e5m_bounds"
    prior = read(pilot / "audit.json")
    require(
        sha(pilot / "bounds.csv") == prior["data"]
        and sha(SUB / "e5m_analysis/bounds.py") == prior["code"],
        "Legacy data",
    )
    root = archives / "study-e5l-replay-v1"
    require(sha(root / "completed.json") == prior["archive"], "Archive")
    lock = read(folder / "decision.json")
    require(
        sha(folder / "windows.csv") == lock["hashes"]["windows.csv"],
        "Primary comparison",
    )
    rows = table(pilot, "bounds")
    for r in rows:
        for k in ("original", "h", "upper", "integer"):
            r[k] = float(r[k])
        for k in ("month", "window", "block", "moved"):
            r[k] = int(r[k])
    cache.mkdir(parents=True, exist_ok=True)
    keys = [
        (s, i, v)
        for i in range(2, 20)
        for s in ("e5i", "e5j")
        for v in ("base", "rolling")
    ]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        jobs = [pool.submit(worker, root, cache, *k) for k in keys]
        for j, f in enumerate(as_completed(jobs), 1):
            data = f.result()
            rows.extend(data)
            print(stamp(), j, flush=True)

    def key(r):
        return (
            r["source"],
            int(r["block"]),
            r["service"],
            int(r["month"]),
            int(r["window"]),
        )

    paired = {
        key(r): r
        for r in table(folder, "windows")
        if r["rule"] == "NB" and r["rep"] == "0"
    }
    require(
        len(rows) == len(paired) == len({key(r) for r in rows}) == 1320, "Window count"
    )
    for r in rows:
        other = paired[key(r)]
        for k in ("h", "original", "upper"):
            require(abs(r[k] - float(other[k])) < 1e-7, k)
        r["current"] = float(other["net"])
        r["legacy_search"] = max(r["integer"], r["original"])
        r["combined"] = max(r["legacy_search"], r["current"])
    rows.sort(key=key)
    summary = []
    for group in ("pilot", "remaining", "all"):
        for s in ("base", "rolling"):
            for m in (6, 12, 18):
                z = [
                    r
                    for r in rows
                    if r["service"] == s
                    and r["month"] == m
                    and (group == "all" or (r["block"] < 2) == (group == "pilot"))
                ]
                den = sum(r["h"] for r in z)
                summary.append(
                    dict(
                        subset=group,
                        service=s,
                        month=m,
                        windows=len(z),
                        **{
                            k: sum(r[k] for r in z) / den
                            for k in (
                                "original",
                                "legacy_search",
                                "current",
                                "combined",
                                "upper",
                            )
                        },
                        broad_wins=sum(
                            r["legacy_search"] > r["current"] + 1e-10 for r in z
                        ),
                        fast_wins=sum(
                            r["current"] > r["legacy_search"] + 1e-10 for r in z
                        ),
                        rejected=sum(r["status"] == "rejected" for r in z),
                        no_witness=sum(r["status"].startswith("no_witness") for r in z),
                    )
                )
    out.mkdir(parents=True, exist_ok=False)
    write(out / "windows.csv", rows)
    write(out / "summary.csv", summary)
    atomic(
        out / "audit.json",
        dict(
            status="post-gate solver sensitivity",
            code=sha(Path(__file__)),
            decision=sha(folder / "decision.json"),
            original=prior,
            hashes={p.name: sha(p) for p in out.glob("*.csv")},
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("archives", "cache", "folder", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--jobs", type=int, default=13)
    a = p.parse_args()
    run(a.archives, a.cache, a.folder, a.out, a.jobs)
