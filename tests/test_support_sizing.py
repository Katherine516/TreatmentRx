from __future__ import annotations

from copy import deepcopy
import unittest

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.feedback import support_sizing as ss
from treatmentrx.feedback.continuation_support import arm_support_by_stage
from treatmentrx.simulation import retention_worlds


class ArmSupportTests(unittest.TestCase):
    def test_counts_distinct_patients_and_resamples_cannot_inflate_them(self):
        cohort = retention_worlds.cohort(300, 1141, "baseline")
        support = arm_support_by_stage(cohort)
        for stage in range(3):
            observed = [p for p in cohort if len(p.stages) > stage]
            self.assertEqual(sum(support[str(stage)]["by_arm"].values()), len(observed))
            self.assertEqual(support[str(stage)]["minimum"], min(support[str(stage)]["by_arm"].values()))
        self.assertEqual(arm_support_by_stage(cohort+cohort[:50]), support)
        self.assertGreaterEqual(support["0"]["minimum"], support["2"]["minimum"])
        with self.assertRaises(ValueError):
            arm_support_by_stage([])


class SupportSizingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = ss.protocol(sizes=(400,), datasets=2, bootstrap_replicates=3, oracle_datasets=4,
                                 oracle_chunk=2, panel_patients=2)
        cls.records = [{"kind": key[0], "size": key[1], **ss._run(key, cls.config)} for key in ss.keys(cls.config)]

    def test_protocol_protects_blocks(self):
        config = ss.protocol()
        self.assertEqual(config["sizes"], [400, 600, 800, 1200, 1600])
        self.assertEqual(config["panel_seed"], 204330081)
        with self.assertRaises(ValueError):
            ss.protocol(blocks={**ss.BLOCKS, 400: 204510091})
        with self.assertRaises(ValueError):
            ss.protocol(blocks={**ss.BLOCKS, 600: 204610091+5})
        with self.assertRaises(ValueError):
            ss.protocol(datasets=501)

    def test_workers_record_support_and_are_deterministic(self):
        self.assertFalse([r["failure"] for r in self.records if r["failure"]])
        boot = [r["result"] for r in self.records if r["kind"] == "bootstrap"]
        self.assertEqual(boot[0]["seed"], ss.BLOCKS[400])
        self.assertEqual(ss.bootstrap_worker(400, 1, self.config), boot[1])
        self.assertEqual(set(boot[0]["stage2_support"]["by_arm"]), set(TREATMENT_ARMS))

    def test_summary_bins_datasets_and_counts_failures(self):
        summary = ss.summarise(deepcopy(self.records), self.config)
        size = summary["sizes"]["400"]
        self.assertEqual(size["datasets_completed"], 2)
        self.assertEqual(sum(b["datasets"] for b in summary["support_bins"].values()), 2)
        records = [r for r in deepcopy(self.records) if not (r["kind"] == "bootstrap" and r["result"]["index"] == 1)]
        failed = ss.summarise(records, self.config)
        self.assertEqual(failed["datasets_without_support_bin"], 1)
        self.assertLessEqual(failed["sizes"]["400"]["coverage"]["bootstrap_200_t"]["family_coverage"], .5)
        # Two datasets cannot populate a scored bin, so no statement can be made.
        self.assertIsNone(summary["sizing_statement"]["minimum_stage2_arm_support"])


if __name__ == "__main__":
    unittest.main()
