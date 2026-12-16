from __future__ import annotations

import unittest
import numpy as np

from e5.policy import SERVICES, select
from e5b.experiment import BLOCKS as OLD_N, SEED as OLD_SEED
from e5c.experiment import SEED
from e5c.policy import choose, function_forecast, function_mean


class JointTests(unittest.TestCase):
    def test_fresh_seeds(self):
        self.assertGreater(SEED, OLD_SEED + 1000 * (OLD_N - 1) + 1)

    def test_fallback(self):
        eligible = np.ones(3, bool)
        effects = np.array([[0.0, 0.0, 0.0], [2.0, 1.0, -1.0], [1.0, -1.0, 1.0]])
        pick, d = choose(eligible, np.arange(3), 1, np.array([5.0, 2.0, 1.0]), effects)
        self.assertTrue(pick[0] and d["fallback"])

    def test_both_floors(self):
        eligible = np.array([True, True, True, True, False])
        effects = np.array(
            [
                [0.0, 0.0, 0.0],
                [2.0, 1.0, -2.0],
                [1.0, -1.0, 1.0],
                [1.0, 1.0, 1.0],
                [20.0, 20.0, 20.0],
            ]
        )
        pick, d = choose(
            eligible, np.arange(5), 1, np.array([5.0, 2.0, 1.0, 1.0, 10.0]), effects
        )
        self.assertTrue(pick[3] and not d["fallback"])
        self.assertEqual(d["net"], 1.0)

    def test_equal_budget_random_inputs(self):
        rng = np.random.default_rng(351)
        for count in range(15):
            e = np.arange(20) < 16
            tie, age = rng.random((2, 20))
            effects = rng.normal(size=(20, 3))
            d = select(e, age, tie, count)
            picked, record = choose(e, tie, count, age, effects)
            self.assertEqual(picked.sum(), count)
            self.assertFalse((picked & ~e).any())
            delta = effects[picked].sum(0) - effects[d].sum(0)
            self.assertTrue(np.all(delta >= -1e-10))
            self.assertEqual(np.array_equal(picked, d), record["fallback"])

    def test_function_survives_advanced_disease(self):
        # Progression certain, but function is constant irrespective of order or wait.
        kernel = np.zeros((2, 4, 2, 3, 4))
        for f in range(4):
            kernel[:, f, :, 2, f] = 1.0
        q, advanced = function_forecast(kernel, np.zeros((4, 6)), SERVICES["slow"])
        np.testing.assert_allclose(advanced, np.tile(np.arange(4), (5, 1)))
        np.testing.assert_allclose(q, np.broadcast_to(np.arange(4)[:, None], q.shape))

    def test_function_after_wait_event(self):
        service = SERVICES["high_hazard"]
        q = np.zeros((2, 2, 4, 2))
        d = np.arange(2)
        f = np.array([2, 3])
        got = function_mean(q, np.arange(4), 1, d, f, d, d > 0, service)
        np.testing.assert_allclose(got, service.risk * f * d)

    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError):
            choose(
                np.ones(3, bool), np.arange(3), 1, np.arange(3), np.full((3, 3), np.nan)
            )
