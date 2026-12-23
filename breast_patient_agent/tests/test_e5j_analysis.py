from copy import deepcopy
import unittest
from unittest.mock import patch
from e5i.experiment import SEED as OLD, block as previous
from e5j.experiment import block, SCENARIOS, SEED
from e5j_analysis.audit import check


class ControlTest(unittest.TestCase):
    def test_reproduction_and_rejection(self):
        with patch.dict(SCENARIOS, {"base": SCENARIOS["base"]}, clear=True):
            row = block(122)
            check(row, 122)
            prior = previous(122 + (SEED - OLD) // 1000)
            for arm in ("D", "HHH", "KKK", "KHH"):
                self.assertEqual(
                    row["scenarios"]["base"][arm], prior["scenarios"]["base"][arm]
                )
            bad = deepcopy(row)
            bad["scenarios"]["base"]["JHH"]["queues"][0][0]["cells"][0]["partial"][
                "target"
            ] += 1
            with self.assertRaises(ValueError):
                check(bad, 122)
            bad = deepcopy(row)
            bad["comparisons"]["base"]["JHH-HHH"]["different_requests"][0] += 1
            with self.assertRaises(ValueError):
                check(bad, 122)
