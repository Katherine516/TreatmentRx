"""Cohort-first contrasts of prioritization, capacity and recovery-group gaps."""

from argparse import ArgumentParser
from pathlib import Path
from collections import defaultdict
import numpy as np
from e5k.run import read
from e5l_analysis.effects import critical
from e5m.feasibility import write
from e5p.policy import QUOTAS, ARMS
from selection_timing.snapshots import atomic, sha
from .audit import require, collect

POLICIES = ("CW", "DCW")
SUBSETS = {"remaining": range(2, 20), "pilot": range(2), "all": range(20)}
SERVICES = ("base", "rolling")
METRICS = (
    "net",
    "advanced_12",
    "advanced_18",
    "advanced",
    "persistent",
    "function",
    "any_request",
    "repeated",
    "first_6",
    "first_12",
    "first_18",
    "request_6",
    "request_12",
    "request_18",
)
OW_METRICS = ("net", "advanced", "persistent", "function", "any_request")
GROUPS = ("all", "slow", "other", "gap")


def metric(r, k, g):
    if g == "gap":
        return r["slow_" + k] - r["other_" + k]
    return r[("" if g == "all" else g + "_") + k]


def paired(values):
    """Columns are endpoints. The middle axis contains paired replicates."""
    require(
        values.ndim == 3 and values.shape[1] == 3 and np.isfinite(values).all(),
        "Paired data",
    )
    y = values.mean(axis=1)
    n = len(y)
    mean = y.mean(axis=0)
    margin = critical(n) * y.std(axis=0, ddof=1) / np.sqrt(n)
    return [
        dict(
            n=n,
            estimate=float(mu),
            lower=float(mu - d),
            upper=float(mu + d),
            positive=int((x > 1e-12).sum()),
            negative=int((x < -1e-12).sum()),
        )
        for x, mu, d in zip(y.T, mean, margin)
    ]


def contrasts(data):
    eq = data["equal"]
    for v, cur in data.items():
        for a in POLICIES:
            yield v, a, "equal_DDD", cur[a] - eq["DDD"]
            yield v, a, "equal_HHH", cur[a] - eq["HHH"]
            yield v, a, "matched_DDD", cur[a] - cur["DDD"]
            yield v, a, "matched_HHH", cur[a] - cur["HHH"]
        priority = cur["DCW"] - cur["CW"]
        yield v, "DCW", "priority", priority
        if v != "equal":
            for a in ARMS:
                yield v, a, "capacity", cur[a] - eq[a]
            for a in POLICIES:
                yield v, a, "incremental", (cur[a] - cur["DDD"]) - (eq[a] - eq["DDD"])
            yield v, "DCW", "interaction", priority - (eq["DCW"] - eq["CW"])


def effects(records):
    out = []
    for svc in SERVICES:
        lookup = {
            (r["source"], r["block"], r["rep"], r["vector"], r["policy"]): r
            for name in ("results", "ow")
            for r in records[name]
            if r["service"] == svc
        }
        for sub, ids in SUBSETS.items():
            keys = [(s, i) for s in ("e5i", "e5j") for i in ids]
            tags = dict(subset=sub, service=svc)

            def array(v, a, columns):
                return np.asarray(
                    [
                        [
                            [metric(lookup[s, i, r, v, a], k, g) for k, g in columns]
                            for r in range(3)
                        ]
                        for s, i in keys
                    ]
                )

            cols = [(k, g) for k in METRICS for g in GROUPS]
            data = {v: {a: array(v, a, cols) for a in ARMS} for v in QUOTAS}

            def append(v, a, kind, m, columns):
                for (k, g), row in zip(columns, paired(m)):
                    out.append(
                        dict(
                            **tags,
                            vector=v,
                            policy=a,
                            contrast=kind,
                            metric=k,
                            group=g,
                            **row,
                        )
                    )

            for v, a, kind, m in contrasts(data):
                append(v, a, kind, m, cols)
            for v, cur in data.items():
                for a, values in cur.items():
                    append(v, a, "level", values, cols)
            owcols = [("net", "all")] + [
                (k, g)
                for k in OW_METRICS[1:]
                for g in (GROUPS if k != "function" else ("all",))
            ]
            old = array("equal", "OW", owcols)
            for v in QUOTAS:
                for a in POLICIES:
                    append(v, a, "equal_OW", array(v, a, owcols) - old, owcols)
    return out


def activity(records):
    groups = defaultdict(list)
    for r in records:
        for sub, blocks in SUBSETS.items():
            if r["block"] in blocks:
                groups[sub, r["service"], r["vector"], r["policy"], r["month"]].append(
                    r
                )
    out = []
    for (sub, svc, vec, a, m), z in sorted(groups.items()):
        n = 2 * len(SUBSETS[sub])

        def total(key):
            return sum(r[key] for r in z)

        def active(key):
            return len({(r["source"], r["block"]) for r in z if r[key] > 1e-10})

        moved = total("moved") / total("quota")
        for score in ("corrected", "local", "rep1", "rep2", "matched"):
            gain = total("cw_" + score)
            h = total("h_" + score)
            share = gain / h if h > 0 else None
            count = active("cw_" + score)
            out.append(
                dict(
                    subset=sub,
                    service=svc,
                    vector=vec,
                    policy=a,
                    month=m,
                    score=score,
                    n=n,
                    windows=len(z),
                    active=count,
                    rate=moved,
                    gain=gain,
                    h=h,
                    share=share,
                    historical=total("net") / total("h_local"),
                    passes=bool(
                        share is not None
                        and share >= 0.1
                        and 2 * count >= n
                        and moved >= 0.01
                    ),
                )
            )
    return out


def gate(eff, activity):
    index = {
        (
            r["service"],
            r["vector"],
            r["policy"],
            r["contrast"],
            r["metric"],
            r["group"],
        ): r
        for r in eff
        if r["subset"] == "remaining"
    }
    decisions = []
    for v in QUOTAS:
        for a in POLICIES:
            for svc in SERVICES:

                def get(c, k, g):
                    return index[svc, v, a, c, k, g]

                x = get("equal_DDD", "net", "all")
                z = [
                    r
                    for r in activity
                    if r["subset"] != "pilot"
                    and r["policy"] == a
                    and r["vector"] == v
                    and r["service"] == svc
                    and r["score"] == "corrected"
                ]
                require(len(z) == (6 if a == "CW" else 4), "Activity settings")
                value = x["estimate"] >= 0.001 and x["lower"] > 0
                ok = all(r["passes"] for r in z)
                risks = (
                    []
                    if v == "equal"
                    else [
                        get("capacity", k, g)
                        for k in ("advanced_12", "advanced")
                        for g in ("slow", "other")
                    ]
                )
                harm = [
                    k + "_" + g
                    for k in ("advanced_12", "advanced", "persistent")
                    for g in ("slow", "other")
                    if get("equal_DDD", k, g)["lower"] > 0
                ]
                safe = all(r["upper"] <= 1e-12 for r in risks)
                decisions.append(
                    dict(
                        vector=v,
                        policy=a,
                        service=svc,
                        activity=ok,
                        value=value,
                        transfer_clear=safe if risks else None,
                        adverse_vs_DDD=" ".join(harm),
                        review=ok and value and safe and not harm,
                    )
                )
    return decisions


def run(archives, raw, out):
    tab = collect(archives, raw)
    tab["effects"] = effects(tab)
    tab["activity"] = activity(tab["windows"])
    tab["screen"] = gate(tab["effects"], tab["activity"])
    eligible = [
        (v, a)
        for v in QUOTAS
        for a in POLICIES
        if all(
            r["review"] for r in tab["screen"] if (r["vector"], r["policy"]) == (v, a)
        )
    ]
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, rows in tab.items():
        path = out / (name + ".csv")
        write(path, rows)
        hashes[path.name] = sha(path)
    atomic(
        out / "audit.json",
        dict(
            launch=read(raw / "launch.json"),
            completed=read(raw / "completed.json"),
            hashes=hashes,
            code={
                n: sha(Path(__file__).with_name(n)) for n in ("audit.py", "report.py")
            },
            counts={k: len(v) for k, v in tab.items()},
            eligible=eligible,
        ),
    )
    print({k: len(v) for k, v in tab.items()}, "Eligible for review", eligible)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("archives", "raw", "out"):
        p.add_argument(k, type=Path)
    run(**vars(p.parse_args()))
