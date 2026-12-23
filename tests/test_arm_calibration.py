from __future__ import annotations

from copy import deepcopy
import unittest

from treatmentrx.feedback import arm_calibration as ac
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import transport_calibration as tc
from treatmentrx.simulation import retention_worlds


class ArmCalibrationProtocolTests(unittest.TestCase):
    def test_protocol_inherits_the_stage_one_design_and_protects_blocks(self):
        config = ac.protocol()
        self.assertEqual(config["reference_protocol"]["policy_id"], si.protocol()["policy_id"])
        self.assertTrue(config["gate_in_every_bootstrap_draw"])
        self.assertEqual(config["true_burden_shift"]["auxiliary_burden_small"], .25)
        for block in (204870091, 204770091+3, 203010081):
            with self.assertRaises(ValueError):
                ac.protocol(blocks={**ac.BLOCKS, "baseline": block})


class ArmCalibrationSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = ac.protocol(datasets=2, bootstrap_replicates=2, cohort_size=400, source_size=800,
                                 integration_nodes=16, worlds=("auxiliary_burden_shift",))
        cls.result = ac.dataset_worker("auxiliary_burden_shift", 0, cls.config)

    def test_gated_estimator_is_exactly_its_chosen_candidate(self):
        gate = self.result["gate"]
        self.assertTrue(gate["computed"])
        self.assertEqual(gate["chosen"], "aux_cal_slope" if gate["passed"] else "target_only")
        self.assertEqual(self.result["point"]["gated"], self.result["point"][gate["chosen"]])
        self.assertTrue(all(self.result["point"][c] is not None for c in ac.INTEGRATED))
        self.assertEqual(set(self.result["arm_corrections"]), set(tc.TREATMENT_ARMS)-{"continue-current"})
        self.assertEqual(ac.dataset_worker("auxiliary_burden_shift", 0, self.config), self.result)

    def test_an_uncomputable_gate_falls_back_to_the_target_only_model(self):
        policy = si._policy(tc._reference_config(self.config))
        cohort = retention_worlds.cohort(400, 1301, "baseline")
        source = retention_worlds.cohort(800, 1303, "baseline", auxiliary=True)
        models, gate, _ = ac.fit(cohort, source, policy, self.config)
        del models["aux_cal_slope"]
        fallback = ac.points(models, {"chosen": "target_only"}, tc.panel(self.config)[:1])
        self.assertEqual(fallback["gated"], fallback["target_only"])
        self.assertIsNone(fallback["aux_cal_slope"])

    def test_summary_counts_failures_against_every_candidate(self):
        patients = sorted({p for p, _, _ in tc.panel(self.config)})
        width = len(si.PAIRS)
        references = [{"kind": "reference", "world": "-", "failure": None, "result": {"patient": p, "references": {
            m: [{"value": 0., "monte_carlo_se": 0.}]*(2*width) for m in si.METHODS}}} for p in patients]
        dataset = {"kind": "dataset", "world": "auxiliary_burden_shift", "failure": None, "result": deepcopy(self.result)}
        failed = {"kind": "dataset", "world": "auxiliary_burden_shift", "result": None,
                  "failure": {"key": ["dataset", "auxiliary_burden_shift", 1]}}
        world = ac.summarise(references+[dataset, failed], self.config)["worlds"]["auxiliary_burden_shift"]
        self.assertEqual(world["datasets_completed"], 1)
        for candidate in world["candidates"].values():
            self.assertLessEqual(candidate["family_coverage_t"]["mean"], .5)
        self.assertLessEqual(world["gate"]["pass_rate"], .5)


if __name__ == "__main__":
    unittest.main()
