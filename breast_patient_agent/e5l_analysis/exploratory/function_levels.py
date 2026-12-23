"""Post hoc split of the HHH history diagnostic by current and baseline function."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch

import numpy as np
from e5k.experiment import SEEDS
from e5l_analysis import history
from e5l_analysis.effects import estimate
from selection_timing.snapshots import atomic, sha

METRICS = ("prevalence", "request", "forecast", "expected", "residual")
LABELS = ("below", "at_lower", "at_top", "above")


def levels(f, t):
    # Minimum baseline is one below the maximum, so initial level and
    # change are uniquely determined in all three non-low categories.
    start, now = f[0], f[t]
    return dict(
        below=now < start,
        at_lower=(now == start) & (start == 2),
        at_top=(now == start) & (start == 3),
        above=now > start,
    )


def block(args):
    with patch.object(history, "strata", levels):
        return history.run_case(args)


def summarize(data, control):
    result = []
    for metric in METRICS:
        for month in (6, 12, 18):
            arr = np.array([r[metric] for r in data if r["month"] == month])
            arr = arr.reshape(40, history.DRAWS, 2, 4)
            # Compare each group's sum with the original four-category analysis.
            old = np.array(
                [float(r[metric]) for r in control if int(r["month"]) == month]
            )
            np.testing.assert_allclose(
                arr.sum(-1), old.reshape(arr.shape).sum(-1), atol=1e-12, rtol=0
            )
            for i, label in enumerate(LABELS):
                slow, other = arr[:, :, 0, i], arr[:, :, 1, i]
                for group, values in (
                    ("slow", slow),
                    ("other", other),
                    ("gap", slow - other),
                ):
                    result.append(
                        dict(
                            metric=metric,
                            month=month,
                            group=group,
                            level=label,
                            **estimate(values),
                        )
                    )
    return result


def export(root, original, out, jobs):
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        cases = []
        for i, batch in enumerate(
            pool.map(block, [(root, s, i) for i in range(20) for s in SEEDS])
        ):
            cases.extend(batch)
            print(i + 1, flush=True)
    with (original / "cases.csv").open() as f:
        summary = summarize(cases, list(csv.DictReader(f)))
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, rows in (("summary.csv", summary), ("cases.csv", cases)):
        with (out / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        hashes[name] = sha(out / name)
    atomic(
        out / "audit.json",
        dict(
            status="post hoc",
            hashes=hashes,
            code=sha(Path(__file__)),
            history=sha(original / "audit.json"),
            archive=sha(root / "completed.json"),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("root", "original", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    export(a.root, a.original, a.out, a.jobs)
