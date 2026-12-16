"""The learner test: cohorts match the exact model, policies see only records, values are exact."""
from __future__ import annotations

import unittest

import numpy as np

from worldscreen import learners as l, study, world as w

HARD = w.World(.9, "wide", "strong", "no_benefit", "high", 1)


class Learners(unittest.TestCase):
    def test_sampled_usual_care_matches_its_exact_value(self):
        for world in (w.World(), HARD):
            cohort = l.simulate(world, l.seed("fixture", world, 1), 60000)
            exact = w.solve(world, w.profiles(world)[1], w.usual_care).sum(axis=0)
            error = (cohort.final.mean(axis=0) - exact)/(cohort.final.std(axis=0)/np.sqrt(60000))
            self.assertLess(abs(error).max(), 4., error)

    def test_sampled_histories_are_histories_of_the_tree(self):
        cohort = l.simulate(HARD, 5, 4000)
        for visit, level in enumerate(w.tree(HARD)):
            seen = {tuple(r) for r in cohort.x[visit][cohort.p[visit] > 0][:, :l.CURRENT].round(9)}
            possible = {tuple(r) for r in level.features()[level.choice].round(9)}
            self.assertLessEqual(seen, possible)

    def test_a_known_rule_gets_its_exact_value_through_the_learner_path(self):
        arms = l.value_arms(HARD, lambda rows, t: rows[:, :1] - .5, names=("if_active",))
        np.testing.assert_allclose(list(arms["if_active"].values()), w.simple_rules(HARD)["if_active"], atol=1e-12)

    def test_seeds_are_distinct_and_separate_by_phase(self):
        seeds = [l.seed(p, world, r) for p in ("fixture", "pilot", "confirm") for world in (w.World(), HARD) for r in range(300)]
        self.assertEqual(len(set(seeds)), len(seeds))

    def test_fit_is_deterministic_and_ignores_the_noise_free_outcome(self):
        cohort = l.simulate(HARD, 11, 300)
        first, audit = l.fit(cohort, 3)
        cohort.final[:] = np.nan
        second, again = l.fit(cohort, 3)
        rows = cohort.x[2][:50]
        np.testing.assert_array_equal(first(rows, 2), second(rows, 2))
        self.assertEqual(audit, again)
        self.assertEqual(first(rows, 2).shape[1], len(l.ARMS))
        single = l.ARMS.index(audit["chosen_single"])
        np.testing.assert_allclose(first(rows, 2)[:, 2], first(rows, 2)[:, single], atol=1e-12)
        self.assertAlmostEqual(sum(audit["weights"]), 1., places=9)


class Gate(unittest.TestCase):
    def test_worlds_come_from_the_stored_screen(self):
        names, count = study.second_round(list(study.stored().values()))
        self.assertEqual(count, 29)
        self.assertEqual([x.name for x in study.worlds()], names)
        self.assertEqual(len(set(names)), 3)

    def test_one_sided_test_matches_scipy_and_averages_worlds(self):
        from scipy import stats
        rng = np.random.default_rng(1)
        a, b = rng.normal(.2, 1, 40), rng.normal(.1, 2, 40)
        self.assertAlmostEqual(study.one_sided(a)["p"], stats.ttest_1samp(a, 0, alternative="greater").pvalue, places=12)
        both = study.one_sided([a, b])
        self.assertAlmostEqual(both["mean"], (a.mean() + b.mean())/2, places=12)
        self.assertAlmostEqual(both["se"], (a.var(ddof=1)/40 + b.var(ddof=1)/40)**.5/2, places=12)

    def test_sizing_has_a_floor_and_a_stop(self):
        rng = np.random.default_rng(2)
        easy = {"w": {"h": rng.normal(1., .1, 20)}}
        self.assertEqual(study.size(easy), study.MINIMUM)
        hard = {"w": {"h": np.linspace(-1, 1.01, 20)}}
        with self.assertRaises(study.StudyStopped):
            study.size(hard)


if __name__ == "__main__":
    unittest.main()
