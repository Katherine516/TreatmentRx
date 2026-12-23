from copy import deepcopy
from unittest.mock import patch
import unittest
from e5f.experiment import block as prior, SEED as PREVIOUS
from e5g.experiment import SCENARIOS, SEED, block
from e5g_analysis.audit import check
from e5g_analysis.report import aggregate, diagnostics, TIMING


class PairedChecks(unittest.TestCase):
    def test_matched_controls_and_checks(self):
        i = 117
        with patch.dict(SCENARIOS, {"base": SCENARIOS["base"]}, clear=True):
            row = block(i)
            check(row, i)
            old = prior(i + (SEED - PREVIOUS) // 1000)
            for arm in ("D", "K", "T", "R", "F"):
                for key, v in old["scenarios"]["base"][arm].items():
                    self.assertEqual(row["scenarios"]["base"][arm][key], v)
            data = diagnostics([row], [])
            self.assertEqual(len(data["searches"]), 24)
            for key, v in (("alpha", 0.2), ("gain", -1), ("progression", -1)):
                bad = deepcopy(row)
                bad["scenarios"]["base"]["P"]["queues"][0][0]["cells"][0]["joint"][
                    key
                ] = v
                with self.assertRaises(ValueError):
                    check(bad, i)
            bad = deepcopy(row)
            bad["scenarios"]["base"]["L"]["first_12"] += 0.1
            with self.assertRaises(ValueError):
                check(bad, i)
            tables = aggregate([row] * 20)
            for item in tables["timing"]:
                if item["metric"] == "first_12" and item["effect"] != "month6":
                    self.assertAlmostEqual(item["estimate"], 0)

    def test_factorial(self):
        vals = dict(T=10, E=12, L=15, F=20)
        estimates = {
            key: sum(vals[a] * w for a, w in weights.items())
            for key, weights in TIMING.items()
        }
        self.assertEqual(estimates, dict(month6=3.5, month12=6.5, interaction=3))
