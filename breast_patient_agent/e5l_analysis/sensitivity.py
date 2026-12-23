"""Exploratory batch-only stress test. Alter the function kernel, never the allocator."""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
from e5 import patient
from e5.policy import assisted
from e5k.experiment import COUNTS, SCENARIOS, SEEDS, endpoints, redraw
from e5k.run import read
from e5l.experiment import Substitution, prepare_case
from followup.cohort import tables
from patient_agents.world import TRAIT_CELLS
from selection_timing.snapshots import SUB, atomic, sha

from .effects import estimate

SCALES = (1.0, 0.5, 0.0)
DRAWS = 3
RULES = ("HDD", "DHD", "DDH")


def kernel(scale):
    """Interpolate paired slow/fast transition CDFs with all other traits fixed."""
    if not 0 <= scale <= 1:
        raise ValueError("Gap fraction")
    cdf = tables()[-1]
    result = cdf.copy()
    for i, t in enumerate(TRAIT_CELLS):
        opposite = replace(t, recovery="fast" if t.recovery == "slow" else "slow")
        other = cdf[TRAIT_CELLS.index(opposite)]
        result[i] = scale * cdf[i] + (1 - scale) * 0.5 * (cdf[i] + other)
    np.testing.assert_allclose(result[..., 3::4], cdf[..., 3::4], rtol=0, atol=1e-12)
    return result


def expected_increment(current, trait, report, fell, service):
    """Exact conditional incremental probability of new progression from a request."""
    p = 1.0 - tables()[-1][trait, current, :, 7]
    p0 = assisted(report, fell)
    revised = service.accuracy * assisted(1, fell) + (
        1.0 - service.accuracy
    ) * assisted(0, fell)
    p1 = p0 + service.completion * (revised - p0)
    standard, delta = p[:, 0], p[:, 1] - p[:, 0]
    gain = (
        service.risk
        + (1 - service.risk) * (standard + delta * p1)
        - (standard + delta * p0)
    )
    return np.where(current // 4 == 1, gain, 0.0)


class Trace(Substitution):
    def scores(self, arm, view, t, wait, service):
        if self.code[t - 1] == "H":
            self.report = view.reports[t].copy()
        return super().scores(arm, view, t, wait, service)


def run_case(args):
    archive, source, i = args
    name = f"{source}-{i:02d}-base.json"
    raw = archive / "blocks" / name
    if sha(raw) != read(SUB / "docs/e5k/audit.json")["completed"]["records"][name]:
        raise ValueError("E5k mismatch")
    old = read(raw)
    svc = SCENARIOS["base"]
    seed, pop, params, masks = prepare_case(source, i)
    rows = []
    for scale in SCALES:
        distribution = kernel(scale)
        starts = {}
        # This patch is process-local to the dedicated sensitivity worker.
        with patch.object(
            patient, "tables", return_value=(*tables()[:-1], distribution)
        ):
            for rep in range(DRAWS):
                new = redraw(pop, seed, rep)
                cache = dict(starts)
                tail = (*params, new.tie, COUNTS, 1)
                d = patient.simulate(new, Trace("DDD", cache, *tail), "G", svc, COUNTS)
                if (
                    scale == 1.0
                    and endpoints(d, d, new, svc, masks)
                    != old["draws"][rep]["results"]["D"]
                ):
                    raise ValueError("Control replay failed")
                for t, rule in enumerate(RULES, 1):
                    q = Trace(rule, cache, *tail)
                    path = patient.simulate(new, q, "G", svc, COUNTS)
                    if not np.array_equal(path.states[: t + 1], d.states[: t + 1]):
                        raise ArithmeticError("Changed prefix")
                    event = path.events[t]
                    local = d.events[t]["request"]
                    if not np.array_equal(q.benchmark[t - 1], local):
                        raise ArithmeticError("Incorrect control")
                    change = event["request"].astype(int) - local
                    state = d.states[t]
                    fell = state % 4 < d.states[t - 1] % 4
                    inc = expected_increment(state, new.trait, q.report, fell, svc)
                    for group, mask in (
                        ("slow", masks["slow_recovery=1"]),
                        ("other", masks["slow_recovery=0"]),
                    ):
                        rows.append(
                            dict(
                                source=source,
                                block=i,
                                rep=rep,
                                scale=scale,
                                month=6 * t,
                                group=group,
                                request=float(change[mask].mean()),
                                expected_onset=float((change * inc)[mask].mean()),
                                low=float((state % 4 < new.initial % 4)[mask].mean()),
                            )
                        )
                starts.update({k: v for k, v in cache.items() if len(k) == 1})
    return rows


def summarize(rows):
    out = []
    for month in (6, 12, 18):
        for metric in ("request", "expected_onset", "low"):
            v = {
                (x["source"], x["block"], x["rep"], x["group"], x["scale"]): x[metric]
                for x in rows
                if x["month"] == month
            }
            default = None
            for scale in SCALES:
                slow, other = [
                    np.array(
                        [
                            [v[s, i, r, g, scale] for r in range(DRAWS)]
                            for s in SEEDS
                            for i in range(20)
                        ]
                    )
                    for g in ("slow", "other")
                ]
                gap = slow - other
                if default is None:
                    default = gap
                for group, y in (
                    ("slow", slow),
                    ("other", other),
                    ("gap", gap),
                    ("gap_change", gap - default),
                ):
                    out.append(
                        dict(
                            month=month,
                            metric=metric,
                            scale=scale,
                            group=group,
                            **estimate(y),
                        )
                    )
    return out


def export(archive, out, jobs):
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        rows = []
        for i, batch in enumerate(
            pool.map(run_case, [(archive, s, i) for i in range(20) for s in SEEDS])
        ):
            rows.extend(batch)
            print(i + 1, flush=True)
    out.mkdir(parents=True, exist_ok=False)
    checks = {}
    for name, data in (("cases.csv", rows), ("summary.csv", summarize(rows))):
        with (out / name).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
        checks[name] = sha(out / name)
    atomic(
        out / "audit.json",
        dict(
            status="exploratory",
            phase="separate",
            hashes=checks,
            code=sha(Path(__file__)),
            archive=sha(archive / "completed.json"),
            draws=DRAWS,
            scales=SCALES,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    export(a.archive, a.out, a.jobs)
