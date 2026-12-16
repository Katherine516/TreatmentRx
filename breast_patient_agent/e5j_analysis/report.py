"""Apply E5i criteria to independently verified, paired development blocks."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean

from e5d.experiment import CELLS, MARGINAL, OBSERVED
from e5d_analysis.audit import GROUP_METRICS
from e5i_analysis.report import METRICS, ci, screen
from e5j.experiment import ARMS, EDGES, SCENARIOS, TEST
from e5j.replay import summarize
from selection_timing.snapshots import atomic, sha

from .audit import read

PAIRS = tuple((a, b) for i, a in enumerate(ARMS) for b in ARMS[:i])


def diagnostics(tables, rows, name, cases):
    records = [
        dict(
            service=name,
            block=r["block"],
            window=w["window"],
            cell=c["cell"],
            quota=c["quota"],
            eligible=c["eligible"],
            **c["partial"],
        )
        for r, x in zip(rows, cases)
        for w in x["JHH"]["queues"][0]
        for c in w["cells"]
        if "partial" in c
    ]
    tables["searches"].extend(records)
    tables["feasibility"].append(dict(service=name, **summarize(records)))
    for t, a, b in EDGES:
        pairs = [x["comparisons"][name][a + "-" + b] for x in rows]
        keys = dict(service=name, arm=a, reference=b)
        for j in range(4 - t):
            tables["divergence"].append(
                dict(
                    **keys,
                    decision=6 * (t + j),
                    swapped_slots=sum(p["different_requests"][j] for p in pairs),
                    different_orders=sum(p["different_orders"][j] for p in pairs),
                )
            )

    for metric, key, sign in (
        ("advanced", "reduction", -1),
        ("persistent", "prevention", -1),
        ("function", "function", 1),
        ("net", "net", 1),
    ):
        predictions = [
            sign
            * sum(c[key] - c["h_" + key] for c in records if c["block"] == r["block"])
            / TEST
            for r in rows
        ]
        realized = [x["JHH"][metric] - x["HHH"][metric] for x in cases]
        tables["forecast"].append(
            dict(
                service=name,
                metric=metric,
                predicted=mean(predictions),
                realized=mean(realized),
                **{
                    "gap_" + k: v
                    for k, v in ci(x - y for x, y in zip(realized, predictions)).items()
                },
            )
        )


def aggregate(rows):
    tables = defaultdict(list)
    for name in SCENARIOS:
        cases = [r["scenarios"][name] for r in rows]
        diagnostics(tables, rows, name, cases)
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
                            fallback_cells=sum(c["displaced"] == 0 for c in active),
                            rule=arm[t],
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
            if (arm, ref) == ("JHH", "HHH"):
                gates = dict(
                    progression=stats["advanced"]["upper"] <= 0,
                    persistence=stats["persistent"]["upper"] <= 0,
                    function=stats["function"]["lower"] >= 0,
                    net=stats["net"]["lower"] >= 0,
                    request_access=min(groups[g]["request"]["lower"] for g in OBSERVED)
                    >= -0.01,
                    reach_access=min(
                        groups[g]["any_request"]["lower"] for g in OBSERVED
                    )
                    >= -0.01,
                )
                tables["priority"].append(
                    dict(**key, **gates, passes=all(gates.values()))
                )
    return tables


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
        r for r in tables["screen"] if r["service"] == "base" and r["arm"] == "JHH"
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
            priority=next(r for r in tables["priority"] if r["service"] == "base"),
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
