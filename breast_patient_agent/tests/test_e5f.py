from itertools import combinations
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from e5f.solver import solve
from e5f.experiment import recovery


class SearchTests(unittest.TestCase):
    def search(self, values, target=0.25):
        effects = np.array(values, float)
        d = np.arange(len(values)) == 0
        return solve(effects, d, d, np.arange(len(d)), target, True)

    def test_fractional_only(self):
        pick, record = self.search([[0] * 4, [1, 1, 1, -0.5], [1, 1, -0.5, 1]])
        self.assertEqual(record["lp"], "positive")
        self.assertEqual(record["outcome"], "integer_blocked")
        self.assertEqual(pick.tolist(), [True, False, False])

    def test_limit_is_not_proof(self):
        with patch(
            "e5f.solver._integer",
            return_value=SimpleNamespace(x=None, status=1, message="limit"),
        ):
            _, record = self.search([[0] * 4, [1, 1, 1, -0.5], [1, 1, -0.5, 1]])
            self.assertEqual(record["outcome"], "unresolved")

    def test_guard(self):
        _, record = self.search([[0] * 4, [1, 1, 0, -1]])
        self.assertEqual(record["lp"], "infeasible")
        self.assertEqual(
            record["relax"], dict(buffer=False, function=False, prevention=True)
        )
        with self.assertRaises(ValueError):
            self.search([[0] * 4, [np.nan] * 4])

    def test_duplicates_and_ties(self):
        x = np.array([[0] * 4, [1] * 4, [1] * 4], float)
        d = np.array([True, False, False])
        tie = np.array([0, 0.5, 0.25])
        a, r = solve(x, d, d, tie, 0)
        self.assertEqual(r["types"], 2)
        self.assertEqual(a.tolist(), [False, False, True])
        pick, diag = solve(x, d, ~(d | a), tie, 0)
        self.assertFalse(diag["improved"])
        self.assertEqual(pick.tolist(), [False, True, False])

    def test_brute_force(self):
        rng = np.random.default_rng(456)
        d = np.arange(9) < 3
        for _ in range(15):
            x = rng.integers(-4, 5, size=(9, 4)).astype(float)
            gains = [x[list(c)].sum(0) - x[d].sum(0) for c in combinations(range(9), 3)]
            best = max([0] + [g[0] for g in gains if g[1] >= 1 and min(g[2:]) >= 0])
            a, r = solve(x, d, d, rng.random(9), 1)
            self.assertEqual(a.sum(), 3)
            self.assertEqual(r["gain"], best)

    def test_recovery(self):
        path = SimpleNamespace(
            states=np.array(
                [[2, 2, 2, 2], [10, 9, 1, 2], [9, 10, 9, 2], [10, 10, 10, 1]]
            )
        )
        stats = recovery(path)
        self.assertEqual(stats["returned"], 0.75)
        self.assertEqual(stats["early_low"], 0.75)
        self.assertEqual(stats["ever_low"], 1)
        for name in ("same_visit", "decline_first", "progress_first"):
            self.assertEqual(stats[name], 0.25)
