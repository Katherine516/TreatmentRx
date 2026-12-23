from __future__ import annotations

import unittest

from treatmentrx.feedback.research_checks import numerical_checks, recommendation_metrics
from treatmentrx.feedback.research_actions import audit_action
from treatmentrx.feedback import deployment_pipeline as dp
from treatmentrx.feedback.study_seeds import FIXTURE_BLOCKS
from treatmentrx.data import DataLayer
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.domain import CalibrationReport


class NumericalGateTests(unittest.TestCase):
    def setUp(self):
        self.config = dict(reference_halfwidth_multiplier=3.5, reference_error_budget=.002,
                           integration_contrast_budget=.001)
        self.args = ([[.0001, .0002]], 1, {(0,): {"m": .0005}}, [(0,)], ["m"], self.config)

    def test_complete_precise_calculations_can_pass(self):
        self.assertTrue(numerical_checks(*self.args)["passed"])

    def test_reference_precision_is_a_required_gate(self):
        args = list(self.args); args[0] = [[.001]]
        result = numerical_checks(*args)
        self.assertFalse(result["passed"])
        self.assertIn("reference_precision_budget_exceeded", result["reasons"])

    def test_missing_reference_never_passes_vacuously(self):
        for rows in ([], [[]], [[float("nan")]], [[-1.]], [[True]]):
            args = list(self.args); args[0] = rows
            self.assertFalse(numerical_checks(*args)["passed"])

    def test_each_scheduled_method_audit_is_required(self):
        for audits in ({}, {(0,): {"m": None}}, {(1,): {"m": .0001}}, {(0,): {"m": .01}}):
            args = list(self.args); args[2] = audits
            self.assertFalse(numerical_checks(*args)["passed"])

    def test_zero_scheduled_audits_is_not_complete(self):
        args = list(self.args); args[3] = []
        self.assertFalse(numerical_checks(*args)["passed"])

    def test_no_recommendations_means_unmeasured_conditional_error(self):
        row = recommendation_metrics(0, 0, 20)
        self.assertEqual(row["abstentions"], 20)
        self.assertIsNone(row["zero_error_verdict"])
        self.assertIsNone(row["error_among_recommendations"])
        self.assertEqual(recommendation_metrics(10, 2, 20)["error_among_recommendations"], .2)


class ResearchActionTests(unittest.TestCase):
    def setUp(self):
        self.config = dp.protocol(block=FIXTURE_BLOCKS["deployment"], purpose="fixture")
        self.state = DataLayer().build_patient_state(sample_ra_bundle())
        self.point = [(1. if a == "rituximab" else 0.)-(1. if b == "rituximab" else 0.) for a, b in dp.continuation.PAIRS]
        self.sds = [.001]*len(self.point)

    def test_candidate_cannot_borrow_serving_calibration(self):
        row = audit_action(self.state, self.point, self.sds, self.config)
        self.assertEqual(row["status"], "review")
        self.assertIsNone(row["recommended"])
        self.assertIn("candidate_calibration_unavailable", row["reasons"])

    def test_shared_safety_gate_blocks_an_allergic_leader_without_substitution(self):
        from dataclasses import replace
        state = replace(self.state, allergies=["rituximab"])
        calibration = CalibrationReport(0., .05, True, [])  # explicit fixture, never supplied by a study
        row = audit_action(state, self.point, self.sds, self.config, calibration)
        self.assertEqual(row["status"], "blocked")
        self.assertIsNone(row["recommended"])
        self.assertNotIn("rituximab", row["feasible_arms"])

    def test_shared_care_goal_threshold_is_used(self):
        from dataclasses import replace
        from treatmentrx.domain import CareGoal
        state = replace(self.state, care_goal=CareGoal.TOXICITY_CONTROL)
        row = audit_action(state, self.point, self.sds, self.config)
        self.assertEqual(row["threshold"], .08)

    def test_stage_zero_is_unavailable_not_a_synthetic_clinical_service(self):
        self.assertEqual(audit_action(None, self.point, self.sds, self.config)["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
