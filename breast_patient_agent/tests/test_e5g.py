from itertools import combinations
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from e5g.experiment import repeated
from e5g.solver import solve
from e5g.policy import protect, LEVELS


class JointTests(unittest.TestCase):
    def test_exhaustive(self):
        rng = np.random.default_rng(573)
        d = np.arange(9) < 3
        for _ in range(18):
            x = rng.integers(-4, 5, size=(9, 4)).astype(float)
            gains = [x[list(c)].sum(0) - x[d].sum(0) for c in combinations(range(9), 3)]
            best = max(
                [0] + [g[0] for g in gains if g[1] >= 1 and g[2] >= 0 and g[3] >= 2]
            )
            a, r = solve(x, d, rng.random(9), 1, 2)
            self.assertEqual(r["gain"], best)
            self.assertEqual(a is None, best == 0)

    def test_competing_protections(self):
        x = np.array([[0] * 4, [2, 1, 0, 0], [2, 0, 0, 1]], float)
        d = np.array([True, False, False])
        t = np.arange(3)
        self.assertIsNone(solve(x, d, t, 1, 1)[0])
        for a, b in ((1, 0), (0, 1)):
            self.assertEqual(solve(x, d, t, a, b)[1]["outcome"], "feasible")
        with patch(
            "e5g.solver._integer",
            return_value=SimpleNamespace(x=None, status=1, message="limit"),
        ):
            pick, r = solve(x, d, t, 0.5, 0.5)
            self.assertEqual(r["lp"], "positive")
            self.assertIsNone(pick)
            self.assertEqual(r["enumerated"], 3)
            self.assertEqual(r["outcome"], "integer_blocked")

    def test_tie(self):
        x = np.array([[0] * 4, [1] * 4, [1] * 4], float)
        t = np.arange(3)
        pick, r = solve(x, t == 0, t, 1, 1, [t == 1, t == 2])
        np.testing.assert_array_equal(pick, t == 1)
        self.assertEqual(r["gain"], 1)
        with self.assertRaises(ValueError):
            solve(x, t == 0, t, np.nan, 0)

    def test_replay_keeps_original(self):
        from e5e.policy import allocate

        rng = np.random.default_rng(38)
        args = (
            np.ones(20, bool),
            rng.random(20),
            6,
            rng.random(20),
            rng.normal(size=(20, 4)),
            np.zeros(20, int),
        )
        baseline, audit = allocate("T", *args)
        actual, record, cells = protect(*args, replay=True)
        self.assertEqual(record, audit)
        np.testing.assert_array_equal(baseline, actual)
        self.assertEqual(len(cells), len(LEVELS))
        common = [r["gain"] for r in cells if r["alpha"] == r["beta"]]
        self.assertEqual(common, sorted(common))

    def test_repeated_decline(self):
        state = np.array([[2, 2, 2], [1, 2, 1], [2, 1, 1], [1, 2, 1], [2, 2, 2]])
        self.assertEqual(repeated(SimpleNamespace(states=state)), 1 / 3)
