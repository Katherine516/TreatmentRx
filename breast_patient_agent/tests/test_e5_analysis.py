"""Study E5 audit mutation tests. No study files used."""

from __future__ import annotations

import copy
import importlib.util
import unittest
from unittest.mock import patch


EXTRAS = all(importlib.util.find_spec(k) for k in ("numpy", "scipy", "sklearn"))
if EXTRAS:
    from e5 import experiment
    from e5_analysis import report


@unittest.skipUnless(EXTRAS, "Needs terminal-research")
class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row = experiment.block(777, 500, 1000)

    def check(self, row):
        with patch.object(report, "TRAIN", 500), patch.object(report, "TEST", 1000):
            report.check_block(row, 777)

    def test_valid(self):
        self.check(self.row)
        tables = report.aggregate([self.row] * 2)
        self.assertEqual(len(tables["policies"]), 55)
        self.assertEqual(len(tables["visits"]), 55 * 4)
        self.assertEqual(len(tables["subgroups"]), 55 * 10)

    def test_wrong_split(self):
        row = copy.deepcopy(self.row)
        row["assessment_seed"] = row["training_seed"]
        with self.assertRaisesRegex(ValueError, "Seed split"):
            self.check(row)

    def test_rejects_unbalanced_appointments(self):
        row = copy.deepcopy(self.row)
        row["scenarios"]["base"]["G-1.0"]["visits"][1]["complete"] += 1
        with self.assertRaisesRegex(ValueError, "Flow"):
            self.check(row)

    def test_masked_burden(self):
        row = copy.deepcopy(self.row)
        row["scenarios"]["slow"]["G-stop"]["net"] += 0.005
        with self.assertRaisesRegex(ValueError, "Cost"):
            self.check(row)
