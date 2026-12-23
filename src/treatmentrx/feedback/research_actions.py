"""Audit existing decision/safety gates with research contrasts, without serving.

No calibration is borrowed from the legacy model. Without candidate-owned
held-out calibration the operational result stays REVIEW (or safety BLOCKED).
This is not a model adapter registered with the orchestrator, and no narrative
or clinician recommendation is emitted. Full human-fallback value is unknown.
"""
from __future__ import annotations

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.contracts import Decision, RegimeEstimate
from treatmentrx.decision import DecisionLayer
from treatmentrx.decision.uncertainty import UncertaintyDecomposer
from treatmentrx.domain import RegimeType, RecommendationStatus, Uncertainty
from treatmentrx.estimation.inference import ContrastTest
from treatmentrx.feedback.integrated_continuation_study import PAIRS
from treatmentrx.safety import SafetyLayer


def audit_action(state, contrasts, standard_errors, config, calibration=None):
    if state is None:
        return {"status": "unavailable", "recommended": None, "reasons": ["no_stage0_serving_contract"]}
    if contrasts is None or standard_errors is None:
        return {"status": "review", "recommended": None, "reasons": ["candidate_interval_unavailable"]}
    if len(contrasts) != len(PAIRS) or len(standard_errors) != len(PAIRS):
        raise ValueError("A complete all-pair family is required")
    scores = {a: 0. for a in TREATMENT_ARMS}
    for (a, b), value in zip(PAIRS, contrasts):
        scores[a] += value/len(TREATMENT_ARMS)
        scores[b] -= value/len(TREATMENT_ARMS)
    leader = max(TREATMENT_ARMS, key=lambda a: scores[a])
    selected = RegimeEstimate(estimator="integrated-research", regime_type=RegimeType.DTR,
                             recommended_arm=leader, q_values=scores, policy_value=0., confidence_band=(0., 0.))
    # Only contrasts/ranking reach the gates. Centered scores are not absolute
    # utilities; placeholder policy_value/confidence_band never enter output.
    safety, decision_layer = SafetyLayer(), DecisionLayer()
    feasible = safety.feasible_arm_names(state, list(TREATMENT_ARMS))
    comparators = feasible if leader in feasible else list(TREATMENT_ARMS)
    tests = {}
    for (a, b), value, se in zip(PAIRS, contrasts, standard_errors):
        if leader not in (a, b):
            continue
        other = b if leader == a else a
        if other not in comparators:
            continue
        difference = value if leader == a else -value
        margin = config["t_critical"]*se
        tests[other] = ContrastTest(leader, other, difference, se, difference-margin, difference+margin,
                                    config["alpha_per_pair"], "Research bootstrap; not clinically validated", True)
    candidates = tuple([leader]+[a for a, t in tests.items() if not t.robustly_distinguishable])
    uncertainty = Uncertainty(0., max(standard_errors), 0., UncertaintyDecomposer()._ood_score(state.stages),
                              bool(calibration is not None and calibration.passed),
                              ["candidate_calibration_unavailable"] if calibration is None else [])
    goal, candidates, contrast, status, rationale = decision_layer.assess_contrasts(
        state, selected, uncertainty, tests, len(comparators)-1, candidates)
    # Explanation is deliberately absent: this research-only handoff is passed
    # to SafetyLayer, never to AgentLayer or the public service.
    decision = Decision(leader, scores, {}, uncertainty, status, rationale, [selected], selected,
                        goal, None, goal.observed_gap, contrast, candidates, tests)
    safe = safety.apply(decision, state)
    return {"status": safe.status.value,
            "recommended": leader if safe.status is RecommendationStatus.RECOMMEND else None,
            "top_scored_arm": leader, "threshold": goal.threshold,
            "feasible_arms": safe.feasible_arms, "candidate_calibration_available": calibration is not None,
            "reasons": (["candidate_calibration_unavailable"] if calibration is None else [])
                       + [rationale] + [f.code for f in safe.safety_flags]}
