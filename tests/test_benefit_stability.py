"""Checks for observed-label assignment tuning and grouped augmentation."""
from __future__ import annotations

import ast
from dataclasses import replace
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.benefit_assignment import (
    AssignmentSpec, FrozenAssignment, assignment_basis, audit_assignment,
    fit_assignment, fold_number, probability_scores, select_assignment,
)
from treatmentrx.estimation.benefit_continuation import (
    assert_partitions, augmentation, bootstrap_variants, bridge_design,
    fit_augmented_candidates, fit_variants,
)
from treatmentrx.estimation.patient_benefit import learn_policy, select_model
from treatmentrx.feedback.benefit_stability import StabilityConfig, run, study_summary
from treatmentrx.patient_benefit import BenefitState
from treatmentrx.simulation.patient_benefit import cohort


class AssignmentStabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = cohort(350, 831001, .25, "randomized")
        cls.frozen, cls.selection = select_assignment(cls.data)

    def test_specification_requires_known_basis_and_positive_ridge(self):
        for change in ({"ridge": 0.}, {"ridge": True}, {"ridge": float("nan")}, {"basis": "oracle"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                AssignmentSpec(**change)

    def test_frozen_specification_tracks_development_identity(self):
        self.assertEqual(len(self.frozen.development_ids), 350)
        self.assertEqual(self.frozen.fingerprint, self.selection["fingerprint"])
        self.assertNotEqual(self.frozen.fingerprint, replace(self.frozen, development_ids=("other",)).fingerprint)

    def test_development_selection_retains_all_candidates_and_folds(self):
        self.assertEqual(len(self.selection["candidates"]), 6)
        self.assertTrue(any(c["cv_log_loss"] is not None for c in self.selection["candidates"]))
        self.assertEqual(self.selection["selected"], min((c for c in self.selection["candidates"] if c["cv_log_loss"] is not None), key=lambda c:c["cv_log_loss"])["specification"])

    def test_audit_cannot_reuse_development_patients(self):
        with self.assertRaises(ValueError):
            audit_assignment(self.data, self.data, self.frozen)

    def test_audit_requires_matching_development_record(self):
        with self.assertRaises(ValueError):
            audit_assignment(self.data[:300], cohort(20, 831002), self.frozen)

    def test_lean_features_retain_feasibility_history(self):
        state = BenefitState((5.,30.,1.,0.,80.,30.),True,(TREATMENT_ARMS[0],))
        self.assertEqual(len(assignment_basis(state, AssignmentSpec("lean",4.))),11)
        self.assertEqual(len(assignment_basis(state, AssignmentSpec("full",4.))),14)
        self.assertNotEqual(assignment_basis(state, AssignmentSpec("lean",4.)),assignment_basis(replace(state,discontinued_arms=()), AssignmentSpec("lean",4.)))

    def test_assignment_fit_does_not_read_reward_values(self):
        changed = [replace(p, visits=tuple(replace(v, utility=.123 if "death" not in v.events else -1.) for v in p.visits)) for p in self.data]
        original = fit_assignment(self.data, self.frozen.specification)
        altered = fit_assignment(changed, self.frozen.specification)
        self.assertEqual(original.fit.coefficients, altered.fit.coefficients)

    def test_assignment_probabilities_preserve_structural_zero(self):
        fitted = fit_assignment(self.data, self.frozen.specification)
        state = BenefitState((5.,30.,1.,0.,25.,100.))
        ps = fitted.probabilities(state)
        self.assertEqual(ps["JAK-inhibitor"],0.)
        self.assertEqual(ps["methotrexate-optimization"],0.)
        self.assertAlmostEqual(sum(ps.values()),1.)

    def test_independent_probability_scores_use_all_patients(self):
        data = cohort(50, 831003)
        scores = probability_scores(data, fit_assignment(self.data, self.frozen.specification))
        self.assertEqual(scores["patients"],50)
        self.assertEqual(len(scores["log_losses"]),50)
        self.assertGreater(scores["log_loss"],0.)
        self.assertIn("reliability_feasible_actions_only", scores)


class AugmentationIdentityTests(unittest.TestCase):
    def test_no_loss_cancels_the_bridge(self):
        self.assertAlmostEqual(augmentation(.4, 200., 1.2, 1.), 1.6)

    def test_missing_future_uses_bridge_not_zero(self):
        self.assertAlmostEqual(augmentation(.4, 1.2, None, .8),1.6)

    def test_death_keeps_reward_and_zero_future(self):
        self.assertEqual(augmentation(-1., 200., None, .8, terminal=True),-1.)

    def test_correct_observation_probability_cancels_bridge_error(self):
        p=.7
        expected=p*augmentation(.4,20.,1.2,p)+(1-p)*augmentation(.4,20.,None,p)
        self.assertAlmostEqual(expected,1.6)

    def test_correct_bridge_cancels_mean_residual_with_wrong_probability(self):
        observed_mean=(augmentation(.4,2.,1.,.6)+augmentation(.4,2.,3.,.6))/2
        expected=.8*observed_mean+.2*augmentation(.4,2.,None,.6)
        self.assertAlmostEqual(expected,2.4)

    def test_fold_identity_is_stable_across_repeated_patients(self):
        self.assertEqual(fold_number("patient-1",2),fold_number("patient-1",2))
        self.assertEqual(set(fold_number(str(i),2) for i in range(30)),{0,1})


class ContinuationStabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy=learn_policy(cohort(1000,832001,.25,"randomized"))
        cls.training=cohort(1000,832002,.25,"randomized")
        cls.validation=cohort(240,832003,.25,"randomized")
        cls.assignment=FrozenAssignment(AssignmentSpec("lean",4.),("reserved-assignment-development",))
        cls.results=fit_variants(cls.training,cls.validation,cls.policy,cls.assignment)

    def test_all_variants_keep_same_target(self):
        self.assertTrue(all(r["status"]=="fit_completed" for r in self.results.values()), self.results)
        targets=[r["selected"].target for r in self.results.values()]
        self.assertTrue(all(t==targets[0] for t in targets))

    def test_baseline_matches_previous_implementation(self):
        selected,_,info=select_model(self.training,self.validation,self.policy)
        revised=self.results["baseline"]
        self.assertEqual(info["selected"],revised["selection"]["selected"])
        state=self.training[0].visits[0].state
        self.assertEqual(selected.values(state,0),revised["selected"].values(state,0))
        for name in info["contrast_risk"]:
            self.assertAlmostEqual(info["contrast_risk"][name],revised["selection"]["contrast_risk"][name])

    def test_crossfit_nuisances_are_patient_disjoint(self):
        model=self.results["augmented_continuation"]["selected"]
        for fold in model.diagnostics["folds"]:
            self.assertFalse(set(fold["training_groups"]) & set(fold["heldout_groups"]))
        self.assertFalse(model.diagnostics["global_double_robustness_claim"])

    def test_bridge_has_only_current_observed_inputs(self):
        visit=next(v for p in self.training for v in p.visits if v.followup=="next_observed")
        self.assertEqual(len(bridge_design(visit)),32)
        lost=replace(visit,followup="lost_followup",next_state=None)
        self.assertEqual(bridge_design(visit),bridge_design(lost))

    def test_terminal_values_are_unchanged_by_augmentation(self):
        state=self.training[0].visits[0].state
        for spec in ("linear","nonlinear"):
            self.assertEqual(self.results["baseline"]["models"][spec].values(state,2),self.results["augmented_continuation"]["models"][spec].values(state,2))

    def test_assignment_development_overlap_rejected(self):
        frozen=replace(self.assignment,development_ids=(self.training[0].patient_id,))
        with self.assertRaises(ValueError):
            assert_partitions(self.training,self.validation,self.policy,frozen)

    def test_origin_alias_cannot_hide_reserved_patients(self):
        origins={p.patient_id:p.patient_id for p in self.training}
        origins[self.training[0].patient_id]=self.assignment.development_ids[0]
        with self.assertRaises(ValueError):
            fit_variants(self.training,self.validation,self.policy,self.assignment,origins)

    def test_group_mapping_must_cover_all_training_patients(self):
        with self.assertRaises(ValueError):
            fit_augmented_candidates(self.training,self.policy,{})

    def test_bootstrap_keeps_failure_counts_and_original_groups(self):
        calls=[]
        def fail(train,valid,policy,assignment,origins):
            calls.append(origins)
            original={p.patient_id:p.visits for p in self.training}
            self.assertEqual(set(origins),{p.patient_id for p in train})
            self.assertTrue(all(original[origins[p.patient_id]]==p.visits for p in train))
            return {n:{"status":"fit_failed","error":"deliberate"} for n in self.results}
        with patch("treatmentrx.estimation.benefit_continuation.fit_variants",side_effect=fail):
            fits,info=bootstrap_variants(self.training,self.validation,self.policy,self.assignment,2,832004)
        self.assertEqual(len(calls),2)
        for name in fits:
            self.assertEqual(fits[name],[])
            self.assertEqual(len(info[name]["failures"]),2)
            self.assertFalse(info[name]["valid_for_interval_diagnostic"])

    def test_estimation_modules_cannot_import_reference_or_simulation(self):
        import treatmentrx.estimation.benefit_assignment as assignment
        import treatmentrx.estimation.benefit_continuation as continuation
        for module in (assignment,continuation):
            tree=ast.parse(Path(module.__file__).read_text())
            imports=[n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
            self.assertFalse(any("simulation" in (n or "") or "feedback" in (n or "") for n in imports))


class StabilityStudyTests(unittest.TestCase):
    def test_protocol_precedes_data_and_failed_study_is_saved(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"study.json"
            def fail(*args,**kwargs):
                self.assertTrue(path.with_suffix(".protocol.json").exists())
                raise ValueError("failed development")
            with patch("treatmentrx.feedback.benefit_stability.cohort",side_effect=fail):
                result=run(path)
            self.assertEqual(result["status"],"study_failed")
            self.assertFalse(json.loads(path.read_text())["clinical_release"])
            self.assertIsNone(result["recommended_action"])

    def test_existing_results_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"study.json"
            path.touch()
            with self.assertRaises(ValueError):
                run(path)

    def test_bootstraps_after_failed_point_fits_stay_in_denominator(self):
        records=[{"method":"baseline","assignment":"observational","loss_level":.25,
                  "status":"fit_failed","bootstrap":{"requested":19,"completed":4}}]
        cell=study_summary(records)["baseline"][-1]
        self.assertEqual(cell["all_attempted_bootstrap_draws"],19)
        self.assertEqual(cell["all_completed_bootstrap_draws"],4)
        self.assertEqual(cell["failed_point_fits"],1)

    def test_invalid_configuration_is_rejected(self):
        for change in ({"seed":-1},{"assignment_development_n":299},{"replications":1000}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                StabilityConfig(**change)


if __name__=="__main__":
    unittest.main()
