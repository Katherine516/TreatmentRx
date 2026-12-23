"""Apply E5g criteria to independently verified, paired development blocks."""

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
from e5g.experiment import ARMS, SCENARIOS, TEST
from selection_timing.snapshots import atomic, sha
from .audit import read

PAIRS = tuple(
    tuple(s)
    for s in "PD PK PT PF PR PE PL KD TD RD FD ED LD ET LT FT FL FE RT FR FK TK EK LK".split()
)
METRICS = (*PREVIOUS, "repeated")
TIMING = {
    "month6": {"E": 0.5, "T": -0.5, "F": 0.5, "L": -0.5},
    "month12": {"L": 0.5, "T": -0.5, "F": 0.5, "E": -0.5},
    "interaction": {"F": 1, "E": -1, "L": -1, "T": 1},
}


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
    for month, pairs in ((6, ("ET", "FL", "PT", "PK", "PF")), (12, ("LT", "FE"))):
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
        for switch, weights in TIMING.items():
            for key in METRICS:
                diffs = [sum(x[a][key] * w for a, w in weights.items()) for x in cases]
                tables["timing"].append(
                    dict(service=name, effect=switch, metric=key, **ci(diffs))
                )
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


def diagnostics(rows, old):
    cells = []
    for r in old:
        for c in r["cells"]:
            cells.append(
                dict(phase="replay", service="base", block=r["block"], window=0, **c)
            )
    for r in rows:
        for service, arms in r["scenarios"].items():
            for t, windows in enumerate(arms["P"]["queues"][:2], 1):
                for w in windows:
                    for c in w["cells"]:
                        if "joint" in c:
                            cells.append(
                                dict(
                                    phase="dev",
                                    service=service,
                                    block=r["block"],
                                    month=t * 6,
                                    window=w["window"],
                                    **c["joint"],
                                )
                            )
    grouped = defaultdict(list)
    baseline = {}
    for c in cells:
        for k in ("verified_function", "verified_prevention", "verified_reduction"):
            c.setdefault(k, None)
        if (c["alpha"], c["beta"]) == (0, 0):
            baseline[c["block"], c["month"], c["cell"]] = c["gain"]
        c["both_active"] = c["k"] > c["buffer"] + 1e-10 and c["t"] > 1e-10
        key = tuple(c[k] for k in ("phase", "service", "month", "alpha", "beta"))
        grouped[key + ("all",)].append(c)
        if c["both_active"]:
            grouped[key + ("both_active",)].append(c)
    summary = []
    for (phase, service, month, a, b, label), group in sorted(grouped.items()):
        ok = [c for c in group if c["outcome"] == "feasible"]
        item = dict(
            phase=phase,
            service=service,
            month=month,
            alpha=a,
            beta=b,
            subset=label,
            cells=len(group),
            slots=sum(c["quota"] for c in group),
            feasible=len(ok),
            feasible_slots=sum(c["quota"] for c in ok),
            enumerated=sum(bool(c["enumerated"]) for c in group),
            net=sum(c["gain"] for c in ok),
            zero_net_same_cells=sum(
                baseline[c["block"], c["month"], c["cell"]] for c in ok
            )
            if phase == "replay"
            else None,
        )
        for key, terms in (
            ("outcome", ("lp_blocked", "integer_blocked", "unresolved")),
            ("lp", ("positive", "no_gain", "infeasible", "unknown")),
        ):
            for value in terms:
                item[key + "_" + value] = sum(c[key] == value for c in group)
        summary.append(item)
    return dict(searches=cells, feasibility=summary)


def export(folder, out, archive, replay):
    old, old_launch, old_end = read(replay, archive, "replay")
    rows, launch, end = read(folder, replay)
    tables = aggregate(rows)
    tables.update(diagnostics(rows, old))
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
        r for r in tables["screen"] if r["service"] == "base" and r["arm"] == "P"
    )
    atomic(
        out / "audit.json",
        dict(
            launch=launch,
            replay_launch=old_launch,
            replay_completed=old_end,
            verified_replay=len(old),
            replay_errors=[p.name for p in (replay / "errors").glob("*.json")],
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
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    export(args.folder, args.out, args.archive, args.replay)
