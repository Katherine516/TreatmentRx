import unittest
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np

from e5e.policy import allocate
from e5h.policy import protected
from e5h.continuation import diagnose


class GuardTests(unittest.TestCase):
    def test_forecasts(self):
        rng = np.random.default_rng(910)
        for _ in range(10):
            args = (
                np.ones(36, bool),
                rng.random(36),
                12,
                rng.random(36),
                rng.normal(size=(36, 4)),
                np.arange(36) % 2,
            )
            t, base = allocate("T", *args)
            pick, audit = protected(*args)
            self.assertEqual(pick.sum(), 12)
            for r, g in zip(audit["cells"], base["cells"]):
                self.assertEqual(r["assigned"], g["assigned"])
                self.assertGreaterEqual(r["prevention"] + 1e-10, g["prevention"])
                self.assertGreaterEqual(r["net"] + 1e-10, g["net"])
                if not r["protection"]["improved"]:
                    ids = args[-1] == r["cell"]
                    np.testing.assert_array_equal(pick[ids], t[ids])

    def test_invalid_replacement(self):
        args = (
            np.ones(3, bool),
            np.arange(3),
            1,
            np.array([3, 2, 1]),
            np.array([[0, 0, 0, 0], [1, 1, 1, 1], [2, 1, 1, -1]], float),
            np.zeros(3, int),
        )
        with patch(
            "e5h.policy.solve",
            return_value=(np.array([False, False, True]), dict(gain=2)),
        ):
            with self.assertRaises(ArithmeticError):
                protected(*args)
        pick, audit = protected(*args)
        np.testing.assert_array_equal(pick, [False, True, False])
        self.assertFalse(audit["cells"][0]["protection"]["improved"])

    def test_missing_separate_from_old(self):
        event = dict(
            request=np.array([True, False]),
            age=np.array([180, 180]),
            missing=np.array([True, False]),
            eligible=np.ones(2, bool),
        )
        path = SimpleNamespace(events=[event] * 4, states=np.ones((5, 2)))
        pop = SimpleNamespace(tie=None)
        rates = np.zeros((4, 6))
        rates[3, -2:] = [0.25, 0.75]
        with (
            patch("e5h.continuation.simulate", return_value=path),
            patch("e5h.continuation.summarize", return_value={}),
        ):
            rows = diagnose(pop, None, None, rates, None, (1, 1, 1), 1, path)[
                "allocation"
            ]
        self.assertEqual(
            {r["missing"]: r["expected"] for r in rows if r["eligible"]},
            {False: 0.25, True: 0.75},
        )
