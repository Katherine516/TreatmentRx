"""Recompute E5o contrasts and gate from exported data without planner calls."""

from collections import defaultdict
from pathlib import Path
import argparse
import csv
import json
import hashlib
import math
import statistics
from scipy.stats import t


def require(x):
    if not x:
        raise ValueError("E5o reconciliation failed")


def close(x, y):
    if not math.isclose(float(x), float(y), abs_tol=1e-10, rel_tol=1e-8):
        raise ValueError((x, y))


def rows(f):
    with f.open() as handle:
        return list(csv.DictReader(handle))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def interval(x, row):
    n = len(x)
    mean = statistics.mean(x)
    width = t.ppf(0.975, n - 1) * statistics.stdev(x) / math.sqrt(n)
    for k, v in zip(
        ("n", "estimate", "lower", "upper"), (n, mean, mean - width, mean + width)
    ):
        close(row[k], v)


def select(d, row):
    u = row["subset"]
    return [
        v for (s, i), v in d.items() if u == "all" or ((int(i) < 2) == (u == "pilot"))
    ]


def effect(k, a):
    if k == "correction":
        return ((a["CW"] - a["OW"]) + (a["CR"] - a["OR"])) / 2
    if k == "search":
        return ((a["CW"] - a["CR"]) + (a["OW"] - a["OR"])) / 2
    if k == "interaction":
        return (a["CW"] - a["CR"]) - (a["OW"] - a["OR"])
    left, right = k.split("-")
    return a[left] - a[right]


def verify(folder, benchmark=None):
    def read(k):
        return rows(folder / (k + ".csv"))

    audit = json.loads((folder / "audit.json").read_text())
    for name, h in audit["hashes"].items():
        require(sha(folder / name) == h)
    for name, h in audit["code"].items():
        require(sha(Path(__file__).with_name(name)) == h)
    scores = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    results = read("results")
    require(len(results) == 1440)
    for r in results:
        a = scores[r["service"]][r["source"], r["block"]][r["rep"]]
        require(r["arm"] not in a)
        a[r["arm"]] = r
    for by in scores.values():
        require(len(by) == 40)
        for z in by.values():
            require(len(z) == 3 and all(len(x) == 6 for x in z.values()))
    rules = ("OR", "OW", "CR", "CW")
    checks = {a: [] for a in rules}
    values = {a: [] for a in rules}
    effects = read("effects")
    require(len(effects) == 6 * 17 * 18)
    for r in effects:
        z = []
        for cohort in select(scores[r["service"]], r):
            z.append(
                statistics.mean(
                    effect(
                        r["contrast"],
                        {a: float(x[r["metric"]]) for a, x in rep.items()},
                    )
                    for rep in cohort.values()
                )
            )
        interval(z, r)
        if (
            r["subset"] == "remaining"
            and r["metric"] == "net"
            and r["contrast"][:2] in rules
            and r["contrast"].endswith("-DDD")
        ):
            values[r["contrast"][:2]].append(
                statistics.mean(z) >= 0.001 and float(r["lower"]) > 0
            )
    bench = {
        (r["source"], r["block"], r["service"], r["month"], r["window"]): r
        for r in rows(benchmark or folder.parent / "e5n_broad/windows.csv")
    }
    seen = set()
    groups = defaultdict(lambda: defaultdict(list))
    windows = read("windows")
    require(len(windows) == 22880)
    for r in windows:
        if r["queue"] != "local":
            continue
        if r["rep"] == "0" and r["arm"] == "OW":
            k = (r["source"], r["block"], r["service"], r["month"], r["window"])
            seen.add(k)
            close(r["net"], bench[k]["combined"])
            close(r["restricted"], bench[k]["current"])
        groups[r["arm"], r["service"], r["month"]][r["source"], r["block"]].append(r)
    require(len(seen) == len(bench) == 1320)
    for r in read("activity"):
        z = select(groups[r["arm"], r["service"], r["month"]], r)

        def total(key):
            return math.fsum(float(x[key]) for cohort in z for x in cohort)

        active = sum(any(float(x["net"]) > 1e-10 for x in cohort) for cohort in z)
        rate = total("moved") / total("quota")
        share = total("net") / total("h")
        close(r["active"], active)
        close(r["rate"], rate)
        close(r["share"], share)
        passes = active * 2 >= len(z) and share >= 0.1 and rate >= 0.01
        require((r["passes"] == "True") == passes)
        if r["subset"] != "pilot":
            checks[r["arm"]].append(passes)
    for a, decision in audit["gate"].items():
        require(len(checks[a]) == 12 and len(values[a]) == 2)
        require(
            all(checks[a]) == decision["activity"]
            and all(values[a]) == decision["value"]
            and all(checks[a] + values[a]) == decision["eligible_for_review"]
        )
    records = read("components")
    require(len(records) == 1920)
    signed = defaultdict(lambda: defaultdict(list))
    for r in records:
        for stage in ("pred", "truth", "exact", "actual"):
            close(
                r[stage],
                sum(
                    float(r[stage + "_" + p])
                    for p in ("disease", "function", "joint", "cost")
                ),
            )
        signed[r["assignment"], r["service"], r["model"]][
            r["source"], r["block"]
        ].append(float(r["actual"]) - float(r["pred"]))
    for r in read("fixed"):
        pairs = select(signed[r["assignment"], r["service"], r["model"]], r)
        errors = [statistics.mean(x) for x in pairs]
        interval(errors, r)
        close(r["rmse"], math.sqrt(statistics.mean(x * x for x in errors)))
    print(
        "Verified",
        len(effects),
        "effect intervals,",
        len(windows),
        "window records,",
        len(bench),
        "E5n matches, decomposition and gate",
        audit["gate"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--benchmark", type=Path)
    verify(**vars(p.parse_args()))
