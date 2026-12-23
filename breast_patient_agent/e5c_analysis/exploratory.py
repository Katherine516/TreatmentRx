"""Post hoc descriptive checks. The recorded primary decision stays fixed."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from statistics import mean, stdev

from e4_analysis.report import ci
from e5_analysis.report import LABELS
from selection_timing.snapshots import atomic, sha
from .report import read, size


def supplement(folder, out):
    rows, launch, _ = read(folder)
    cases = [r["scenarios"]["base"] for r in rows]
    groups = []
    for label in LABELS:
        for key in ("request", "advanced", "function", "value"):
            values = [
                x["J"]["groups"][label][key] - x["D"]["groups"][label][key]
                for x in cases
            ]
            groups.append(dict(group=label, metric=key, **ci(values)))
    reductions = [x["D"]["advanced"] - x["J"]["advanced"] for x in cases]
    sensitivity = []
    for factor in (0.5, 0.75, 1.0):
        for inflation in (1.0, 1.25):
            gap = mean(reductions) * factor
            sd = stdev(reductions) * inflation
            sensitivity.append(
                dict(
                    effect_fraction=factor,
                    sd_multiplier=inflation,
                    gap=gap,
                    sd=sd,
                    illustrative_cohorts=size(gap, sd) or "unsupported",
                )
            )
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, table in (
        ("group_intervals", groups),
        ("progression_precision", sensitivity),
    ):
        path = out / (name + ".csv")
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        hashes[path.name] = sha(path)
    atomic(
        out / "audit.json",
        dict(
            identity=launch["identity"],
            post_hoc=True,
            hashes=hashes,
            script=sha(Path(__file__)),
            report=sha(Path(__file__).with_name("report.py")),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    a = parser.parse_args()
    supplement(a.folder, a.out)
