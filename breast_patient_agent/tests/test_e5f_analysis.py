from copy import deepcopy
import unittest
from unittest.mock import patch

from e5e.experiment import SEED as PRIOR, block as previous
from e5f.experiment import SEED, SCENARIOS, block
from e5f_analysis.audit import check
from e5f_analysis.report import diagnostics


class Audit(unittest.TestCase):
    def test_controls_and_corruption(self):
        i = 123
        with patch.dict(SCENARIOS, {"base": SCENARIOS["base"]}, clear=True):
            row = block(i)
            check(row, i)
            old = previous(i + (SEED - PRIOR) // 1000)
            for arm in ("D", "J", "K", "T"):
                for k, v in old["scenarios"]["base"][arm].items():
                    self.assertEqual(v, row["scenarios"]["base"][arm][k])
            data = diagnostics([row], [])
            self.assertTrue(all(r["month"] in (6, 12) for r in data["searches"]))
            self.assertTrue(
                all(not r["grid"] for r in data["searches"] if r["arm"] == "R")
            )
            for k, v in (("gain", -1), ("grid", None), ("outcome", "invalid")):
                bad = deepcopy(row)
                bad["scenarios"]["base"]["F"]["queues"][0][0]["cells"][0]["search"][
                    k
                ] = v
                with self.assertRaises(ValueError):
                    check(bad, i)
            bad = deepcopy(row)
            bad["scenarios"]["base"]["F"]["returned"] = 1.1
            with self.assertRaises(ValueError):
                check(bad, i)
