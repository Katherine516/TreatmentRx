from __future__ import annotations

import unittest
import numpy as np

from e4.simulation import simulate as logs
from e5.experiment import SEED, BLOCKS
from e5.patient import Population, simulate
from e5.policy import Planner, SERVICES, quotas
from e5b.experiment import SEED as NEW
from e5b.forecast import backward, continuation, transitions, expected
from e5b.queue import Queue, allocate, reserve


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train = logs(Population(815, 1000), "S3").view
        cls.planner = Planner(cls.train)
        cls.kernel = transitions(cls.train, cls.planner.model)
        cls.rates = continuation(cls.train, 1.0)

    def test_disjoint_seeds(self):
        self.assertGreater(NEW, SEED + 1000 * (BLOCKS - 1) + 1)

    def test_training_fractions(self):
        for t, k in enumerate(quotas(1000, 1.0), 1):
            x = self.train
            bins = np.where(
                x.missing[t], 5, np.searchsorted([0, 7, 30, 90, 180], x.ages[t])
            )
            self.assertAlmostEqual(self.rates[t, bins[x.reports[t] < 2]].sum(), k)
            self.assertEqual(self.rates[t, 0], 0.0)

    def test_perfect_future_agrees_with_e5(self):
        full = np.ones_like(self.rates)
        q = backward(self.kernel, full, SERVICES["instant"])
        np.testing.assert_allclose(self.kernel.sum(axis=(-2, -1)), 1)
        np.testing.assert_allclose(q[:, 0, ..., 0], self.planner.q)
        np.testing.assert_allclose(q[:, 1], q[:, 0])
        self.assertTrue(((q[..., 1] >= 0) & (q[..., 1] <= 1)).all())

    def test_reassessment_affects_earlier_visits_only(self):
        q = backward(self.kernel, self.rates, SERVICES["base"])
        other = backward(self.kernel, self.rates * 0, SERVICES["base"])
        np.testing.assert_allclose(q[-1], other[-1])
        np.testing.assert_allclose(q[-1, 1, ..., 0], self.planner.q[-1])
        self.assertGreater(np.max(abs(q[1] - other[1])), 1e-5)

    def test_wait_penalty_and_direction(self):
        service = SERVICES["base"]
        q = np.zeros((2, 2, 4, 2, 2))
        q[..., 0] = 1.0
        d = np.arange(2)
        got = expected(q, 1, d, d, d, d > 0, service)
        np.testing.assert_allclose(got[:, 0], 1 - service.cost - service.risk * d)
        np.testing.assert_allclose(got[:, 1], service.risk * d)

    def test_control_paths(self):
        pop = Population(816, 1000)
        counts = quotas(1000, 1.0)
        service = SERVICES["base"]
        for arm in "CDG":
            queue = Queue(self.planner, None, arm, pop.tie, counts, 1)
            old = simulate(pop, self.planner, arm, service, counts)
            new = simulate(pop, queue, "G", service, counts)
            np.testing.assert_array_equal(old.states, new.states)
            for a, b in zip(old.events, new.events):
                np.testing.assert_array_equal(a["request"], b["request"])


class AllocationTests(unittest.TestCase):
    def test_swap_and_reserve(self):
        args = (
            np.ones(6, bool),
            np.arange(6.0),
            np.arange(6.0, 0, -1),
            np.arange(6.0),
            4,
            np.arange(6) < 4,
        )
        r, _ = reserve(*args, False)
        p, audit = reserve(*args, True)
        np.testing.assert_array_equal(np.flatnonzero(r), [0, 1, 4, 5])
        np.testing.assert_array_equal(p, args[-1])
        self.assertEqual(audit["swaps"], 2)

    def test_discrete_ties_and_negative_predictions(self):
        rng = np.random.default_rng(773)
        for k in range(31):
            net, gain = rng.integers(-4, 3, (2, 30)).astype(float)
            oldest = np.arange(30) < k
            p, diag = reserve(
                np.ones(30, bool), net, gain, rng.random(30), k, oldest, True
            )
            self.assertEqual(p.sum(), k)
            self.assertGreaterEqual(diag["predicted_gain"], diag["target_gain"])

    def test_deadline_invariance(self):
        rng = np.random.default_rng(919)
        priority, net, gain, tie = rng.random((4, 100))
        args = ("P", np.ones(100, bool), tie, 21, 2, priority, (net, gain))
        before, records = allocate(*args)
        priority[50:] = 999.0
        net[50:] *= -1.0
        gain[50:] *= -1.0
        after, changed = allocate(*args)
        np.testing.assert_array_equal(before[:50], after[:50])
        self.assertEqual(records[0], changed[0])
        self.assertEqual(before[:50].sum(), 11)

    def test_no_borrowing(self):
        with self.assertRaises(ValueError):
            allocate("D", np.arange(10) >= 5, np.arange(10), 2, 2, np.arange(10))
