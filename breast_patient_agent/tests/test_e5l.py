import unittest
from copy import deepcopy
from unittest.mock import patch

import numpy as np
from e5j.experiment import SEED, block
from e5k.experiment import SCENARIOS, future, original, redraw
from e5l.experiment import ARMS, NEW, prepare_case, repeat
from e5l_analysis.audit import check_draw
from e5l_analysis.effects import estimate, shapley, switches
from e5l_analysis.report import choose


class RecoveryTests(unittest.TestCase):
    def test_insertion_with_interaction(self):
        values = {}
        for code in ARMS:
            a, b, c = [int(s != "D") for s in code]
            values[code] = 10 + a + 2 * b + 3 * c + 4 * a * b + 6 * a * b * c
        for code in ("HHH", "JHH"):
            np.testing.assert_allclose(shapley(values, code), [5, 6, 5])
        self.assertEqual(switches("JHH"), ["DHH", "JDH", "JHD"])

    def test_paired_units(self):
        y = np.array([[1, 3], [5, 7], [9, 11]], float)
        ans = estimate(y)
        self.assertEqual((ans["n"], ans["estimate"]), (3, 6))
        self.assertAlmostEqual(ans["se"], 4 / np.sqrt(3))
        self.assertAlmostEqual(ans["within_sd"], np.sqrt(2))
        self.assertAlmostEqual(ans["between_sd"], np.sqrt(15))

    def test_visit_rule(self):
        rows = []
        for name in ("base", "rolling"):
            for a, d in zip(switches("HHH"), (-3.0, -2.0, -2.0)):
                for group, k, v in (
                    ("slow", "advanced", d),
                    ("slow", "any_request", 1.0),
                    ("gap", "advanced", -1.0),
                ):
                    if name == "rolling" and a == "DHH" and k == "any_request":
                        v = -1.0
                    rows.append(
                        dict(
                            service=name,
                            source="all",
                            arm=a,
                            reference="HHH",
                            group=group,
                            metric=k,
                            estimate=v,
                        )
                    )
        self.assertEqual(choose(rows)["selected"], "HDH")
        for r in rows:
            if r["metric"] == "any_request":
                r["estimate"] = -1.0
        self.assertEqual(choose(rows)["selected"], "DHH")
        self.assertTrue(choose(rows)["diagnostic_only"])

    def test_substitutions_and_tamper(self):
        case = prepare_case("fresh", 127)
        seed, pop, params, masks = case
        svc = SCENARIOS["base"]
        with patch.dict(SCENARIOS, {"base": svc}, clear=True):
            prior = block(127 + (NEW - SEED) // 1000)["scenarios"]["base"]
        starts, ref, _, _ = original(pop, params, masks, svc, 1, prior)
        z = future(redraw(pop, seed, 0), params, masks, svc, 1, starts, ref)
        row = repeat(case, 0, "base", {}, None, "HDH")
        n = int(masks["slow_recovery=1"].sum())
        check_draw(row, n, "HDH", dict(results=z))
        for a in ("DHH", "HHD"):
            sample = repeat(case, 0, "base", {}, None, a)
            check_draw(sample, n, a, dict(results=z))
        bad = deepcopy(row)
        bad["arms"]["HDH"]["visits"]["12"]["slow"]["first"] += 1
        with self.assertRaises(ValueError):
            check_draw(bad, n, "HDH")
