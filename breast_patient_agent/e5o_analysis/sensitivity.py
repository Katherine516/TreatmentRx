"""Exploratory paired checks on fixed OR switches and one-visit substitutions."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
import numpy as np
from e5o.policy import ARMS
from e5l_analysis.effects import estimate
from e5m.feasibility import write
from selection_timing.snapshots import atomic, sha
from .report import require


def run(folder, out):
    rows = []
    for name in ("components", "visits"):
        with (folder / (name + ".csv")).open() as f:
            data = list(csv.DictReader(f))
        for svc in ("base", "rolling"):
            part = [x for x in data if x["service"] == svc and int(x["block"]) >= 2]

            def values(field, **where):
                samples = defaultdict(dict)
                for x in part:
                    if all(x[k] == v for k, v in where.items()):
                        samples[x["source"], x["block"]][int(x["rep"])] = float(
                            x[field]
                        )
                require(len(samples) == 36, "Missing cohort")
                return np.array(
                    [[samples[k][j] for j in range(3)] for k in sorted(samples)]
                )

            def save(measure, month, arm, arr):
                rows.append(
                    dict(
                        service=svc,
                        measure=measure,
                        month=month,
                        arm=arm,
                        **estimate(arr),
                    )
                )

            if name == "components":
                for target in ("exact", "actual"):
                    arrays = []
                    for model in ("O", "C"):
                        key = dict(assignment="OR", model=model)
                        arrays.append(
                            (values("pred", **key) - values(target, **key)).mean(1) ** 2
                        )
                    # Paired difference of squared errors of cohort means. No replicate-level SE.
                    diff = arrays[1] - arrays[0]
                    from scipy.stats import t

                    half = (
                        diff.std(ddof=1)
                        / len(diff) ** 0.5
                        * t.ppf(0.975, len(diff) - 1)
                    )
                    rows.append(
                        dict(
                            service=svc,
                            measure="mse_C_minus_O_" + target,
                            month=18,
                            arm="OR",
                            n=36,
                            estimate=float(diff.mean()),
                            lower=float(diff.mean() - half),
                            upper=float(diff.mean() + half),
                        )
                    )
            else:
                for month in ("6", "12", "18"):
                    for a in ARMS:
                        y = values("realized", arm=a, month=month)
                        save("visit_vs_D", month, a, y)
                        if a != "OR":
                            save(
                                "visit_vs_OR",
                                month,
                                a,
                                y - values("realized", arm="OR", month=month),
                            )
    out.mkdir(parents=True, exist_ok=False)
    keys = ("service", "measure", "month", "arm", "n", "estimate", "lower", "upper")
    write(out / "paired.csv", [{k: r[k] for k in keys} for r in rows])
    atomic(
        out / "audit.json",
        dict(
            input=sha(folder / "audit.json"),
            code=sha(Path(__file__)),
            results=sha(out / "paired.csv"),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    run(**vars(p.parse_args()))
