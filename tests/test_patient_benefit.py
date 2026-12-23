"""Target, data-separation and failure-accounting tests for the research profile."""
from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import random
from statistics import mean
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.patient_benefit import (
    FrozenPolicy, ObservationModel, aligned_average, fit_evaluator, learn_policy,
    patient_bootstrap, select_model,
)
from treatmentrx.feedback.patient_benefit_reference import evaluate_reference, rollout, summarize_draws
from treatmentrx.feedback.patient_benefit_study import StudyConfig, interval_diagnostic, run_study, summarize_fits
from treatmentrx.patient_benefit import (
    BenefitState, BenefitTarget, ObservedPatient, ObservedVisit, design,
    feasible_actions, validate_cohort,
)
from treatmentrx.simulation.patient_benefit import clinical_step, cohort, generate_complete, observe


STATE = BenefitState((5., 30., 1., 0., 80., 30.))


def constant_policy(preferred=0):
    parameters = tuple(tuple(tuple([float(i == preferred)]+[0.]*13) for i in range(6)) for _ in range(3))
    return FrozenPolicy(parameters, (), specification="linear")


class BenefitContractTests(unittest.TestCase):
    def test_stage_horizon_cannot_be_relabeled_days(self):
        with self.assertRaises(ValueError):
            BenefitTarget("a"*64, horizon_days=90)
        with self.assertRaises(ValueError):
            BenefitTarget("a"*64, horizon_stages=True)

    def test_target_requires_valid_policy_identity(self):
        for identity in (None, "x"*64, "a"*63):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                BenefitTarget(identity)

    def test_target_rejects_retention_or_optimal_policy_relabel(self):
        for change in ({"summary": "utility_while_retained"}, {"continuation": "optimal"}, {"safety_version": "clinical"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                BenefitTarget("a"*64, **change)

    def test_compatibility_includes_frozen_policy(self):
        target = BenefitTarget(constant_policy().fingerprint)
        target.assert_compatible(replace(target))
        with self.assertRaises(ValueError):
            target.assert_compatible(BenefitTarget(constant_policy(1).fingerprint))

    def test_state_is_immutable_and_finite(self):
        with self.assertRaises(FrozenInstanceError):
            STATE.progressed = True
        for values in (list(STATE.values), (5., 30., 1., 0., 80., float("nan")), (5., 30., True, 0., 80., 30.)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                BenefitState(values)
        with self.assertRaises(ValueError):
            replace(STATE, discontinued_arms=[])

    def test_identity_of_discontinued_treatment_enters_design(self):
        a = replace(STATE, discontinued_arms=(TREATMENT_ARMS[0],))
        b = replace(STATE, discontinued_arms=(TREATMENT_ARMS[1],))
        self.assertNotEqual(design(a), design(b))
        self.assertEqual(len(design(STATE)), 14)
        self.assertEqual(len(design(STATE, "nonlinear")), 18)

    def test_feasibility_respects_labs_and_discontinuation(self):
        state = replace(STATE, values=(5., 30., 1., 0., 25., 100.), discontinued_arms=(TREATMENT_ARMS[1],))
        self.assertNotIn("methotrexate-optimization", feasible_actions(state))
        self.assertNotIn("JAK-inhibitor", feasible_actions(state))
        self.assertNotIn(TREATMENT_ARMS[1], feasible_actions(state))

    def test_frozen_policy_cannot_mutate_parameters(self):
        policy = constant_policy()
        with self.assertRaises(ValueError):
            replace(policy, parameters=list(policy.parameters))
        self.assertEqual(policy.fingerprint, replace(policy).fingerprint)

    def test_policy_cannot_choose_discontinued_preferred_action(self):
        policy = constant_policy()
        state = replace(STATE, discontinued_arms=(TREATMENT_ARMS[0],))
        self.assertIn(policy.choose(state, 1), feasible_actions(state))
        self.assertNotEqual(policy.choose(state, 1), TREATMENT_ARMS[0])

    def test_lost_future_state_rejected(self):
        with self.assertRaises(ValueError):
            ObservedVisit(0, STATE, TREATMENT_ARMS[0], .5, (), "lost_followup", STATE)

    def test_death_cannot_be_observation_loss(self):
        with self.assertRaises(ValueError):
            ObservedVisit(0, STATE, TREATMENT_ARMS[0], -1., ("death",), "lost_followup", None)
        visit = ObservedVisit(0, STATE, TREATMENT_ARMS[0], -1., ("death",), "clinical_terminal", None)
        self.assertEqual(ObservedPatient("dead", (visit,)).visits[0].utility, -1.)

    def test_events_must_be_carried_into_next_state(self):
        with self.assertRaises(ValueError):
            ObservedVisit(0, STATE, TREATMENT_ARMS[0], .5, ("progression",), "next_observed", STATE)

    def test_observed_prefix_cannot_continue_after_loss(self):
        first = ObservedVisit(0, STATE, TREATMENT_ARMS[0], .5, (), "lost_followup", None)
        second = ObservedVisit(1, STATE, TREATMENT_ARMS[0], .5, (), "lost_followup", None)
        with self.assertRaises(ValueError):
            ObservedPatient("broken", (first, second))

    def test_latent_trajectories_rejected_by_estimation(self):
        with self.assertRaises(ValueError):
            fit_evaluator(generate_complete(30, 900), constant_policy())

    def test_duplicate_patient_ids_rejected(self):
        data = cohort(2, 910)
        with self.assertRaises(ValueError):
            validate_cohort([data[0], data[0]])


class BenefitSimulationTests(unittest.TestCase):
    def test_masking_never_changes_clinical_history(self):
        full = generate_complete(100, 920)
        snapshot = repr(full)
        no_loss, loss = observe(full, 921, 0.), observe(full, 921, .7)
        self.assertEqual(snapshot, repr(full))
        self.assertLess(sum(len(p.visits) for p in loss), sum(len(p.visits) for p in no_loss))
        for complete, patient in zip(full, loss):
            for truth, visit in zip(complete.steps, patient.visits):
                self.assertEqual((truth.action, truth.utility, truth.events), (visit.action, visit.utility, visit.events))
            if patient.visits[-1].followup == "lost_followup":
                self.assertIsNone(patient.visits[-1].next_state)

    def test_clinical_death_absorbs_but_toxicity_is_not_loss(self):
        class EventRng:
            def gauss(self, mu, sd):
                return mu
            def random(self):
                return 0.
        step = clinical_step(STATE, TREATMENT_ARMS[0], 0, EventRng())
        self.assertEqual(step.utility, -1.)
        self.assertIn("death", step.events)
        self.assertIsNone(step.next_state)
        self.assertIn("serious_toxicity", step.events)
        self.assertIn("treatment_discontinued", step.events)

    def test_loss_parameter_validation_even_at_terminal_stage(self):
        for loss in (-1., float("nan"), True, 2.):
            with self.subTest(loss=loss), self.assertRaises(ValueError):
                rollout(STATE, TREATMENT_ARMS[0], 2, constant_policy(), 1, 2, loss)
        with self.assertRaises(ValueError):
            observe([], -1, .25)

    def test_primary_rollout_invariant_to_loss(self):
        policy = constant_policy()
        for seed in range(25):
            total, _ = rollout(STATE, TREATMENT_ARMS[0], 0, policy, seed, seed+30, 0.)
            masked_total, _ = rollout(STATE, TREATMENT_ARMS[0], 0, policy, seed, seed+30, .7)
            self.assertEqual(total, masked_total)

    def test_no_loss_supplementary_and_primary_values_coincide(self):
        policy = constant_policy()
        reference = evaluate_reference(STATE, 0, policy, BenefitTarget(policy.fingerprint), draws=32, loss_level=0.)
        for pair in reference["pairs"]:
            self.assertEqual(pair["patient_benefit"], pair["observed_program_utility"])

    def test_reference_is_stochastic_and_terminal_matches_direct_sampling(self):
        policy = constant_policy()
        reference = evaluate_reference(STATE, 2, policy, BenefitTarget(policy.fingerprint), draws=64, seed=940)
        a, b = reference["pairs"][0]["arm"], reference["pairs"][0]["comparator"]
        expected = [clinical_step(STATE, a, 2, random.Random(940*1000003+i)).utility-
                    clinical_step(STATE, b, 2, random.Random(940*1000003+i)).utility for i in range(64)]
        self.assertEqual(reference["pairs"][0]["patient_benefit"], summarize_draws(expected))

    def test_mc_se_uses_paired_differences(self):
        result = summarize_draws([.1, .1, .1])
        self.assertAlmostEqual(result["mean"], .1)
        self.assertAlmostEqual(result["mc_se"], 0.)
        with self.assertRaises(ValueError):
            summarize_draws([1.])

    def test_reference_rejects_mismatched_policy(self):
        with self.assertRaises(ValueError):
            evaluate_reference(STATE, 1, constant_policy(), BenefitTarget(constant_policy(1).fingerprint), 2)

    def test_observation_model_no_loss_is_one(self):
        data = cohort(100, 950, 0.)
        model = ObservationModel(data)
        self.assertEqual(model.constant, 1.)
        self.assertEqual(model.diagnostics["floor_count"], 0)

    def test_invalid_assignment_mode_rejected(self):
        with self.assertRaises(ValueError):
            generate_complete(100, 1, "clinical")


class BenefitEstimatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.anchor = cohort(1000, 310011, .25, "randomized")
        cls.policy = learn_policy(cls.anchor)
        cls.training = cohort(1000, 310012, .25, "randomized")
        cls.validation = cohort(240, 310013, .25, "randomized")
        cls.selected, cls.models, cls.info = select_model(cls.training, cls.validation, cls.policy)

    def test_models_share_the_same_unscaled_target(self):
        self.assertEqual(self.models["linear"].target, self.models["nonlinear"].target)
        coefficients = tuple(tuple(tuple([2.]+[0.]*13) for _ in range(6)) for _ in range(3))
        fixed = replace(self.models["linear"], parameters=coefficients)
        self.assertEqual(set(fixed.values(STATE, 0).values()), {2.})

    def test_selection_uses_reserved_validation_patients(self):
        self.assertEqual(self.info["selection_patients"], 240)
        self.assertIn(self.info["selected"], self.models)
        self.assertFalse(set(self.selected.training_ids) & {p.patient_id for p in self.validation})

    def test_policy_and_training_overlap_rejected(self):
        with self.assertRaises(ValueError):
            fit_evaluator(self.anchor, self.policy)

    def test_training_and_selection_overlap_rejected(self):
        with self.assertRaises(ValueError):
            select_model(self.training, self.training, self.policy)

    def test_raw_support_failure_is_not_trimmed_or_clipped(self):
        from types import SimpleNamespace
        unsupported = SimpleNamespace(fit=SimpleNamespace(converged=True),
                                      probabilities=lambda state: {a: .001 for a in TREATMENT_ARMS})
        with patch("treatmentrx.estimation.patient_benefit.fit_evaluator", side_effect=lambda rows, policy, spec: self.models[spec]), \
                patch("treatmentrx.estimation.patient_benefit.PropensityModel", return_value=unsupported):
            with self.assertRaisesRegex(ValueError, "240/240 patients; no post hoc trimming"):
                select_model(self.training, self.validation, self.policy)

    def test_bootstrap_checks_overlap_before_relabeling(self):
        with self.assertRaises(ValueError):
            patient_bootstrap(self.training, self.training, self.policy, 2, 1)

    def test_mismatched_target_cannot_be_ensembled(self):
        other = replace(self.models["nonlinear"], target=BenefitTarget(constant_policy().fingerprint))
        with self.assertRaises(ValueError):
            aligned_average([self.selected, other], [1., 1.], STATE, 0)

    def test_same_target_ensemble_equals_arithmetic_average(self):
        predicted = aligned_average(tuple(self.models.values()), [1., 1.], STATE, 0)
        for arm in predicted:
            self.assertAlmostEqual(predicted[arm], mean(m.values(STATE, 0)[arm] for m in self.models.values()))

    def test_bootstrap_keeps_whole_patients_and_reselects(self):
        calls = []
        def selector(train, valid, policy):
            self.assertIs(policy, self.policy)
            self.assertEqual(len({p.patient_id for p in train}), len(self.training))
            self.assertTrue(all(p.visits in [q.visits for q in self.training] for p in train))
            self.assertTrue(all(p.visits in [q.visits for q in self.validation] for p in valid))
            calls.append(1)
            return self.selected, self.models, {"selected": self.selected.specification}
        with patch("treatmentrx.estimation.patient_benefit.select_model", side_effect=selector):
            fits, info = patient_bootstrap(self.training, self.validation, self.policy, 2, 2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(fits), 2)
        self.assertTrue(info["conditional_on_frozen_policy"])

    def test_failed_bootstrap_draws_invalidate_intervals(self):
        with patch("treatmentrx.estimation.patient_benefit.select_model", side_effect=ValueError("unsupported")):
            fits, info = patient_bootstrap(self.training, self.validation, self.policy, 2, 2)
        self.assertEqual(fits, [])
        self.assertEqual(len(info["failures"]), 2)
        self.assertFalse(info["valid_for_interval_diagnostic"])

    def test_estimator_module_has_no_reference_or_simulator_import(self):
        import treatmentrx.estimation.patient_benefit as module
        tree = ast.parse(Path(module.__file__).read_text())
        imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        self.assertFalse(any("simulation" in (name or "") or "feedback" in (name or "") for name in imports))

    def test_current_death_reward_not_discarded_in_backward_fit(self):
        import treatmentrx.estimation.patient_benefit as module
        captured = []
        real_fit = module._fit_actions
        def capture(visits, targets, specification):
            for visit, target in zip(visits, targets):
                if "death" in visit.events:
                    captured.append(target)
            return real_fit(visits, targets, specification)
        with patch.object(module, "_fit_actions", side_effect=capture):
            fit_evaluator(self.training, self.policy)
        self.assertTrue(captured)
        self.assertEqual(set(captured), {-1.})


class BenefitStudyTests(unittest.TestCase):
    def test_interval_keeps_reference_numerical_error_separate(self):
        narrow = interval_diagnostic(.1, [.09, .1, .11], {"mean": .1, "mc_se": .001}, 15, True)
        wide = interval_diagnostic(.1, [.09, .1, .11], {"mean": .1, "mc_se": 1.}, 15, True)
        self.assertEqual(narrow["se"], wide["se"])
        self.assertEqual(narrow["reference_band_classification"], "reference_band_contained")
        self.assertEqual(wide["reference_band_classification"], "reference_boundary_ambiguous")

    def test_partial_or_degenerate_bootstrap_has_no_interval(self):
        ref = {"mean": .1, "mc_se": .001}
        self.assertFalse(interval_diagnostic(.1, [.09, .1], ref, 15, False)["available"])
        self.assertFalse(interval_diagnostic(.1, [.1, .1], ref, 15, True)["available"])

    def test_study_writes_protocol_before_data_and_retains_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"study.json"
            def fail(*args, **kwargs):
                self.assertTrue(path.with_suffix(".protocol.json").exists())
                raise ValueError("deliberate failed anchor fit")
            with patch("treatmentrx.feedback.patient_benefit_study.cohort", side_effect=fail):
                result = run_study(path, StudyConfig(policy_n=2))
            self.assertEqual(result["status"], "study_failed")
            self.assertEqual(json.loads(path.read_text())["error"], "deliberate failed anchor fit")
            self.assertFalse(result["clinical_release"])
            self.assertIsNone(result["recommended_action"])

    def test_study_cannot_overwrite_protocol(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"study.json"
            path.with_suffix(".protocol.json").touch()
            with self.assertRaises(ValueError):
                run_study(path)

    def test_failed_fits_stay_in_summary_denominator(self):
        result = summarize_fits([{"assignment": "observational", "loss_level": .25, "status": "fit_failed"}])
        failed = result[-1]
        self.assertEqual(failed["planned_fits"], 1)
        self.assertEqual(failed["families_planned"], 9)
        self.assertEqual(failed["families_available"], 0)
        self.assertIsNone(failed["family_containment_rate"])

    def test_invalid_run_sizes_and_seeds_rejected(self):
        for changes in ({"seed": -1}, {"reference_draws": 1}, {"replications": 1000}, {"training_n": True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                StudyConfig(**changes)


if __name__ == "__main__":
    unittest.main()
