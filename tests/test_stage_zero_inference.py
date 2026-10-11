from __future__ import annotations

from copy import deepcopy
import unittest

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import stage_zero_inference as sz
from treatmentrx.feedback.stage_zero_numerics import joint_path_value, shared_joint_path_values
from treatmentrx.simulation import retention_worlds


class SharedJointPathTests(unittest.TestCase):
    def test_shared_walk_is_bit_identical_and_refuses_unrelated_fits(self):
        policy = si.frozen_policy(1401, 400)
        cohort = retention_worlds.cohort(400, 1402, "baseline")
        config = dict(si.protocol(cohort_size=400), integration_nodes=16)
        models, failures = si._fit(cohort, policy, config)
        self.assertFalse(failures)
        ordered = [models[m] for m in si.METHODS]
        features = dict(retention_worlds.cohort(1, 1403, dropout=False)[0].stages[0].features)
        for stage in (0, 1):
            for arm in TREATMENT_ARMS[:3]:
                self.assertEqual(shared_joint_path_values(ordered, features, arm, stage, 64),
                                 [joint_path_value(m, features, arm, stage, count=64) for m in ordered])
        other, _ = si._fit(retention_worlds.cohort(400, 1404, "baseline"), policy, config)
        with self.assertRaises(ValueError):
            shared_joint_path_values([ordered[0], other["integrated_complete"]], features, TREATMENT_ARMS[0], 0, 64)


class StageZeroProtocolTests(unittest.TestCase):
    def test_protocol_reuses_step_one_design_and_protects_blocks(self):
        config = sz.protocol()
        step1 = si.protocol()
        self.assertEqual((config["policy_id"], config["panel_seed"]), (step1["policy_id"], step1["panel_seed"]))
        self.assertGreater(config["audit_paths"], config["joint_paths"])
        for block in (204990091, 204970091+9, 203010081):
            with self.assertRaises(ValueError):
                sz.protocol(block=block)
        with self.assertRaises(ValueError):
            sz.protocol(joint_paths=255)


class StageZeroSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = dict(sz.protocol(datasets=2, bootstrap_replicates=2, oracle_datasets=3, oracle_chunk=2,
                                      reference_draws=20, joint_paths=32, audit_paths=64, audit_datasets=1,
                                      integration_nodes=16), panel_patients=2)
        cls.records = [{"kind": key[0], **sz._run(key, cls.config)} for key in sz.keys(cls.config)]

    def test_workers_complete_with_seeds_audit_and_both_stages(self):
        self.assertFalse([r["failure"] for r in self.records if r["failure"]])
        boot = sorted((r["result"] for r in self.records if r["kind"] == "bootstrap"), key=lambda r: r["index"])
        self.assertEqual(boot[0]["seed"], sz.BLOCK+sz.BOOTSTRAP_OFFSET)
        width = len(sz.panel(self.config))*len(si.PAIRS)
        self.assertTrue(all(len(b["point"][m]) == width for b in boot for m in sz.METHODS))
        self.assertIsNotNone(boot[0]["integration_audit_max_change"])
        self.assertIsNone(boot[1]["integration_audit_max_change"])
        self.assertEqual(sz.bootstrap_worker(1, self.config), boot[1])

    def test_summary_keeps_failures_in_the_denominator(self):
        records = deepcopy(self.records)
        summary = sz.summarise(records, self.config)
        self.assertEqual(set(summary["cells"]), {f"{m}/stage{s}" for m in sz.METHODS for s in sz.STAGES})
        for record in records:
            if record["kind"] == "bootstrap" and record["result"]["index"] == 1:
                record["result"]["point"]["integrated_complete"] = None
        cell = sz.summarise(records, self.config)["cells"]["integrated_complete/stage0"]
        self.assertEqual(cell["datasets_with_point"], 1)
        for rule in sz.RULES:
            self.assertLessEqual(cell["coverage"][rule]["family_coverage"], .5)
        self.assertIn("error", sz.summarise([r for r in records if r["kind"] != "reference"], self.config))


if __name__ == "__main__":
    unittest.main()
