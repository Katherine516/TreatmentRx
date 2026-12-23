"""Breast-focused preparation must not imply clinical readiness or leak truth."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import statistics
import unittest

from treatmentrx.feedback.breast_readiness import COVARIATES, audit_cohort, protocol_status
from treatmentrx.simulation.breast_pilot import (
    ACTIONS, STATES, WORLDS, Row, generate, exact_value, mean_benefit, mean_utility,
    oracle_policy, population, toxicity,
)
from treatmentrx.estimation.breast_pilot import LIBRARY, fit, scores, select, vote, weight_grid

ROOT = Path(__file__).resolve().parents[1]


def extract():
    exposure = dict(regimen_id="review_A_low", dose=1, dose_unit="fictional_unit",
                    route="fictional", schedule="fictional", administration_day=0)
    row = dict(patient_id="private-token", decision_id="private-decision", site_id="private-site",
               partition="development", decision_day=0, line=1, eligibility_adjudicated=True,
               action_id="review_A_low", feasible_actions=["review_A_low", "review_B"],
               assignment_reason="synthetic fixture", planned_exposure=exposure,
               actual_exposure=deepcopy(exposure), events=[],
               covariates={k: dict(value="synthetic", measured_day=-2, available_day=-1) for k in COVARIATES},
               endpoint=dict(name="fictional", unit="fictional", kind="biomarker", assessment_day=10,
                             observed=True, value=0, adjudicated=True))
    return dict(schema_version="breast-decision-audit-v1", provenance="synthetic",
                protocol_id="breast-focus-20261020", catalog_version="fictional-v1",
                action_catalog=["review_A_low", "review_B"], records=[row])


class BreastReadinessTests(unittest.TestCase):
    def test_clinical_protocol_remains_unresolved(self):
        report = protocol_status(json.loads((ROOT/"examples/breast_focus_protocol_v1.json").read_text()))
        self.assertEqual(len(report["unresolved_decisions"]), 12)
        self.assertEqual(len(report["undocumented_reviews"]), 3)
        self.assertFalse(report["fitting_authorized"])

    def test_release_flag_cannot_be_enabled(self):
        protocol = json.loads((ROOT/"examples/breast_focus_protocol_v1.json").read_text())
        for flag in ("clinical_release", "confirmation_authorized"):
            changed = dict(protocol, **{flag: True})
            with self.assertRaises(ValueError):
                protocol_status(changed)

    def test_valid_structure_is_not_causal_authorization(self):
        report = audit_cohort(extract())
        self.assertTrue(report["structural_pass"])
        self.assertFalse(report["causal_identification_established"])
        self.assertFalse(report["fitting_authorized"])

    def test_no_private_tokens_or_values_in_report(self):
        encoded = json.dumps(audit_cohort(extract()))
        for token in ("private-token", "private-decision", "private-site"):
            self.assertNotIn(token, encoded)

    def test_zero_and_false_covariates_are_present(self):
        data = extract()
        data["records"][0]["covariates"]["age"]["value"] = 0
        data["records"][0]["covariates"]["er"]["value"] = False
        self.assertEqual(audit_cohort(data)["missing_counts"], {})

    def test_empty_cohort_is_not_a_pass(self):
        data = extract()
        data["records"] = []
        self.assertIn("empty_cohort", audit_cohort(data)["issue_counts"])

    def test_duplicate_patients_and_partition_overlap(self):
        data = extract()
        row = deepcopy(data["records"][0])
        row["partition"] = "final_test"
        data["records"].append(row)
        result = audit_cohort(data)
        self.assertEqual(result["unique_patients"], 1)
        self.assertEqual(result["records_requested"], 2)
        self.assertIn("patient_partition_overlap", result["issue_counts"])
        self.assertIn("duplicate_decision", result["issue_counts"])

    def test_post_decision_data_rejected(self):
        data = extract()
        data["records"][0]["covariates"]["her2"]["available_day"] = 1
        self.assertIn("post_decision_or_inconsistent_covariate", audit_cohort(data)["issue_counts"])

    def test_actual_and_planned_exposures_required(self):
        for field in ("actual_exposure", "planned_exposure"):
            data = extract()
            data["records"][0].pop(field)
            self.assertIn("invalid_"+field, audit_cohort(data)["issue_counts"])

    def test_invalid_numeric_inputs(self):
        for value in (True, float("nan"), float("inf"), -1):
            data = extract()
            data["records"][0]["actual_exposure"]["dose"] = value
            self.assertIn("invalid_actual_exposure", audit_cohort(data)["issue_counts"])

    def test_action_must_be_feasible(self):
        data = extract()
        data["records"][0]["feasible_actions"] = ["review_B"]
        self.assertIn("administered_action_not_feasible", audit_cohort(data)["issue_counts"])

    def test_grace_period_requires_review(self):
        data = extract()
        data["records"][0]["actual_exposure"]["administration_day"] = 1
        self.assertIn("assignment_grace_period_requires_review", audit_cohort(data)["issue_counts"])

    def test_missing_endpoint_is_not_zero_or_filtered(self):
        data = extract()
        data["records"][0]["endpoint"].update(observed=False, value=None, missing_reason="observation_loss")
        result = audit_cohort(data)
        self.assertEqual(result["records_requested"], 1)
        self.assertEqual(result["missing_counts"]["endpoint"], 1)

    def test_death_is_distinct_from_missingness(self):
        data = extract()
        data["records"][0]["events"] = [dict(kind="death", day=5)]
        report = audit_cohort(data)
        self.assertEqual(report["event_counts"], {"death": 1})
        self.assertIn("biomarker_after_death", report["issue_counts"])

    def test_malformed_rows_counted_without_crash(self):
        data = extract()
        data["records"] = [None, 3, {}, {"patient_id": [], "decision_id": {}}]
        result = audit_cohort(data)
        self.assertFalse(result["structural_pass"])
        self.assertEqual(result["records_requested"], 4)

    def test_breast_is_registered_closed_and_cannot_score(self):
        # Registered as the target since 2026-10-22, but never scoreable while
        # any protocol gate is open or no workflow implementation exists.
        from treatmentrx.diseases import DiseaseRegistry
        definition = DiseaseRegistry().get("breast_cancer")
        self.assertFalse(definition.ready())
        self.assertIsNone(definition.workflow_factory)
        self.assertEqual(definition.treatment_arms, ())


class BreastPilotTests(unittest.TestCase):
    def setUp(self):
        self.rows = generate("effect_modification", 300, 17)

    def test_deterministic_prefix_stability(self):
        self.assertEqual(self.rows[:20], generate("effect_modification", 20, 17))

    def test_world_and_numeric_validation(self):
        for args in (("unknown", 20, 1), ("homogeneous", True, 1), ("homogeneous", 1, -1)):
            with self.assertRaises(ValueError):
                generate(*args)
        with self.assertRaises(ValueError):
            replace(self.rows[0], assignment_probability=0)

    def test_exact_reference_independent_toxicity_enumeration(self):
        for world in WORLDS:
            for a in range(3):
                enumerated = sum(mass * sum(chance * (mean_benefit(world, state, a) - .5*harm)
                                             for harm, chance in ((0, 1-toxicity(state, a)), (1, toxicity(state, a))))
                                 for state, mass in zip(STATES, population(world)))
                self.assertAlmostEqual(enumerated, exact_value(world, (a,)*4), places=14)

    def test_oracle_dominates_all_deterministic_policies(self):
        from itertools import product
        for world in WORLDS:
            best = exact_value(world, oracle_policy(world))
            self.assertEqual(best, max(exact_value(world, actions) for actions in product(range(3), repeat=4)))

    def test_missing_followup_preserves_record_denominator(self):
        rows = generate("missing_followup", 300, 5)
        self.assertEqual(len(rows), 300)
        self.assertGreater(sum(r.utility is None for r in rows), 0)

    def test_known_design_aipw_is_unbiased_by_enumeration(self):
        from treatmentrx.estimation.breast_pilot import Fit
        from treatmentrx.simulation.breast_pilot import assignment, observation
        # Deliberately wrong nuisance; sum over every assignment and observation
        # event independently, using expected utility and four state masses.
        actions = (0, 1, 2, 1)
        q = Fit("wrong", ((7., 7., 7.),)*4, actions, frozenset())
        for world in WORLDS:
            total = 0.
            for s, mass in zip(STATES, population(world)):
                for a, p in enumerate(assignment(world, s)):
                    obs = observation(world, s, a)
                    for seen, chance in ((True, obs), (False, 1-obs)):
                        row = Row("enumerated", s, a, p, obs, mean_utility(world, s, a) if seen else None)
                        total += mass*p*chance*scores([row], actions, q)[0][0]
            self.assertAlmostEqual(total, exact_value(world, actions), places=13)

    def test_no_train_selection_or_score_overlap(self):
        models = tuple(fit(self.rows[:200], name) for name in LIBRARY)
        with self.assertRaises(ValueError):
            select(models, self.rows[:20], models[-1])
        with self.assertRaises(ValueError):
            scores(self.rows[:20], models[0].actions, models[-1])

    def test_fits_are_deterministic_and_duplicate_patients_fail(self):
        self.assertEqual(fit(self.rows, "xz_shrink8"), fit(self.rows, "xz_shrink8"))
        with self.assertRaises(ValueError):
            fit(self.rows + self.rows[:1], "pooled")

    def test_empty_action_fails(self):
        with self.assertRaises(ValueError):
            fit(tuple(r for r in self.rows if r.action == 0), "pooled")

    def test_weights_and_ties(self):
        models = tuple(fit(self.rows[:200], name) for name in LIBRARY)
        for weights in weight_grid():
            self.assertAlmostEqual(sum(weights), 1.)
        self.assertEqual(vote(models, (1, 0, 0, 0)), models[0].actions)
        with self.assertRaises(ValueError):
            vote(models, (0, 0, 0, float("nan")))

    def test_selection_at_least_matches_single_on_selection_score_only(self):
        models = tuple(fit(self.rows[:200], name) for name in LIBRARY)
        index, weights, audit = select(models, self.rows[200:], models[-1])
        self.assertGreaterEqual(audit["selected_score"]+1e-12, max(audit["single_scores"]))
        self.assertFalse(audit["ranking_uncertainty_resolved"])

    def test_full_replicate_partitions_and_score_reconstruction(self):
        spec = importlib.util.spec_from_file_location("breast_workflow", ROOT/"scripts/breast_focus_workflow.py")
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        config = json.loads((ROOT/"examples/breast_pilot_study_v1.json").read_text())
        result = runner.replicate(config, "homogeneous", 998)
        for method, bank in result["raw_audit_terms"].items():
            delta = statistics.mean(a-b for a, b in zip(bank["weighted_vote"], bank["selected_single"]))
            self.assertAlmostEqual(delta, result["audit"][method]["contrast"]["mean"])
        self.assertAlmostEqual(result["refit_shift"], result["refit_gain"]-result["frozen_gain"])
        self.assertEqual(len(set(result["partition_hashes"].values())), 3)


if __name__ == "__main__":
    unittest.main()
