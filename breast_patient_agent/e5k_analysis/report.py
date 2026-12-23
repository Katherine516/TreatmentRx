"""Export conditional trajectories, forecast reliability and paired policy screens."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
from e5d.experiment import OBSERVED
from e5i_analysis.report import screen
from e5k.experiment import ARMS, FOCUS, GROUP, MARGINAL, METRICS, REPS, SEEDS, SERVICES
from selection_timing.snapshots import atomic, sha

from .audit import load
from .statistics import (
    EPS,
    calibration,
    conditional_replays,
    interval,
    tt,
    variance,
    welch,
)

PAIRS = tuple((a, b) for j, a in enumerate(ARMS) for b in ARMS[:j])
MATCHED = (("JHH", "HHH"), ("KHH", "HHH"), ("JHH", "KHH"))


def gates(stats, groups):
    checks = dict(
        progression=stats["advanced"]["upper"] <= 0,
        persistence=stats["persistent"]["upper"] <= 0,
        function=stats["function"]["lower"] >= 0,
        net=stats["net"]["lower"] >= 0,
        request_access=min(groups[g]["request"]["lower"] for g in OBSERVED) >= -0.01,
        reach_access=min(groups[g]["any_request"]["lower"] for g in OBSERVED) >= -0.01,
    )
    return dict(**checks, passes=all(checks.values()))


def outcomes(rows, tables):
    for row in rows:
        fields = dict(
            source=row["source"],
            block=row["block"],
            service=row["service"],
            seed=row["seed"],
        )
        for draw in row["draws"]:
            for a, x in draw["results"].items():
                tables["trajectories"].append(
                    dict(**fields, rep=draw["rep"], arm=a, **{k: x[k] for k in METRICS})
                )


def comparisons(rows, tables, source, service):
    batch = [
        r for r in rows if r["service"] == service and source in ("all", r["source"])
    ]
    common = dict(source=source, service=service)
    values = {
        a: {
            m: np.array([[d["results"][a][m] for d in r["draws"]] for r in batch])
            for m in METRICS
        }
        for a in ARMS
    }
    groups = {
        a: {
            g: {
                k: np.array(
                    [
                        [d["results"][a]["groups"][g][k] for d in r["draws"]]
                        for r in batch
                    ]
                ).mean(axis=1)
                for k in GROUP
            }
            for g in MARGINAL
        }
        for a in ARMS
    }
    for a in ARMS:
        tables["policies"].append(
            dict(**common, arm=a, **{k: float(v.mean()) for k, v in values[a].items()})
        )
    store = {}
    for a, b in PAIRS:
        key = dict(**common, arm=a, reference=b)
        stats = {}
        for m in METRICS:
            y = values[a][m] - values[b][m]
            means = y.mean(axis=1)
            stats[m] = tt(means)
            tables["contrasts"].append(dict(**key, metric=m, **stats[m], **variance(y)))
            if (a, b) not in MATCHED or m not in FOCUS:
                continue
            p = np.array([r["forecasts"][a][m] - r["forecasts"][b][m] for r in batch])
            old = np.array([r["control"][a][m] - r["control"][b][m] for r in batch])
            tables["reliability"].append(dict(**key, metric=m, **calibration(p, y)))
            if source != "all":
                for j, row in enumerate(batch):
                    tables["blocks"].append(
                        dict(
                            **key,
                            metric=m,
                            block=row["block"],
                            seed=row["seed"],
                            predicted=p[j],
                            original_draw=old[j],
                            reconstructed=source == "e5i" and a == "JHH",
                            realized=means[j],
                            within_sd=y[j].std(ddof=1),
                            negative=int((y[j] < -EPS).sum()),
                            ties=int((abs(y[j]) <= EPS).sum()),
                            positive=int((y[j] > EPS).sum()),
                        )
                    )
                sim = conditional_replays(y, seed=51213001 + list(SEEDS).index(source))
                store[a, b, m] = (means, sim, old)
                if not (source == "e5i" and a == "JHH"):
                    tables["historical"].append(
                        dict(
                            **key,
                            metric=m,
                            original=old.mean(),
                            repeated=means.mean(),
                            **interval(sim),
                            **{"change_" + k: v for k, v in tt(means - old).items()},
                        )
                    )
        if b not in ("D", "HHH"):
            continue
        sub = {}
        for g in MARGINAL:
            sub[g] = {k: tt(groups[a][g][k] - groups[b][g][k]) for k in GROUP}
            for k, result in sub[g].items():
                tables["groups"].append(dict(**key, group=g, metric=k, **result))
        if b == "D":
            tables["screen"].append(dict(**key, **screen(stats, sub)))
        elif a in ("JHH", "KHH"):
            tables["priority"].append(dict(**key, **gates(stats, sub)))
    return store


def aggregate(rows):
    tables = defaultdict(list)
    outcomes(rows, tables)
    for service in SERVICES:
        first, last = [comparisons(rows, tables, s, service) for s in SEEDS]
        comparisons(rows, tables, "all", service)
        for (a, b, m), (u, x, c) in first.items():
            v, y, d = last[a, b, m]
            historical = a != "JHH"
            tables["replication"].append(
                dict(
                    service=service,
                    arm=a,
                    reference=b,
                    metric=m,
                    original_difference=float(c.mean() - d.mean())
                    if historical
                    else None,
                    e5i=u.mean(),
                    e5j=v.mean(),
                    **welch(u, v),
                    **interval(x - y),
                )
            )
    return tables


def export(folder, out, archives):
    rows, launch, end = load(folder, archives)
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
    atomic(
        out / "audit.json",
        dict(
            launch=launch,
            completed=end,
            hashes=hashes,
            analysis={p.name: sha(p) for p in Path(__file__).parent.glob("*.py")},
            counts={k: len(v) for k, v in tables.items()},
            verified_blocks=len(rows) // len(SERVICES),
            repeated_paths=len(rows) * REPS * len(ARMS),
            confirmation="hold",
            workflow_calibrated=False,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("folder", "out", "archives"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    export(args.folder, args.out, args.archives)
