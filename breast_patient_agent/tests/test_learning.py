"""Checks for learning from data: clinician datasets, the backward Q learner, and
the exact valuation of both.

The datasets must keep only observed fields with correct propensities, a logging
clinician must be valued exactly as its samples average, and the learner must
recover known coefficients and improve on the fixed reference where the world
rewards personalization.
"""
from __future__ import annotations

from dataclasses import fields
import math
import statistics
import unittest

from patient_agents import datasets, engine, learners, policies
from patient_agents.exports import LATENT_FIELDS
from patient_agents.world import World

SEED = 13


def value(world, policy):
    return engine.evaluate(world, policy)["all"]["r24"]


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = {c: datasets.generate("W1", c, 400, SEED) for c in datasets.CLINICIANS}

    def test_records_hold_no_latent_field(self):
        names = {f.name for f in fields(datasets.Record)}
        self.assertFalse(names & set(LATENT_FIELDS))
        for r in self.records["standard_of_care"]:
            self.assertNotIn("reporting", dict(r.persona))

    def test_logged_propensities_are_the_clinicians_own_and_respect_positivity(self):
        for clinician, records in self.records.items():
            policy = datasets.CLINICIANS[clinician]
            for r in records:
                first = engine.info1(r.persona, r.obs1)
                for stage, info, action, p, eligible in (
                        (1, first, r.a1, r.p1, r.eligible1),
                        (2, engine.info2(first, r.a1, r.obs2), r.a2, r.p2, r.eligible2)):
                    if not eligible:
                        self.assertEqual(p, 1.)
                        continue
                    self.assertAlmostEqual(p, policy.probabilities(stage, info)[action])
                    self.assertTrue(datasets.FLOOR <= p <= 1 - datasets.FLOOR)

    def test_clinicians_share_each_patients_pre_decision_course(self):
        # Common random numbers: the clinician changes only what follows its choices.
        a, b = self.records["randomized"], self.records["standard_of_care"]
        self.assertEqual([(r.persona, r.obs1) for r in a], [(r.persona, r.obs1) for r in b])

    def test_standard_of_care_is_confounded_by_what_it_records(self):
        records = self.records["standard_of_care"]
        severe = [r.a1 == "lower" for r in records if r.eligible1 and r.obs1[1] == "severe"]
        none = [r.a1 == "lower" for r in records if r.eligible1 and r.obs1[1] == "none"]
        self.assertGreater(statistics.mean(severe), statistics.mean(none) + .3)


class ExactClinicianValueTests(unittest.TestCase):
    def test_randomized_value_is_the_average_of_the_four_fixed_policies(self):
        world = World("W1")
        fixed = [policies.FixedPolicy("f", a1, a2) for a1 in ("continue", "lower") for a2 in ("standard", "escalated")]
        self.assertAlmostEqual(value(world, datasets.RANDOMIZED), statistics.mean(value(world, p) for p in fixed),
                               places=12)

    def test_sampled_standard_of_care_agrees_with_its_exact_value(self):
        world = World("W2")
        records = datasets.generate(world, "standard_of_care", 1500, SEED)
        y = [r.r24 for r in records]
        se = statistics.stdev(y)/math.sqrt(len(y))
        self.assertLess(abs(statistics.mean(y) - value(world, datasets.STANDARD_OF_CARE)), 3*se)


class LearnerTests(unittest.TestCase):
    def test_ridge_recovers_known_coefficients_with_a_small_penalty(self):
        import random
        rng = random.Random(3)
        truth = [.4, .2, -.3, .1, .25, -.15]
        rows, y = [], []
        for _ in range(2000):
            base = [1., float(rng.random() < .5), float(rng.random() < .3)]
            x = learners.design(base, rng.random() < .5)
            rows.append(x)
            y.append(sum(b*v for b, v in zip(truth, x)) + rng.gauss(0, .05))
        beta = learners.ridge_solve(*learners.moments(rows, y), 1e-6)
        for b, t in zip(beta, truth):
            self.assertAlmostEqual(b, t, delta=.03)  # about 4 standard errors for the rarest interaction

    def test_learned_policy_needs_no_hidden_truth(self):
        policy = learners.q_learning(datasets.generate("W4", "randomized", 300, SEED))
        self.assertFalse(policy.privileged)
        for r in datasets.generate("W4", "randomized", 50, SEED + 1):
            self.assertNotIn("fitness", dict(r.persona))
            first = engine.info1(r.persona, r.obs1)
            self.assertIn(policy.first(first), ("continue", "lower"))
            self.assertIn(policy.second(engine.info2(first, r.a1, r.obs2)), ("standard", "escalated"))

    def test_learning_from_randomized_data_beats_the_reference_where_personalization_pays(self):
        world = World("W1")
        learned = value(world, learners.q_learning(datasets.generate(world, "randomized", 2000, SEED)))
        best = value(world, engine.optimal_policy(world))
        self.assertGreater(learned, value(world, policies.REFERENCE) + .02)
        self.assertLessEqual(learned, best + 1e-12)


if __name__ == "__main__":
    unittest.main()
