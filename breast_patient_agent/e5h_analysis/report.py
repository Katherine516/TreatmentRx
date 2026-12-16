"""Apply E5h criteria to independently verified, paired development blocks."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean

from e4_analysis.report import ci
from e5d.experiment import CELLS, MARGINAL, OBSERVED
from e5d_analysis.audit import GROUP_METRICS
from e5f_analysis.report import METRICS as PREVIOUS, screen
from e5h.experiment import ARMS, SCENARIOS, TEST
from selection_timing.snapshots import atomic, sha
from .audit import read

PAIRS = tuple(tuple(x) for x in "HD HK HE HF FE KD ED FD EK FK".split())
METRICS = (*PREVIOUS, "repeated")
SWITCHES = (("H", "E"), ("H", "F"), ("F", "E"))


def fallback(c):
    return c["displaced"] == 0


def forecast_comparison(cases, name):
    """Compare a single shared-queue decision forecast to the entire policy effect."""
    metrics = (
        ("net", "net", 1),
        ("function", "function", 1),
        ("reduction", "advanced", -1),
        ("prevention", "persistent", -1),
    )
    for month, pairs in ((12, SWITCHES),):
        for arm, ref in pairs:

            def forecast(case, a, key):
                return (
                    sum(
                        c[key]
                        for w in case[a]["queues"][month // 6 - 1]
                        for c in w["cells"]
                    )
                    / TEST
                )

            for key, endpoint, sign in metrics:
                if key == "prevention" and ref == "K":
                    continue
                predicted = [
                    sign * (forecast(x, arm, key) - forecast(x, ref, key))
                    for x in cases
                ]
                realized = [x[arm][endpoint] - x[ref][endpoint] for x in cases]
                yield dict(
                    service=name,
                    month=month,
                    arm=arm,
                    reference=ref,
                    metric=endpoint,
                    forecast=mean(predicted),
                    realized=mean(realized),
                    **{
                        "gap_" + k: v
                        for k, v in ci(
                            a - b for a, b in zip(realized, predicted)
                        ).items()
                    },
                )


def aggregate(rows):
    tables = defaultdict(list)
    for name in SCENARIOS:
        cases = [r["scenarios"][name] for r in rows]
        tables["forecast"].extend(forecast_comparison(cases, name))
        for arm in ARMS:
            keys = dict(service=name, arm=arm)
            items = [x[arm] for x in cases]
            cols = (*METRICS, "worse_D", "better_D")
            for r, item in zip(rows, items):
                tables["cohorts"].append(
                    dict(**keys, seed=r["training_seed"], **{k: item[k] for k in cols})
                )
            tables["policies"].append(
                dict(**keys, **{k: mean(x[k] for x in items) for k in cols})
            )
            if arm != "D":
                for t in range(3):
                    windows = [d for x in items for d in x["queues"][t]]
                    cells = [c for d in windows for c in d["cells"]]
                    active = [c for c in cells if 0 < c["quota"] < c["eligible"]]
                    tables["queues"].append(
                        dict(
                            **keys,
                            month=6 * (t + 1),
                            windows=len(windows),
                            cells=len(cells),
                            flexible_cells=len(active),
                            fallback_cells=sum(fallback(c) for c in active),
                            grid_added_rankings=sum(c["extended"] for c in active)
                            if arm != "K"
                            else None,
                            buffer_changed=sum(c["buffer_changed"] for c in active)
                            if arm != "K"
                            else None,
                            forgone_floor=sum(
                                c["target"] > 0 and fallback(c) for c in active
                            )
                            if arm != "K"
                            else None,
                            prevention=sum(c["prevention"] for c in cells)
                            if arm != "K"
                            else None,
                            first=sum(
                                c["assigned"] for c in cells if c["cell"] % 2 == 0
                            ),
                            **{
                                k: sum(c[k] for c in cells)
                                for k in (
                                    "quota",
                                    "assigned",
                                    "displaced",
                                    "net",
                                    "reduction",
                                    "function",
                                )
                            },
                            max_access_error=max(
                                abs(c["assigned"] - c["quota"]) for c in cells
                            ),
                        )
                    )
        diagnostic_tables(tables, name, cases)
        for arm, ref in PAIRS:
            key = dict(service=name, arm=arm, reference=ref)
            stats = {}
            for k in METRICS:
                stats[k] = ci(x[arm][k] - x[ref][k] for x in cases)
                tables["contrasts"].append(dict(**key, metric=k, **stats[k]))
            groups = {}
            for g in (*MARGINAL, *CELLS):
                pair = [(x[arm]["groups"][g], x[ref]["groups"][g]) for x in cases]
                groups[g] = {}
                for k in GROUP_METRICS:
                    effect = ci(a[k] - b[k] for a, b in pair)
                    groups[g][k] = effect
                    tables["groups"].append(
                        dict(
                            **key,
                            group=g,
                            metric=k,
                            members=sum(a["n"] for a, b in pair),
                            arm_mean=mean(a[k] for a, b in pair),
                            reference_mean=mean(b[k] for a, b in pair),
                            **effect,
                        )
                    )
                if g in OBSERVED:
                    m = groups[g]
                    tables["observed"].append(
                        dict(
                            **key,
                            group=g,
                            **{
                                k: m[k]["estimate"]
                                for k in (
                                    "request",
                                    "any_request",
                                    "advanced",
                                    "function",
                                    "value",
                                    "persistent",
                                )
                            },
                            request_lower=m["request"]["lower"],
                            reach_lower=m["any_request"]["lower"],
                            advanced_upper=m["advanced"]["upper"],
                        )
                    )
            if ref == "D":
                tables["screen"].append(dict(**key, **screen(stats, groups)))
    return tables


def diagnostic_tables(tables, name, cases):
    rows = []
    for i, case in enumerate(cases):
        for w in case["H"]["queues"][1]:
            for c in w["cells"]:
                if "protection" not in c:
                    continue
                row = dict(
                    service=name,
                    block=i,
                    window=w["window"],
                    cell=c["cell"],
                    quota=c["quota"],
                    eligible=c["eligible"],
                    ranking=c["ranking"],
                    actual_net=c["net"],
                    actual_reduction=c["reduction"],
                    actual_prevention=c["prevention"],
                    actual_function=c["function"],
                    **c["protection"],
                )
                rows.append(row)
                tables["searches"].append(row)
    for label, part in (
        ("all", rows),
        ("positive_target", [c for c in rows if c["t_prevention"] > 1e-10]),
        ("zero_target", [c for c in rows if c["t_prevention"] <= 1e-10]),
    ):
        tables["protection"].append(
            dict(
                service=name,
                subset=label,
                cells=len(part),
                slots=sum(c["quota"] for c in part),
                improved=sum(c["improved"] for c in part),
                swaps=sum(c["swaps"] for c in part),
                t_fallback=sum(c["ranking"] is None for c in part),
                final_fallback=sum(
                    c["ranking"] is None and not c["improved"] for c in part
                ),
                enumerated=sum(bool(c["enumerated"]) for c in part),
                **{
                    k: sum(c["outcome"] == k for c in part)
                    for k in ("feasible", "integer_blocked", "lp_blocked", "unresolved")
                },
                **{
                    k: sum(c[k] for c in part)
                    for k in (
                        "actual_net",
                        "t_net",
                        "actual_prevention",
                        "t_prevention",
                    )
                },
            )
        )
    for arm in ("E", "F", "H"):
        bins = defaultdict(list)
        for x in cases:
            for r in x[arm]["continuation"]["allocation"]:
                bins[r["age"], r["missing"], r["prior"]].append(r)
        for (age, missing, prior), items in bins.items():
            tables["allocation"].append(
                dict(
                    service=name,
                    arm=arm,
                    age=age,
                    missing=missing,
                    prior=prior,
                    **{
                        k: sum(r[k] for r in items)
                        for k in ("eligible", "expected", "actual", "oldest", "overlap")
                    },
                )
            )
    for arm, ref in SWITCHES:
        for group in ("all", "prior6", "no_prior6"):
            for key in (
                "advanced",
                "persistent",
                "first_12",
                "first_18",
                "first_24",
                "net",
                "function",
                "value",
            ):
                effects = {}
                for method in ("T", "D"):
                    effects[method] = [
                        x[arm]["continuation"][method][group][key]
                        - x[ref]["continuation"][method][group][key]
                        for x in cases
                    ]
                effects["T-D"] = [a - b for a, b in zip(effects["T"], effects["D"])]
                for method, v in effects.items():
                    tables["continuation"].append(
                        dict(
                            service=name,
                            arm=arm,
                            reference=ref,
                            group=group,
                            members=sum(
                                x[arm]["continuation"]["T"][group]["n"] for x in cases
                            ),
                            metric=key,
                            month18=method,
                            **ci(v),
                        )
                    )


def export(folder, out, archive):
    rows, launch, end = read(folder, archive)
    tables = aggregate(rows)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, table in tables.items():
        path = out / (name + ".csv")
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        hashes[path.name] = sha(path)
    primary = next(
        r for r in tables["screen"] if r["service"] == "base" and r["arm"] == "H"
    )
    atomic(
        out / "audit.json",
        dict(
            launch=launch,
            completed=end,
            hashes=hashes,
            report_sha=sha(Path(__file__)),
            checks_sha=sha(Path(__file__).with_name("audit.py")),
            verified_blocks=len(rows),
            development=primary,
            errors=[p.name for p in (folder / "errors").glob("*.json")],
            confirmation="hold",
            workflow_calibrated=False,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    export(args.folder, args.out, args.archive)
