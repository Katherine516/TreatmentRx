from __future__ import annotations

import math
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treatmentrx.estimation import training
from treatmentrx.estimation.dwols import DWOLSSharedEstimator
from treatmentrx.estimation.inference import ContrastTest, normal_critical_value
from treatmentrx.feedback.target_alignment import (
    DiagnosticWeights, VARIANTS, TARGETS, complete_followup_value, evaluate,
    pair_record, protocol, reference_values, summarize,
)
from treatmentrx.feedback.coverage import REFERENCE_FEATURES


class TargetAlignmentTests(unittest.TestCase):
    def test_dwols_respects_arbitrary_alpha(self):
        model = SimpleNamespace(blip=lambda arm, features: .2 if arm == "a" else 0,
                                contrast_standard_error=lambda *args: .01)
        with patch("treatmentrx.estimation.dwols.fitted_model", return_value=model), patch("treatmentrx.estimation.dwols.model_features", return_value={}):
            test = DWOLSSharedEstimator().contrast([], "a", "b", .05/15)
        self.assertAlmostEqual(test.upper-test.difference, normal_critical_value(.05/15)*.01)
        self.assertGreater(test.upper-test.difference, 1.96*.01)

    def test_weights_are_explicit_and_do_not_change_class(self):
        results = [SimpleNamespace(estimator=training.Q_POOLED, policy_value=.5),
                   SimpleNamespace(estimator=training.DWOLS_SHARED, policy_value=.6)]
        self.assertEqual(DiagnosticWeights("q_only")._weights(results)[training.Q_POOLED], 1)
        self.assertEqual(DiagnosticWeights("dwols_only")._weights(results)[training.Q_POOLED], 0)
        self.assertEqual(DiagnosticWeights("equal_weights")._weights(results)[training.Q_POOLED], .5)
        self.assertNotEqual(DiagnosticWeights("learned_weights")._weights(results)[training.Q_POOLED], .5)

    def test_unknown_or_missing_members_rejected(self):
        with self.assertRaises(ValueError):
            DiagnosticWeights("unknown")
        with self.assertRaises(ValueError):
            DiagnosticWeights("q_only")._weights([])

    def test_terminal_mean_path_targets_agree(self):
        refs = reference_values(REFERENCE_FEATURES, 2, 3)
        self.assertEqual(refs["retained_mean_path"], refs["complete_followup_mean_path"])

    def test_nonterminal_reference_targets_are_not_interchangeable(self):
        refs = reference_values(REFERENCE_FEATURES, 1, 3)
        retained = refs["retained_mean_path"]["rituximab"]-refs["retained_mean_path"]["JAK-inhibitor"]
        complete = refs["complete_followup_mean_path"]["rituximab"]-refs["complete_followup_mean_path"]["JAK-inhibitor"]
        self.assertGreater(abs(retained-complete), .001)

    def test_invalid_stage_rejected(self):
        with self.assertRaises(ValueError):
            reference_values(REFERENCE_FEATURES, 3, 3)

    def test_protocol_rejects_invalid_counts_and_seed_overlap(self):
        for count in (True, 0, -1, 1.5):
            with self.assertRaises(ValueError):
                protocol(count, 2, 400, 100, 500)
        with self.assertRaises(ValueError):
            protocol(2, 2, 400, 100, 101)

    def test_nonfinite_and_missing_intervals_fail_closed(self):
        refs = {t: {"a": .1, "b": 0} for t in TARGETS}
        for test in (None, ContrastTest("a", "b", math.nan, .1, 0, 1, .05)):
            with self.assertRaises(ValueError):
                pair_record(test, refs)

    def test_fixed_profile_spread_uses_independent_refits(self):
        refs = {t: {"a": .1, "b": 0} for t in TARGETS}
        reps = []
        for estimate in (.1, .3):
            p = {"variant": "q_only", "stage": 1, "profile": "fixed",
                 **pair_record(ContrastTest("a", "b", estimate, .1, estimate-.2, estimate+.2, .05), refs)}
            reps.append({"rows": [], "probes": [p]})
        result = summarize(reps, 2)["fixed_profile_pairs"][0]
        self.assertEqual(result["independent_fits"], 2)
        self.assertAlmostEqual(result["empirical_sd"], math.sqrt(.02))
        self.assertAlmostEqual(result["targets"]["immediate_blip"]["bias_against_reference"], .1)

    def test_fit_failures_are_retained(self):
        import subprocess
        with patch("treatmentrx.feedback.target_alignment.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 240)):
            report = evaluate(protocol(2, 3, 400, 100, 500))
        self.assertEqual(len(report["fit_failures"]), 2)
        self.assertEqual(report["requested_patient_variant_assessments"], 24)
        self.assertEqual(report["completed_patient_variant_assessments"], 0)
        self.assertEqual(report["summary"]["serving"], {})

    def test_patient_failure_does_not_become_coverage_success(self):
        row = {"variant": "q_only", "stage": 1, "boundary": "near", "recommended_arm": None,
               "pairs": [{"covered": {t: True for t in TARGETS}}],
               "leader_family_covered": {t: True for t in TARGETS},
               "false_reference_claim": {t: False for t in TARGETS},
               "infeasible_recommendation": False, "clinical_gate_passed": False}
        result = summarize([{"rows": [row], "probes": []}], 2)
        metric = result["serving"]["q_only/stage=None/boundary=None"]["metrics"]["retained_mean_path"]
        self.assertEqual(metric["all_pair_coverage_by_fit"]["mean"], .5)

    def test_real_worker_runs_variants_and_preserves_parent(self):
        seed = training.COHORT_SEED
        report = evaluate(protocol(1, 2, 400, 202612900, 202611900), workers=1)
        self.assertEqual(training.COHORT_SEED, seed)
        self.assertEqual(report["fit_failures"], [])
        self.assertEqual(report["patient_variant_failures"], 0)
        self.assertEqual(report["completed_patient_variant_assessments"] + report["patient_variant_exclusions"], 8)
        fit = report["replicates"][0]
        self.assertEqual({r["variant"] for r in fit["rows"]}, set(VARIANTS))
        self.assertEqual(len(fit["probes"]), 6*(3*5-2)*15)
        self.assertFalse(any(p["stage"] < 2 and p["variant"] == "equal_weights" for p in fit["probes"]))
        for row in fit["rows"]:
            self.assertEqual(len(row["pairs"]), 15)
            self.assertFalse(row["clinical_gate_passed"])
        self.assertFalse(report["protocol"]["clinical_release"])


if __name__ == "__main__":
    unittest.main()
