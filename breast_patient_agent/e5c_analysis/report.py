"""Verify saved development records before applying the new decision rule."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from scipy.special import nctdtr
from scipy.stats import t

from e4_analysis.report import ci, verify
from e5.experiment import GROUPS, OUTCOMES, COUNTS
from e5.policy import quotas
from e5_analysis.report import LABELS
from e5b_analysis.report import check_windows
from e5c.experiment import BLOCKS, BUDGET, SCENARIOS, SEED, TEST, TRAIN
from e5c.run import inputs
from selection_timing.snapshots import atomic, digest, sha

METRICS = (
    *OUTCOMES,
    "net",
    "lower",
    "higher",
    "declined",
    "any_request",
    "request",
    "wait",
    "extra",
    "during_wait",
    "order_change",
)
HURDLES = (0.0, 0.0005, 0.001, 0.002)


def size(gap, sd):
    """Illustrative paired-cohort count for one interval bound, assuming normality."""
    if gap <= 0:
        return None
    if sd == 0:
        return 2

    def power(n):
        p = 1 - nctdtr(n - 1, gap * np.sqrt(n) / sd, t.ppf(0.975, n - 1))
        verify(np.isfinite(p) and 0 <= p <= 1, "Noncentral t probability")
        return float(p)

    lo, hi = 1, 2
    while power(hi) < 0.975:
        hi *= 2
        if hi > 2**30:
            raise ValueError("Impractical planning range")
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if power(mid) >= 0.975:
            hi = mid
        else:
            lo = mid
    return hi


def screen(stats, minimum, target=0.001, allowance=0.0):
    checks = dict(
        progression=stats["advanced"]["upper"] <= 0,
        function=stats["function"]["lower"] >= -allowance,
        value=stats["value"]["lower"] > 0,
        net=stats["net"]["lower"] > target,
        groups=minimum > -0.01,
    )
    return dict(**checks, passes=all(checks.values()))


def check(row, i):
    seed = SEED + 1000 * i
    verify(
        (
            row["block"],
            row["training_seed"],
            row["assessment_seed"],
            row["train"],
            row["assessment"],
        )
        == (i, seed, seed + 1, TRAIN, TEST),
        "Seed or size",
    )
    verify(set(row["scenarios"]) == set(SCENARIOS), "Services")
    for name, service in SCENARIOS.items():
        data = row["scenarios"][name]
        verify(set(data) == {"D", "P", "J"}, "Policy coverage")
        for arm, x in data.items():
            verify(len(x["visits"]) == 4 and len(x["queues"]) == 3, "Visit count")
            for j, (v, k) in enumerate(zip(x["visits"], (0, *quotas(TEST, BUDGET)))):
                verify(
                    v["request"] == k <= v["eligible"] <= TEST
                    and v["complete"] + v["failed"] + v["during_wait"] == k
                    and v["wait"] == k * service.days
                    and v["extra"] <= k
                    and v["order_change"] <= v["updated"] <= v["complete"],
                    "Workload",
                )
                if j:
                    queue = x["queues"][j - 1]
                    # J logs ordered windows implicitly. P and D store the index.
                    if arm == "J":
                        queue = [dict(window=w, **d) for w, d in enumerate(queue)]
                    check_windows(
                        queue, k, v["eligible"], 10 if name == "rolling" else 1, arm
                    )
                    if arm == "J":
                        for d in queue:
                            verify(
                                0 <= d["displaced"] <= d["quota"]
                                and min(d["reduction"], d["function"]) >= -1e-10,
                                "Predicted floors",
                            )
                            verify(
                                (
                                    d["fallback"]
                                    and d["displaced"] == 0
                                    and d["net"] == 0
                                )
                                or (
                                    not d["fallback"]
                                    and d["net"] > 1e-10
                                    and d["displaced"] > 0
                                ),
                                "Fallback",
                            )
            for metric in COUNTS:
                verify(
                    abs(sum(v[metric] for v in x["visits"]) / TEST - x[metric]) < 1e-12,
                    "Counts",
                )
            cost = service.fee * x["request"] + 0.001 * x["extra"] + 0.0001 * x["wait"]
            verify(abs(x["value"] - cost - x["net"]) < 1e-12, "Net")
            m = np.array(x["function_pairs"]).reshape(4, 4)
            verify(
                m.sum() == TEST
                and (m >= 0).all()
                and np.all(
                    m.sum(1)
                    == np.array(data["D"]["function_pairs"]).reshape(4, 4).sum(1)
                ),
                "Pairs",
            )
            verify(
                np.tril(m, -1).sum() / TEST == x["lower"]
                and np.triu(m, 1).sum() / TEST == x["higher"]
                and abs(m.sum(0) @ np.arange(4) / TEST - x["function"]) < 1e-12,
                "Function",
            )
            verify(set(x["groups"]) == set(LABELS), "Group labels")
            for g in GROUPS:
                pair = [x["groups"][f"{g}={b}"] for b in (0, 1)]
                verify(sum(y["n"] for y in pair) == TEST, "Group size")
                for metric in OUTCOMES:
                    verify(
                        abs(
                            sum(y["n"] * y[metric] for y in pair) / TEST
                            - x[metric]
                            + data["D"][metric]
                        )
                        < 1e-12,
                        "Group effects",
                    )


def read(folder):
    manifest = folder / "launch.json"
    launch = json.loads(manifest.read_text())
    end = json.loads((folder / "completed.json").read_text())
    identity = digest(launch["inputs"])
    verify(
        launch["inputs"] == inputs()
        and identity == launch["identity"] == end["identity"]
        and sha(manifest) == end["launch_sha"],
        "Input identity",
    )
    names = [f"e5c-{i:02d}.json" for i in range(BLOCKS)]
    verify(
        set(names)
        == set(end["records"])
        == {p.name for p in (folder / "blocks").glob("*.json")},
        "Records",
    )
    rows = []
    for i, name in enumerate(names):
        path = folder / "blocks" / name
        record = json.loads(path.read_text())
        verify(
            end["records"][name] == sha(path)
            and record["identity"] == identity
            and digest(record["result"]) == record["checksum"],
            "Checksum",
        )
        check(record["result"], i)
        rows.append(record["result"])
    return rows, launch, end


def aggregate(rows):
    tables = defaultdict(list)
    for name in SCENARIOS:
        cases = [r["scenarios"][name] for r in rows]
        for arm in ("D", "P", "J"):
            keys = dict(service=name, arm=arm)
            items = [x[arm] for x in cases]
            for r, item in zip(rows, items):
                tables["cohorts"].append(
                    dict(
                        **keys, seed=r["training_seed"], **{k: item[k] for k in METRICS}
                    )
                )
            tables["policies"].append(
                dict(**keys, **{k: mean(x[k] for x in items) for k in METRICS})
            )
            pairs = np.sum([x["function_pairs"] for x in items], axis=0).reshape(4, 4)
            for i, j in np.ndindex(4, 4):
                tables["function_pairs"].append(
                    dict(**keys, oldest_function=i, arm_function=j, count=pairs[i, j])
                )
            if arm == "J":
                for j in range(3):
                    q = [d for x in items for d in x["queues"][j]]
                    tables["queues"].append(
                        dict(
                            **keys,
                            month=6 * (j + 1),
                            windows=len(q),
                            **{
                                k: sum(d[k] for d in q)
                                for k in (
                                    "fallback",
                                    "displaced",
                                    "quota",
                                    "reduction",
                                    "function",
                                    "net",
                                )
                            },
                        )
                    )
            if arm == "D":
                continue
            group_values = []
            for g in LABELS:
                group = [x[arm]["groups"][g] for x in cases]
                gain = {k: mean(y[k] for y in group) for k in OUTCOMES}
                tables["groups"].append(
                    dict(
                        **keys,
                        group=g,
                        n=sum(y["n"] for y in group),
                        requests_delta=mean(
                            x[arm]["groups"][g]["request"]
                            - x["D"]["groups"][g]["request"]
                            for x in cases
                        ),
                        **gain,
                    )
                )
                group_values.append(gain["value"])
            contrasts = {k: [x[arm][k] - x["D"][k] for x in cases] for k in METRICS}
            stats = {k: ci(v) for k, v in contrasts.items()}
            for k, s in stats.items():
                tables["contrasts"].append(dict(**keys, metric=k, **s))
            for hurdle in HURDLES:
                for allowance in (0.0, 0.05):
                    tables["screen"].append(
                        dict(
                            **keys,
                            hurdle=hurdle,
                            allowance=allowance,
                            group_min=min(group_values),
                            **screen(stats, min(group_values), hurdle, allowance),
                        )
                    )
                if name == "base":
                    for k in ("value", "advanced", "function", "net"):
                        sd = stdev(contrasts[k])
                        gap = stats[k]["estimate"] * (-1 if k == "advanced" else 1) - (
                            hurdle if k == "net" else 0
                        )
                        tables["planning"].append(
                            dict(
                                **keys,
                                hurdle=hurdle,
                                metric=k,
                                gap=gap,
                                sd=sd,
                                illustrative_cohorts=size(gap, sd) or "unsupported",
                            )
                        )
    return tables


def export(folder, out):
    rows, launch, end = read(folder)
    tables = aggregate(rows)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, table in tables.items():
        path = out / (name + ".csv")
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
        hashes[path.name] = sha(path)
    primary = next(
        x
        for x in tables["screen"]
        if x["arm"] == "J"
        and x["service"] == "base"
        and x["hurdle"] == 0.001
        and x["allowance"] == 0
    )
    atomic(
        out / "audit.json",
        dict(
            launch=launch,
            completed=end,
            hashes=hashes,
            report_sha=sha(Path(__file__)),
            verified_blocks=len(rows),
            development=primary,
            errors=[p.name for p in (folder / "errors").glob("*.json")],
            confirmation="hold",
            workflow_calibrated=False,
            clinical_margins_approved=False,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    export(args.folder, args.out)
