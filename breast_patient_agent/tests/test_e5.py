"""Focused synthetic checks. Neither E4 nor E5 study records are needed."""

from __future__ import annotations

import importlib.util
import unittest

EXTRAS = all(importlib.util.find_spec(k) for k in ("numpy", "scipy", "sklearn"))
if EXTRAS:
    import numpy as np
    from e4 import simulation
    from e4.belief import probability
    from e5 import patient, policy, experiment


@unittest.skipUnless(EXTRAS, "Needs terminal-research")
class Reassessment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pop = patient.Population(558313, 2000)
        cls.logs = simulation.simulate(simulation.Draws(558312, 500), "S3")
        cls.planner = policy.Planner(cls.logs.view)
        cls.service = policy.SERVICES["base"]

    def test_original_endpoints(self):
        for arm, delay in (("A", None), ("B", 0)):
            r = patient.simulate(
                self.pop, self.planner, arm, policy.SERVICES["instant"]
            )
            e4 = simulation.simulate(self.pop, "S3", simulation.simple, delay=delay)
            np.testing.assert_array_equal(r.states, e4.states)
            for t, e in enumerate(r.events):
                np.testing.assert_array_equal(
                    e["intensified"], e4.events[t]["received"]
                )
                np.testing.assert_array_equal(e["accepted"], e4.events[t]["accepted"])
                self.assertFalse((e["request"] & ~e["eligible"]).any())

    def test_no_stale_reports(self):
        pop = patient.Population(85245, 400)
        pop.delay.fill(0)
        pop.missing.fill(False)
        r = patient.simulate(pop, self.planner, "B", self.service)
        self.assertEqual(experiment.request_counts(r), (0, 0, 0))
        np.testing.assert_array_equal(
            r.states, simulation.simulate(pop, "S1", simulation.simple).states
        )

    def test_depleted_capacity_and_tie_breaks(self):
        eligible = np.array([True, False, True, True])
        score = np.array([0.0, 3.0, 2.0, 0.0])
        tie = np.array([0.8, 0.2, 0.35, 0.1])
        np.testing.assert_array_equal(
            policy.select(eligible, score, tie, 2), [False, False, True, True]
        )
        np.testing.assert_array_equal(
            policy.select(eligible, score, tie, 2, True), [False, False, True, False]
        )
        with self.assertRaises(ValueError):
            policy.select(eligible, score, tie, 4)
        self.assertEqual(policy.quotas(10000, 1.0), (3334, 3333, 3333))

    def test_realized_attempts_match_by_visit(self):
        limit = policy.quotas(2000, 1.0)
        for k in policy.RANKINGS:
            r = patient.simulate(self.pop, self.planner, k, self.service, limit)
            self.assertEqual(experiment.request_counts(r), limit)
        stop = patient.simulate(self.pop, self.planner, "G", self.service, limit, True)
        control = patient.simulate(
            self.pop, self.planner, "C", self.service, experiment.request_counts(stop)
        )
        self.assertEqual(
            experiment.request_counts(control), experiment.request_counts(stop)
        )

    def test_failed_attempt_costs_time_without_new_information(self):
        fail = policy.Service(7, 0.0, 1.0, 0.0)
        r = patient.simulate(self.pop, self.planner, "B", fail)
        for e in r.events:
            np.testing.assert_array_equal(e["request"], e["failed"])
            np.testing.assert_array_equal(e["wait"], 7 * e["request"])
            self.assertFalse(e["order_change"].any())
        zero = patient.simulate(
            self.pop, self.planner, "B", policy.Service(0, 0.0, 1.0, 0.0)
        )
        np.testing.assert_array_equal(
            zero.states, simulation.simulate(self.pop, "S3", simulation.simple).states
        )

    def test_progression_preempts_result(self):
        r = patient.simulate(
            self.pop, self.planner, "B", policy.Service(1, 1.0, 1.0, 1.0)
        )
        count = 0
        for t, e in enumerate(r.events):
            m = e["during_wait"]
            count += int(m.sum())
            self.assertFalse(e["complete"][m].any())
            self.assertFalse(e["offer"][m].any())
            self.assertFalse(e["intensified"][m].any())
            self.assertTrue((r.states[t + 1][m] // 4 == 2).all())
        self.assertGreater(count, 0)

    def test_error_flow(self):
        r = patient.simulate(
            self.pop, self.planner, "B", policy.Service(0, 1.0, 0.0, 0.0)
        )
        for e in r.events:
            np.testing.assert_array_equal(e["request"], e["incorrect"])
            np.testing.assert_array_equal(e["request"], e["complete"])

    def test_belief_equals_e4_without_wait(self):
        v = self.logs.view
        for t in (1, 2, 3):
            np.testing.assert_allclose(
                self.planner.active(v, t, np.zeros(500)),
                probability(v, t, self.planner.model),
            )

    def test_online_boundary(self):
        planner = self.planner

        class Check:
            def scores(self, arm, view, t, wait, service):
                assert len(view.reconciled) == len(view.received) == t
                assert not hasattr(view, "truth") and not hasattr(view, "trait")
                assert (view.issued[t] <= t * 180).all() and (
                    view.assessed[t] <= view.issued[t]
                ).all()
                return planner.scores(arm, view, t, wait, service)

        a = patient.simulate(self.pop, Check(), "G", self.service, (300, 300, 300))
        self.assertEqual(experiment.request_counts(a), (300, 300, 300))

    def test_no_use_of_future_reassessment_results(self):
        p = patient.Population(478211, 500)
        before = patient.simulate(p, self.planner, "G", self.service, (150, 150, 150))
        p.complete[1].fill(1.0)
        p.correct[1].fill(1.0)
        p.hazard[1].fill(0.0)
        after = patient.simulate(p, self.planner, "G", self.service, (150, 150, 150))
        np.testing.assert_array_equal(
            before.events[1]["request"], after.events[1]["request"]
        )

    def test_reassessing_when_impossible_has_no_positive_value(self):
        scores = self.planner.scores(
            "G", self.logs.view, 1, np.zeros(500), policy.Service(0, 0.0, 1.0, 0.0)
        )
        self.assertTrue((scores < 0).all())
        self.assertTrue(np.all((self.planner.q >= 0) & (self.planner.q <= 1)))

    def test_identity_and_workload(self):
        d = experiment.block(333, 500, 1000)
        self.assertEqual(sum(map(len, d["scenarios"].values())), 55)
        for name, arms in d["scenarios"].items():
            for arm, r in arms.items():
                self.assertAlmostEqual(r["gain"], r["value"] - arms["A"]["value"])
                self.assertAlmostEqual(
                    r["request"], r["complete"] + r["failed"] + r["during_wait"]
                )
                self.assertAlmostEqual(
                    r["wait"], policy.SERVICES[name].days * r["request"]
                )
                self.assertLessEqual(r["net"], r["value"])
                self.assertEqual(len(r["groups"]), 10)
                self.assertAlmostEqual(sum(r["class_gain_sum"]) / 1000, r["gain"])
                if arm in ("A", "B"):
                    continue
                self.assertEqual(
                    [v["request"] for v in r["visits"]],
                    [v["request"] for v in arms["C" + arm[1:]]["visits"]],
                )
