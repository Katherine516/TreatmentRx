"""Regression tests for the month-6 cut and block-level estimators."""

import unittest

import numpy as np
from e5.patient import Population
from e5k.experiment import (
    ARMS,
    REPS,
    SCENARIOS,
    future,
    original,
    prepare_block,
    redraw,
)
from e5k_analysis.audit import check_outcome
from e5k_analysis.statistics import (
    calibration,
    conditional_replays,
    tt,
    variance,
    welch,
)


class RepeatedTest(unittest.TestCase):
    def test_cut_and_streams(self):
        pop = Population(87, 200)
        new = redraw(pop, 86, 0)
        again = redraw(pop, 86, 0)
        for k in ("persona", "trait", "initial"):
            np.testing.assert_array_equal(getattr(new, k), getattr(pop, k))
        for name in (
            "tie",
            "change",
            "delay",
            "missing",
            "shift",
            "assignment",
            "accept",
            "movement",
            "complete",
            "correct",
            "return_visit",
            "hazard",
        ):
            a, b = getattr(pop, name), getattr(new, name)
            t = 2 if name in ("tie", "change", "delay", "missing", "shift") else 1
            np.testing.assert_array_equal(a[:t], b[:t])
            np.testing.assert_array_equal(b, getattr(again, name))
            self.assertFalse(np.array_equal(a[t], b[t]))
            self.assertFalse(np.shares_memory(a, b))
        self.assertFalse(np.array_equal(new.movement, redraw(pop, 86, 1).movement))
        self.assertFalse(np.array_equal(new.movement, redraw(pop, 87, 0).movement))
        with self.assertRaises(ValueError):
            redraw(pop, 86, REPS)

    def test_fixed_and_dynamic(self):
        # Independent fixture. Obtain unmodified original policy paths separately.
        from unittest.mock import patch

        from e5j.experiment import SCENARIOS as all_services
        from e5j.experiment import block

        service = SCENARIOS["base"]
        with patch.dict(all_services, {"base": service}, clear=True):
            prior = block(127)["scenarios"]["base"]
        seed, pop, params, masks = prepare_block("e5j", 127)
        starts, ref, old, f = original(pop, params, masks, service, 1, prior)
        self.assertEqual(old, future(pop, params, masks, service, 1, starts, ref))
        self.assertEqual(set(f), {"HHH", "KHH", "JHH"})
        new = future(redraw(pop, seed, 0), params, masks, service, 1, starts, ref)
        for a in ARMS:
            check_outcome(new[a], old[a])
            self.assertNotEqual(old[a], new[a])
        with self.assertRaises(ValueError):
            check_outcome(dict(new["HHH"], first_12=1.0), old["HHH"])

    def test_random_effects(self):
        y = np.array([[0.0, 2.0], [2.0, 4.0], [4.0, 6.0]])
        stats = variance(y)
        self.assertAlmostEqual(stats["within_sd"], 2**0.5)
        self.assertAlmostEqual(stats["between_sd"], 3**0.5)
        self.assertAlmostEqual(stats["mean_mcse"], 1.0)
        self.assertAlmostEqual(stats["within_share"], 0.4)
        self.assertEqual(variance([[0.0, 2.0], [0.0, 2.0]])["between_sd"], 0)
        self.assertEqual(tt(y.mean(axis=1))["n"], 3)

    def test_forecast_sign_and_units(self):
        y = np.array([[-2.0, 0.0], [0.0, 0.0], [1.0, 3.0]])
        result = calibration(np.array([-1.0, 0.0, 2.0]), y)
        self.assertAlmostEqual(result["rmse"], 0)
        self.assertAlmostEqual(result["r"], 1)
        self.assertEqual((result["same"], result["neutral"]), (2, 1))
        offset = calibration(np.ones(3), y)
        self.assertAlmostEqual(offset["bias_estimate"], -2 / 3)
        self.assertIsNone(offset["r"])

    def test_replay_and_set_comparison(self):
        y = np.array([[1.0, 1.0], [9.0, 9.0]])
        self.assertTrue((conditional_replays(y, n=100) == 5).all())
        x = welch([3.0, 4.0, 5.0], [0.0, 1.0, 2.0])
        self.assertAlmostEqual(x["df"], 4.0)
        self.assertAlmostEqual(x["estimate"], 3.0)
        self.assertEqual(welch([1.0, 1.0], [1.0, 1.0])["se"], 0)
