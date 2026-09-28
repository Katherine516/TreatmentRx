"""What is the most a better propensity model could possibly buy?

dWOLS's ``|A - pi|`` weight is doubly robust, so a more flexible propensity — a
forest, a boosted model, anything — protects the blip when the treatment-free
surface is wrong. That is a real argument, and the nuisance slots are the right
place for a flexible learner in this architecture: never the blip, which has no
coefficient vector to decompose (invariants 56-60), no sandwich (invariant 38),
and therefore no candidate set and no simultaneous level.

The ceiling is measurable **without writing the learner**. Substitute the
generator's own pair-conditional propensity, which no fitted model can beat, and
read the gap against the deployed linear-probability model. Whatever that gap
is, it bounds every possible improvement.

Scored as pooled ``|bias|`` over the blip parameters rather than mean absolute
error: confounding is a systematic shift and at this cohort size the sampling
spread swamps it. That is invariant 40's distinction and the lesson invariant 74
learned by measuring it the wrong way first.

**The answer on the deployed cohort is that there is no headroom** — see
invariant 83. `ra_cohort.assignment_probabilities` scores arms from
``blip_basis(features)``, so a linear model on that basis is not misspecified
and already matches the oracle. Headroom appears only under ``curvature > 0``,
which is off by default and is a test fixture rather than a seam (invariant 75).

    PYTHONPATH=src python3 -m treatmentrx.feedback.nuisance_headroom
"""
from __future__ import annotations

import argparse
import json
import statistics

from treatmentrx.arms import REFERENCE_ARM, TREATMENT_ARMS
from treatmentrx.estimation import dwols as dwols_module
from treatmentrx.estimation.basis import BLIP_BASIS
from treatmentrx.simulation.ra_cohort import (
    TRUE_BLIPS,
    assignment_probabilities,
    generate_ra_cohort,
)

DEFAULT_SEEDS = tuple(range(7000, 7012))
DEFAULT_SIZE = 400
DEFAULT_CURVATURES = (0.0, 0.05, 0.10, 0.15)

PARAMETERS = [
    (arm, term)
    for arm in TREATMENT_ARMS
    if arm != REFERENCE_ARM
    for term in BLIP_BASIS
]


def _oracle_propensities(self, rows):
    """The generator's own pair-conditional propensity, `p_a / (p_a + p_ref)`.

    Each `ArmFit` is one-vs-reference, so the relevant quantity is the
    probability of this arm *given* one of the two was chosen. Unbeatable by
    construction, which is the whole point: it is a ceiling, not a proposal.
    """
    out = []
    for features, _, _ in rows:
        probabilities = assignment_probabilities(features)
        denominator = probabilities[self.arm] + probabilities[REFERENCE_ARM]
        out.append(
            probabilities[self.arm] / denominator if denominator > 0 else 0.5
        )
    return out


def _unweighted(self, rows):
    """A constant propensity makes `|A - pi|` a constant weight, i.e. OLS."""
    return [0.5] * len(rows)


def _pooled_bias(curvature, propensities, seeds, size) -> float:
    original = dwols_module.ArmFit._propensities
    try:
        dwols_module.ArmFit._propensities = propensities
        per_seed = []
        for seed in seeds:
            model = dwols_module.DWOLSModel(
                generate_ra_cohort(size, seed, curvature=curvature)
            )
            truth = {arm: dict(zip(BLIP_BASIS, TRUE_BLIPS[arm])) for arm, _ in PARAMETERS}
            per_seed.append({
                key: model.blip_parameters(key[0])[key[1]] - truth[key[0]][key[1]]
                for key in PARAMETERS
            })
    finally:
        dwols_module.ArmFit._propensities = original
    return sum(
        abs(statistics.mean(errors[key] for errors in per_seed))
        for key in PARAMETERS
    )


def propensity_headroom(
    curvatures: tuple[float, ...] = DEFAULT_CURVATURES,
    seeds: tuple[int, ...] = DEFAULT_SEEDS,
    size: int = DEFAULT_SIZE,
) -> dict:
    deployed = dwols_module.ArmFit._propensities
    rows = []
    for curvature in curvatures:
        unweighted = _pooled_bias(curvature, _unweighted, seeds, size)
        fitted = _pooled_bias(curvature, deployed, seeds, size)
        oracle = _pooled_bias(curvature, _oracle_propensities, seeds, size)
        rows.append({
            "curvature": curvature,
            "deployed_cohort": curvature == 0.0,
            "no_weight_ols": round(unweighted, 4),
            "deployed_linear_probability": round(fitted, 4),
            "oracle_propensity": round(oracle, 4),
            "headroom": round(fitted - oracle, 4),
        })
    at_zero = next(r for r in rows if r["deployed_cohort"])
    return {
        "size": size,
        "seeds": len(seeds),
        "parameters_scored": len(PARAMETERS),
        "curve": rows,
        "headroom_on_the_deployed_cohort": at_zero["headroom"],
        "a_flexible_propensity_is_worth_building": at_zero["headroom"] > 0.0,
        "note": (
            "headroom = deployed - oracle, the most ANY better propensity "
            "model can remove. At curvature 0 — the cohort that serves — it is "
            "zero or negative, because `assignment_probabilities` scores arms "
            "from `blip_basis(features)` and a linear model on that basis is "
            "not misspecified. A learner that *helps* at curvature 0 is "
            "evidence of a bug, not of a better model; that is the control "
            "discipline invariant 75 used. Any future attempt needs "
            "cross-fitting or the plug-in bias breaks the sandwich's "
            "asymptotics, and belongs in the propensity, the treatment-free "
            "surface, the censoring model or the augmenting Q of "
            "`sequential_dr_value` — never in the blip."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=len(DEFAULT_SEEDS))
    args = parser.parse_args()
    seeds = tuple(range(7000, 7000 + args.seeds))
    print(json.dumps(propensity_headroom(seeds=seeds), indent=2))


if __name__ == "__main__":
    main()
