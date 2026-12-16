"""Apply E5i criteria to independently verified, paired development blocks."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean

from functools import lru_cache
from math import sqrt
from statistics import stdev
from scipy.stats import t as student
from e5i.policy import EDGES, SCHEDULES
from e5i.progression import TRAJECTORY
from e5d.experiment import CELLS, MARGINAL, OBSERVED
from e5d_analysis.audit import GROUP_METRICS
from e5f_analysis.report import METRICS as PREVIOUS, screen
from e5i.experiment import ARMS, SCENARIOS, TEST
from selection_timing.snapshots import atomic, sha
from .audit import read

PAIRS = tuple(
    dict.fromkeys(
        [(a, "D") for a in SCHEDULES]
        + [(a, b) for t, a, b in EDGES]
        + [(a, b) for a in SCHEDULES for b in ("HHH", "KKK") if a != b]
    )
)
METRICS = (*PREVIOUS, "repeated", *TRAJECTORY)
ENDPOINTS = ("advanced", "persistent", "function", "net")


@lru_cache(None)
def critical(n):
    return float(student.ppf(0.975, n - 1))


def ci(values):
    data = list(values)
    n = len(data)
    estimate = mean(data)
    se = stdev(data) / sqrt(n)
    width = critical(n) * se
    return dict(
        n=n,
        estimate=estimate,
        se=se,
        lower=estimate - width,
        upper=estimate + width,
        positive=sum(x > 1e-12 for x in data),
    )


def factorial(values):
    """All seven unscaled differences and two contrasts of visit differences."""
    out = {}
    for dims in ((0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)):
        key = "x".join(str(6 * (j + 1)) for j in dims)
        out[key] = sum(
            (-1) ** sum(code[j] == "H" for j in dims) * values[code]
            for code in SCHEDULES
        ) / 2 ** (3 - len(dims))
    for visit in ("12", "18"):
        out["6-" + visit] = out["6"] - out[visit]
    return out


def factorial_tables(tables, rows, name, cases):
    for key in METRICS:
        diffs = [factorial({a: x[a][key] for a in SCHEDULES}) for x in cases]
        for effect in diffs[0]:
            tables["factorial"].append(
                dict(
                    service=name,
                    metric=key,
                    effect=effect,
                    **ci(d[effect] for d in diffs),
                )
            )
    for group in (*MARGINAL, *CELLS):
        for metric in ("advanced", "persistent"):
            diffs = [
                factorial({a: x[a]["groups"][group][metric] for a in SCHEDULES})
                for x in cases
            ]
            for effect in ("6", "12", "18"):
                tables["factorial_groups"].append(
                    dict(
                        service=name,
                        metric=metric,
                        group=group,
                        effect=effect,
                        **ci(d[effect] for d in diffs),
                    )
                )
    for t, a, b in EDGES:
        pairs = [x["comparisons"][name][a + "-" + b] for x in rows]
        keys = dict(service=name, month=6 * t, arm=a, reference=b)
        for g in pairs[0]["strata"]:
            strata = [p["strata"][g] for p in pairs]
            for metric in ("advanced", "persistent"):
                tables["prior"].append(
                    dict(
                        **keys,
                        prior=g,
                        metric=metric,
                        members=sum(s["n"] for s in strata),
                        swaps=sum(s["swaps"] for s in strata),
                        difference=sum(s[metric] for s in strata),
                        **ci(s[metric] / s["n"] for s in strata),
                    )
                )
        for j in range(4 - t):
            tables["divergence"].append(
                dict(
                    **keys,
                    decision=6 * (t + j),
                    swapped_slots=sum(p["different_requests"][j] for p in pairs),
                    different_orders=sum(p["different_orders"][j] for p in pairs),
                )
            )

        def pred(x, code):
            return (
                -sum(
                    c["reduction"] for w in x[code]["queues"][t - 1] for c in w["cells"]
                )
                / TEST
            )

        forecasts = [pred(x, a) - pred(x, b) for x in cases]
        outcomes = [x[a]["advanced"] - x[b]["advanced"] for x in cases]
        tables["forecast"].append(
            dict(
                **keys,
                predicted=mean(forecasts),
                realized=mean(outcomes),
                **{
                    "gap_" + k: v
                    for k, v in ci(x - y for x, y in zip(outcomes, forecasts)).items()
                },
            )
        )


def aggregate(rows):
    tables = defaultdict(list)
    for name in SCENARIOS:
        cases = [r["scenarios"][name] for r in rows]
        factorial_tables(tables, rows, name, cases)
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
            if (arm, ref) == ("KHH", "HHH"):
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
        r for r in tables["screen"] if r["service"] == "base" and r["arm"] == "KHH"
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
