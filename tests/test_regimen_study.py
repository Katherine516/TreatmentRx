"""Dose identity, leakage barriers, policy selection and conservative release."""
from __future__ import annotations

import copy
import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from treatmentrx.data.fhir import FHIRAdapter
from treatmentrx.data.stages import StageHistoryBuilder
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.estimation.model_registry import FeatureDesign, MANDATORY, ModelSpec, candidate_registry
from treatmentrx.estimation.q_learning import QLearningModel
from treatmentrx.estimation.regimen_study import (
    choose, example_patient, fit_library, folds, load_bundle, partitions, save_bundle,
    train_study, validate_cohort, write_report,
)
from treatmentrx.regimens import ActionSpec, parse_exposure, resolve_exposure
from treatmentrx.simulation.dose_cohort import ARMS, A_HIGH, A_LOW, CATALOG, feasible_actions, synthetic_cohort


def prescription(value=5, unit="mg"):
    return {"resourceType": "MedicationRequest", "id": "order-1", "startDay": 0,
            "medicationCodeableConcept": {"text": "Fictional A"},
            "dosageInstruction": [{"doseAndRate": [{"doseQuantity": {"value": value, "code": unit}}],
                                   "route": {"text": "oral"}, "timing": {"repeat": {
                                       "frequency": 1, "period": 1, "periodUnit": "d"}}}]}


class ExposureTests(unittest.TestCase):
    def test_doses_have_distinct_stable_action_ids(self):
        self.assertNotEqual(CATALOG[0].action_id, CATALOG[1].action_id)
        self.assertEqual(CATALOG[0].action_id, replace(CATALOG[0]).action_id)

    def test_action_changes_version_when_schedule_changes(self):
        self.assertNotEqual(CATALOG[0].action_id, replace(CATALOG[0], frequency_per_day=2).action_id)

    def test_invalid_amounts_are_rejected(self):
        for amount in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                replace(CATALOG[0], amount=amount)

    def test_mass_conversion_is_exact_and_source_retained(self):
        dose = parse_exposure(prescription(.005, "g"), "Fictional A")
        self.assertEqual((dose.amount, dose.unit, dose.frequency_per_day), (5, "mg", 1))
        self.assertEqual((dose.source, dose.source_id, dose.day), ("prescribed", "order-1", 0))

    def test_resolver_requires_exact_protocol_action(self):
        low = parse_exposure(prescription(), "Fictional A")
        self.assertEqual(resolve_exposure(low, CATALOG, duration_days=90, formulation="tablet"), A_LOW)
        with self.assertRaises(ValueError):
            resolve_exposure(replace(low, amount=7), CATALOG, duration_days=90, formulation="tablet")
        with self.assertRaises(ValueError):
            resolve_exposure(low, CATALOG, duration_days=30, formulation="tablet")

    def test_missing_dose_never_defaults(self):
        self.assertEqual(parse_exposure({"dose": "5 mg"}, "Fictional A").status, "unresolved")

    def test_weight_based_prn_ranges_and_complex_doses_stay_unresolved(self):
        cases = [prescription(5, "mg/kg")]
        prn = prescription()
        prn["dosageInstruction"][0]["asNeededBoolean"] = True
        cases.append(prn)
        taper = prescription()
        taper["dosageInstruction"] *= 2
        cases.append(taper)
        ranged = prescription()
        ranged["dosageInstruction"][0]["doseAndRate"] = [{"doseRange": {"low": 5, "high": 10}}]
        cases.append(ranged)
        malformed = prescription()
        malformed["dosageInstruction"][0]["timing"] = None
        cases.append(malformed)
        bounded = prescription()
        bounded["dosageInstruction"][0]["timing"]["repeat"]["boundsPeriod"] = {"start": "2020-01-01"}
        cases.append(bounded)
        for case in cases:
            self.assertEqual(parse_exposure(case, "Fictional A").status, "unresolved")

    def test_dose_survives_fhir_and_stage_construction(self):
        bundle = sample_ra_bundle()
        for entry in bundle["entry"]:
            r = entry["resource"]
            if r.get("resourceType") == "MedicationRequest":
                r["dosageInstruction"] = prescription()["dosageInstruction"]
        patient = FHIRAdapter().parse_bundle(bundle)
        stages = StageHistoryBuilder().build(patient)
        self.assertTrue(stages)
        self.assertEqual(stages[0].exposure, patient.medications[0].exposure)
        self.assertEqual(stages[0].exposure.amount, 5)

    def test_prescribed_and_realized_doses_are_separate(self):
        bundle = sample_ra_bundle()
        dispense = prescription(10)
        dispense["resourceType"] = "MedicationDispense"
        bundle["entry"].append({"resource": dispense})
        patient = FHIRAdapter().parse_bundle(bundle)
        self.assertEqual(patient.realized_exposures[0].amount, 10)
        self.assertEqual(patient.realized_exposures[0].source, "dispensed")
        self.assertNotEqual(patient.medications[0].exposure.amount, 10)


class RegistryAndDesignTests(unittest.TestCase):
    def test_registry_contains_16_unique_implementations(self):
        registry = candidate_registry()
        self.assertEqual(len(registry), 16)
        self.assertEqual(len({s.model_id for s in registry}), 16)
        self.assertEqual(len({s.algorithm for s in registry}), 4)

    def test_all_nuisance_models_retain_confounders(self):
        cohort = synthetic_cohort(20)
        for spec in candidate_registry():
            design = FeatureDesign.fit(cohort, spec.feature_set)
            self.assertTrue(set(MANDATORY).issubset(design.free_names))

    def test_missing_confounder_is_not_imputed(self):
        row = example_patient()
        del row["age"]
        with self.assertRaisesRegex(ValueError, "mandatory"):
            FeatureDesign.validate(row)

    def test_preprocessing_is_frozen_on_training_rows(self):
        design = FeatureDesign.fit(synthetic_cohort(15), "history")
        means = dict(design.means)
        design.free(dict(example_patient(), age=1000))
        self.assertEqual(means, design.means)

    def test_partitions_are_patient_disjoint(self):
        parts = partitions(synthetic_cohort(120), 43)
        ids = [set(p.patient_index for p in part) for part in parts]
        self.assertEqual(sum(map(len, ids)), 120)
        self.assertFalse(ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])

    def test_bootstrap_duplicates_never_cross_a_fold(self):
        cohort = synthetic_cohort(12)
        for train, validation in folds(cohort + cohort):
            self.assertFalse({p.patient_index for p in train} & {p.patient_index for p in validation})

    def test_censored_or_duplicate_cohorts_are_rejected(self):
        cohort = synthetic_cohort(12)
        for invalid in (cohort + cohort[:1], [replace(cohort[0], censored=True)]):
            with self.assertRaises(ValueError):
                validate_cohort(invalid)

    def test_unknown_models_are_rejected(self):
        with self.assertRaises(ValueError):
            ModelSpec("pretend-neural-net", "history")

    def test_unsafe_high_dose_is_excluded(self):
        self.assertNotIn(A_HIGH, feasible_actions(dict(example_patient(), renal=.3)))

    def test_q_backups_use_the_feasible_menu(self):
        cohort = synthetic_cohort(20)
        design = FeatureDesign.fit(cohort, "clinical")
        model = QLearningModel(cohort, arms=ARMS, reference_arm=A_LOW,
                               feature_design=design, feasible_actions=feasible_actions,
                               use_ipcw=False, compute_covariance=False)
        features = dict(example_patient(), renal=.3)
        free, blips = model._future_terms(features, 1)
        self.assertEqual(len(blips), 2)
        self.assertNotEqual(model.recommend(features, 1), A_HIGH)
        self.assertEqual(set(model.blip_parameters(A_HIGH)), set(design.blip_names))


class StudyIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs = (ModelSpec("q_stage", "clinical"), ModelSpec("dwols_stage", "history"))
        cls.bundle = train_study(n=120, seed=42, bootstrap=1, nested=False, specs=cls.specs)

    def test_case_is_review_never_a_clinical_recommendation(self):
        result = self.bundle.decide(example_patient())
        self.assertEqual(result["status"], "review")
        self.assertIsNone(result["recommended_action"])
        self.assertFalse(result["minimum_benefit_rule"]["passed"])
        self.assertIsNone(result["minimum_benefit_rule"]["simultaneous_lower_bounds"])

    def test_final_test_and_calibration_never_fit(self):
        expected, _, _ = partitions(synthetic_cohort(120), 43)
        allowed = {p.patient_index for p in expected}
        from treatmentrx.estimation import regimen_study
        original = regimen_study.fit_library
        def guarded(cohort, specs):
            self.assertTrue({p.patient_index for p in cohort} <= allowed)
            return original(cohort, specs)
        with patch.object(regimen_study, "fit_library", side_effect=guarded):
            regimen_study.train_study(n=120, seed=42, bootstrap=0, nested=True, specs=self.specs[:1])

    def test_all_models_propose_explicit_doses(self):
        proposals = self.bundle.decide(example_patient())["model_proposals"]
        self.assertEqual(set(proposals), {s.model_id for s in self.specs})
        for proposal in proposals.values():
            self.assertIn(proposal["action"], ARMS)

    def test_safety_is_applied_before_each_model_proposal(self):
        result = self.bundle.decide(dict(example_patient(), renal=.3))
        self.assertNotIn(A_HIGH, result["feasible_actions"])
        for proposal in result["model_proposals"].values():
            self.assertNotEqual(proposal["action"], A_HIGH)

    def test_missing_covariates_and_unknown_stage_rejected(self):
        with self.assertRaises(ValueError):
            self.bundle.decide({})
        with self.assertRaises(ValueError):
            self.bundle.decide(example_patient(), 20)

    def test_selection_bootstrap_does_not_claim_calibration(self):
        result = self.bundle.decide(example_patient())
        self.assertEqual(sum(result["bootstrap_selection_counts"].values()), result["bootstrap_replicates"])
        self.assertFalse(self.bundle.manifest["calibration"]["effect_interval_calibrated"])

    def test_response_does_not_mutate_frozen_weights(self):
        result = self.bundle.decide(example_patient())
        result["frozen_weights"].clear()
        self.assertTrue(self.bundle.weights)

    def test_ood_and_local_support_are_reported(self):
        result = self.bundle.decide(dict(example_patient(), age=1000))
        self.assertTrue(any("outside" in reason for reason in result["reasons"]))
        self.assertEqual(result["supported_actions"], [])

    def test_artifact_roundtrip_preserves_decision_without_fitting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "frozen.json"
            save_bundle(self.bundle, path)
            with patch("treatmentrx.estimation.regimen_study.fit_library", side_effect=AssertionError("must not retrain")):
                loaded = load_bundle(path)
                self.assertEqual(loaded.decide(example_patient()), self.bundle.decide(example_patient()))

    def test_artifact_tampering_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "frozen.json"
            save_bundle(self.bundle, path)
            envelope = json.loads(path.read_text())
            envelope["data"]["weights"] = {}
            path.write_text(json.dumps(envelope))
            with self.assertRaises(ValueError):
                load_bundle(path)

    def test_case_report_contains_real_model_ids_and_research_warning(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_report(self.bundle, Path(directory) / "case.html")
            report = path.read_text()
            self.assertIn("Synthetic research only", report)
            self.assertIn(self.specs[0].model_id, report)
            self.assertTrue(path.with_suffix(".model.json").exists())

    def test_orchestrator_explicit_research_entry_point(self):
        from treatmentrx.orchestrator import TreatmentRxOrchestrator
        result = TreatmentRxOrchestrator.legacy_ra().run_regimen_research(self.bundle, example_patient())
        self.assertTrue(result["research_only"])
