import unittest
from copy import deepcopy
from unittest.mock import patch
from e5h.experiment import SCENARIOS, SEED, block
from e5g.experiment import SEED as PRIOR, block as previous
from e5h_analysis.audit import check
from e5h_analysis.report import aggregate


class StudyTest(unittest.TestCase):
    def test_prior_policies_and_continuation(self):
        i = 138
        with patch.dict(SCENARIOS, {"base": SCENARIOS["base"]}, clear=True):
            current = block(i)
            check(current, i)
            old = previous(i + (SEED - PRIOR) // 1000)
            for arm in ("D", "K", "E", "F"):
                for k, v in old["scenarios"]["base"][arm].items():
                    self.assertEqual(current["scenarios"]["base"][arm][k], v)
            bad = deepcopy(current)
            bad["scenarios"]["base"]["H"]["queues"][1][0]["cells"][0]["protection"][
                "t_net"
            ] = -1
            with self.assertRaises(ValueError):
                check(bad, i)
            bad = deepcopy(current)
            bad["scenarios"]["base"]["H"]["continuation"]["D"]["all"]["first_18"] += (
                0.01
            )
            with self.assertRaises(ValueError):
                check(bad, i)
            rows = aggregate([current] * 20)
            for r in rows["continuation"]:
                if r["metric"] in ("first_12", "first_18") and r["month18"] == "T-D":
                    self.assertAlmostEqual(r["estimate"], 0)
            self.assertEqual(len(rows["protection"]), 3)
