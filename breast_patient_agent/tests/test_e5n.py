import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from e5m.policy import verify
from e5n.solver import solve, window
from e5n_analysis.replay import gate, valid


class JointProtection(unittest.TestCase):
    def test_spurious_infeasible_bound(self):
        from e5n import solver

        d = np.array([True, False, False])
        c = np.zeros(3, int)
        x = np.zeros((3, 4))
        x[:, 0] = np.arange(3)
        menus = {0: SimpleNamespace(pool=np.arange(3), target=np.zeros(3))}
        args = ("B", 1, d, ~np.zeros_like(d), np.arange(3), x, c, c, menus, d)
        failed = SimpleNamespace(success=False)
        with patch.object(solver, "milp", return_value=failed) as f:
            pick, info = solve(*args)
            self.assertEqual(f.call_count, 2)
            np.testing.assert_array_equal(pick, d)
            self.assertEqual(
                (info["status"], info["lp_retry"], info["loose_bound"]),
                ("unresolved", 1, 1),
            )
            self.assertGreaterEqual(info["upper"], 2)
        real = solver.milp

        def retry(*a, **k):
            if k["integrality"] == 0 and k["options"].get("presolve", True):
                return failed
            return real(*a, **k)

        with patch.object(solver, "milp", retry):
            pick, info = solve(*args)
            self.assertEqual(
                (info["net"], info["lp_retry"], info["loose_bound"]), (2, 1, 0)
            )

    def test_nested_costs(self):
        # Two seats with one in each band. H prefers both in band 0.
        # A can trade protection between bands, while B cannot.
        d = np.array([True, True, False, False, False, False])
        e = np.ones(6, bool)
        c = np.zeros(6, int)
        b = np.array([0, 1, 0, 0, 1, 1])
        x = np.array(
            [
                [0, 0, 0, 0],
                [0, 0, 0, 0],
                [5, 2, 0, 0],
                [4, 1, 0, 0],
                [3, -1, 0, 0],
                [2, 0, 0, 0],
            ],
            float,
        )
        tie = np.arange(6, dtype=float)
        menus = {0: SimpleNamespace(pool=np.arange(6), target=np.zeros(3))}
        for a, expected in zip("HAB", [9, 8, 7]):
            pick, info = solve(a, 1, d, e, tie, x, c, b, menus, d)
            self.assertEqual(info["net"], expected)
            self.assertEqual(pick.sum(), 2)
            self.assertGreaterEqual(info["upper"] + 1e-7, expected)
            verify(a, pick, d, e, c, b, x, menus)

    def test_bounds_no_gain_and_invalid(self):
        d = np.array([False, True, True, False])
        e = np.ones(4, bool)
        c = np.zeros(4, int)
        b = np.zeros(4, int)
        tie = np.arange(4)
        x = np.zeros((4, 4))
        menus = {0: SimpleNamespace(pool=np.arange(4), target=np.zeros(3))}
        y, info = solve("B", 2, d, e, tie, x, c, b, menus, d)
        self.assertEqual(info["status"], "bound")
        np.testing.assert_array_equal(d, y)
        with self.assertRaises(ValueError):
            solve("B", 2, d, e, tie, x, c, b, menus, e)

    def test_limited_search_retains_incumbent(self):
        from e5n import solver

        d = np.array([True, False, False])
        inc = np.array([False, True, False])
        e = np.ones(3, bool)
        c = np.zeros(3, int)
        x = np.zeros((3, 4))
        x[:, 0] = np.arange(3)
        menus = {0: SimpleNamespace(pool=np.arange(3), target=np.zeros(3))}
        milp = solver.milp
        budgets = []

        def limited(*args, **kwargs):
            if kwargs["integrality"]:
                budgets.append(kwargs["options"]["node_limit"])
                return SimpleNamespace(status=1, x=None)
            return milp(*args, **kwargs)

        with patch.object(solver, "milp", limited):
            pick, info = solve("A", 2, d, e, np.arange(3), x, c, c, menus, inc)
        self.assertEqual(budgets, [32, 64])
        np.testing.assert_array_equal(pick, inc)
        self.assertEqual(info["status"], "unresolved")

    def test_record_tamper(self):
        e = np.ones(8, bool)
        x = np.zeros((8, 4))
        c = np.zeros(8, int)
        d, p, logs, _ = window(
            e, np.arange(8), 4, np.ones(8), x, c, np.arange(8) % 4, 1, rule="NB"
        )
        record = dict(logs["NB"], rule="NB")
        valid(record)
        with self.assertRaises(ValueError):
            valid(dict(record, margin_moves=1))
        with self.assertRaises(ValueError):
            valid(dict(record, band1=-0.01))
        self.assertTrue(np.array_equal(p["NB"], d))

    def test_gate_preference_and_stop(self):
        fs = [
            dict(rule=a, subset=subset, passes=True)
            for subset in ("all", "remaining")
            for a in ("NB", "NA")
            for _ in range(6)
        ]
        values = [
            dict(rule=a, subset="remaining", metric="net", estimate=0.001, lower=0.0003)
            for a in ("NB", "NA")
            for _ in range(2)
        ]
        t = dict(feasibility=fs, rollouts=values)
        self.assertEqual(gate(t)["selected"], "NB")
        values[0]["estimate"] = 0.000999
        self.assertEqual(gate(t)["selected"], "NA")
        values[3]["lower"] = 0
        self.assertIsNone(gate(t)["selected"])
        values[0]["estimate"] = 0.0011
        fs[0]["passes"] = False
        self.assertIsNone(gate(t)["selected"])
