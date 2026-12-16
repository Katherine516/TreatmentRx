"""Exploratory immediate progression forecast audit on incoming HHH queues."""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from e5.patient import simulate
from e5b.forecast import scores
from e5k.experiment import COUNTS, SCENARIOS, SEEDS, redraw
from e5k.run import read
from e5l.experiment import Substitution, flows, prepare_case
from selection_timing.snapshots import atomic, sha

from .effects import estimate
from .sensitivity import DRAWS, expected_increment


class Capture(Substitution):
    def scores(self, arm, view, t, wait, service):
        # The final-step value table has no continuation. Reuse it with
        # the current visit's as-of belief to align both forecast horizons.
        terminal = np.broadcast_to(self.q[3], self.q.shape)
        predicted = -scores(self.planner, terminal, view, t, wait, service)[1]
        self.forecasts.append((predicted, view.reports[t]))
        return super().scores(arm, view, t, wait, service)


def strata(function, t):
    below = function[t] < function[0]
    previous = function[t - 1] < function[0]
    parts = {
        "new_low": below & ~previous,
        "still_low": below & previous,
        "back": ~below & previous,
        "neither": ~below & ~previous,
    }
    np.testing.assert_array_equal(sum(v.astype(int) for v in parts.values()), 1)
    return parts


def run_case(args):
    root, source, i = args
    name = f"{source}-{i:02d}-base.json"
    path = root / "blocks" / name
    if sha(path) != read(root / "completed.json")["records"][name]:
        raise ValueError(name)
    old = read(path)
    svc = SCENARIOS["base"]
    seed, pop, params, masks = prepare_case(source, i)
    slow = masks["slow_recovery=1"]
    rows, cache = [], {}
    for rep in range(DRAWS):
        new = redraw(pop, seed, rep)
        q = Capture("HHH", dict(cache), *params, new.tie, COUNTS, 1)
        q.forecasts = []
        result = simulate(new, q, "G", svc, COUNTS)
        cache["H"] = q.cache["H"]
        if (
            flows(result, q.benchmark, slow)
            != old["draws"][rep]["arms"]["HHH"]["visits"]
        ):
            raise ValueError("Different actions or outcomes")
        function = result.states % 4
        for t, (predicted, report) in enumerate(q.forecasts, 1):
            change = result.events[t]["request"].astype(int) - q.benchmark[t - 1]
            fell = function[t] < function[t - 1]
            truth = expected_increment(result.states[t], new.trait, report, fell, svc)
            for g, group in (("slow", slow), ("other", ~slow)):
                for label, mask in strata(function, t).items():
                    idx = group & mask
                    n = group.sum()
                    rows.append(
                        dict(
                            source=source,
                            block=i,
                            rep=rep,
                            group=g,
                            month=6 * t,
                            history=label,
                            prevalence=idx.sum() / n,
                            request=change[idx].sum() / n,
                            forecast=(predicted[idx] * change[idx]).sum() / n,
                            expected=(truth[idx] * change[idx]).sum() / n,
                            residual=((truth[idx] - predicted[idx]) * change[idx]).sum()
                            / n,
                        )
                    )
    return rows


def summarize(rows):
    out = []
    for month in (6, 12, 18):
        for metric in ("request", "prevalence", "forecast", "expected", "residual"):
            data = {
                (x["source"], x["block"], x["rep"], x["group"], x["history"]): x[metric]
                for x in rows
                if x["month"] == month
            }
            labels = ("new_low", "still_low", "back", "neither")
            for label in (*labels, "total"):
                keys = labels if label == "total" else (label,)
                s, o = [
                    np.array(
                        [
                            [
                                sum(data[src, i, r, g, k] for k in keys)
                                for r in range(DRAWS)
                            ]
                            for src in SEEDS
                            for i in range(20)
                        ]
                    )
                    for g in ("slow", "other")
                ]
                for g, y in (("slow", s), ("other", o), ("gap", s - o)):
                    out.append(
                        dict(
                            month=month,
                            metric=metric,
                            history=label,
                            group=g,
                            **estimate(y),
                        )
                    )
    return out


def export(root, out, jobs):
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        rows = []
        for i, batch in enumerate(
            pool.map(run_case, [(root, s, i) for i in range(20) for s in SEEDS])
        ):
            rows.extend(batch)
            print(i + 1, flush=True)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, data in (("cases.csv", rows), ("summary.csv", summarize(rows))):
        with (out / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(data)
        hashes[name] = sha(out / name)
    atomic(
        out / "audit.json",
        dict(
            status="exploratory",
            draws=DRAWS,
            hashes=hashes,
            archive=sha(root / "completed.json"),
            code=sha(Path(__file__)),
            increment_code=sha(Path(__file__).with_name("sensitivity.py")),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=3)
    a = p.parse_args()
    export(a.root, a.out, a.jobs)
