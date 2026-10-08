from dataclasses import replace
from fractions import Fraction as F
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from treatmentrx.contracts import RegimeEstimate
from treatmentrx.decision.policy_score_ensemble import PolicyScoreEnsemble
from treatmentrx.domain import RegimeType
from treatmentrx.score_target import ScoreTarget, legacy_score_target
from treatmentrx.simulation.exact_two_stage import World, WORLDS, cohort, paths, enumerated_values, bellman_values, Record
from treatmentrx.estimation.exact_policy import TARGET, select, contrasts, partition_check
from treatmentrx.feedback.exact_policy_study import Config, decision, evaluate, run, summarize, wilson, interval


class SemanticGuardTests(unittest.TestCase):
    def estimate(self, target, name="one"):
        return RegimeEstimate(name, RegimeType.SPTR, "A", {"A": .6, "B": .5}, .6, (.5, .7),
                              estimand_fingerprint="same_request", score_target=target)

    def test_every_semantic_dimension_blocks_even_with_same_request(self):
        target = TARGET
        changes = {"outcome": "other", "horizon": (1,), "information_set": ("other",),
                   "feasible_actions": ("A", "C"), "continuation_policy": "other",
                   "scale": "other", "population": "other", "observation_strategy": "other"}
        for name, value in changes.items():
            with self.subTest(field=name), self.assertRaisesRegex(ValueError, "Incompatible score targets"):
                PolicyScoreEnsemble().aggregate([self.estimate(target), self.estimate(replace(target, **{name: value}), "two")])

    def test_unknown_target_duplicate_name_and_missing_action_rejected(self):
        e = self.estimate(TARGET)
        for estimates in ([replace(e, score_target=None)], [e, e], [replace(e, q_values={"A": .6})]):
            with self.assertRaises(ValueError):
                PolicyScoreEnsemble().aggregate(estimates)

    def test_compatible_scores_and_canonical_name(self):
        e = self.estimate(TARGET)
        result = PolicyScoreEnsemble().aggregate([e, replace(e, estimator="two")])
        self.assertEqual(result.score_target, TARGET)
        self.assertEqual(result.estimator, "Policy Score Ensemble")

    def test_intermediate_dwols_incompatible_but_terminal_matches(self):
        for stage in (0, 1):
            with self.assertRaises(ValueError):
                legacy_score_target(stage, 3, ("A", "B"), True).assert_compatible(
                    legacy_score_target(stage, 3, ("A", "B"), False))
        legacy_score_target(2, 3, ("A", "B"), True).assert_compatible(legacy_score_target(2, 3, ("A", "B"), False))

    def test_live_intermediate_score_and_interval_use_only_q(self):
        from treatmentrx.data import DataLayer
        from treatmentrx.demo_data import sample_ra_bundle
        from treatmentrx.estimation import EstimationLayer
        from treatmentrx.estimation.dwols import DWOLSSharedEstimator
        from treatmentrx.estimation import training
        from treatmentrx.decision import DecisionLayer
        state = DataLayer().build_patient_state(sample_ra_bundle())
        state = replace(state, stages=state.stages[:2], stage=2)
        estimates = EstimationLayer().estimate(state)
        self.assertEqual([e.estimator for e in estimates], [training.Q_POOLED])
        self.assertTrue(any(d.name.startswith("excluded_incompatible_estimator:") for d in estimates[0].diagnostics))
        with patch.object(DWOLSSharedEstimator, "contrast", side_effect=AssertionError("Excluded estimator entered inference")):
            result = DecisionLayer().decide(state, estimates)
        self.assertEqual(result.model_weights, {training.Q_POOLED: 1.0})
        self.assertTrue(result.candidate_contrasts)

    def test_live_mixed_intermediate_results_rejected(self):
        from treatmentrx.data import DataLayer
        from treatmentrx.demo_data import sample_ra_bundle
        from treatmentrx.estimation.dwols import DWOLSSharedEstimator
        from treatmentrx.estimation.estimators import PooledQEstimator
        stages = DataLayer().build_patient_state(sample_ra_bundle()).stages[:2]
        estimates = [PooledQEstimator().fit_predict(stages), DWOLSSharedEstimator().fit_predict(stages)]
        estimates = [replace(e, estimand_fingerprint="identical_upstream_label") for e in estimates]
        with self.assertRaisesRegex(ValueError, "Incompatible score targets"):
            PolicyScoreEnsemble().aggregate(estimates)

    def test_missing_selected_member_interval_is_not_silently_dropped(self):
        from treatmentrx.data import DataLayer
        from treatmentrx.demo_data import sample_ra_bundle
        from treatmentrx.estimation import EstimationLayer
        from treatmentrx.estimation.dwols import DWOLSSharedEstimator
        from treatmentrx.decision import DecisionLayer
        state = DataLayer().build_patient_state(sample_ra_bundle())
        estimates = EstimationLayer().estimate(state)
        with patch.object(DWOLSSharedEstimator, "contrast", side_effect=ValueError("unavailable")):
            result = DecisionLayer().decide(state, estimates)
        self.assertFalse(result.candidate_contrasts)
        self.assertEqual(set(result.candidate_arms), set(state.feasible_arms))


class ExactReferenceTests(unittest.TestCase):
    def test_independent_literal_deterministic_values(self):
        v = enumerated_values(World("literal", stochastic=False))
        self.assertEqual(v[(0, 0, -1, 0)], F(3, 5))
        self.assertEqual(v[(0, 0, -1, 1)], F(11, 10))
        self.assertEqual(v[(0, 1, -1, 0)], F(4, 5))
        self.assertEqual(v[(0, 1, -1, 1)], F(13, 10))

    def test_independent_literal_noise_clamp_values(self):
        v = enumerated_values(World("literal"))
        self.assertEqual(v[(1, 0, 1, 1)], F(17, 20))  # (0.7+1.0)/2, NOT clamp(0.9)
        self.assertEqual(v[(0, 0, -1, 0)], F(61, 80))
        self.assertEqual(v[(0, 0, -1, 1)], F(71, 80))
        self.assertEqual(v[(0, 1, -1, 0)], F(19, 20))
        self.assertEqual(v[(0, 1, -1, 1)], F(21, 20))
        terminal = {(0, 0, 0): F(1, 5), (0, 0, 1): F(3, 10),
                    (0, 1, 0): F(7, 10), (0, 1, 1): F(17, 20),
                    (1, 0, 0): F(3, 10), (1, 0, 1): F(2, 5),
                    (1, 1, 0): F(4, 5), (1, 1, 1): F(9, 10)}
        for profile, expected in terminal.items():
            self.assertEqual(v[(1, *profile)], expected)

    def test_death_is_absorbing_with_literal_value(self):
        v = enumerated_values(World("death", death=True))
        self.assertEqual(v[(0, 0, -1, 0)], F(501, 800))
        self.assertEqual(v[(0, 0, -1, 1)], F(11, 20))
        self.assertTrue(all(total == F(-3, 5) for _, total, _, event in paths(World("death", death=True), 0, 0) if event == "death"))

    def test_loss_does_not_change_complete_target(self):
        w = World("loss", death=True)
        self.assertEqual(enumerated_values(w), enumerated_values(replace(w, loss=True)))
        branches = list(paths(replace(w, loss=True), 0, 0))
        self.assertLess(sum(p*retained for p, _, retained, _ in branches), sum(p*total for p, total, _, _ in branches))

    def test_all_paths_and_bellman_exactly_agree(self):
        for w in WORLDS:
            self.assertEqual(enumerated_values(w), bellman_values(w))
            for h in (0, 1):
                for a in (0, 1):
                    self.assertEqual(sum(p for p, *_ in paths(w, h, a)), 1)

    def test_same_clinical_draws_after_changing_loss(self):
        w = World("paired", death=True)
        full, lost = cohort(w, 400, 713, "same"), cohort(replace(w, loss=True), 400, 713, "same")
        for a, b in zip(full, lost):
            self.assertEqual((a.h, a.action, a.immediate, a.dead), (b.h, b.action, b.immediate, b.dead))
            if b.observed:
                self.assertEqual(a, b)

    def test_hidden_future_rejected(self):
        with self.assertRaises(ValueError):
            Record("x", 0, 0, .4, False, False, 1, 1, .9)


class ExactEstimatorStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w = World("testing")
        cls.training = cohort(w, 1200, 91551, "training")
        cls.selection = cohort(w, 400, 91552, "selection")

    def test_observed_data_estimators_share_target_and_fit(self):
        models, info = select(self.training, self.selection)
        self.assertEqual(info["target_fingerprint"], TARGET.fingerprint)
        self.assertEqual(set(models), {"g_computation", "sequential_ipw", "selected"})
        truth = contrasts(enumerated_values(World("testing")))
        for name in models:
            self.assertLess(max(abs(float(a)-b) for a, b in zip(truth, contrasts(models[name]))), .12)

    def test_partition_overlap_rejected(self):
        with self.assertRaises(ValueError):
            partition_check(self.training, self.training)

    def test_no_oracle_reference_access_during_fit(self):
        with patch("treatmentrx.simulation.exact_two_stage.enumerated_values", side_effect=AssertionError("oracle leak")), patch.object(World, "baseline_probability", side_effect=AssertionError("oracle leak")):
            select(self.training, self.selection)

    def test_failure_denominators_fallback_and_closed_gate(self):
        config = Config(training_n=80, selection_n=40, replications=2, bootstrap_draws=2)
        row = evaluate(WORLDS[-1], config, 955012)
        for method in row["records"]:
            self.assertFalse(method["interval_available"])
            self.assertEqual(method["bootstrap_requested"], 2)
            self.assertEqual(method["bootstrap_completed"]+len(method["bootstrap_failures"]), 2)
            self.assertFalse(method["family_covered"])
            self.assertEqual(method["full_system"]["value_gain_vs_fallback"], 0)
            self.assertTrue(all(r["research_action"] is None for r in method["profiles"]))

    def test_decision_requires_bound_not_point_sign(self):
        self.assertEqual(decision(None, .02)[0], None)
        self.assertEqual(decision([.01, .3], .02)[0], None)
        self.assertEqual(decision([.03, .3], .02)[0], 1)
        self.assertEqual(decision([-.3, -.03], .02)[0], 0)

    def test_protocol_written_before_execution_and_overwrite_refused(self):
        with TemporaryDirectory() as d:
            out = Path(d)/"run.json"
            config = Config(training_n=80, selection_n=40, replications=2, bootstrap_draws=2, seed=955013)
            result = run(out, config)
            self.assertFalse(result["clinical_release"])
            self.assertIsNone(result["recommended_action"])
            self.assertEqual(len(result["results"]), 10)
            self.assertTrue(out.with_suffix(".protocol.json").exists())
            self.assertEqual(len(out.with_suffix(".progress.jsonl").read_text().splitlines()), 10)
            self.assertEqual(json.loads(out.read_text())["summary"], result["summary"])
            with self.assertRaises(ValueError):
                run(out, config)

    def test_zero_events_do_not_prove_zero_risk(self):
        self.assertGreater(wilson(0, 60)[1], .05)

    def test_numerical_envelope_not_false_deterministic_noncoverage(self):
        point = .3-.2
        band = interval(point, [point]*99, 3.)
        self.assertLessEqual(band[0], .1)
        self.assertGreaterEqual(band[1], .1)
        self.assertLess(band[1]-band[0], 1e-13)
        self.assertLess(band[1], .100000001)  # cannot hide substantive bias


if __name__ == "__main__":
    unittest.main()
