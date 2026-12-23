"""Verify the run independently of the development loop and export cohort-level tables."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean

import numpy as np

from e4_analysis.report import ci, decision, verify
from e5.experiment import BLOCKS, COUNTS, OUTCOMES, SEED, TEST, TRAIN, GROUPS
from e5.policy import BUDGETS, RANKINGS, SERVICES, quotas
from e5.run import inputs
from selection_timing.snapshots import digest, sha

METRICS = (*OUTCOMES, "net", "double_cost", "request", "wait", "extra", "order_change")
LABELS = tuple(f"{name}={i}" for name in GROUPS for i in (0, 1))


def check_block(row, idx):
    verify(
        (row["training_seed"], row["assessment_seed"])
        == (SEED + 1000 * idx, SEED + 1000 * idx + 1),
        "Seed split",
    )
    verify(
        (row["block"], row["train"], row["assessment"]) == (idx, TRAIN, TEST), "Block"
    )
    verify(len(row["classes"]) == 256 and sum(row["classes"]) == TEST, "Class counts")
    verify(set(row["scenarios"]) == set(SERVICES), "Scenario coverage")
    for name, data in row["scenarios"].items():
        service = SERVICES[name]
        verify(data["A"] == row["scenarios"]["base"]["A"], "No-request paths differ")
        budgets = BUDGETS if name == "base" else (1.0,)
        expected = {"A", "B", "C-stop", "G-stop"} | {
            f"{k}-{b}" for k in RANKINGS for b in budgets
        }
        verify(set(data) == expected, "Arm coverage")
        for arm, r in data.items():
            verify(
                len(r["visits"]) == 4 and set(r["groups"]) == set(LABELS), "Coverage"
            )
            verify(
                0 <= r["advanced"] <= 1 - r["controlled"] + 1e-10
                and 0 <= r["value"] <= 1
                and 0 <= r["function"] <= 3,
                "Domain",
            )
            verify(abs(r["value"] - data["A"]["value"] - r["gain"]) < 1e-12, "Gain")
            cost = service.fee * r["request"] + 0.001 * r["extra"] + 0.0001 * r["wait"]
            verify(abs(r["value"] - cost - r["net"]) < 1e-12, "Cost")
            verify(
                len(r["class_gain_sum"]) == 256
                and abs(sum(r["class_gain_sum"]) / TEST - r["gain"]) < 1e-12,
                "Class effects",
            )
            for group in GROUPS:
                pair = [r["groups"][f"{group}={j}"] for j in (0, 1)]
                verify(sum(g["n"] for g in pair) == TEST, "Group denominator")
                for k in OUTCOMES:
                    verify(
                        abs(
                            sum(g[k] * g["n"] for g in pair) / TEST
                            - (r[k] - data["A"][k])
                        )
                        < 1e-12,
                        "Group sum",
                    )
            for j, v in enumerate(r["visits"]):
                verify(all(isinstance(x, int) and x >= 0 for x in v.values()), "Counts")
                count = v["request"]
                verify(
                    count <= v["eligible"] <= TEST and (j or count == 0), "Eligibility"
                )
                verify(count == v["failed"] + v["complete"] + v["during_wait"], "Flow")
                verify(
                    v["incorrect"] <= v["complete"] and v["extra"] <= count, "Returns"
                )
                verify(
                    v["wait"] == count * service.days
                    and v["order_change"] <= v["updated"] <= v["complete"],
                    "Impact",
                )
                verify(
                    v["accepted"] <= v["offer"] <= TEST
                    and v["intensified"] <= v["offer"],
                    "Orders",
                )
                if arm == "A":
                    verify(not count, "Unscheduled request")
                elif arm == "B":
                    verify(count == v["eligible"], "Incomplete universal")
                elif j:
                    b = arm.split("-")[1]
                    if b == "stop":
                        verify(
                            count
                            == data["C-stop"]["visits"][j]["request"]
                            <= quotas(TEST, 1.0)[j - 1],
                            "Adaptive match",
                        )
                    else:
                        verify(
                            count == quotas(TEST, float(b))[j - 1], "Budget mismatch"
                        )
                if name == "instant":
                    verify(
                        v["complete"] == count
                        and not (v["incorrect"] or v["wait"] or v["extra"]),
                        "Instant",
                    )
            for k in COUNTS:
                verify(
                    abs(sum(v[k] for v in r["visits"]) / TEST - r[k]) < 1e-12,
                    "Visit totals",
                )


def read(folder):
    launch = json.loads((folder / "launch.json").read_text())
    end = json.loads((folder / "completed.json").read_text())
    identity = digest(launch["inputs"])
    verify(
        end["launch_sha"] == sha(folder / "launch.json")
        and identity == end["identity"] == launch["identity"],
        "Lock",
    )
    verify(launch["inputs"] == inputs(), "Source or version mismatch")
    names = [f"e5-{i:02d}.json" for i in range(BLOCKS)]
    verify(
        set(names)
        == set(end["records"])
        == {p.name for p in (folder / "blocks").glob("*.json")},
        "Block set",
    )
    rows = []
    for i, name in enumerate(names):
        path = folder / "blocks" / name
        verify(sha(path) == end["records"][name], "Block hash")
        data = json.loads(path.read_text())
        verify(
            data["identity"] == identity and digest(data["result"]) == data["checksum"],
            "Content hash",
        )
        check_block(data["result"], i)
        rows.append(data["result"])
    return rows, launch, end


def metric(r, k):
    return 2 * r["net"] - r["value"] if k == "double_cost" else r[k]


def comparisons(arm):
    if arm == "A":
        return []
    if arm == "B":
        return ["A"]
    kind, budget = arm.split("-")
    others = ["A"]
    if kind != "C":
        others.append("C-" + budget)
    if kind == "G" and budget != "stop":
        others.extend(["B"] + [a + "-" + budget for a in "DEF"])
    if arm == "G-stop":
        others.append("G-1.0")
    return others


def aggregate(rows):
    tables = defaultdict(list)
    classes = np.sum([r["classes"] for r in rows], axis=0)
    ideal = mean(r["scenarios"]["instant"]["B"]["gain"] for r in rows)
    for name in SERVICES:
        data = [r["scenarios"][name] for r in rows]
        for arm in sorted(data[0]):
            keys = dict(service=name, arm=arm)
            cases = [d[arm] for d in data]
            for row, c in zip(rows, cases):
                tables["cohorts"].append(
                    dict(
                        **keys,
                        seed=row["training_seed"],
                        **{
                            k: v
                            for k, v in c.items()
                            if k not in ("visits", "groups", "class_gain_sum")
                        },
                    )
                )
            total = np.sum([c["class_gain_sum"] for c in cases], axis=0)
            loss = (
                classes[(classes > 0) & (total <= -0.01 * classes)].sum()
                / classes.sum()
            )
            metrics = {
                k: mean(metric(c, k) for c in cases)
                for k in dict.fromkeys((*METRICS, *COUNTS, "any_request", "gain"))
            }
            workload = metrics["request"]
            tables["policies"].append(
                dict(
                    **keys,
                    **metrics,
                    net_gain=metrics["net"] - mean(d["A"]["value"] for d in data),
                    ideal_share=metrics["gain"] / ideal if ideal else None,
                    break_even_per_request=metrics["gain"] / workload
                    if workload
                    else None,
                    changes_per_request=metrics["order_change"] / workload
                    if workload
                    else None,
                    class_loss_share=loss,
                    min_class_count=int(classes.min()),
                )
            )
            for j in range(4):
                tables["visits"].append(
                    dict(
                        **keys,
                        month=6 * j,
                        **{
                            k: mean(c["visits"][j][k] for c in cases) / TEST
                            for k in COUNTS
                        },
                    )
                )
            for group in LABELS:
                g = [c["groups"][group] for c in cases]
                tables["subgroups"].append(
                    dict(
                        **keys,
                        group=group,
                        count=sum(v["n"] for v in g),
                        request=mean(v["request"] for v in g),
                        **{k + "_vs_A": mean(v[k] for v in g) for k in OUTCOMES},
                    )
                )
            for ref in comparisons(arm):
                stats = {}
                for k in METRICS:
                    s = ci(metric(d[arm], k) - metric(d[ref], k) for d in data)
                    stats[k] = s
                    tables["contrasts"].append(
                        dict(**keys, reference=ref, metric=k, **s)
                    )
                group_min = min(
                    mean(
                        d[arm]["groups"][g]["value"] - d[ref]["groups"][g]["value"]
                        for d in data
                    )
                    for g in LABELS
                )
                criteria = decision(stats, group_min)
                net = stats["net"]["lower"] > 0
                tables["screen"].append(
                    dict(
                        **keys,
                        reference=ref,
                        **criteria,
                        net=net,
                        clears_all=criteria["passes"] and net,
                        worst_group_gain=group_min,
                        b24_lower=stats["value"]["lower"],
                        advanced_upper=stats["advanced"]["upper"],
                        function_lower=stats["function"]["lower"],
                        net_lower=stats["net"]["lower"],
                    )
                )
    return tables


def export(folder, out):
    rows, launch, end = read(folder)
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, table in aggregate(rows).items():
        path = out / (name + ".csv")
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        hashes[path.name] = sha(path)
    (out / "audit.json").write_text(
        json.dumps(
            dict(
                launch=launch,
                completed=end,
                hashes=hashes,
                report_sha=sha(Path(__file__)),
                errors=[p.name for p in (folder / "errors").glob("*.json")],
                verified_blocks=len(rows),
                max_matched_visit_error=0,
            ),
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    export(args.folder, args.out)
