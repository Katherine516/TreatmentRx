"""Do the serving ensemble's two members converge on the same blip?

Invariant 16 bounds the contrast standard error by ``sum w_k SE_k``, which is a
valid Cauchy-Schwarz bound on the sampling variance of the weighted average
**with the weights held fixed**. Proper model averaging also carries a
between-model term ``sum w_k (theta_k - theta_bar)^2``, and invariants 56 and 60
measured the two members disagreeing by up to 0.041 on one patient's blip
against a contrast standard error of 0.0173. Whether that term belongs in the
published interval had never been asked.

It turns on one question. If both members are consistent for the **same**
estimand — which is what invariant 18 requires of anything in the ensemble —
their disagreement is itself sampling noise, is already inside
``Var(theta_bar)`` through the covariance, and adding it would double-count. If
they are not, it is a bias that no weighting scheme repairs and the bound
understates.

Sampling noise decays at ``n^-0.5``. A structural gap does not decay at all. So
the two are separable by sweeping the training size and reading the slope.

**Split by horizon or this measures the stage mix.** Invariant 40 established
that dWOLS publishes a single-visit blip while ``Q-Pooled`` publishes a
value-to-go divided by the remaining horizon, and that those coincide *exactly*
at a terminal block and nowhere else. A statistic pooled over stages is
therefore dominated by whichever patients sit away from the terminal block: the
first version of this study took a max over patients, read a slope of -0.014,
and would have been written down as an invariant-18 violation across the whole
ensemble. It was measuring the stage mix. See invariant 82.

Reported rather than pinned by the suite: the slope comes from four sizes at
three draws each, and invariant 74's rule applies — a test that flips on the
seed block is worse than no test. Re-run this instead of quoting it.

    PYTHONPATH=src python3 -m treatmentrx.feedback.ensemble_agreement
"""
from __future__ import annotations

import argparse
import json
import math
import statistics

from treatmentrx.data import DataLayer
from treatmentrx.estimation import training
from treatmentrx.estimation.features import model_features
from treatmentrx.simulation.fhir_export import simulated_bundles

DEFAULT_SIZES = (140, 280, 560, 1120)
DEFAULT_DRAWS = 3
DEFAULT_PATIENTS = 40

#: A slope at or below this reads as sampling noise rather than a fixed gap.
#: Nominal for noise is -0.50; the terminal block measures -0.44 over four
#: sizes, and horizon 2 measures -0.03.
NOISE_SLOPE_BAR = -0.35


def _disagreement_by_horizon(fit, patients: int) -> dict[int, list[float]]:
    """Per-arm |Q-Pooled blip / horizon  -  dWOLS blip|, keyed by horizon.

    The division is invariant 9's: without it this would measure a horizon
    rather than a disagreement.
    """
    layer = DataLayer()
    out: dict[int, list[float]] = {}
    for bundle in simulated_bundles(patients):
        try:
            state = layer.build_patient_state(bundle)
        except Exception:
            continue  # a record the gate refuses is not an ensemble question
        features = model_features(state.stages)
        index = state.stages[-1].stage - 1
        horizon = fit.pooled.remaining_stages(index)
        for arm in state.feasible_arms:
            try:
                gap = abs(
                    fit.pooled.blip(arm, features, index) / horizon
                    - fit.dwols.blip(arm, features)
                )
            except Exception:
                continue
            out.setdefault(horizon, []).append(gap)
    return out


def _slope(points: list[tuple[int, float]]) -> float | None:
    """Ordinary least squares on log size against log disagreement."""
    if len(points) < 3:
        return None
    xs = [math.log(n) for n, _ in points]
    ys = [math.log(v) for _, v in points]
    mean_x, mean_y = statistics.mean(xs), statistics.mean(ys)
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0:
        return None
    return sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator


def agreement_decay(
    sizes: tuple[int, ...] = DEFAULT_SIZES,
    draws: int = DEFAULT_DRAWS,
    patients: int = DEFAULT_PATIENTS,
) -> dict:
    """Sweep the training size and report the decay slope per horizon.

    Restores both ``COHORT_SIZE`` and ``COHORT_SEED``, which invariant 78 is the
    scar for: a restored size with a drifted seed leaves everything after it
    scoring against a cohort nobody chose.
    """
    original_size, original_seed = training.COHORT_SIZE, training.COHORT_SEED
    by_size: dict[int, dict[int, list[float]]] = {}
    try:
        for size in sizes:
            pooled: dict[int, list[float]] = {}
            for draw in range(draws):
                training.COHORT_SEED = original_seed + draw
                training.COHORT_SIZE = size
                training.reset()
                for horizon, gaps in _disagreement_by_horizon(
                    training.fitted(), patients
                ).items():
                    pooled.setdefault(horizon, []).extend(gaps)
            by_size[size] = pooled
    finally:
        training.COHORT_SIZE, training.COHORT_SEED = original_size, original_seed
        training.reset()

    horizons = sorted({h for block in by_size.values() for h in block})
    rows = []
    for horizon in horizons:
        points = [
            (size, statistics.mean(block[horizon]))
            for size, block in sorted(by_size.items())
            if block.get(horizon)
        ]
        slope = _slope(points)
        rows.append(
            {
                "horizon": horizon,
                "terminal": horizon == 1,
                "observations": sum(
                    len(block[horizon]) for block in by_size.values()
                    if block.get(horizon)
                ),
                "mean_disagreement_by_size": {n: round(v, 4) for n, v in points},
                "log_log_slope": None if slope is None else round(slope, 3),
                "reads_as": (
                    "insufficient sizes" if slope is None
                    else "sampling noise" if slope <= NOISE_SLOPE_BAR
                    else "a fixed structural gap"
                ),
            }
        )
    terminal = next((r for r in rows if r["terminal"]), None)
    return {
        "sizes": list(sizes),
        "training_cohorts_drawn": draws,
        "patients_scored_per_draw": patients,
        "noise_slope_bar": NOISE_SLOPE_BAR,
        "by_horizon": rows,
        "between_model_term_belongs_in_the_interval": (
            None if terminal is None or terminal["log_log_slope"] is None
            else terminal["log_log_slope"] > NOISE_SLOPE_BAR
        ),
        "note": (
            "At the terminal block — where `build_patient_state` puts about 95% "
            "of served patients — a slope near -0.5 means the members' "
            "disagreement is sampling noise, already inside Var(theta_bar), so "
            "invariant 16's bound is correct and adding a between-model term "
            "would double-count. A flat slope at any horizon is invariant 40's "
            "mechanism: the two members coincide exactly at a terminal block "
            "and nowhere else. Split by horizon; a statistic pooled over stages "
            "measures the stage mix."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draws", type=int, default=DEFAULT_DRAWS)
    parser.add_argument("--patients", type=int, default=DEFAULT_PATIENTS)
    args = parser.parse_args()
    print(json.dumps(
        agreement_decay(draws=args.draws, patients=args.patients), indent=2
    ))


if __name__ == "__main__":
    main()
