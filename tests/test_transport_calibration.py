from __future__ import annotations

from copy import copy, deepcopy
import math
import unittest

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel, shared_raw_q
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel
from treatmentrx.estimation.stage_retention import TargetCalibratedRetentionModel
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback import transport_calibration as tc
from treatmentrx.simulation import ra_cohort as rc, retention_worlds

WINDOW = stage_retention_study.WINDOW_ID


def _logit(p):
    return math.log(p/(1-p))


class SourceShiftWorldTests(unittest.TestCase):
    def test_source_only_worlds_leave_the_target_mechanism_unchanged(self):
        features = dict(retention_worlds.cohort(1, 1151, dropout=False)[0].stages[1].features)
        for world in retention_worlds.SOURCE_ONLY:
            for arm in TREATMENT_ARMS:
                for y in (.2, .5, .9):
                    base = retention_worlds.dropout_probability(features, y, arm, 1, "baseline")
                    self.assertEqual(retention_worlds.dropout_probability(features, y, arm, 1, world), base)
                    shifted = _logit(retention_worlds.dropout_probability(features, y, arm, 1, world, auxiliary=True))
                    expected = {"auxiliary_followup": .8,
                                "auxiliary_response_slope": retention_worlds.SOURCE_RESPONSE_SLOPE*(y-.5),
                                "auxiliary_burden_shift": (retention_worlds.SOURCE_BURDEN_SHIFT
                                                           if arm in rc.HIGH_BURDEN_ARMS else 0.)}[world]
                    self.assertAlmostEqual(shifted-_logit(base), expected, places=9)


class SlopeCalibrationTests(unittest.TestCase):
    """Recovery of the known source/target return-logit differences."""

    def _fit(self, world, terms, seed):
        source = PrecisionRetentionModel(retention_worlds.cohort(3200, seed, world, auxiliary=True),
                                         stage_terms="intercept", window_id=WINDOW, probability_floor=.05)
        target = retention_worlds.cohort(3000, seed+1, world)
        return TargetCalibratedRetentionModel(source, target, WINDOW, terms=terms)

    def test_intercept_path_is_unchanged_and_recovers_a_constant_shift(self):
        model = self._fit("auxiliary_followup", "intercept", 1161)
        self.assertEqual(len(model.beta), 2)
        self.assertEqual(model.diagnostics["stage_response_slopes"], [])
        # Source dropout log odds +0.8, so the target's return logit is 0.8 higher.
        self.assertTrue(.4 < sum(model.beta)/2 < 1.2, model.beta)

    def test_response_slope_recovers_the_source_slope_change(self):
        model = self._fit("auxiliary_response_slope", "response", 1171)
        slopes = model.diagnostics["stage_response_slopes"]
        self.assertEqual(len(slopes), 2)
        # Source dropout slope changed by -2.0, so the target return slope differs by -2.0.
        self.assertTrue(-3.2 < sum(slopes)/2 < -.8, slopes)
        features = dict(retention_worlds.cohort(1, 1172, dropout=False)[0].stages[1].features)
        for y in (.3, .9):
            expected = model.source.predict_logit(features, y, TREATMENT_ARMS[0], stage=1)+model.beta[1]+model.beta[3]*(y-.5)
            self.assertAlmostEqual(model.predict_logit(features, y, TREATMENT_ARMS[0], stage=1), expected, places=12)
        with self.assertRaises(ValueError):
            TargetCalibratedRetentionModel(model.source, retention_worlds.cohort(50, 1173), WINDOW, terms="arm")


class SharedIntegrationTests(unittest.TestCase):
    def test_shared_pass_is_bit_identical_and_refuses_unrelated_fits(self):
        cohort = retention_worlds.cohort(400, 1181, "baseline")
        policy = si.frozen_policy(1182, 400)
        backbone = IntegratedContinuationModel(cohort, policy, policy.policy_id, integration_nodes=8,
                                               bounded_solver="newton")
        retained = copy(backbone)
        retained._cache, retained.target = {}, "retained"
        retained.retention = PrecisionRetentionModel(cohort, probability_floor=.05)
        models = [backbone, retained]
        features = dict(retention_worlds.cohort(1, 1183, dropout=False)[0].stages[0].features)
        for stage in (0, 1, 2):
            for arm in TREATMENT_ARMS[:3]:
                shared = shared_raw_q(models, features, arm, stage)
                fresh = []
                for m in models:
                    m._cache = {}
                    fresh.append(m.raw_q(features, arm, stage))
                self.assertEqual(shared, fresh)
        other = IntegratedContinuationModel(cohort, policy, policy.policy_id, integration_nodes=8,
                                            bounded_solver="newton")
        with self.assertRaises(ValueError):
            shared_raw_q([backbone, other], features, TREATMENT_ARMS[0], 1)


class TransportProtocolTests(unittest.TestCase):
    def test_protocol_reuses_the_stage_one_design_and_protects_blocks(self):
        config = tc.protocol()
        step1 = si.protocol()
        self.assertEqual(config["reference_protocol"]["policy_id"], step1["policy_id"])
        self.assertEqual(config["bootstrap_replicates"], 40)
        self.assertEqual(len(tc.panel(config)), step1["panel_patients"])
        for block in (204510091, 204690091+5, 203010081):
            with self.assertRaises(ValueError):
                tc.protocol(blocks={**tc.BLOCKS, "auxiliary_followup": block})
        with self.assertRaises(ValueError):
            tc.protocol(worlds=("stage_shift",))


class TransportSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = tc.protocol(datasets=2, bootstrap_replicates=2, cohort_size=400, source_size=800,
                                 integration_nodes=16, worlds=("auxiliary_burden_shift",))
        cls.result = tc.dataset_worker("auxiliary_burden_shift", 0, cls.config)

    def test_worker_fits_every_candidate_and_records_support(self):
        self.assertFalse(self.result["fit_failures"])
        self.assertTrue(all(self.result["point"][m] is not None for m in tc.METHODS))
        self.assertEqual(self.result["seed"], tc.BLOCKS["auxiliary_burden_shift"])
        self.assertIn("2", self.result["target_support"])
        self.assertEqual(len(self.result["calibration"]["integrated_retained_aux_calibrated_slope"]["stage_response_slopes"]), 2)

    def test_summary_counts_a_failed_dataset_against_every_candidate(self):
        patients = sorted({p for p, _, _ in tc.panel(self.config)})
        width = len(si.PAIRS)
        references = [{"kind": "reference", "world": "-", "failure": None, "result": {"patient": p, "references": {
            m: [{"value": 0., "monte_carlo_se": 0.}]*(2*width) for m in si.METHODS}}} for p in patients]
        dataset = {"kind": "dataset", "world": "auxiliary_burden_shift", "failure": None, "result": deepcopy(self.result)}
        failed = {"kind": "dataset", "world": "auxiliary_burden_shift", "result": None,
                  "failure": {"key": ["dataset", "auxiliary_burden_shift", 1]}}
        summary = tc.summarise(references+[dataset, failed], self.config)
        world = summary["worlds"]["auxiliary_burden_shift"]
        self.assertEqual(world["datasets_completed"], 1)
        for candidate in world["candidates"].values():
            self.assertEqual(candidate["datasets_with_point"], 1)
            self.assertLessEqual(candidate["family_coverage_t"]["mean"], .5)
        self.assertIn("T3", summary["predictions"])
        self.assertIn("error", tc.summarise([dataset], self.config))


if __name__ == "__main__":
    unittest.main()
