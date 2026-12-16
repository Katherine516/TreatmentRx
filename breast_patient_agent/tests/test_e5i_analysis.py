from copy import deepcopy
import unittest
from unittest.mock import patch
from e5h.experiment import SEED as OLD, block as previous
from e5i.experiment import block, SCENARIOS, SEED
from e5i.policy import SCHEDULES
from e5i_analysis.audit import check
from e5i_analysis.report import factorial


class FactorialTest(unittest.TestCase):
    def test_coefficients(self):
        values = {}
        for arm in SCHEDULES:
            a, b, c = (int(x == "K") for x in arm)
            values[arm] = 10 + a + 2 * b + 3 * c + 4 * a * b + 8 * a * b * c
        self.assertEqual(
            factorial(values),
            {
                "6": 5,
                "12": 6,
                "18": 5,
                "6x12": 8,
                "6x18": 4,
                "12x18": 4,
                "6x12x18": 8,
                "6-12": -1,
                "6-18": 0,
            },
        )

    def test_controls(self):
        with patch.dict(SCENARIOS, {"base": SCENARIOS["base"]}, clear=True):
            row = block(122)
            check(row, 122)
            prior = previous(122 + (SEED - OLD) // 1000)
            for a, b in (("D", "D"), ("KKK", "K"), ("HHH", "H")):
                for key, val in prior["scenarios"]["base"][b].items():
                    if key != "continuation":
                        self.assertEqual(row["scenarios"]["base"][a][key], val)
            bad = deepcopy(row)
            bad["scenarios"]["base"]["KHH"]["onset_24"] += 0.0001
            with self.assertRaises(ValueError):
                check(bad, 122)
            bad = deepcopy(row)
            bad["comparisons"]["base"]["KHH-HHH"]["strata"]["all"]["advanced"] -= 1
            with self.assertRaises(ValueError):
                check(bad, 122)
