from __future__ import annotations

from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from e5.patient import Pathway
from e5.policy import SERVICES
from e5d import policy as previous
from e5d.experiment import SEED as PRIOR, BLOCKS
from e5e.experiment import SEED, first_events
from e5e.forecast import forecast, prevention
from e5e.policy import allocate


class Forecast(unittest.TestCase):
    def test_absorbing_endpoint_after_recovery(self):
        f = np.array(
            [[3, 2, 2, 1], [2, 1, 2, 1], [1, 2, 1, 1], [2, 1, 1, 0], [3, 2, 2, 0]]
        )
        self.assertEqual(
            first_events(Pathway(f, [])),
            dict(first_12=0.25, first_18=0.25, first_24=0.25),
        )

    def test_constant_function(self):
        kernel = np.zeros((2, 4, 2, 3, 4))
        for f in range(4):
            kernel[:, f, :, 2, f] = 1
        q, advanced = forecast(kernel, np.zeros((4, 6)), SERVICES["slow"])
        for level in range(4):
            for f in range(4):
                np.testing.assert_allclose(q[level, :, :, :, f], float(f < level))
                np.testing.assert_allclose(advanced[level, :4, f], float(f < level))
        self.assertEqual(advanced[:, 4].sum(), 0)

    def test_exact_probabilities_after_progression(self):
        # With 50% chance of low at each subsequent visit, probability of
        # a pair by 24 months starting at month 6 high is 3/8, low is 5/8.
        kernel = np.zeros((2, 4, 2, 3, 4))
        kernel[:, :, :, 2, :2] = 0.5
        q, a = forecast(kernel, np.full((4, 6), 0.6), SERVICES["base"])
        np.testing.assert_allclose(q[1, 1, :, :, 1], 3 / 8)
        np.testing.assert_allclose(q[1, 1, :, :, 0], 5 / 8)
        self.assertAlmostEqual(a[1, 1, 1], 3 / 8)
        self.assertAlmostEqual(a[1, 1, 0], 5 / 8)
        np.testing.assert_allclose(q[1, 3, :, :, 0], 0.5)
        np.testing.assert_allclose(q[1, 3, :, :, 1], 0)

    def test_no_prevention_after_completed_event(self):
        # Both currently low, but only one has already had a consecutive pair.
        view = SimpleNamespace(
            functions=[np.array([2, 2]), np.array([1, 2]), np.array([1, 1])]
        )
        view.variables = lambda t: (
            np.zeros(2, int),
            view.functions[t],
            None,
            np.zeros(2, bool),
        )
        planner = SimpleNamespace(active=lambda *args: np.zeros(2))
        q = np.zeros((4, 4, 2, 2, 4, 2))
        q[:, :, 0] = 0.4
        gain = prevention(
            planner, (q, np.zeros((4, 5, 4))), view, 2, np.zeros(2), SERVICES["instant"]
        )
        np.testing.assert_allclose(gain, [0, 0.4])


class Allocation(unittest.TestCase):
    def test_distinct_seeds(self):
        self.assertGreater(SEED, PRIOR + 1000 * BLOCKS)

    def test_ablation_equals_original_with_zero_buffer(self):
        rng = np.random.default_rng(171)
        for size in (50, 450):
            cells = rng.integers(0, 16, size)
            eligible = rng.random(size) < 0.9
            args = (eligible, rng.random(size), size // 3, rng.random(size))
            effects = rng.normal(size=(size, 4))
            with patch.object(previous, "BUFFER", 0.0):
                original, _ = previous.allocate(
                    "K", *args, effects[:, :3].copy(), cells
                )
            z, _ = allocate("Z", *args, effects, cells)
            np.testing.assert_array_equal(z, original)
            effects[:, 3] = 0.0
            k, _ = previous.allocate("K", *args, effects[:, :3].copy(), cells)
            t, _ = allocate("T", *args, effects, cells)
            np.testing.assert_array_equal(t, k)

    def test_trajectory_can_change_choice(self):
        args = (np.ones(3, bool), np.arange(3), 1, np.array([5.0, 1.0, 2.0]))
        effects = np.array([[0.0, 0, 0, 0], [1.0, 0.1, 0.1, -1], [0.9, 0.1, 0.1, 0.1]])
        picked, record = allocate("T", *args, effects, np.zeros(3, int))
        np.testing.assert_array_equal(picked, [False, False, True])
        self.assertTrue(record["cells"][0]["extended"])

    def test_fallback_preserves_access(self):
        effects = np.array([[0.0, 0, 0, 0], [1.0, 1, 1, -1]])
        pick, r = allocate(
            "T",
            np.ones(2, bool),
            np.arange(2),
            1,
            np.array([5.0, 1.0]),
            effects,
            np.zeros(2, int),
        )
        np.testing.assert_array_equal(pick, [True, False])
        self.assertIsNone(r["cells"][0]["ranking"])
        self.assertAlmostEqual(r["cells"][0]["target"], 0.25)
        self.assertEqual(r["cells"][0]["floor"], 0.0)
