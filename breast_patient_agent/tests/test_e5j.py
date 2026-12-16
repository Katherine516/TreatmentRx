import unittest
import numpy as np
from e5j.policy import partial
from e5j.replay import gate, SERVICES


class PartialTest(unittest.TestCase):
    def run_case(self, alpha, protect=1.0):
        x = np.array(
            [[0, 0, 0, 0], [4, 1, 1, 1], [3, 2, 0, protect], [2, 3, 1, 0]], float
        )
        d, h, _, k = np.eye(4, dtype=bool)
        return partial(x, d, h, k, np.arange(4), 0.25, alpha)

    def test_midpoint(self):
        pick, r = self.run_case(0.5)
        self.assertEqual(list(np.flatnonzero(pick)), [2])
        self.assertEqual(
            (r["target"], r["guard"], r["outcome"]), (2.0, 1.0, "feasible")
        )

    def test_fallback_preserves_h(self):
        pick, r = self.run_case(0.5, 0.0)
        self.assertEqual(list(np.flatnonzero(pick)), [1])
        self.assertEqual((r["outcome"], r["swaps"]), ("lp_blocked", 0))
        self.assertLess(r["reduction"], r["target"])

    def test_zero_and_invalid(self):
        self.assertEqual(self.run_case(0.0)[1]["outcome"], "retained")
        with self.assertRaises(ValueError):
            self.run_case(1.5)

    def test_gate(self):
        data = {key: dict(changed_blocks=10, share=0.10) for key in SERVICES}
        self.assertTrue(gate(data))
        data["rolling"]["share"] = 0.099
        self.assertFalse(gate(data))
        data["rolling"].update(share=0.9, changed_blocks=9)
        self.assertFalse(gate(data))
