"""The exact screen must agree with the two independent evaluators it generalizes."""
from __future__ import annotations

import csv
from pathlib import Path
import unittest

import numpy as np

from patient_agents import sequential as seq
from worldscreen import screen, world as w

S1, S3 = w.World(), w.World(delay=1)
REFERENCE = Path(__file__).resolve().parents[1] / "docs" / "followup" / "worlds.csv"


def total(world, choose):
    return w.solve(world, w.profiles(world)[1], choose).sum(axis=0)


class Full:
    """Full execution, to compare with `sequential.evaluate`, which has no clinician."""
    def __enter__(self):
        self.old, w.ACCEPTANCE = w.ACCEPTANCE, 1.

    def __exit__(self, *_):
        w.ACCEPTANCE = self.old


class ExactValues(unittest.TestCase):
    def test_transitions_are_probabilities_and_reduce_to_s1(self):
        for world in w.grid():
            t = w.transitions(world)
            self.assertGreaterEqual(t.min(), 0.)
            np.testing.assert_allclose(t.sum(axis=-1), 1., atol=1e-12)
        t = w.transitions(S1)
        for j, trait in enumerate(w.TRAIT_CELLS):
            for i, state in enumerate(w.STATES):
                for a, action in enumerate(seq.ACTIONS):
                    expected = dict(seq.transition("S1", trait, state, action))
                    np.testing.assert_allclose(t[j, i, a], [expected.get(s, 0.) for s in w.STATES], atol=1e-12)

    def test_s1_matches_the_recursive_evaluator(self):
        world = seq.World("S1")
        with Full():
            optimum = total(S1, w.best)
            simple = total(S1, w.if_active_unless_fell)
        expected = seq.evaluate(world, seq.optimal_policy(world))
        self.assertAlmostEqual(optimum[0], expected["b24"], places=10)
        self.assertAlmostEqual(optimum[2], expected["function"], places=10)
        self.assertAlmostEqual(simple[0], seq.evaluate(world, seq.SIMPLE)["b24"], places=10)

    def test_both_reporting_delays_match_the_earlier_screen(self):
        with REFERENCE.open() as handle:
            rows = {(r["world"], r["arm"]): r for r in csv.DictReader(handle)}
        for name, world in (("S1", S1), ("S3", S3)):
            for arm, rule in (("usual", w.usual_care), ("simple", w.if_active)):
                want = rows[name, arm]
                np.testing.assert_allclose(total(world, rule), [float(want["value"]), float(want["advanced"]),
                                                                float(want["function"])/3], atol=1e-9)

    def test_probability_is_conserved_in_every_world(self):
        for world in w.grid()[::7]:
            _, weight = w.profiles(world)
            self.assertAlmostEqual(weight[:, :, :].sum(), 1., places=12)
            for level in w.tree(world):
                self.assertTrue((level.alpha >= 0).all())
                self.assertFalse(level.alpha[level.disease != 2][:, :, 2].any())

    def test_more_information_never_hurts(self):
        for world in (S1, S3, w.World(.9, "wide", "strong", "no_benefit", "high", 1)):
            rules = w.simple_rules(world)
            values = [rules["if_active"][0], rules["no_question"][0], rules["best"]["value"][0], total(world, w.best)[0]]
            self.assertEqual(values, sorted(values))

    def test_the_winning_simple_rule_replays_to_its_value(self):
        for world in (S1, w.World(.9, "wide", "strong", "no_benefit", "high", 1)):
            rows, _ = w.profiles(world)
            rules = w.simple_rules(world)
            np.testing.assert_allclose(total(world, w.simple_policy(world, rows)), rules["best"]["value"], atol=1e-12)
            np.testing.assert_allclose(total(world, w.if_active_unless_fell), rules["unless_fell"], atol=1e-12)

    def test_a_visible_marker_is_worth_nothing_at_even_odds(self):
        rows, weight = w.profiles(S1)
        np.testing.assert_allclose(weight[rows[:, -1] == 0].sum(axis=0), weight[rows[:, -1] == 1].sum(axis=0), atol=1e-15)


class Selection(unittest.TestCase):
    def test_rule_needs_gain_and_neither_endpoint_worse(self):
        ok = dict(b24=.02, advanced=.005, function=-.01)
        self.assertTrue(screen.qualifies(ok))
        for change in (dict(b24=.0199), dict(advanced=.0051), dict(function=-.0101)):
            self.assertFalse(screen.qualifies(dict(ok, **change)))

    def test_selection_is_median_and_largest_per_delay(self):
        rows = [dict(name=f"{d}{g}", qualifies=g > 1, factors=dict(delay=d), gain=dict(b24=g)) for d in (0, 1) for g in range(5)]
        self.assertEqual(screen.select(rows), ["03", "04", "13", "14"])
        self.assertEqual(screen.select([r for r in rows if r["name"] in ("02", "11")]), ["02"])


if __name__ == "__main__":
    unittest.main()
