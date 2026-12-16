"""Reconcile cohort records, queue constraints and outcomes before reporting."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean

from e4_analysis.report import ci, decision, verify
from e5.experiment import COUNTS, GROUPS, OUTCOMES
from e5.policy import quotas
from e5_analysis.report import LABELS, METRICS, metric
from e5b.experiment import ARMS, BLOCKS, BUDGETS, SCENARIOS, SEED, TEST, TRAIN
from e5b.run import inputs
from selection_timing.snapshots import atomic, digest, sha


def check_windows(records, count, eligible, windows, arm):
    verify(
        len(records) == windows and sum(d["eligible"] for d in records) == eligible,
        "Eligibility",
    )
    for j, d in enumerate(records):
        k = count // windows + int(j < count % windows)
        verify(
            d["window"] == j and d["quota"] == k <= d["eligible"] <= TEST // windows,
            "Window quota",
        )
        if arm in "RP":
            verify(
                d["reserved"] == (k + 1) // 2
                and 0 <= d["swaps"] <= k // 2
                and 0 <= d["displaced"] <= k,
                "Reserve",
            )
            if arm == "P":
                verify(
                    d["predicted_gain"] + 1e-10 >= d["target_gain"] >= -1e-10,
                    "Progression floor",
                )
            else:
                verify(d["swaps"] == 0, "Unexpected swaps")


def check_block(row, i):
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
        "Block identity",
    )
    verify(len(row["classes"]) == 256 and sum(row["classes"]) == TEST, "Class counts")
    verify(set(row["scenarios"]) == set(SCENARIOS), "Scenarios")
    for name, service in SCENARIOS.items():
        data = row["scenarios"][name]
        verify(data["A"] == row["scenarios"]["base"]["A"], "Reference")
        verify(
            set(data) == {"A"} | {f"{arm}-{b}" for arm in ARMS for b in BUDGETS}, "Arms"
        )
        for key, x in data.items():
            arm = key[0]
            counts = (0, 0, 0) if arm == "A" else quotas(TEST, float(key[2:]))
            verify(
                len(x["visits"]) == 4 and (arm == "A" or len(x["queues"]) == 3),
                "Visits",
            )
            for j, (v, k) in enumerate(zip(x["visits"], (0, *counts))):
                verify(
                    all(isinstance(n, int) and n >= 0 for n in v.values()),
                    "Invalid counts",
                )
                verify(
                    v["request"] == k <= v["eligible"] <= TEST
                    and v["complete"] + v["failed"] + v["during_wait"] == k
                    and v["wait"] == service.days * k
                    and v["extra"] <= k
                    and v["incorrect"] <= v["complete"]
                    and v["order_change"] <= v["updated"] <= v["complete"]
                    and max(v["accepted"], v["intensified"]) <= v["offer"] <= TEST,
                    "Visit flow",
                )
                if j and arm != "A":
                    check_windows(
                        x["queues"][j - 1],
                        k,
                        v["eligible"],
                        10 if name == "rolling" else 1,
                        arm,
                    )
            for k in COUNTS:
                verify(
                    abs(sum(v[k] for v in x["visits"]) / TEST - x[k]) < 1e-12,
                    "Flow totals",
                )
            verify(
                0 <= x["advanced"] <= 1 - x["controlled"] + 1e-10
                and 0 <= x["value"] <= 1
                and 0 <= x["function"] <= 3,
                "Outcome range",
            )
            cost = service.fee * x["request"] + 0.001 * x["extra"] + 0.0001 * x["wait"]
            verify(abs(x["value"] - cost - x["net"]) < 1e-12, "Burden")
            verify(
                len(x["class_gain_sum"]) == 256
                and abs(sum(x["class_gain_sum"]) / TEST - x["gain"]) < 1e-12,
                "Class effects",
            )
            verify(set(x["groups"]) == set(LABELS), "Subgroups")
            for group in GROUPS:
                pair = [x["groups"][f"{group}={j}"] for j in (0, 1)]
                verify(sum(g["n"] for g in pair) == TEST, "Group counts")
                for k in (*OUTCOMES, "request"):
                    verify(
                        abs(
                            sum(g["n"] * g[k] for g in pair) / TEST
                            - (x[k] - data["A"][k])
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
        end["launch_sha"] == sha(manifest)
        and identity == end["identity"] == launch["identity"]
        and launch["inputs"] == inputs(),
        "Input lock",
    )
    names = [f"e5b-{i:02d}.json" for i in range(BLOCKS)]
    verify(
        set(names)
        == set(end["records"])
        == {p.name for p in (folder / "blocks").glob("*.json")},
        "Block list",
    )
    rows = []
    for i, name in enumerate(names):
        path = folder / "blocks" / name
        record = json.loads(path.read_text())
        verify(
            sha(path) == end["records"][name]
            and record["identity"] == identity
            and digest(record["result"]) == record["checksum"],
            "Checksum",
        )
        check_block(record["result"], i)
        rows.append(record["result"])
    return rows, launch, end


def aggregate(rows):
    tables = defaultdict(list)
    for name in SCENARIOS:
        cases = [row["scenarios"][name] for row in rows]
        for key in sorted(cases[0]):
            keys = dict(service=name, arm=key)
            items = [d[key] for d in cases]
            metrics = tuple(dict.fromkeys((*METRICS, *COUNTS, "any_request")))
            for row, item in zip(rows, items):
                tables["cohorts"].append(
                    dict(
                        **keys,
                        seed=row["training_seed"],
                        **{k: metric(item, k) for k in metrics},
                    )
                )
            tables["policies"].append(
                dict(**keys, **{k: mean(metric(x, k) for x in items) for k in metrics})
            )
            for j in range(4):
                tables["visits"].append(
                    dict(
                        **keys,
                        month=6 * j,
                        **{
                            k: mean(x["visits"][j][k] for x in items) / TEST
                            for k in COUNTS
                        },
                    )
                )
                if j and key[0] in "RP":
                    windows = [d for x in items for d in x["queues"][j - 1]]
                    tables["queues"].append(
                        dict(
                            **keys,
                            month=6 * j,
                            windows=len(windows),
                            **{
                                k: sum(d[k] for d in windows)
                                for k in windows[0]
                                if k != "window"
                            },
                        )
                    )
            if key == "A":
                continue
            for ref in [
                "A",
                *(
                    a + key[1:]
                    for a in "CDGVR"
                    if a != key[0] and (a in "CD" or key[0] == "P")
                ),
            ]:
                pair = dict(**keys, reference=ref)
                stats = {}
                for k in METRICS:
                    stats[k] = ci(metric(d[key], k) - metric(d[ref], k) for d in cases)
                    tables["contrasts"].append(dict(**pair, metric=k, **stats[k]))
                groups = []
                for label in LABELS:
                    effects = {
                        k: mean(
                            d[key]["groups"][label][k] - d[ref]["groups"][label][k]
                            for d in cases
                        )
                        for k in (*OUTCOMES, "request")
                    }
                    groups.append(effects["value"])
                    tables["subgroups"].append(
                        dict(
                            **pair,
                            group=label,
                            n=sum(x["groups"][label]["n"] for x in items),
                            **effects,
                        )
                    )
                criteria = decision(stats, min(groups))
                net = stats["net"]["lower"] > 0
                tables["screen"].append(
                    dict(
                        **pair,
                        **criteria,
                        net=net,
                        clears_all=net and criteria["passes"],
                        clears_zero_function=net and criteria["passes_zero_function"],
                        worst_group_gain=min(groups),
                        advanced_upper=stats["advanced"]["upper"],
                        net_lower=stats["net"]["lower"],
                        function_lower=stats["function"]["lower"],
                    )
                )
    return tables


def export(folder, out):
    rows, launch, end = read(folder)
    tables = aggregate(rows)
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, table in tables.items():
        path = out / (name + ".csv")
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        hashes[path.name] = sha(path)
    atomic(
        out / "audit.json",
        dict(
            launch=launch,
            completed=end,
            hashes=hashes,
            report_sha=sha(Path(__file__)),
            errors=[p.name for p in (folder / "errors").glob("*.json")],
            verified_blocks=len(rows),
            max_matched_visit_error=0,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    export(args.folder, args.out)
