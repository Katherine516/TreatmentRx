from __future__ import annotations

from copy import deepcopy
import unittest

from treatmentrx.feedback import policy_variation as pv
from treatmentrx.feedback import stage_inference as si


class PolicyVariationProtocolTests(unittest.TestCase):
    def test_policies_are_distinct_recorded_and_protected(self):
        config = pv.protocol()
        self.assertEqual(len(set(config["policy_ids"])), config["policies"])
        self.assertNotIn(config["step1_policy_id"], config["policy_ids"])
        self.assertEqual(config["panel"]["seed"], si.protocol()["panel_seed"])
        for block in (204970091, 204890091+11, 203010081):
            with self.assertRaises(ValueError):
                pv.protocol(block=block)
        with self.assertRaises(ValueError):
            pv.protocol(datasets=101)


class PolicyVariationSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = pv.protocol(policies=2, datasets=2, bootstrap_replicates=2, cohort_size=400,
                                 reference_draws=20, integration_nodes=16)
        cls.dataset = pv.dataset_worker(1, 0, cls.config)
        cls.reference = pv.reference_worker(1, min(p for p, _, _ in pv.panel(cls.config)), cls.config)

    def test_workers_record_seeds_references_and_a_policy_description(self):
        self.assertEqual(self.dataset["seed"], pv.BLOCK+pv.DATASET_OFFSET+pv.POLICY_STRIDE)
        self.assertTrue(all(self.dataset["point"][m] is not None for m in pv.METHODS))
        self.assertEqual(len(self.reference["references"]["integrated_complete"]), len(si.PAIRS))
        description = self.reference["policy_description"]
        self.assertTrue(1 <= description["distinct_stage2_arms"] <= 6)
        self.assertTrue(0 <= description["stage2_agreement_with_step1_policy"] <= 1)
        self.assertEqual(pv.dataset_worker(1, 0, self.config), self.dataset)

    def test_summary_counts_missing_datasets_and_references_as_non_covering(self):
        patients = sorted({p for p, _, _ in pv.panel(self.config)})
        width = len(si.PAIRS)
        references = [{"kind": "reference", "failure": None, "result": {"policy": k, "patient": p, "references": {
            m: [{"value": 0., "monte_carlo_se": 0.}]*width for m in pv.METHODS}}} for k in (1,) for p in patients]
        records = references+[{"kind": "dataset", "failure": None, "result": deepcopy(self.dataset)}]
        summary = pv.summarise(records, self.config)
        self.assertIn("error", summary["policies"]["0"]["integrated_complete"])
        policy = summary["policies"]["1"]["integrated_complete"]
        self.assertEqual(policy["datasets_completed"], 1)
        self.assertLessEqual(policy["family_coverage_t"], .5)
        self.assertEqual(summary["targets"]["integrated_complete"]["policy_coverage_min"], 0.)


if __name__ == "__main__":
    unittest.main()
