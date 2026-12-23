"""Layer 2 — `PatientState` to a set of `RegimeEstimate`s.

Current behavior: adapters declare their actual score targets. Intermediate
immediate-outcome dWOLS estimates are excluded from the sequential Q score and
its uncertainty calculation. Terminal members may combine only after semantic
matching. The historical rationale below is NOT an inference-validity claim.

Two estimators score the same arm menu on the same scale, fit once per process on
the same training split (`training.py`). They are kept deliberately different in
their failure modes: stage-specific Q-learning is an outcome-model method, dWOLS
is doubly-robust. Averaging them is only informative because they can fail
differently. Matching targets is necessary, not sufficient for valid inference.

That second condition is why the shared-blip fit is not here. It is still fitted
and still scored; `training.SERVING_ENSEMBLE` carries the membership and the
measurements behind it. Averaging a stage-pooled ψ with a stage-resolved one
produced an ensemble centred between two parameters, which no weighting can
repair.

This layer hands the estimators the patient's `StageRecord`s untouched, so the
timing, belief, switching and competing-risk annotations from Layer 1 reach the
covariate mapping intact.

**There is no regime-selection step, deliberately.** An `AdaptiveRegimeSelector`
used to run here and route the patient to SPTR, DTR or a hybrid. Its result was
passed to every estimator and read by none of them — `RegimeEstimate.regime_type`
comes from the estimator's own class — and the "BIC" it selected on was
degenerate: the stage-specific term was `sum((outcome - stage.outcome) ** 2)`
over the same sequence twice, which is identically zero, so one side of the
comparison was a constant. The shared-versus-stage-specific question it purported
to answer is not resolved by unconditional averaging. Stage-specific score
compatibility now takes precedence over historical ensemble membership.
"""

from __future__ import annotations

from dataclasses import replace

from treatmentrx.contracts import LayerDiagnostic, PatientState, RegimeEstimate
from treatmentrx.estimation.dwols import DWOLSSharedEstimator
from treatmentrx.estimation.estimators import PooledQEstimator
from treatmentrx.scientific import ScientificMode, ra_dtr_estimand
from treatmentrx.arms import TREATMENT_ARMS


class EstimationLayer:
    def __init__(self) -> None:
        self.estimators = (
            PooledQEstimator(),
            DWOLSSharedEstimator(),
        )

    def estimate(self, state: PatientState) -> list[RegimeEstimate]:
        if state.operating_mode is not ScientificMode.DTR_RESEARCH:
            raise ValueError(
                "EstimationLayer is authorized only for dtr_research patient states"
            )
        if state.estimand_contract is None:
            raise ValueError("PatientState is missing its estimand contract")
        incompatible_sources = sorted({
            stage.outcome_source
            for stage in state.stages
            if stage.end_day is not None
            and stage.outcome_source not in {"response_text", "missing_default"}
        })
        if incompatible_sources:
            raise ValueError(
                "the serving synthetic RA estimators have not been validated "
                "with this history outcome definition: "
                + ", ".join(incompatible_sources)
            )
        menu = tuple(state.feasible_arms)
        # The menu about to be scored must be the one the contract declares.
        #
        # It was not checked, and that is how a second disease reaches these
        # estimators. `state.feasible_arms` comes from
        # `RADataContract.treatment_arms`, a class attribute hardcoded to
        # `arms.TREATMENT_ARMS`; `DiseaseDefinition.treatment_arms` is carried,
        # reported in `capability()`, and reaches neither Layer 1 nor here. So a
        # definition could declare an oncology menu while these models scored the
        # RA one — measured, patching only the contract's diagnosis check and the
        # DAG registry served a **Breast Cancer** record a **rituximab**
        # recommendation over the RA arm vocabulary.
        #
        # Invariant 34 says a missing disease workflow must never reuse RA arms
        # or models. That held on two fail-closed guards upstream rather than on
        # anything asserting it here, which is invariant 3's rule — one arm
        # vocabulary — left to curation. Today all three declarations agree
        # because all three read `arms.TREATMENT_ARMS`; this is what makes them
        # agree by construction.
        declared = tuple(state.estimand_contract.treatment_strategies)
        if set(menu) != set(declared):
            raise ValueError(
                "estimand contract declares a different menu than the one being "
                f"scored: contract={sorted(declared)} scored={sorted(menu)}. The "
                "estimators are fit on one arm vocabulary and must not be asked "
                "about another."
            )
        # The model is bound to its training target, not merely to arm names.
        # Relabeling a cancer endpoint with the RA menu must not bypass isolation.
        ra_dtr_estimand(TREATMENT_ARMS).assert_compatible(state.estimand_contract)
        estimates = [
            self._with_diagnostic(
                replace(
                    estimator.fit_predict(state.stages, menu),
                    estimand_fingerprint=state.estimand_contract.fingerprint,
                )
            )
            for estimator in self.estimators
        ]
        # Q's sequential value and dWOLS's immediate response are different
        # estimands before the terminal stage. Keep the latter out of both the
        # score and its uncertainty calculation, with an explicit audit reason.
        target = estimates[0].score_target
        included, excluded = [], []
        for estimate in estimates:
            try:
                target.assert_compatible(estimate.score_target)
            except ValueError as exc:
                excluded.append(LayerDiagnostic(
                    name=f"excluded_incompatible_estimator:{estimate.estimator}",
                    passed=False, severity="warning", message=str(exc),
                ))
            else:
                included.append(estimate)
        if excluded:
            included[0] = replace(included[0], diagnostics=included[0].diagnostics + excluded)
        return included

    def _with_diagnostic(self, estimate: RegimeEstimate) -> RegimeEstimate:
        return replace(
            estimate,
            diagnostics=[
                LayerDiagnostic(
                    name=f"estimator:{estimate.estimator}",
                    passed=True,
                    severity="info",
                    message=(
                        f"{estimate.estimator} recommends {estimate.recommended_arm}; "
                        f"held-out policy value {estimate.policy_value:.3f}"
                    ),
                )
            ],
        )


__all__ = ["EstimationLayer"]
