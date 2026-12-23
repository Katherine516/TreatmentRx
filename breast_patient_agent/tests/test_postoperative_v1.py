import json
import unittest
import numpy as np
from postoperative import simulate as k


class Historical(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads(k.CONFIG.read_text())

    def test_endpoints(self):
        for p in (0.666, 0.821, 0.807, 0.907):
            for shape in (0.7, 1.0, 1.4):
                x = k.survival(p, shape, [0, 6, 36, 84])
                self.assertEqual(x[0], 1.0)
                self.assertAlmostEqual(x[2], p)
                self.assertTrue((np.diff(x) < 0).all())

    def test_no_feedback_from_followup(self):
        rows = list(k.simulate(self.cfg))
        self.assertEqual(len(rows), 60)
        self.cfg["reported_all_hr_comparison_only"]["T-DM1"]["84"] = 0.1
        self.assertEqual(rows, list(k.simulate(self.cfg)))
        mix = list(k.compare(self.cfg, rows))
        self.assertEqual(len(mix), 12)
        self.assertAlmostEqual(mix[0]["weighted_idfs"], 0.7684764468)

    def test_invalid(self):
        self.cfg["clinical_use"] = True
        with self.assertRaises(ValueError):
            k.check(self.cfg)
        with self.assertRaises(ValueError):
            k.survival(1, 1, 6)
        with self.assertRaises(ValueError):
            k.survival(0.8, 0, 6)
