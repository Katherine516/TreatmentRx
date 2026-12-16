from types import SimpleNamespace
import unittest
import numpy as np
from e5i.progression import progression, pair
from e5i.policy import EDGES, SCHEDULES


class TimingTests(unittest.TestCase):
    def test_design(self):
        self.assertEqual(len(SCHEDULES), 8)
        self.assertEqual(len(set(EDGES)), 12)
        for t, a, b in EDGES:
            self.assertEqual(a[t - 1], "K")
            self.assertEqual(b[t - 1], "H")
            self.assertEqual([i + 1 for i in range(3) if a[i] != b[i]], [t])

    def path(self):
        states = np.full((5, 4), 2)
        states[2:, :3] = 10
        states[-1, 3] = 10
        events = [
            {
                k: np.zeros(4, bool)
                for k in (
                    "during_wait",
                    "request",
                    "eligible",
                    "intensified",
                    "order_change",
                )
            }
            for _ in range(4)
        ]
        e = events[1]
        e["request"][:2] = True
        e["order_change"][:2] = True
        e["during_wait"][0] = True
        e["intensified"][1] = True
        return SimpleNamespace(states=states, events=events)

    def test_wait_partition(self):
        path = self.path()
        v = progression(path)
        self.assertEqual(v["onset_12"], 0.75)
        for k in ("after_change", "wait_event", "other_event", "after_switch"):
            self.assertEqual(v[k + "_12"], 0.25)
        self.assertEqual(v["onset_24"], 0.25)
        path.states[-1, 0] = 2
        with self.assertRaises(ValueError):
            progression(path)

    def test_prior_is_before_switch(self):
        path = self.path()
        self.assertEqual(pair(2, path, path)["strata"]["prior"]["n"], 2)
        other = self.path()
        other.events[1]["request"][0] = False
        with self.assertRaises(AssertionError):
            pair(2, path, other)
