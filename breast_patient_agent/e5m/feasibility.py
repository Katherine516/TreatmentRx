"""Locked same-queue comparison against H and local oldest first."""

import argparse
import csv
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from e5j.run import stamp
from e5k.run import read, label
from e5k.experiment import SEEDS, SERVICES, COUNTS
from e5l.run import inputs as previous
from selection_timing.snapshots import ROOT, SUB, sha, atomic
from .experiment import probe, PROBES

PARENT = "475c53c0da847ad0aba2c4f240248a16d2bdac35"
PROTOCOL = SUB / "docs/STUDY_E5M_DEVELOPMENT_PROTOCOL_20261213.md"
LOCK = SUB / "docs/e5m_replay"


def inputs(archives):
    raw = archives / "study-e5l-replay-v1"
    old = read(SUB / "docs/e5l_replay/audit.json")
    if previous(archives, False) != old["launch"]["inputs"] or any(
        old[k] != read(raw / (k + ".json")) for k in ("launch", "completed")
    ):
        raise ValueError("Different replay inputs")
    files = [
        PROTOCOL,
        *sorted((SUB / "e5m").glob("*.py")),
        *sorted((SUB / "e5l_analysis").glob("*.py")),
        SUB / "docs/e5l_replay/audit.json",
        SUB / "docs/STUDY_E5L_DEVELOPMENT_RESULTS_20261213.md",
    ]
    return dict(
        parent=PARENT,
        archive=sha(raw / "completed.json"),
        sources={str(f.relative_to(ROOT)): sha(f) for f in files},
    )


def worker(args):
    raw, source, i, service, h = args
    path = raw / "blocks" / (label(source, i, service) + ".json")
    if sha(path) != h:
        raise ValueError(path)
    return probe(read(path), source, i, service)


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def passed(blocks, share, rate):
    return bool(blocks >= 20 and share >= 0.10 and rate >= 0.01)


def summarize(rows):
    out = []
    for svc in SERVICES:
        for month in (6, 12, 18):
            draws = 1 if month == 6 else PROBES
            ref = None
            for rule in ("H", "A", "B"):
                subset = [
                    r
                    for r in rows
                    if (r["service"], r["month"], r["rule"]) == (svc, month, rule)
                ]
                keys = {
                    (r["source"], r["block"], r["rep"], r["window"]) for r in subset
                }
                expected = {
                    (s, i, j, w)
                    for s in SEEDS
                    for i in range(20)
                    for j in range(draws)
                    for w in range(10 if svc == "rolling" else 1)
                }
                if keys != expected or len(keys) != len(subset):
                    raise ValueError("Incomplete replay")
                blocks = len(
                    {(r["source"], r["block"]) for r in subset if r["net"] > 1e-10}
                )
                metadata = {
                    "source",
                    "block",
                    "service",
                    "rep",
                    "month",
                    "window",
                    "rule",
                }
                sums = {
                    k: sum(r[k] for r in subset) for k in subset[0] if k not in metadata
                }
                if (
                    sums["quota"] != COUNTS[month // 6 - 1] * 40 * draws
                    or (rule != "H" and sums["margin_moves"])
                    or (rule == "B" and sums["negative_bands"])
                ):
                    raise ValueError("Invalid quota or forecast")
                if rule == "H":
                    ref = sums["net"]
                share = sums["net"] / ref if ref > 0 else 0.0
                rate = sums["moved"] / sums["quota"]
                out.append(
                    dict(
                        service=svc,
                        month=month,
                        rule=rule,
                        blocks=blocks,
                        windows=len(subset),
                        inactive=sum(r["moved"] == 0 for r in subset),
                        share=share,
                        rate=rate,
                        passes=passed(blocks, share, rate),
                        **sums,
                    )
                )
    return out


def choose(table):
    for rule in ("B", "A"):
        x = [r for r in table if r["rule"] == rule]
        if len(x) == 6 and all(r["passes"] for r in x):
            return rule
    return None


def run(archives, out, jobs):
    params = inputs(archives)
    out.mkdir(parents=True, exist_ok=False)
    start = stamp()
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    raw = archives / "study-e5l-replay-v1"
    hashes = read(raw / "completed.json")["records"]
    work = [
        (raw, s, i, svc, hashes[label(s, i, svc) + ".json"])
        for i in range(20)
        for s in SEEDS
        for svc in ("rolling", "base")
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for j, result in enumerate(pool.map(worker, work), 1):
            rows.extend(result)
            print(stamp(), j, flush=True)
    if params != inputs(archives):
        raise ValueError("Changed sources")
    table = summarize(rows)
    write(out / "windows.csv", rows)
    write(out / "summary.csv", table)
    decision = choose(table)
    atomic(
        out / "decision.json",
        dict(
            start=start,
            commit=commit,
            inputs=params,
            finished=stamp(),
            selected=decision,
            hashes={p.name: sha(p) for p in out.glob("*.csv")},
        ),
    )
    print("selected", decision)


def locked(archives):
    d = read(LOCK / "decision.json")
    if d["inputs"] != inputs(archives) or any(
        sha(LOCK / k) != v for k, v in d["hashes"].items()
    ):
        raise ValueError("Changed replay")
    with (LOCK / "summary.csv").open() as f:
        table = list(csv.DictReader(f))
    for r in table:
        r["passes"] = passed(int(r["blocks"]), float(r["share"]), float(r["rate"]))
    if not d["selected"] or d["selected"] != choose(table):
        raise ValueError("No eligible rule")
    return dict(**d["inputs"], selected=d["selected"], lock=sha(LOCK / "decision.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=12)
    a = p.parse_args()
    run(a.archives, a.out, a.jobs)
