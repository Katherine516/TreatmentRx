from __future__ import annotations

from copy import deepcopy
import math
import unittest

from treatmentrx.estimation.inference import chi_square_survival
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel, sigmoid
from treatmentrx.estimation.stage_retention import CORRECTED_ARMS, TargetCalibratedRetentionModel, arm_transport_test
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback import transport_diagnostic as td
from treatmentrx.simulation import ra_cohort as rc, retention_worlds

WINDOW = stage_retention_study.WINDOW_ID


def _log_likelihood(model, cohort):
    total = 0.
    for patient in cohort:
        for j, record in enumerate(patient.stages[:model.n_stages-1]):
            p = sigmoid(model.predict_logit(record.features, record.outcome, record.arm, j))
            total += math.log(p if j+1 < len(patient.stages) else 1-p)
    return total


class ChiSquareTests(unittest.TestCase):
    def test_survival_matches_tabulated_critical_values(self):
        for statistic, df, expected in ((3.841459, 1, .05), (11.0705, 5, .05), (18.3070, 10, .05),
                                        (0.5543, 5, .99), (29.5883, 10, .001)):
            self.assertAlmostEqual(chi_square_survival(statistic, df), expected, places=5)
        self.assertAlmostEqual(chi_square_survival(1.0, 2), math.exp(-.5), places=12)
        self.assertEqual(chi_square_survival(0., 3), 1.)
        with self.assertRaises(ValueError):
            chi_square_survival(-1., 2)


class ArmTransportTestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fits = {}
        for world, seed in (("baseline", 1201), ("auxiliary_burden_shift", 1211)):
            source = PrecisionRetentionModel(retention_worlds.cohort(3200, seed, world, auxiliary=True),
                                             stage_terms="intercept", window_id=WINDOW, probability_floor=.05)
            target = retention_worlds.cohort(1600, seed+1, world)
            cls.fits[world] = (source, target)

    def _models(self, world):
        source, target = self.fits[world]
        null = TargetCalibratedRetentionModel(source, target, WINDOW, terms="response")
        # A negligible arm penalty makes the alternative an (almost) unpenalized MLE.
        alternative = TargetCalibratedRetentionModel(source, target, WINDOW, terms="arm", arm_penalty=1e-6)
        return null, alternative, target

    def test_known_offset_score_agrees_with_the_likelihood_ratio(self):
        """Both hold the source fixed, so they estimate the same quantity."""
        for world in self.fits:
            null, alternative, target = self._models(world)
            score = arm_transport_test(null, target)
            ratio = 2*(_log_likelihood(alternative, target)-_log_likelihood(null, target))
            self.assertEqual(score["degrees_of_freedom"], len(CORRECTED_ARMS))
            self.assertLess(abs(score["known_offset_statistic"]-ratio), max(1.5, .15*ratio),
                            (world, score["known_offset_statistic"], ratio))

    def test_carrying_source_error_can_only_shrink_the_statistic(self):
        """Adding a positive semidefinite variance term cannot enlarge the quadratic form."""
        for world in self.fits:
            null, _, target = self._models(world)
            score = arm_transport_test(null, target)
            self.assertTrue(score["source_uncertainty"])
            self.assertLessEqual(score["statistic"], score["known_offset_statistic"]+1e-9)
            plain = arm_transport_test(null, target, source_uncertainty=False)
            self.assertAlmostEqual(plain["statistic"], score["known_offset_statistic"], places=9)

    def test_flags_an_arm_shift_and_recovers_its_size(self):
        null, alternative, target = self._models("auxiliary_burden_shift")
        self.assertLess(arm_transport_test(null, target)["p_value"], 1e-3)
        for arm, value in alternative.diagnostics["arm_corrections"].items():
            expected = retention_worlds.SOURCE_BURDEN_SHIFT if arm in rc.HIGH_BURDEN_ARMS else 0.
            self.assertLess(abs(value-expected), .35, (arm, value))
        null, _, target = self._models("baseline")
        self.assertGreater(arm_transport_test(null, target)["p_value"], .01)
        self.assertEqual(arm_transport_test(null, target, by_stage=True)["degrees_of_freedom"], 2*len(CORRECTED_ARMS))
        with self.assertRaises(ValueError):
            arm_transport_test(self._models("baseline")[1], target)


class DiagnosticStudyTests(unittest.TestCase):
    def test_protocol_protects_blocks(self):
        config = td.protocol()
        self.assertEqual(config["true_burden_shift"]["auxiliary_burden_moderate"], .5)
        for block in (204750091, 204710091+7, 203010081):
            with self.assertRaises(ValueError):
                td.protocol(blocks={**td.BLOCKS, "baseline": block})

    def test_worker_is_deterministic_and_failures_never_count_as_passes(self):
        config = td.protocol(datasets=2, chunk=2, cohort_size=400, source_size=800,
                             worlds=("auxiliary_burden_shift",))
        first = td.worker("auxiliary_burden_shift", 0, config)
        self.assertEqual(first, td.worker("auxiliary_burden_shift", 0, config))
        self.assertEqual(first[0]["result"]["seed"], td.BLOCKS["auxiliary_burden_shift"])
        records = [{"key": ("auxiliary_burden_shift", 0), "result": deepcopy(first), "failure": None}]
        records[0]["result"][1] = {"result": None, "failure": {"index": 1, "error": "forced"}}
        cell = td.summarise(records, config)["worlds"]["auxiliary_burden_shift"]
        self.assertEqual(cell["datasets_completed"], 1)
        self.assertEqual(len(cell["dataset_failures"]), 1)
        self.assertLessEqual(cell["tests"]["slope_cal_arm"]["rejection_rate"], .5)


if __name__ == "__main__":
    unittest.main()
