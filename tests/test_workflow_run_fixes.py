"""Regressions reproduced by the end-to-end workflow audit."""
from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from treatmentrx.data.fhir import FHIRAdapter
from treatmentrx.estimation.model_registry import ModelSpec
from treatmentrx.estimation.regimen_study import (
    evaluate_policy, example_patient, load_bundle, nuisance_model, save_bundle,
    select_policy, train_study, write_report,
)
from treatmentrx.regimens import parse_exposure
from treatmentrx.simulation.dose_cohort import A_HIGH, A_LOW, CATALOG, synthetic_cohort


def order(name="Fictional A", identifier="a"):
    return dict(resourceType="MedicationRequest", id=identifier, startDay=0,
                medicationCodeableConcept={"text": name}, dosageInstruction=[dict(
                    doseAndRate=[{"doseQuantity": {"value": 5, "code": "mg"}}],
                    route={"text": "oral"}, timing={"repeat": {"frequency": 1, "period": 1, "periodUnit": "d"}})])


class IngestionRegressionTests(unittest.TestCase):
    def test_negative_components_cannot_cancel_into_valid_schedule(self):
        r = order()
        r["dosageInstruction"][0]["timing"]["repeat"].update(frequency=-1, period=-1)
        self.assertEqual(parse_exposure(r, "A").status, "unresolved")

    def test_numeric_booleans_and_fractional_frequency_rejected(self):
        self.assertEqual(CATALOG[0].action_id, replace(CATALOG[0], amount=5.0, frequency_per_day=1.0).action_id)
        for duration in (True, float("nan"), float("inf"), 1.5):
            with self.assertRaises(ValueError):
                replace(CATALOG[0], duration_days=duration)
        for frequency in (True, .5, "1", float("inf")):
            r = order()
            r["dosageInstruction"][0]["timing"]["repeat"]["frequency"] = frequency
            self.assertEqual(parse_exposure(r, "A").status, "unresolved")

    def test_malformed_route_is_unresolved_without_crashing(self):
        for route in ({"coding": None}, {"coding": [1]}, {"text": 5}, {"text": "  "}):
            r = order()
            r["dosageInstruction"][0]["route"] = route
            self.assertEqual(parse_exposure(r, "A").status, "unresolved")

    def _patient(self, orders, supply):
        return FHIRAdapter().parse_bundle({"entry": [{"resource": r} for r in
            [{"resourceType": "Patient", "id": "p"}] + orders + supply]})

    def test_concurrent_orders_do_not_share_unrelated_supply(self):
        supply = dict(resourceType="MedicationDispense", medicationCodeableConcept={"text": "Fictional B"},
                      whenHandedOverDay=1, daysSupply=30)
        p = self._patient([order(), order("Fictional B", "b")], [supply])
        self.assertIsNone(p.medications[0].dispensed_name)
        self.assertEqual(p.medications[1].dispensed_name, "Fictional B")

    def test_explicit_substitution_link_is_preserved(self):
        supply = dict(resourceType="MedicationDispense", medicationCodeableConcept={"text": "Fictional B"},
                      whenHandedOverDay=1, daysSupply=30,
                      authorizingPrescription=[{"reference": "MedicationRequest/a"}])
        p = self._patient([order(), order("Fictional B", "b")], [supply])
        self.assertEqual(p.medications[0].dispensed_name, "Fictional B")
        self.assertIsNone(p.medications[1].dispensed_name)

    def test_ambiguous_same_drug_orders_do_not_invent_adherence(self):
        supply = dict(resourceType="MedicationDispense", medicationCodeableConcept={"text": "Fictional A"},
                      whenHandedOverDay=1, daysSupply=30)
        p = self._patient([order(), order(identifier="a2")], [supply])
        self.assertTrue(all(m.dispensed_days_supply is None for m in p.medications))


class StudyRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs = (ModelSpec("q_stage", "clinical"), ModelSpec("dwols_stage", "history"))
        cls.study = train_study(120, 42, 0, False, cls.specs)

    def test_stage_requires_integer_not_bool_or_float(self):
        for stage in (True, False, 0.0, 1.5, "0"):
            with self.assertRaises(ValueError):
                self.study.decide(example_patient(), stage)

    def test_registry_order_cannot_change_policy_value(self):
        cohort = synthetic_cohort(30, 45)
        b = self.study
        first = evaluate_policy(cohort, b.models, b.propensity, b.weights)
        last = evaluate_policy(cohort, dict(reversed(list(b.models.items()))), b.propensity, b.weights)
        self.assertEqual(first, last)

    def test_evaluation_rejects_empty_cohort(self):
        b = self.study
        with self.assertRaises(ValueError):
            evaluate_policy([], b.models, b.propensity, b.weights)

    def test_zero_propensity_only_blocks_a_matching_target_action(self):
        b = self.study
        cohort = synthetic_cohort(30, 45)
        probabilities = {a: (0. if a == A_HIGH else .5) for a in b.propensity[0].arms}
        with patch("treatmentrx.estimation.regimen_study.raw_probabilities", return_value=probabilities):
            result = evaluate_policy(cohort, b.models, b.propensity, {"fixed:"+A_LOW: 1.})
            self.assertEqual(result["n"], len(cohort))
            with self.assertRaisesRegex(ValueError, "zero fitted"):
                evaluate_policy(cohort, b.models, b.propensity, {"fixed:"+A_HIGH: 1.})

    def test_zero_matching_paths_cannot_win_selection(self):
        def unsupported(*args):
            return dict(scores=[1., 2., 3.], low_support_decisions=0,
                        path_weights=[0., 0., 0.], propensity_converged=True)
        with patch("treatmentrx.estimation.regimen_study.evaluate_policy", side_effect=unsupported):
            winner, _, ranking = select_policy(synthetic_cohort(30), self.specs)
        self.assertEqual(winner, "fixed:" + A_LOW)
        self.assertFalse(ranking[winner]["selection_support_passed"])
        self.assertEqual(ranking[winner]["sequential_ess"], 0)

    def test_nonconverged_propensities_cannot_pass_selection(self):
        def unconverged(*args):
            return dict(scores=[1.]*10, low_support_decisions=0,
                        path_weights=[1.]*10, propensity_converged=False)
        with patch("treatmentrx.estimation.regimen_study.evaluate_policy", side_effect=unconverged):
            winner, _, ranking = select_policy(synthetic_cohort(30), self.specs)
        self.assertFalse(ranking[winner]["selection_support_passed"])

    def test_fixed_benchmark_fallback_is_explicit(self):
        b = copy.deepcopy(self.study)
        b.weights = {"fixed:" + A_HIGH: 1.0}
        result = b.decide(dict(example_patient(), renal=.3))
        self.assertEqual(result["research_candidate"], A_LOW)
        self.assertEqual(result["benchmark_fallbacks"][0]["requested_action"], A_HIGH)
        self.assertIsNone(result["recommended_action"])

    def test_each_model_has_separate_calibration_diagnostics(self):
        self.assertEqual(set(self.study.manifest["calibration"]["per_model"]), set(self.study.models))

    def test_invalid_output_extension_cannot_overwrite_report(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "case.json"
            with self.assertRaises(ValueError):
                write_report(self.study, path)
            self.assertFalse(path.exists())

    def test_logically_invalid_but_checksummed_artifact_is_rejected(self):
        changes = [lambda d: d["propensity"][0]["design"]["scales"].update(age=0),
                   lambda d: d["manifest"]["registry"].clear(),
                   lambda d: d["manifest"]["partitions"]["calibration"].clear(),
                   lambda d: d.update(weights={"fixed:" + A_HIGH: 1.0})]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            for change in changes:
                save_bundle(self.study, path)
                envelope = json.loads(path.read_text())
                change(envelope["data"])
                envelope["sha256"] = hashlib.sha256(json.dumps(envelope["data"], sort_keys=True,
                                                               allow_nan=False).encode()).hexdigest()
                path.write_text(json.dumps(envelope))
                with self.assertRaises(ValueError):
                    load_bundle(path)
