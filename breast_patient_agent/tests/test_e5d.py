from __future__ import annotations

import unittest
import numpy as np

from e5.patient import Pathway
from e5.policy import select
from e5c.experiment import SEED as LAST, BLOCKS
from e5d.experiment import SEED, trajectory
from e5d.policy import allocate, preferred, strata


class Allocation(unittest.TestCase):
    def test_new_seed_family(self):
        self.assertGreater(SEED, LAST + BLOCKS * 1000)

    def test_first_and_repeat_match(self):
        rng = np.random.default_rng(141)
        for n in (0, 7, 100, 713):
            x = rng.integers(0, 2, size=(n, 3))
            prior = rng.integers(0, 2, n)
            cells = 2 * strata(x) + prior
            eligible = rng.random(n) < 0.8
            k = int(eligible.sum() // 3)
            tie, age = rng.random((2, n))
            d = select(eligible, age, tie, k)
            effects = rng.normal(size=(n, 3))
            for arm in "AK":
                picked, record = allocate(arm, eligible, tie, k, age, effects, cells)
                np.testing.assert_array_equal(
                    np.bincount(cells[d], minlength=16),
                    np.bincount(cells[picked], minlength=16),
                )
                self.assertFalse((picked & ~eligible).any())
                self.assertTrue(
                    np.all(effects[picked].sum(0) >= effects[d].sum(0) - 1e-10)
                )
                if arm == "K":
                    for cell in record["cells"]:
                        self.assertGreaterEqual(
                            cell["reduction"] + 1e-10, cell["floor"]
                        )
                        self.assertGreaterEqual(cell["function"], -1e-10)

    def test_protection_when_other_groups_can_compensate(self):
        # Global protection allows harm in cell 0. Local protection vetoes it.
        args = (
            np.ones(4, bool),
            np.arange(4),
            2,
            np.array([5, 1, 4, 2]),
            np.array([[0.0, 0, 0], [1.0, -1, 1], [0, 0, 0], [1, 2, 1]]),
            np.array([0, 0, 2, 2]),
        )
        a, _ = allocate("A", *args)
        k, _ = allocate("K", *args)
        np.testing.assert_array_equal(a, [False, True, False, True])
        np.testing.assert_array_equal(k, [True, False, False, True])

    def test_buffer_excludes_weak_gain(self):
        diff = np.array([[3, 0.01, 1], [2, 0.4, 0.1], [5, 0.9, -1], [1, 0.2, 0]])
        rank, floor = preferred(diff, 0.25)
        self.assertEqual(rank, 1)
        self.assertAlmostEqual(floor, 0.1)
        self.assertEqual(preferred(diff * 0, 0.25), (None, 0.0))

    def test_unobservable_columns_excluded(self):
        with self.assertRaises(ValueError):
            strata(np.ones((10, 5)))
        with self.assertRaises(ValueError):
            strata(np.full((10, 3), np.nan))

    def test_independent_tie_break(self):
        args = (
            np.ones(3, bool),
            np.array([0.3, 0.2, 0.1]),
            1,
            np.array([3, 2, 1]),
            np.array([[0.0, 0, 0], [1, 1, 1], [1, 1, 1]]),
            np.zeros(3, int),
        )
        np.testing.assert_array_equal(allocate("K", *args)[0], [False, False, True])

    def test_duration_and_recovery(self):
        path = Pathway(np.array([[2, 2], [1, 1], [2, 1], [1, 2], [2, 3]]), [])
        m = trajectory(path, path)
        np.testing.assert_array_equal(m["persistent"], [False, True])
        np.testing.assert_array_equal(m["below_24"], [False, False])
        np.testing.assert_array_equal(m["fall_18"], [True, False])
