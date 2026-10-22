"""What each choice of decision rule costs, as a surface rather than an opinion.

The agent recommends for 11% of patients and three overlapping strata — union
207 of 240 — abstain for 100% of their members. That is not a defect: the
ranking underneath is unchanged and excellent (`if_forced_to_commit` reads
0.925 oracle-arm at mean regret 0.0003). It is a consequence of three numbers
nobody has approved, and the question "what should the threshold be?" has no
answer in the abstract.

It has one in front of a table. This sweeps the two levers that are actually
available and reports, for each cell, what is bought and what is paid:

* the **care-goal minimum benefit**, `GOAL_ACTION_THRESHOLD` — illustrative,
  and originally calibrated against a *point gap* rather than the lower bound
  it is now compared to, so its meaning changed without it being re-derived
  (invariant 24's rule).
* the **family-wise level**, `simultaneous_alpha` over all unordered arm pairs.
  Invariant 32 argues for all-pairs on the grounds that the leader is selected
  by looking at every arm, and this does not reopen that — it prices it, which
  is a different thing.

**The third lever is cohort size and it is not swept here** because `cli power`
already prices it (about 9,945 trajectories for 30% abstention under this
rule). Between them the two files cover the decomposition: at the deployed SE
the 0.0707 effective bar is 0.0200 threshold + 0.0338 ordinary 95% half-width +
0.0168 Bonferroni, so the sample-size term is the largest and this file sweeps
the two smaller ones.

**Read the cost column, not the rate column.** Every cell that recommends more
also recommends on smaller true gaps, and the honest comparison is regret when
committing — a rule that recommends twice as often at ten times the regret is
worse, and only the paired columns show that. Lowering a bar until the rate
looks acceptable is the tuning invariant 32 exists to refuse; this table exists
so that a *clinician* can set the bar on evidence, not so that anyone here can.

    PYTHONPATH=src python3 -m treatmentrx.feedback.decision_surface
"""
from __future__ import annotations

import argparse
import json
import statistics

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.data import DataLayer
from treatmentrx.data.contract import DataContractError
from treatmentrx.domain import CareGoal, RecommendationStatus
from treatmentrx.estimation import training
from treatmentrx.estimation import goal_conditioned
from treatmentrx.estimation.features import model_features, stage_index
from treatmentrx.orchestrator import TreatmentRxOrchestrator
from treatmentrx.simulation.fhir_export import simulated_bundles
from treatmentrx.simulation.ra_cohort import (
    oracle_action_value,
    oracle_arm,
    oracle_value,
)

DEFAULT_PATIENTS = 120
DEFAULT_SEED = 4242

#: Thresholds to sweep for the induction goal. 0.02 is deployed.
DEFAULT_THRESHOLDS = (0.00, 0.01, 0.02, 0.04, 0.06)

#: Families, as the number of comparisons the Bonferroni divisor assumes.
#: 1 is pointwise, 5 is leader-vs-each, 15 is all unordered pairs of six arms
#: and is what the agent deploys.
DEFAULT_FAMILIES = (1, 5, 15)

#: Strata that read 100% abstention on the deployed rule, and the reason this
#: sweep reports them: a pooled rate that improves while a stratum stays at
#: 100% has not made the agent usable for that stratum.
_STRATA = {
    "anti-CCP negative": lambda f: f.get("anti_ccp", 0.0) < 0.5,
    "TNF naive": lambda f: f.get("prior_tnf", 0.0) < 0.5,
    "das28 >= 5.89": lambda f: f.get("das28", 0.0) >= 5.89,
}


class _Patched:
    """Hold `GOAL_ACTION_THRESHOLD` and the family size for one cell.

    Patching rather than reimplementing, because a reimplementation of the
    decision rule is a second decision path and this repo opens on why that is
    the failure to design against. The real `DecisionLayer` runs in every cell.
    """

    def __init__(self, threshold: float, family: int) -> None:
        self.threshold = threshold
        self.family = family

    def __enter__(self):
        from treatmentrx.decision import DecisionLayer

        self._goal = dict(goal_conditioned.GOAL_ACTION_THRESHOLD)
        self._alpha = DecisionLayer._simultaneous_alpha
        for goal in goal_conditioned.GOAL_ACTION_THRESHOLD:
            goal_conditioned.GOAL_ACTION_THRESHOLD[goal] = self.threshold
        family = self.family
        DecisionLayer._simultaneous_alpha = lambda self, n: 0.05 / family
        return self

    def __exit__(self, *exc):
        from treatmentrx.decision import DecisionLayer

        goal_conditioned.GOAL_ACTION_THRESHOLD.clear()
        goal_conditioned.GOAL_ACTION_THRESHOLD.update(self._goal)
        DecisionLayer._simultaneous_alpha = self._alpha
        return False


def _score_cell(bundles, horizon) -> dict:
    """One (threshold, family) cell, scored against the generating process."""
    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    layer = DataLayer()
    committed_regrets: list[float] = []
    committed_hits = 0
    gaps: dict[str, list[float]] = {}
    per_stratum: dict[str, list[int]] = {name: [] for name in _STRATA}
    scored = 0
    recommends = 0

    for bundle in bundles:
        try:
            recommendation = orchestrator.run(bundle)
            state = layer.build_patient_state(bundle)
        except DataContractError:
            continue
        features = model_features(state.stages)
        index = stage_index(state.stages, horizon)
        scored += 1

        ranked = sorted(
            TREATMENT_ARMS,
            key=lambda arm: oracle_action_value(features, arm, index),
            reverse=True,
        )
        true_gap = (
            oracle_action_value(features, ranked[0], index)
            - oracle_action_value(features, ranked[1], index)
        )
        committed = recommendation.status is RecommendationStatus.RECOMMEND
        gaps.setdefault("recommend" if committed else "declined", []).append(true_gap)
        for name, predicate in _STRATA.items():
            if predicate(features):
                per_stratum[name].append(0 if committed else 1)

        if committed:
            recommends += 1
            arm = recommendation.recommended_arm
            committed_regrets.append(
                oracle_value(features, index)
                - oracle_action_value(features, arm, index)
            )
            if arm == oracle_arm(features, index):
                committed_hits += 1

    return {
        "patients": scored,
        "recommend": recommends,
        "recommend_rate": round(recommends / scored, 4) if scored else None,
        # The cost column. A rule that recommends more on smaller gaps is not
        # better, and only this pair shows it.
        "oracle_arm_rate_when_it_commits": (
            round(committed_hits / recommends, 4) if recommends else None
        ),
        "mean_regret_when_it_commits": (
            round(statistics.mean(committed_regrets), 5) if committed_regrets else None
        ),
        "max_regret_when_it_commits": (
            round(max(committed_regrets), 5) if committed_regrets else None
        ),
        "mean_true_gap_recommend": (
            round(statistics.mean(gaps["recommend"]), 4) if gaps.get("recommend") else None
        ),
        "mean_true_gap_declined": (
            round(statistics.mean(gaps["declined"]), 4) if gaps.get("declined") else None
        ),
        "abstention_is_earned": (
            bool(gaps.get("recommend") and gaps.get("declined")
                 and statistics.mean(gaps["recommend"])
                 > statistics.mean(gaps["declined"]))
        ),
        "stratum_abstention": {
            name: round(statistics.mean(values), 4) if values else None
            for name, values in per_stratum.items()
        },
        "strata_still_at_100_percent": sorted(
            name for name, values in per_stratum.items()
            if values and statistics.mean(values) == 1.0
        ),
    }


def decision_surface(
    thresholds: tuple[float, ...] = DEFAULT_THRESHOLDS,
    families: tuple[int, ...] = DEFAULT_FAMILIES,
    patients: int = DEFAULT_PATIENTS,
    seed: int = DEFAULT_SEED,
) -> dict:
    horizon = training.fitted().pooled.n_stages
    bundles = list(simulated_bundles(patients, seed=seed))
    deployed_threshold = goal_conditioned.GOAL_ACTION_THRESHOLD[CareGoal.INDUCTION]

    cells = []
    for family in families:
        for threshold in thresholds:
            with _Patched(threshold, family):
                cell = _score_cell(bundles, horizon)
            cell.update({
                "family_comparisons": family,
                "alpha": round(0.05 / family, 5),
                "threshold": threshold,
                "deployed": family == 15 and threshold == deployed_threshold,
            })
            cells.append(cell)

    deployed = next((c for c in cells if c["deployed"]), None)
    return {
        "patients_scored": patients,
        "seed": seed,
        "deployed_cell": deployed,
        "cells": cells,
        "note": (
            "Read the cost columns beside the rate. Every cell that recommends "
            "more also recommends on smaller true gaps; a rule is only better "
            "if `oracle_arm_rate_when_it_commits` and the regret columns hold "
            "while the rate rises. `strata_still_at_100_percent` is there "
            "because a pooled rate can improve while a stratum stays mute, and "
            "the three listed are the ones that do on the deployed rule — they "
            "overlap heavily, union 207 of 240. Cohort size is the third lever "
            "and is priced by `cli power`, not here; at the deployed standard "
            "error it is the largest of the three terms in the effective bar."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patients", type=int, default=DEFAULT_PATIENTS)
    args = parser.parse_args()
    print(json.dumps(decision_surface(patients=args.patients), indent=2))


if __name__ == "__main__":
    main()
