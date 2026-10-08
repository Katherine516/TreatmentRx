from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import unittest

from treatmentrx.data import DataLayer
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.diseases import DiseaseRegistry, UnsupportedDiseaseError
from treatmentrx.estimation import EstimationLayer
from treatmentrx.estimation.features import stage_index
from treatmentrx.feedback.oncology_readiness import SCHEMA_VERSION, cohort_feasibility, protocol_draft
from treatmentrx.scientific import EstimandContractError

PROFILE = "breast_hr_positive_her2_negative_metastatic"


def synthetic_extract():
    covariates = {key: {"value": "synthetic_placeholder", "measured_day": -2, "available_day": -1}
                  for key in protocol_draft(PROFILE)["required_covariates"]}
    return {"schema_version": SCHEMA_VERSION, "profile_id": PROFILE, "provenance": "synthetic",
            "records": [{"patient_id": "private_patient_token", "decision_id": "d1",
                         "site_id": "synthetic_site", "partition": "development", "line": 1,
                         "decision_day": 0, "action_id": "fictional_action", "followup_days": 20,
                         "outcome_event": "censored", "covariates": covariates}]}


class OncologyReadinessTests(unittest.TestCase):
    def test_drafts_do_not_enable_disease_routing(self):
        for profile in (PROFILE, "adult_idh_wildtype_glioblastoma"):
            draft = protocol_draft(profile)
            self.assertFalse(draft["clinical_release"])
            self.assertTrue(draft["unresolved_decisions"])
            with self.assertRaises(UnsupportedDiseaseError):
                DiseaseRegistry().get(profile)

    def test_protocol_fingerprint_is_stable_and_disease_specific(self):
        self.assertEqual(protocol_draft(PROFILE)["fingerprint"], protocol_draft(PROFILE)["fingerprint"])
        self.assertNotEqual(protocol_draft(PROFILE)["fingerprint"], protocol_draft("adult_idh_wildtype_glioblastoma")["fingerprint"])

    def test_counts_are_not_causal_or_clinical_authorization(self):
        report = cohort_feasibility(synthetic_extract(), PROFILE)
        self.assertEqual(report["unique_patients"], 1)
        self.assertEqual(report["support_by_site_line_action"][0]["events"], {"censored": 1})
        self.assertEqual(report["support_by_site_line_action"][0]["actual_exposure_missing"], 1)
        self.assertFalse(report["clinical_release"])
        self.assertFalse(report["causal_identification_established"])
        self.assertNotIn("private_patient_token", json.dumps(report))

    def test_profile_and_version_mismatch_rejected(self):
        for key in ("profile_id", "schema_version", "provenance"):
            payload = synthetic_extract()
            payload[key] = "unknown"
            with self.subTest(key=key), self.assertRaises(ValueError):
                cohort_feasibility(payload, PROFILE)

    def test_patient_overlap_duplicate_decision_and_future_covariates(self):
        payload = synthetic_extract()
        row = deepcopy(payload["records"][0])
        row["partition"] = "final_test"
        row["covariates"]["er"]["available_day"] = 1
        payload["records"].append(row)
        codes = {issue["code"] for issue in cohort_feasibility(payload, PROFILE)["issues"]}
        self.assertTrue({"patient_partition_overlap", "duplicate_decision_id", "invalid_covariate_availability:er"} <= codes)

    def test_zero_and_false_covariates_are_not_missing(self):
        payload = synthetic_extract()
        payload["records"][0]["covariates"]["pr"]["value"] = 0
        payload["records"][0]["covariates"]["her2"]["value"] = False
        payload["records"][0]["covariates"]["er"]["value"] = None
        missing = cohort_feasibility(payload, PROFILE)["missing_counts"]
        self.assertEqual(missing, {"er": 1})

    def test_empty_cohort_does_not_become_ready(self):
        payload = synthetic_extract()
        payload["records"] = []
        report = cohort_feasibility(payload, PROFILE)
        self.assertEqual(report["records_requested"], 0)
        self.assertFalse(report["clinical_release"])

    def test_different_endpoint_cannot_reuse_ra_models_even_with_same_menu(self):
        state = DataLayer().build_patient_state(sample_ra_bundle())
        contract = replace(state.estimand_contract, target_population="breast cancer", outcome="overall survival")
        with self.assertRaises(EstimandContractError):
            EstimationLayer().estimate(replace(state, estimand_contract=contract))

    def test_long_history_cannot_be_clamped_to_terminal_stage(self):
        stages = DataLayer().build_patient_state(sample_ra_bundle()).stages
        with self.assertRaisesRegex(ValueError, "outside the fitted horizon"):
            stage_index(stages + [replace(stages[-1], stage=4)], 3)
        self.assertEqual(stage_index(stages, 3), 2)


if __name__ == "__main__":
    unittest.main()
