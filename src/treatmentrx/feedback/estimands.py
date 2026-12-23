"""Selected single-model policy value and descriptive holdout summaries.

These are not ITT or per-protocol effects and do not evaluate the full agent.
The patient's deviation profile is context, never a multiplier on policy value.
"""

from __future__ import annotations

from treatmentrx.domain import EstimandResult, StageRecord

_NOTES = {
    "per_decision_policy_hajek": (
        "Per-decision policy-matching Hajek value of the selected single model; "
        "not a randomized ITT effect or full-system policy value."
    ),
    "no_arm_change_subset_hajek": (
        "Restricted to decision points with no switch away from the previous arm. "
        "Informative only if switching is not outcome-driven — on this cohort it is, "
        "so this is descriptive selection, not a causal effect or an upper bound."
    ),
    "observed_outcome_mean": "Observed mean outcome; no causal treatment contrast or adherence adjustment.",
}


class EstimandReporter:
    def report(self, stages: list[StageRecord], selected=None) -> list[EstimandResult]:
        """Model-level estimands from the held-out cohort.

        `stages` is the patient's own history; it does not enter the estimand
        values and is used only to describe their deviation profile.
        """
        from treatmentrx.estimation import training

        values = training.holdout_estimands()
        deviations = self.deviation_profile(stages)
        return [
            EstimandResult(
                estimand=name,
                policy_value=value,
                n_effective=n_effective,
                note=f"{_NOTES[name]} Patient profile: {deviations}.",
            )
            for name, (value, n_effective) in values.items()
        ]

    def deviation_profile(self, stages: list[StageRecord]) -> str:
        """How far this patient's own trajectory departed from its assignments."""
        completed = [stage for stage in stages if stage.end_day is not None]
        switched = sum(
            1 for stage in completed if stage.switching and stage.switching.switched
        )
        adherent = sum(
            1
            for stage in completed
            if stage.switching is None
            or (not stage.switching.switched and stage.switching.adherence >= 0.8)
        )
        return f"{adherent}/{len(completed)} adherent completed stages, {switched} switch event(s)"


__all__ = ["EstimandReporter"]
