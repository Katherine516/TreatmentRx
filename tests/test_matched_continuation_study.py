from __future__ import annotations

import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.feedback import matched_continuation_study as study


class StudyTests(unittest.TestCase):
    def test_worker_repeats_full_fits_and_separates_the_three_cohorts(self):
        config = study.protocol(replications=1,cohort_size=300,patients=2,bootstrap_replicates=2,reference_draws=20,base_seed=818)
        result = study.worker(818,config)
        self.assertEqual((result["policy_training_seed"],result["estimation_seed"],result["assessment_seed"]),(818,819,820))
        self.assertEqual(result["fit_failures"],{})
        self.assertEqual(len(result["rows"]),len(study.METHODS)*4)
        for accounting in result["bootstrap_accounting"].values():
            self.assertEqual(accounting["requested"],accounting["completed"]+accounting["failed"]+accounting["not_attempted"])
        for row in result["rows"]:
            if row["stage"] == 1:
                self.assertIn(result["policy_id"],row["score_target"]["continuation_policy"])
            for pair in row["pairs"]:
                self.assertAlmostEqual(pair["estimation_error"]+pair["policy_contrast_gap"]["value"],pair["total_error_vs_optimal"])
                if row["stage"] == 2:
                    self.assertEqual(pair["matched"]["monte_carlo_se"],0)
                    self.assertEqual(pair["policy_contrast_gap"]["value"],0)

    def test_missing_workers_keep_all_requested_assessments_and_draws(self):
        config = study.protocol(replications=2,patients=4,bootstrap_replicates=3)
        report = study.summarise([], [{"seed":1},{"seed":11}],config)
        for entry in report["methods"].values():
            self.assertEqual(entry["assessment_requested"],16)
            self.assertEqual(entry["assessment_completed"],0)
            self.assertEqual(entry["bootstrap_counts"]["requested"],6)
            self.assertEqual(entry["bootstrap_counts"]["not_attempted"],6)
            self.assertEqual(entry["by_stage"]["1"]["point_reference_coverage_operational"],0)
            self.assertEqual(entry["abstention_or_unavailable_share_operational"],1)

    def test_failed_point_and_bootstrap_fits_cannot_recommend(self):
        original = study._fit
        config = study.protocol(replications=1,cohort_size=300,patients=1,bootstrap_replicates=2,reference_draws=20)
        for fail_at in (1,6):
            count = [0]
            def fitted(method, cohort, policy):
                count[0] += 1
                if count[0] == fail_at:
                    raise ValueError("injected_support_failure")
                return original(method,cohort,policy)
            with patch.object(study,"_fit",side_effect=fitted):
                result = study.worker(823,config)
            rows = [r for r in result["rows"] if r["method"]=="q_fixed_complete"]
            self.assertTrue(all(not r["recommended"] and not r["interval_available"] for r in rows))
            report = study.summarise([result],[],config)["methods"]["q_fixed_complete"]
            self.assertEqual(report["by_stage"]["1"]["point_reference_coverage_operational"],0)
            if fail_at == 1:
                self.assertEqual(report["bootstrap_counts"]["not_attempted"],2)
            else:
                self.assertEqual(report["bootstrap_counts"]["failed"],1)

    def test_resuming_does_not_retry_a_failed_worker(self):
        config = study.protocol(replications=1,bootstrap_replicates=2)
        record = {"result":None,"failure":{"kind":"worker","seed":config["base_seed"],"error":"support"}}
        with tempfile.TemporaryDirectory() as root:
            with patch.object(study,"_run_one",return_value=record) as worker:
                first = study.run(config,root,jobs=1)
                second = study.run(config,root,jobs=1)
                self.assertEqual(worker.call_count,1)
                self.assertEqual(first,second)

    def test_requests_reject_ambiguous_counts(self):
        for kwargs in ({"bootstrap_replicates":1},{"patients":True},{"reference_draws":1},{"base_seed":-1}):
            with self.assertRaises(ValueError):
                study.protocol(**kwargs)


if __name__ == "__main__":
    unittest.main()
