"""Executable regressions for the October all-layer review findings."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
import unittest

from treatmentrx import TreatmentRxOrchestrator, UnsupportedDiseaseError
from treatmentrx.data import DataLayer, DataContractError
from treatmentrx.data.fhir import FHIRAdapter
from treatmentrx.data.stages import StageHistoryBuilder
from treatmentrx.decision.uncertainty import UncertaintyDecomposer
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.domain import Observation
from treatmentrx.feedback.coverage import _Tally, _pool, REFERENCE_FEATURES
from treatmentrx.feedback.subgroups import Cell, score_patients


def resource(bundle, name):
    return next(e["resource"] for e in bundle["entry"]
                if e["resource"].get("code", {}).get("text") == name)


class InputIntegrityTests(unittest.TestCase):
    def test_missing_null_and_absent_reason_remain_missing_and_block(self):
        for variant in ("missing", "null", "absent"):
            with self.subTest(variant=variant):
                bundle = sample_ra_bundle()
                lab = resource(bundle, "ALT")
                lab["valueQuantity"].pop("value")
                if variant == "null":
                    lab["valueQuantity"]["value"] = None
                if variant == "absent":
                    lab["dataAbsentReason"] = {"coding": [{"code": "unknown"}]}
                patient = FHIRAdapter().parse_bundle(bundle)
                self.assertIsNone(next(o.value for o in patient.observations if o.code == "ALT"))
                with self.assertRaises(DataContractError):
                    TreatmentRxOrchestrator.legacy_ra().run(bundle)

    def test_numeric_zero_is_not_missing(self):
        bundle = sample_ra_bundle()
        resource(bundle, "ALT")["valueQuantity"]["value"] = 0
        self.assertEqual(DataLayer().build_patient_state(bundle).latest.features["alt"], 0.0)

    def test_absent_reason_cannot_coexist_with_value(self):
        lab = deepcopy(resource(sample_ra_bundle(), "ALT"))
        lab["dataAbsentReason"] = {"text": "unknown"}
        with self.assertRaisesRegex(ValueError, "both"):
            FHIRAdapter()._parse_observation(lab)

    def test_explicit_unconfirmed_and_invalid_diagnoses_do_not_route(self):
        for status in ("refuted", "entered-in-error", "provisional", "differential", "unconfirmed", "unknown"):
            bundle = sample_ra_bundle()
            resource(bundle, "Rheumatoid Arthritis")["verificationStatus"] = {"coding": [{"code": status}]}
            bundle["disease"] = "Rheumatoid Arthritis"  # No fallback bypass.
            patient = FHIRAdapter().parse_bundle(bundle)
            self.assertEqual(patient.condition_records[0].verification_status, status)
            with self.subTest(status=status), self.assertRaises(UnsupportedDiseaseError):
                TreatmentRxOrchestrator.legacy_ra().run(patient)

    def test_negative_uncertain_and_family_history_text_do_not_route(self):
        for diagnosis in ("No rheumatoid arthritis", "Possible rheumatoid arthritis", "Family history of rheumatoid arthritis"):
            bundle = sample_ra_bundle()
            resource(bundle, "Rheumatoid Arthritis")["code"]["text"] = diagnosis
            with self.subTest(diagnosis=diagnosis), self.assertRaises(UnsupportedDiseaseError):
                TreatmentRxOrchestrator.legacy_ra().run(bundle)
            with self.assertRaises(DataContractError):
                DataLayer().build_patient_state(bundle)

    def test_confirmed_inactive_diagnosis_preserves_context_not_automatic_exclusion(self):
        bundle = sample_ra_bundle()
        condition = resource(bundle, "Rheumatoid Arthritis")
        condition.update(verificationStatus={"coding": [{"code": "confirmed"}]},
                         clinicalStatus={"coding": [{"code": "inactive"}]},
                         recordedDate="2020-01-01")
        condition["code"]["coding"] = [{"system": "local", "code": "ra"}]
        patient = FHIRAdapter().parse_bundle(bundle)
        self.assertTrue(patient.condition_records[0].routing_eligible)
        self.assertEqual(patient.condition_records[0].coding, (("local", "ra"),))
        self.assertEqual(patient.condition_records[0].clinical_status, "inactive")


class ObservationTimeTests(unittest.TestCase):
    def setUp(self):
        self.adapter = FHIRAdapter()
        self.lab = deepcopy(resource(sample_ra_bundle(), "ALT"))
        self.lab.pop("effectiveDay")
        self.baseline = "2026-01-01T00:00:00Z"

    def test_unknown_time_is_not_day_zero(self):
        with self.assertRaisesRegex(ValueError, "cannot default"):
            self.adapter._parse_observation(self.lab)

    def test_standard_time_requires_baseline_and_availability(self):
        self.lab["effectiveDateTime"] = "2026-01-03T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "baselineDateTime"):
            self.adapter._parse_observation(self.lab)
        with self.assertRaisesRegex(ValueError, "issued"):
            self.adapter._parse_observation(self.lab, self.baseline)

    def test_timezone_and_availability_prevent_same_day_leakage(self):
        self.lab.update(effectiveDateTime="2026-01-02T19:00:00-05:00",
                        issued="2026-01-03T10:00:00Z")
        obs = self.adapter._parse_observation(self.lab, self.baseline)
        self.assertEqual((obs.days_from_baseline, obs.available_day), (2, 3))
        self.assertEqual(StageHistoryBuilder()._features_until([obs], 2)[0], {})
        self.assertEqual(StageHistoryBuilder()._features_until([obs], 3)[0]["alt"], 25)

    def test_future_standard_result_does_not_enter_current_state(self):
        bundle = sample_ra_bundle()
        bundle["baselineDateTime"] = "2025-01-01T00:00:00Z"
        lab = resource(bundle, "ALT")
        lab.pop("effectiveDay")
        lab.update(effectiveDateTime="2099-01-01T00:00:00Z", issued="2099-01-01T00:00:00Z")
        self.assertNotIn("alt", DataLayer().build_patient_state(bundle).latest.features)
        self.assertIsNone(TreatmentRxOrchestrator.legacy_ra().run(bundle).recommended_arm)

    def test_bounded_period_uses_end_and_rejects_reversed_period(self):
        self.lab.update(effectivePeriod={"start": self.baseline, "end": "2026-01-03T00:00:00Z"},
                        issued="2026-01-03T00:00:00Z")
        self.assertEqual(self.adapter._parse_observation(self.lab, self.baseline).days_from_baseline, 2)
        self.lab["effectivePeriod"]["start"] = "2026-01-04T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "ends before"):
            self.adapter._parse_observation(self.lab, self.baseline)

    def test_partial_naive_conflicting_and_noninteger_times_rejected(self):
        for timestamp in ("2026-01", "2026-01-03", "2026-01-03T00:00:00"):
            self.lab.update(effectiveDateTime=timestamp, issued=timestamp)
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                self.adapter._parse_observation(self.lab, self.baseline)
        self.lab.update(effectiveDay=0, effectiveDateTime="2026-01-03T00:00:00Z", issued="2026-01-03T00:00:00Z")
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.adapter._parse_observation(self.lab, self.baseline)
        for day in (True, 1.5, "0"):
            with self.subTest(day=day), self.assertRaises(ValueError):
                self.adapter._parse_observation({"effectiveDay": day})


class StatisticalReportingTests(unittest.TestCase):
    def test_pending_missing_and_nonfinite_outcomes_not_in_trajectory_variability(self):
        stages = DataLayer().build_patient_state(sample_ra_bundle()).stages
        observed = [replace(s, outcome=1.0) for s in stages[:-1]]
        noise = [replace(stages[-1], outcome=.5),
                 replace(stages[0], outcome=.5, outcome_source="missing_default"),
                 replace(stages[0], outcome=float("nan"))]
        decomposer = UncertaintyDecomposer()
        self.assertEqual(decomposer._aleatoric(observed), 0)
        self.assertEqual(decomposer._aleatoric(observed + noise), 0)

    def test_duplicate_probe_does_not_reduce_monte_carlo_se(self):
        tally = _Tally("probe", REFERENCE_FEATURES, truth=0.0)
        for draw in range(20):
            tally.record(SimpleNamespace(lower=-1 if draw % 2 else 1, upper=2,
                                         difference=0, standard_error=1))
        one, six = _pool("one", [tally]), _pool("six", [tally] * 6)
        self.assertEqual(one.monte_carlo_error, six.monte_carlo_error)
        self.assertEqual(six.independent_replications, 20)
        self.assertEqual(six.as_dict()["probe_evaluations"], 120)
        self.assertEqual(six.as_dict()["all_fixed_probes_covered_rate"], .5)

    def test_real_decision_counterfactual_identity(self):
        outcomes = score_patients(240, seed=20261003)
        self.assertEqual(len(outcomes), 240)
        disagreements = [o for o in outcomes
                         if bool(Cell("one", [o]).counterfactual_abstain_rate(o.standard_error)) != o.abstained]
        self.assertEqual(disagreements, [])


if __name__ == "__main__":
    unittest.main()
