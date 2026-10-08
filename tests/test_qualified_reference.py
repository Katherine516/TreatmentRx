from __future__ import annotations

import math
import random
import unittest
from unittest.mock import patch

from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.coverage import PATIENT_GRID, REFERENCE_FEATURES
from treatmentrx.simulation import ra_cohort as rc


def _correlation(xs: list[float], ys: list[float]) -> float:
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


class ClampedNormalTests(unittest.TestCase):
    """The terminal value is only exact if the closed form is right."""

    def test_the_closed_form_matches_brute_force(self):
        rng = random.Random(20261008)
        n = 200_000
        sd = rc._OUTCOME_NOISE_SD
        for mean in (-0.08, 0.03, 0.5, 0.96, 1.07):
            draws = [rc.clamp(mean + rng.gauss(0.0, sd), 0.0, 1.0) for _ in range(n)]
            empirical = sum(draws) / n
            spread = math.sqrt(sum((d - empirical) ** 2 for d in draws) / (n - 1))
            tolerance = 5 * spread / math.sqrt(n) + 1e-12
            self.assertLess(abs(qr.clamped_normal_mean(mean, sd) - empirical), tolerance, mean)

    def test_far_from_the_bounds_it_is_the_clamped_mean(self):
        sd = rc._OUTCOME_NOISE_SD
        self.assertAlmostEqual(qr.clamped_normal_mean(0.5, sd), 0.5, places=12)
        self.assertAlmostEqual(qr.clamped_normal_mean(1.6, sd), 1.0, places=12)
        self.assertAlmostEqual(qr.clamped_normal_mean(-0.6, sd), 0.0, places=12)

    def test_near_a_bound_it_is_not(self):
        # The gap the mean-path reference ignores: a mean at the ceiling has
        # half its noise clipped, so the expected outcome sits below it.
        sd = rc._OUTCOME_NOISE_SD
        self.assertLess(qr.clamped_normal_mean(1.0, sd), 1.0 - 0.01)


class ReferenceTests(unittest.TestCase):
    def test_the_terminal_block_is_exact_and_ignores_the_draw_count(self):
        few = qr.action_value(REFERENCE_FEATURES, "rituximab", stage=2, stages=3, draws=2)
        many = qr.action_value(REFERENCE_FEATURES, "rituximab", stage=2, stages=3, draws=400)
        self.assertEqual(few.method, "exact")
        self.assertEqual(few.monte_carlo_se, 0.0)
        self.assertEqual(few.value, many.value)
        self.assertEqual(few.value, qr.terminal_value(REFERENCE_FEATURES, "rituximab"))

    def test_retained_value_never_exceeds_complete_follow_up(self):
        # Rewards are non-negative and the retention factor is at most one, so
        # with common random numbers the inequality holds path by path.
        for name, features in PATIENT_GRID.items():
            complete = qr.action_paths(features, 1, 3, qr.COMPLETE_FOLLOWUP, draws=50, seed=7)
            retained = qr.action_paths(features, 1, 3, qr.RETAINED, draws=50, seed=7)
            for arm in rc.TREATMENT_ARMS:
                for full, kept in zip(complete[arm], retained[arm]):
                    self.assertLessEqual(kept, full + 1e-12, (name, arm))

    def test_the_targets_part_where_response_and_so_retention_differs(self):
        """Why the stage-1 misses concentrate on rituximab pairs.

        The first guess was the infusion burden alone, and it was wrong: for
        the demo patient rituximab has the *smallest* gap between the targets
        (about 0.02) because it works for them, and dropout falls steeply with
        response. What holds on every grid patient is that the gap shrinks as
        the immediate response rises, and rituximab's response swings most
        across patients (its blip carries the largest modifier, anti-CCP), so
        the targets disagree most on contrasts that involve it.
        """
        pair_gaps: dict[tuple[str, str], list[float]] = {}
        for name, features in PATIENT_GRID.items():
            gaps, responses = {}, {}
            for arm in rc.TREATMENT_ARMS:
                full = qr.action_value(features, arm, 1, 3, qr.COMPLETE_FOLLOWUP, draws=300, seed=3)
                kept = qr.action_value(features, arm, 1, 3, qr.RETAINED, draws=300, seed=3)
                gaps[arm] = full.value - kept.value
                responses[arm] = qr.terminal_value(features, arm)
            self.assertLess(_correlation(
                [responses[arm] for arm in rc.TREATMENT_ARMS],
                [gaps[arm] for arm in rc.TREATMENT_ARMS],
            ), 0.0, name)
            for i, arm in enumerate(rc.TREATMENT_ARMS):
                for comparator in rc.TREATMENT_ARMS[i + 1:]:
                    pair_gaps.setdefault((arm, comparator), []).append(
                        abs(gaps[arm] - gaps[comparator]) / 2.0
                    )
        mean_gap = {pair: sum(values) / len(values) for pair, values in pair_gaps.items()}
        widest = max(mean_gap, key=mean_gap.get)
        self.assertIn("rituximab", widest, mean_gap)
        with_rituximab = [v for pair, v in mean_gap.items() if "rituximab" in pair]
        without = [v for pair, v in mean_gap.items() if "rituximab" not in pair]
        self.assertGreater(min(with_rituximab), sum(without) / len(without))

    def test_without_dropout_the_two_targets_coincide(self):
        with patch.object(rc, "dropout_probability", lambda *args, **kwargs: 0.0):
            complete = qr.contrasts(REFERENCE_FEATURES, 1, 3, qr.COMPLETE_FOLLOWUP, draws=40, seed=11)
            retained = qr.contrasts(REFERENCE_FEATURES, 1, 3, qr.RETAINED, draws=40, seed=11)
        for pair, value in complete.items():
            self.assertEqual(value.value, retained[pair].value, pair)

    def test_it_agrees_with_the_generators_own_rollout(self):
        """Score the reference against `rollout_value`, not against itself.

        A two-stage rollout from a pinned starting state is the generator's own
        definition of stage-1 value-to-go in the three-stage world: the first
        action fixed, the terminal action the exact best one. `dropout=False`
        is the complete-follow-up target and `dropout=True` the retained one.
        """
        start = dict(PATIENT_GRID["seronegative, TNF-naive"])

        def best_terminal(features):
            return max(rc.TREATMENT_ARMS, key=lambda arm: qr.terminal_value(features, arm))

        n = 40_000
        for arm in ("rituximab", "JAK-inhibitor"):
            def policy(features, stage_index, first=arm):
                return first if stage_index == 0 else best_terminal(features)

            for target, dropout in ((qr.COMPLETE_FOLLOWUP, False), (qr.RETAINED, True)):
                reference = qr.action_value(start, arm, 0, 2, target, draws=4000, seed=5)
                with patch.object(rc, "sample_baseline_features", lambda rng, shift=None: dict(start)):
                    simulated = rc.rollout_value(policy, n=n, seed=17, stages=2, dropout=dropout)
                # The rollout's own error has about the reference's per-path spread.
                spread = reference.monte_carlo_se * math.sqrt(reference.draws)
                tolerance = 4 * math.hypot(reference.monte_carlo_se, spread / math.sqrt(n)) + 5e-5
                self.assertLess(abs(reference.value - simulated), tolerance, (arm, target))

    def test_the_monte_carlo_estimate_converges(self):
        coarse = qr.contrast(REFERENCE_FEATURES, "rituximab", "IL-6 inhibitor", 1, 3, draws=400, seed=1)
        fine = qr.contrast(REFERENCE_FEATURES, "rituximab", "IL-6 inhibitor", 1, 3, draws=6400, seed=2)
        self.assertEqual(coarse.method, "monte_carlo")
        tolerance = 4 * math.hypot(coarse.monte_carlo_se, fine.monte_carlo_se)
        self.assertLess(abs(coarse.value - fine.value), tolerance)
        self.assertLess(fine.monte_carlo_se, coarse.monte_carlo_se)

    def test_contrasts_are_on_the_reported_scale(self):
        terminal = qr.contrast(REFERENCE_FEATURES, "rituximab", "TNF-inhibitor", 2, 3)
        self.assertAlmostEqual(
            terminal.value,
            qr.terminal_value(REFERENCE_FEATURES, "rituximab")
            - qr.terminal_value(REFERENCE_FEATURES, "TNF-inhibitor"),
            places=12,
        )
        a = qr.action_value(REFERENCE_FEATURES, "rituximab", 1, 3, draws=200, seed=9)
        b = qr.action_value(REFERENCE_FEATURES, "TNF-inhibitor", 1, 3, draws=200, seed=9)
        pair = qr.contrast(REFERENCE_FEATURES, "rituximab", "TNF-inhibitor", 1, 3, draws=200, seed=9)
        self.assertAlmostEqual(pair.value, (a.value - b.value) / 2.0, places=12)

    def test_it_is_reproducible_and_actually_seeded(self):
        first = qr.contrast(REFERENCE_FEATURES, "rituximab", "TNF-inhibitor", 1, 3, draws=100, seed=4)
        again = qr.contrast(REFERENCE_FEATURES, "rituximab", "TNF-inhibitor", 1, 3, draws=100, seed=4)
        other = qr.contrast(REFERENCE_FEATURES, "rituximab", "TNF-inhibitor", 1, 3, draws=100, seed=5)
        self.assertEqual(first, again)
        self.assertNotEqual(first.value, other.value)

    def test_stage_zero_is_nested_and_says_so(self):
        value = qr.action_value(REFERENCE_FEATURES, "rituximab", 0, 3, draws=4, inner_draws=4, seed=1)
        self.assertEqual(value.method, "nested_monte_carlo_outer_se_only")
        self.assertTrue(math.isfinite(value.value))

    def test_invalid_requests_are_refused(self):
        with self.assertRaises(ValueError):
            qr.action_value(REFERENCE_FEATURES, "rituximab", 1, 3, target="discharged")
        with self.assertRaises(ValueError):
            qr.action_value(REFERENCE_FEATURES, "rituximab", 3, 3)
        with self.assertRaises(ValueError):
            qr.action_value(REFERENCE_FEATURES, "rituximab", 1, 3, draws=1)
        with self.assertRaises(ValueError):
            qr.contrast(REFERENCE_FEATURES, "rituximab", "rituximab", 1, 3)

    def test_substream_seeds_are_stable_and_distinct(self):
        self.assertEqual(qr.substream_seed(1, "inner", 0), qr.substream_seed(1, "inner", 0))
        self.assertNotEqual(qr.substream_seed(1, "inner", 0), qr.substream_seed(1, "inner", 1))
        # An ambiguous join would make these collide; the JSON list does not.
        self.assertNotEqual(qr.substream_seed(1, "a:b", "c"), qr.substream_seed(1, "a", "b:c"))


if __name__ == "__main__":
    unittest.main()
