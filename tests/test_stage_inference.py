from __future__ import annotations

from copy import deepcopy
import unittest

from treatmentrx.feedback import stage_inference as si


class StageInferenceProtocolTests(unittest.TestCase):
    def test_protocol_protects_blocks_and_records_the_frozen_policy(self):
        config = si.protocol()
        self.assertEqual(config["bootstrap_prefixes"], [40, 200])
        self.assertEqual(config["policy_id"], si.frozen_policy(si.BLOCK, 800).policy_id)
        self.assertGreater(config["t_critical"]["40"], config["t_critical"]["200"])
        for block in (204310091, 204410091+19999, 203010081):
            with self.assertRaises(ValueError):
                si.protocol(block=block)
        with self.assertRaises(ValueError):
            si.protocol(datasets=491)
        with self.assertRaises(ValueError):
            si.protocol(prefixes=(40,))


class StageInferenceSmokeTests(unittest.TestCase):
    """Tiny end-to-end run: every worker kind, then the summary's accounting."""

    @classmethod
    def setUpClass(cls):
        cls.config = si.protocol(cohort_size=400, datasets=2, bootstrap_replicates=3, prefixes=(2, 3),
                                 oracle_datasets=3, panel_patients=2, reference_draws=20, integration_nodes=16,
                                 audit_nodes=32, audit_datasets=1, oracle_chunk=2)
        cls.config = dict(cls.config, t_critical={"40": cls.config["t_critical"]["2"],
                                                  "200": cls.config["t_critical"]["3"]})
        cls.records = [{"kind": key[0], **si._run(key, cls.config)} for key in si.keys(cls.config)]

    def _rename_prefixes(self, records):
        # The summary reads the protocol's named prefixes; map this fixture's onto them.
        for r in records:
            if r["kind"] == "bootstrap" and r["result"]:
                for m in si.METHODS:
                    sds = r["result"]["bootstrap_sd"][m]
                    r["result"]["bootstrap_sd"][m] = {"40": sds["2"], "200": sds["3"]}
        return records

    def test_workers_complete_deterministically_with_recorded_seeds(self):
        self.assertFalse([r["failure"] for r in self.records if r["failure"]])
        boot = [r["result"] for r in self.records if r["kind"] == "bootstrap"]
        self.assertEqual([b["seed"] for b in boot], [si.BLOCK+si.BOOTSTRAP_OFFSET, si.BLOCK+si.BOOTSTRAP_OFFSET+10])
        self.assertEqual(si.bootstrap_worker(1, self.config), boot[1])
        width = len(si.panel(self.config))*len(si.PAIRS)
        self.assertTrue(all(len(b["point"][m]) == width for b in boot for m in si.METHODS))
        self.assertIsNotNone(boot[0]["integration_audit_max_change"])
        self.assertIsNone(boot[1]["integration_audit_max_change"])
        reference = [r["result"] for r in self.records if r["kind"] == "reference"][0]
        self.assertEqual(len(reference["references"]["integrated_complete"]), width//2)

    def test_summary_keeps_failed_points_in_the_denominator(self):
        records = self._rename_prefixes(deepcopy(self.records))
        summary = si.summarise(records, self.config)
        cell = summary["cells"]["integrated_complete/stage1"]
        self.assertEqual(cell["datasets_with_point"], 2)
        self.assertEqual(cell["oracle_fits_completed"], 3)
        for record in records:
            if record["kind"] == "bootstrap" and record["result"]["index"] == 1:
                record["result"]["point"]["integrated_complete"] = None
        failed = si.summarise(records, self.config)["cells"]["integrated_complete/stage1"]
        self.assertEqual(failed["datasets_with_point"], 1)
        for rule, value in failed["coverage"].items():
            self.assertLessEqual(value["family_coverage"], .5, rule)
        self.assertIn("integrated_retained_full", summary["predictions"])

    def test_missing_reference_blocks_scoring(self):
        records = [r for r in self._rename_prefixes(deepcopy(self.records)) if r["kind"] != "reference"]
        self.assertIn("error", si.summarise(records, self.config))


if __name__ == "__main__":
    unittest.main()
