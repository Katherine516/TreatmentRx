"""Honest splitting, common targets, exact truth and fail-closed inference."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from treatmentrx.estimation.policy_evaluation import (
    FrozenPolicy, contrast_family, fit_policy_evaluation, minimum_benefit_rule, simultaneous_intervals,
)
from treatmentrx.estimation.regimen_study import evaluate_policy, fit_propensities
from treatmentrx.feedback.uncertainty_validation import (
    METHODS, ValidationProtocol, probes, run_validation, split_patients, summarize, wilson, _replication,
)
from treatmentrx.simulation.dose_cohort import ARMS, A_LOW, A_HIGH, B
from treatmentrx.simulation.uncertainty_scenarios import Scenario, SCENARIOS, TRANSITIONS


class ProtocolTests(unittest.TestCase):
    def test_pipeline_support_failure_remains_in_the_denominator(self):
        with patch("treatmentrx.feedback.uncertainty_validation.select_policy", side_effect=ValueError("no support")):
            result = _replication(ValidationProtocol(patients=120, replications=2, bootstrap=19), "rare_high_dose", 0)
        for method in result["methods"].values():
            self.assertFalse(method["family_covered"])
            self.assertEqual(len(method["probes"]), 6)
            self.assertTrue(all(p["decision"]["status"] == "review" for p in method["probes"]))

    def test_invalid_run_sizes_rejected(self):
        for change in (dict(patients=30), dict(replications=1), dict(bootstrap=5), dict(seed=True), dict(scenarios=("unknown",))):
            with self.assertRaises(ValueError):
                ValidationProtocol(**change)

    def test_patient_splits_are_disjoint_and_exhaustive(self):
        parts = split_patients(Scenario("baseline").cohort(120, 2), 9)
        ids = [set(p.patient_index for p in rows) for rows in parts]
        self.assertEqual(list(map(len, parts)), [60, 36, 24])
        self.assertEqual(len(set.union(*ids)), 120)
        self.assertFalse(ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])

    def test_wilson_zero_events_is_not_proof_of_zero_error(self):
        estimate = wilson(0, 20)
        self.assertEqual(estimate["rate"], 0)
        self.assertGreater(estimate["interval"][1], .1)
        self.assertIsNone(wilson(0, 0)["rate"])

    def test_protocol_is_written_before_first_replication(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"study.html"
            protocol = ValidationProtocol(replications=2, bootstrap=19, scenarios=("baseline",))
            def stop(*args):
                self.assertTrue(path.with_suffix(".protocol.json").exists())
                saved = json.loads(path.with_suffix(".protocol.json").read_text())
                self.assertEqual(saved["config"]["seed"], protocol.seed)
                self.assertIn("source_hashes", saved)
                raise RuntimeError("stop before generating any data")
            with patch("treatmentrx.feedback.uncertainty_validation._replication", side_effect=stop):
                with self.assertRaises(RuntimeError):
                    run_validation(protocol, path)
            with self.assertRaises(ValueError):
                run_validation(protocol, path)


class ScenarioTests(unittest.TestCase):
    def test_all_scenarios_are_reproducible(self):
        for name in SCENARIOS:
            self.assertEqual(Scenario(name).cohort(10, 31), Scenario(name).cohort(10, 31))

    def test_near_ties_are_below_the_minimum_benefit_margin(self):
        scenario = Scenario("near_ties")
        policy = FrozenPolicy({}, {"fixed:"+A_LOW: 1.})
        for _, features, stage in probes():
            truth = scenario.true_values(policy, features, stage)
            self.assertLess(max(truth.values())-min(truth.values()), .02)

    def test_rare_action_has_positive_but_weak_support(self):
        _, features, _ = probes()[0]
        p = Scenario("rare_high_dose").probabilities(features, 0)
        self.assertGreater(p[A_HIGH], 0)
        self.assertLess(p[A_HIGH], .05)

    def test_truth_is_exact_frozen_continuation_not_a_maximum(self):
        s = Scenario("baseline")
        _, features, _ = probes()[0]
        policy = FrozenPolicy({}, {"fixed:"+A_LOW: 1.})
        expected = (s.reward(features, A_HIGH) + sum(p*s.reward(s.transition(features, A_HIGH, z), A_LOW)
                                                   for z, p in TRANSITIONS))/2
        self.assertAlmostEqual(s.true_values(policy, features, 0)[A_HIGH], expected)

    def test_omitted_modifier_changes_truth_but_not_assignment(self):
        _, features, _ = probes()[0]
        s = Scenario("omitted_modifier")
        opposite = dict(features, modifier=-features["modifier"])
        self.assertEqual(s.probabilities(features, 0), s.probabilities(opposite, 0))
        self.assertAlmostEqual(s.reward(features, B)-s.reward(opposite, B), .36)


class FixedPolicyInferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = Scenario("baseline").cohort(300, 27)
        cls.policy = FrozenPolicy({}, {"fixed:"+A_LOW: 1.})
        cls.model = fit_policy_evaluation(cls.cohort, cls.policy)

    def test_policy_selection_patients_are_excluded_from_inference(self):
        with self.assertRaisesRegex(ValueError, "selection"):
            fit_policy_evaluation(self.cohort, self.policy, {self.cohort[0].patient_index})

    def test_all_contrasts_share_one_target(self):
        self.assertEqual(self.model.target["continuation_policy"], self.policy.fingerprint)
        self.assertEqual(set(self.model.values(probes()[0][1], 0)), set(ARMS))
        self.assertFalse(self.model.target["clinical_release"])
        altered = FrozenPolicy({}, {"fixed:"+A_LOW: 1.})
        altered.weights = {"fixed:"+B: 1.}
        with self.assertRaisesRegex(ValueError, "mutated"):
            fit_policy_evaluation(self.cohort, altered)

    def test_changing_continuation_changes_only_nonterminal_fit(self):
        other = fit_policy_evaluation(self.cohort, FrozenPolicy({}, {"fixed:"+B: 1.}))
        features = probes()[0][1]
        self.assertEqual(self.model.values(features, 1), other.values(features, 1))
        self.assertNotEqual(self.model.values(features, 0), other.values(features, 0))

    def test_policy_evaluation_rejects_wrong_target_and_training_rows(self):
        props = fit_propensities(self.cohort)
        with self.assertRaisesRegex(ValueError, "different continuation"):
            evaluate_policy(self.cohort, {}, props, {"fixed:"+B: 1.}, outcome_model=self.model)
        with self.assertRaisesRegex(ValueError, "fitting patients"):
            evaluate_policy(self.cohort, {}, props, self.policy.weights, outcome_model=self.model)

    def test_joint_family_contains_only_feasible_pairs_at_both_stages(self):
        family = contrast_family(probes())
        self.assertEqual(len(family), 14)
        self.assertEqual({row[1] for row in family}, {0, 1})
        self.assertFalse(any(A_HIGH in pair[2:] for pair in family if pair[0] == "low_renal"))

    def test_honest_patient_bootstrap_returns_both_experimental_methods(self):
        model, bands = simultaneous_intervals(self.cohort, self.policy, probes(), replicates=19, seed=72)
        self.assertEqual(model.policy_fingerprint, self.policy.fingerprint)
        self.assertEqual(bands["completed"]+len(bands["failures"]), 19)
        if bands["failures"]:
            self.assertFalse(bands["methods"])
        else:
            self.assertEqual(set(bands["methods"]), set(METHODS))
            for method in bands["methods"].values():
                self.assertEqual(len(method["intervals"]), 14)
                self.assertFalse(method["validated"])

    def test_insufficient_action_support_fails_instead_of_dropping_comparator(self):
        missing = [p for p in self.cohort if all(s.arm != A_HIGH for s in p.stages)]
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            fit_policy_evaluation(missing, self.policy)


class DecisionRuleTests(unittest.TestCase):
    def test_strict_threshold_requires_every_comparator(self):
        values, support = {a: float(3-i) for i, a in enumerate(ARMS)}, {a: True for a in ARMS}
        intervals = {(A_LOW, A_HIGH): [.03, .10], (A_LOW, B): [.02, .10]}
        self.assertEqual(minimum_benefit_rule(values, ARMS, intervals, support)["status"], "review")
        intervals[A_LOW, B][0] = .021
        self.assertEqual(minimum_benefit_rule(values, ARMS, intervals, support)["status"], "research_recommend")
        del intervals[A_LOW, B]
        self.assertEqual(minimum_benefit_rule(values, ARMS, intervals, support)["status"], "review")
        for invalid in (None, [], [.1], [float("nan"), .2], [.3, .1]):
            intervals[A_LOW, B] = invalid
            self.assertEqual(minimum_benefit_rule(values, ARMS, intervals, support)["status"], "review")

    def test_unsupported_comparator_is_not_removed(self):
        values = {A_LOW: 3., A_HIGH: 2., B: 1.}
        result = minimum_benefit_rule(values, ARMS, {(A_LOW, A_HIGH): [.1, .2], (A_LOW, B): [.1, .2]},
                                      {A_LOW: True, A_HIGH: False, B: True})
        self.assertEqual(result["status"], "review")
        self.assertIn(A_HIGH, result["required_comparators"])

    def test_reverse_contrast_orientation_is_correct(self):
        result = minimum_benefit_rule({A_LOW: 1., B: 2.}, (A_LOW, B), {(A_LOW, B): [-.2, -.1]}, {A_LOW: True, B: True})
        self.assertEqual(result["candidate"], B)
        self.assertEqual(result["minimum_lower"], .1)
        self.assertFalse(result["clinical_authorization"])

    def test_missing_bands_count_as_coverage_failure_not_false_reassurance(self):
        probe_rows = [dict(probe=name, stage=stage, covered=False, false_recommendation=False,
                          decision={"status": "review"}, regret=None) for name, _, stage in probes()]
        row = dict(family_covered=False, any_false_recommendation=False, interval_available=False,
                   recommendations=0, mean_width=None, probes=probe_rows)
        result = summarize([{"methods": {m: copy.deepcopy(row) for m in METHODS}} for _ in range(2)],
                           ValidationProtocol(replications=2, bootstrap=19))
        for summary in result.values():
            self.assertEqual(summary["simultaneous_coverage"]["rate"], 0)
            self.assertEqual(summary["abstention_rate"], 1)
            self.assertIsNone(summary["conditional_false_recommendation_rate"])
            self.assertFalse(summary["preliminary_research_criteria_passed"])
