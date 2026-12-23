from __future__ import annotations

from copy import copy, deepcopy
import random
import unittest

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import stage_zero_inference as sz
from treatmentrx.feedback.stage_zero_numerics import CompiledJointPaths, joint_path_value, shared_joint_path_values
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_retention_study
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel
from treatmentrx.estimation.stage_retention import TargetCalibratedRetentionModel
from treatmentrx.simulation import retention_worlds

WINDOW = stage_retention_study.WINDOW_ID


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


class CompiledJointPathTests(unittest.TestCase):
    """The compiled evaluator must reproduce the generic walk exactly, not approximately."""

    @classmethod
    def setUpClass(cls):
        cls.policy = si.frozen_policy(1411, 400)
        cohort = retention_worlds.cohort(400, 1412, "baseline")
        models, _ = si._fit(cohort, cls.policy, dict(si.protocol(cohort_size=400), integration_nodes=16))
        calibrated = copy(models["integrated_retained_full"])
        source = PrecisionRetentionModel(retention_worlds.cohort(800, 1413, "baseline", auxiliary=True),
                                         stage_terms="intercept", window_id=WINDOW, probability_floor=.05)
        calibrated._cache = {}
        # A multiplier the compiler does not specialise exercises the generic fallback.
        calibrated.retention = TargetCalibratedRetentionModel(source, cohort, WINDOW, terms="response")
        cls.models = [models["integrated_complete"], models["integrated_retained_full"], calibrated]
        cls.states = [dict(t.stages[j].features) for t in retention_worlds.cohort(3, 1414, dropout=False)
                      for j in (0, 1, 2)]

    def test_compiled_values_equal_the_generic_walk_bit_for_bit(self):
        compiled = CompiledJointPaths(self.models)
        for index, features in enumerate(self.states):
            stage = index % 3
            for arm in TREATMENT_ARMS:
                self.assertEqual(compiled.values(features, arm, stage, 32),
                                 shared_joint_path_values(self.models, features, arm, stage, 32))

    def test_rewritten_frozen_policy_matches_the_original_closure(self):
        model = QLearningModel(retention_worlds.cohort(400, 1415, "baseline"), pooling_ridge=DEFAULT_POOLING_RIDGE,
                               compute_covariance=False)
        beta, arms, width = tuple(model.flat_parameters()), tuple(model.arms), model._n_free
        starts = {j: {a: tuple(model._blip_starts(j, a)) for a in arms} for j in range(model.n_stages)}

        def original(features, stage):
            h = model._blip_basis(features)
            base = sum(beta[stage*width+i]*v for i, v in enumerate(model._free_basis(features)))
            return max(arms, key=lambda a: base+sum(beta[s+i]*v for s in starts[stage][a] for i, v in enumerate(h)))
        frozen = qr.freeze_q_policy(model)
        rng = random.Random(1416)
        for features in self.states*20:
            shifted = dict(features, das28=features["das28"]+rng.gauss(0, .6), alt=features["alt"]+rng.gauss(0, 12))
            for stage in range(model.n_stages):
                self.assertEqual(frozen(shifted, stage), original(shifted, stage))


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
