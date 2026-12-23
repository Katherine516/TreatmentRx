"""The diagnosis must use the study's own score before it changes anything about it."""
from __future__ import annotations

import importlib.util
import unittest

OPTIONAL = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))


@unittest.skipUnless(OPTIONAL, "needs the terminal-research extra")
class ScoringTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from treatmentrx.estimation import terminal_confounding as tc
        from treatmentrx.simulation.terminal_confounding import generate
        from treatmentrx.simulation.terminal_revision import target_for
        self.np, self.tc, self.target = np, tc, target_for("nonlinear")
        draw = generate(400, 5, self.target, "moderate")
        self.train, self.held = draw.records[:300], draw.records[300:]
        rng = np.random.default_rng(1)
        self.actions = [[rng.integers(0, 2, (n, 3)) for _ in range(4)] for n in (300, 100)]
        self.p = np.asarray(draw.probability)[300:]
        taken = np.asarray([p.actions for p in self.held])
        self.received = np.where(taken == 1, self.p, 1 - self.p)

    def parts(self):
        from treatmentrx.feedback.terminal_confounding_diagnosis import components
        return components(self.train, self.held, self.target, *self.actions)

    def test_unchanged_weights_reproduce_the_study_score(self):
        from treatmentrx.feedback.terminal_confounding_diagnosis import score
        expected, path = self.tc.score_actions(self.train, self.held, self.target, *self.actions, self.p)
        got, largest = score(*self.parts(), self.received)
        self.np.testing.assert_allclose(got, expected.mean(axis=0), atol=1e-10)
        self.assertGreaterEqual(largest, path.max() - 1e-9)

    def test_self_normalizing_caps_one_patients_influence(self):
        from treatmentrx.feedback.terminal_confounding_diagnosis import score
        value, residual, match = self.parts()
        match[:, 0], residual[3, 0] = 1., 5.
        extreme = self.received.copy()
        extreme[0] = .05
        plain = score(value, residual, match, extreme)[0] - score(value, residual, match, self.received)[0]
        stable = (score(value, residual, match, extreme, True)[0]
                  - score(value, residual, match, self.received, True)[0])
        self.assertGreater(abs(plain).min(), 100.)
        self.assertLess(abs(stable).max(), 40.)


if __name__ == "__main__":
    unittest.main()
