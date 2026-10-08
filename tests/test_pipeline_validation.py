from __future__ import annotations

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treatmentrx.feedback.pipeline_validation import evaluate_serving_pipeline, _mean_se


class PipelineValidationTests(unittest.TestCase):
    def test_monte_carlo_unit_is_fit_not_patient(self):
        result = _mean_se([.2, .8])
        self.assertAlmostEqual(result["mean"], .5)
        self.assertAlmostEqual(result["monte_carlo_se"], .3)
        self.assertIsNone(_mean_se([1])["monte_carlo_se"])

    def test_failures_are_reported_not_silently_dropped(self):
        import subprocess
        with patch("treatmentrx.feedback.pipeline_validation.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 180)):
            result = evaluate_serving_pipeline(replications=2, patients=4)
        self.assertEqual(result["assessment_requested"], 8)
        self.assertEqual(result["assessment_completed"], 0)
        self.assertEqual(len(result["fit_failures"]), 2)
        self.assertIsNone(result["metrics_conditional_on_completed_fits"]["all_pairs_covered"]["mean"])
        self.assertFalse(result["clinical_release"])

    def test_real_worker_runs_all_layers_and_does_not_mutate_parent_training(self):
        from treatmentrx.estimation import training
        seed = training.COHORT_SEED
        result = evaluate_serving_pipeline(replications=1, patients=3, base_seed=202610500)
        self.assertEqual(training.COHORT_SEED, seed)
        self.assertEqual(result["replications_completed"], 1, result["fit_failures"])
        self.assertEqual(result["assessment_completed"], 3)
        for row in result["replicates"][0]["rows"]:
            self.assertEqual(len(row["pairs"]), 15)
            self.assertFalse(row["validation_gate_passed"])
        self.assertFalse(result["confirmatory"])

    def test_invalid_replication_counts_rejected(self):
        for count in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                evaluate_serving_pipeline(replications=count)


if __name__ == "__main__":
    unittest.main()
