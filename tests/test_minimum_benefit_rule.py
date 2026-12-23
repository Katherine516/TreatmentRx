"""The prespecified benefit bar applies to simultaneous lower bounds, not gaps."""

import unittest
from dataclasses import replace
from unittest.mock import patch

from treatmentrx.data import DataLayer
from treatmentrx.decision import DecisionLayer
from treatmentrx.decision.calibration import CalibrationEvaluator
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.domain import RecommendationStatus
from treatmentrx.estimation import EstimationLayer
from treatmentrx.estimation.inference import ContrastTest
from treatmentrx.safety import SafetyLayer


class MinimumBenefitRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = DataLayer().build_patient_state(sample_ra_bundle())
        cls.estimates = EstimationLayer().estimate(cls.state)

    def _decision_with_lower_bounds(self, weakest_lower):
        layer = DecisionLayer()

        def contrast(_state, leader, comparator, _weights, alpha):
            weakest_comparator = sorted(set(self.state.feasible_arms) - {leader})[0]
            lower = weakest_lower if comparator == weakest_comparator else 0.04
            return ContrastTest(
                arm=leader,
                comparator=comparator,
                difference=0.08,
                standard_error=0.01,
                lower=lower,
                upper=0.12,
                alpha=alpha,
                conservative=True,
            )

        with patch.object(layer, "_pair_contrast", side_effect=contrast):
            return layer.decide(self.state, self.estimates)

    def test_one_lower_bound_below_the_bar_forces_equipoise(self):
        decision = self._decision_with_lower_bounds(0.01)
        self.assertEqual(len(decision.candidate_arms), 1)
        self.assertGreater(decision.goal_decision.observed_gap, decision.goal_decision.threshold)
        self.assertFalse(decision.goal_decision.act)
        self.assertEqual(decision.status, RecommendationStatus.EQUIPOISE)
        self.assertIn("lower bound", decision.rationale)

    def test_every_lower_bound_must_exceed_the_bar(self):
        decision = self._decision_with_lower_bounds(0.03)
        self.assertTrue(decision.goal_decision.act)
        self.assertEqual(decision.status, RecommendationStatus.RECOMMEND)

    def test_a_lower_bound_equal_to_the_bar_does_not_pass(self):
        decision = self._decision_with_lower_bounds(0.02)
        self.assertFalse(decision.goal_decision.act)
        self.assertEqual(decision.status, RecommendationStatus.EQUIPOISE)

    def test_failed_calibration_requires_review(self):
        decision = self._decision_with_lower_bounds(0.03)
        layer = DecisionLayer()
        status, rationale = layer._status(
            self.state,
            replace(decision.uncertainty, calibrated=False),
            decision.goal_decision,
            decision.contrast,
            decision.candidate_arms,
            expected_comparators=len(decision.candidate_contrasts),
            observed_comparators=len(decision.candidate_contrasts),
        )
        self.assertEqual(status, RecommendationStatus.REVIEW)
        self.assertIn("calibration", rationale)

    def test_empty_calibration_sample_cannot_pass(self):
        self.assertFalse(CalibrationEvaluator().evaluate([], []).passed)

    def test_missing_comparator_interval_requires_review(self):
        decision = self._decision_with_lower_bounds(0.03)
        status, rationale = DecisionLayer()._status(
            self.state,
            decision.uncertainty,
            decision.goal_decision,
            decision.contrast,
            decision.candidate_arms,
            expected_comparators=len(decision.candidate_contrasts),
            observed_comparators=len(decision.candidate_contrasts) - 1,
        )
        self.assertEqual(status, RecommendationStatus.REVIEW)
        self.assertIn("unavailable", rationale)

    def test_infeasible_leader_is_not_replaced(self):
        first = DecisionLayer().decide(self.state, self.estimates)
        allergic = replace(self.state, allergies=[first.recommended_arm])
        safety = SafetyLayer()
        feasible = safety.feasible_arm_names(allergic, list(first.q_values))
        self.assertNotIn(first.recommended_arm, feasible)
        decision = DecisionLayer().decide(allergic, self.estimates, feasible_arms=feasible)
        self.assertEqual(decision.recommended_arm, first.recommended_arm)
        safe = safety.apply(decision, allergic)
        self.assertNotEqual(safe.status, RecommendationStatus.RECOMMEND)

    def test_infeasible_comparator_is_not_in_the_benefit_test(self):
        first = DecisionLayer().decide(self.state, self.estimates)
        removed = next(arm for arm in first.q_values if arm != first.recommended_arm)
        allergic = replace(self.state, allergies=[removed])
        feasible = SafetyLayer().feasible_arm_names(allergic, list(first.q_values))
        self.assertNotIn(removed, feasible)
        decision = DecisionLayer().decide(allergic, self.estimates, feasible_arms=feasible)
        self.assertNotIn(removed, decision.candidate_contrasts)
        self.assertEqual(len(decision.candidate_contrasts), len(feasible) - 1)


if __name__ == "__main__":
    unittest.main()
