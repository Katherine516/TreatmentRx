"""Checks for the draft four-decision world.

Exact values must agree with an independent forward propagation and with sampled
patients; the null world must leave nothing to personalize; more information can
never lower the best value; and no same-information policy receives the traits.
"""
from __future__ import annotations

import math
import statistics
import unittest

from patient_agents import persona as personas, sequential as sq

SEED = 17


def value(world, policy):
    return sq.evaluate(world, policy)["b24"]


class SequentialWorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = sq.World("S1")
        cls.best = sq.optimal_policy(cls.world)

    def test_exact_values_match_the_forward_reference(self):
        for policy in (sq.SIMPLE, self.best):
            with self.subTest(policy=policy.name):
                self.assertLess(abs(sq.forward_value(self.world, policy) - value(self.world, policy)), 1e-12)

    def test_randomized_value_is_the_mean_of_the_fixed_sequences(self):
        fixed = [value(self.world, p) for p in sq.fixed_sequences()]
        self.assertAlmostEqual(value(self.world, sq.RANDOMIZED), statistics.mean(fixed), places=12)

    def test_sampled_patients_agree_with_exact_values(self):
        n = 2000
        y = [sq.simulate_patient(self.world, sq.SIMPLE, SEED, i).b24 for i in range(n)]
        se = statistics.stdev(y)/math.sqrt(n)
        self.assertLess(abs(statistics.mean(y) - value(self.world, sq.SIMPLE)), 4*se)

    def test_null_world_leaves_nothing_to_personalize(self):
        world = sq.World("S0")
        best = sq.optimal_policy(world)
        self.assertEqual(set(best.table.values()), {"standard"})
        self.assertAlmostEqual(value(world, best), value(world, sq.REFERENCE), places=12)

    def test_more_information_never_lowers_the_best_value(self):
        blind = sq.World("S1", conceal=tuple(personas.ATTRIBUTES))
        values = [value(blind, sq.optimal_policy(blind)), value(sq.World("S4"), sq.optimal_policy(sq.World("S4"))),
                  value(self.world, self.best), value(self.world, sq.optimal_policy(self.world, privileged=True))]
        for less, more in zip(values, values[1:]):
            self.assertLessEqual(less, more + 1e-12)
        for policy in sq.fixed_sequences() + (sq.SIMPLE,):
            self.assertLessEqual(value(self.world, policy), values[2] + 1e-12)

    def test_same_information_policies_never_see_the_traits(self):
        seen = []

        class Spy(sq.SimpleRule):
            def act(self, inf):
                seen.append(inf)
                return super().act(inf)

        sq.evaluate(sq.World("S4"), Spy())
        self.assertTrue(seen)
        self.assertTrue(all(inf["truth"] is None and "fitness" not in dict(inf["persona"]) for inf in seen))

    def test_patients_meet_the_same_luck_under_every_policy(self):
        a = [sq.simulate_patient(self.world, sq.REFERENCE, SEED, i) for i in range(50)]
        b = [sq.simulate_patient(self.world, sq.SIMPLE, SEED, i) for i in range(50)]
        self.assertEqual([(t.persona, t.traits, t.states[0]) for t in a], [(t.persona, t.traits, t.states[0]) for t in b])
        self.assertTrue(all(t.propensities == (1.,)*sq.DECISIONS for t in a))


if __name__ == "__main__":
    unittest.main()
