import unittest
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from e5k.experiment import SCENARIOS
from e5o.policy import ARMS, window
from e5o.experiment import pack, unpack
from e5o.wide import wider
from e5o_analysis.calibration import PART, B, marginal, rho
from e5o_analysis.report import contrasts, reliability, gate, matrix


class Factorial(unittest.TestCase):
    def test_balanced_main_and_interaction(self):
        data = dict(OR=7, OW=9, CR=11, CW=16, DDD=4, HHH=13)
        values = contrasts(data)
        self.assertEqual(values["interaction"], 3)
        self.assertEqual(values["correction"], 5.5)
        self.assertEqual(values["search"], 3.5)
        self.assertEqual(values["CW-OR"], values["correction"] + values["search"])
        self.assertEqual(values["CW-HHH"], 3)

    def test_pairs(self):
        rows = [
            dict(source=s, block=i, rep=r, x=r + i)
            for s in ("i", "j")
            for i in range(2)
            for r in (1, 0, 2)
        ]
        data = matrix(rows, "x")
        x = reliability(2 * data, data)
        self.assertEqual(x["n"], 4)
        self.assertAlmostEqual(x["estimate"], -1.5)
        self.assertAlmostEqual(x["rmse"], np.sqrt(2.5))
        with self.assertRaises(ValueError):
            matrix(rows + rows, "x")

    def test_gate_needs_both_services(self):
        tab = dict(
            activity=[
                dict(arm=a, subset="all", passes=True) for a in ARMS for _ in range(12)
            ],
            effects=[
                dict(
                    contrast=a + "-DDD",
                    metric="net",
                    subset="remaining",
                    estimate=v,
                    lower=0.0001,
                )
                for a in ARMS
                for v in (0.001, 0.001)
            ],
        )
        self.assertTrue(gate(tab)["OR"]["eligible_for_review"])
        tab["effects"][1]["estimate"] = 0.00099999
        self.assertFalse(gate(tab)["OR"]["value"])
        tab["effects"][1].update(estimate=0.002, lower=0)
        self.assertFalse(gate(tab)["OR"]["value"])
        tab["activity"][-1]["passes"] = False
        self.assertFalse(gate(tab)["CW"]["eligible_for_review"])

    def test_verified_wide_fallback(self):
        d = np.array([True, False, False])
        x = np.zeros((3, 4))
        x[:, 0] = [0, 1, 2]
        c = np.zeros(3, dtype=int)
        menus = {0: SimpleNamespace(pool=np.arange(3), target=np.zeros(3))}
        inc = np.array([False, True, False])
        args = d, ~np.zeros_like(d), np.arange(3), x, c, c, menus, inc, 1.0
        pick, detail = wider(*args)
        np.testing.assert_array_equal(pick, [False, False, True])
        self.assertTrue(detail["status"].startswith("improved"))
        for v in (None, np.array([0.5, 0, 0.5, 1.0]), np.array([1.0, 0.0, 0.0, 1.0])):
            with patch("e5o.wide.milp", return_value=SimpleNamespace(x=v, status=1)):
                y, z = wider(*args)
                np.testing.assert_array_equal(y, inc)
                self.assertFalse(z["status"].startswith("improved"))

    def test_band_safeguards_and_active_objective(self):
        # Reversing the net preference should change the ranking.
        e = np.ones(6, bool)
        x = np.zeros((6, 4))
        x[:, 0] = [0, 0, 5, 4, 3, 2]
        x[:, 1] = [0, 0, 2, 1, -1, 0]
        b = np.array([0, 1, 0, 0, 1, 1])
        d, out = window(
            e,
            np.arange(6),
            2,
            np.array([4, 4, 2, 2, 2, 2]),
            np.zeros(6, int),
            b,
            x,
            np.array([0.0, 0.0, 3.0, 6.0, 2.0, 3.0]),
            3,
            ARMS,
        )
        np.testing.assert_array_equal(d, [1, 1, 0, 0, 0, 0])
        for a, (y, z) in out.items():
            self.assertEqual(y.sum(), 2)
            self.assertEqual((z["negative_bands"], z["margin_moves"]), (0, 0))
            self.assertGreaterEqual(z["net"] + 1e-10, z["restricted"])
            self.assertTrue(y[5])
            self.assertTrue(y[2 if a.startswith("O") else 3])

    def test_reconstruction(self):
        x = np.arange(19) % 3 == 1
        np.testing.assert_array_equal(x, unpack(pack(x), len(x)))
        np.testing.assert_allclose(PART.sum(1) + 1, B, atol=1e-12)
        self.assertIsNone(rho(np.ones(3), np.arange(3)))
        self.assertAlmostEqual(rho(np.arange(4), -np.arange(4)), -1.0)

    def test_identical_outcomes_leave_only_cost(self):
        svc = SCENARIOS["base"]
        a = np.array([0, 1])
        q = np.ones((2, 2, 4))
        np.testing.assert_allclose(
            marginal(svc, a, a > 0, a, q, q[:, 0]), [[0, 0, 0, -svc.cost]] * 2
        )
