"""Oncology cohort feasibility, not an oncology treatment workflow.

Run without --input for required fields and unresolved protocol decisions.
With a JSON extract, report aggregate missingness, action/event support and
patient-split/timing defects. No fitting, prescribing or promotion occurs.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path


SCHEMA_VERSION = "oncology-feasibility-v1"
COMMON_FIELDS = ("age", "performance_status", "organ_function", "comorbidity", "prior_treatments")
PROFILES = {
    "breast_hr_positive_her2_negative_metastatic": {
        "population_draft": "Adults with HR-positive/HER2-negative metastatic breast cancer; exact line transition undecided",
        "required_covariates": COMMON_FIELDS + ("stage", "er", "pr", "her2", "menopausal_status", "disease_setting"),
        "reviewers": ("biostatistician", "breast_oncologist", "data_custodian"),
    },
    "adult_idh_wildtype_glioblastoma": {
        "population_draft": "Adults with IDH-wildtype glioblastoma; newly diagnosed and recurrent protocols must be separate",
        "required_covariates": COMMON_FIELDS + ("diagnosis", "idh", "mgmt", "resection_extent", "steroid_dose", "disease_setting"),
        "reviewers": ("biostatistician", "neuro_oncologist", "neuroradiologist", "data_custodian"),
    },
}
UNRESOLVED = (
    "eligibility_and_line_transition", "time_zero_and_landmarks", "action_catalog_and_reference",
    "endpoint_and_horizon", "intercurrent_events_and_censoring", "minimum_benefit_and_error_tolerance",
    "confounding_dag_and_effect_modifiers", "lab_freshness_and_safety_rules",
    "sample_size_and_event_targets", "external_validation_and_data_governance",
)


def protocol_draft(profile_id):
    if profile_id not in PROFILES:
        raise ValueError("Unknown oncology feasibility profile")
    payload = {"profile_id": profile_id, "schema_version": SCHEMA_VERSION, **PROFILES[profile_id],
               "status": "draft_requires_expert_review", "unresolved_decisions": UNRESOLVED,
               "clinical_release": False, "registered_for_treatment_recommendation": False}
    payload["fingerprint"] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return payload


def _present(value):
    return value is not None and value != "" and value != [] and value != {}


def _number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def cohort_feasibility(payload, profile_id):
    draft = protocol_draft(profile_id)
    if payload.get("schema_version") != SCHEMA_VERSION or payload.get("profile_id") != profile_id:
        raise ValueError("Cohort schema/profile does not match the requested protocol")
    records = payload.get("records")
    if not isinstance(records, list):
        raise ValueError("Cohort records must be a list")
    if payload.get("provenance") not in {"synthetic", "deidentified_observational", "randomized_trial"}:
        raise ValueError("Explicit cohort provenance is required")
    missing = Counter()
    support = defaultdict(lambda: {"patients": set(), "decisions": 0, "events": Counter(), "followup": [], "dose_missing": 0})
    partitions = defaultdict(set)
    patients, decisions = set(), set()
    issues = []
    for index, row in enumerate(records):
        def issue(code):
            issues.append({"row": index, "code": code})  # No patient IDs/values in reports.
        if not isinstance(row, dict):
            issue("invalid_record")
            continue
        required = ("patient_id", "decision_id", "site_id", "partition", "line", "decision_day",
                    "action_id", "followup_days", "outcome_event", "covariates")
        missing_core = [key for key in required if not _present(row.get(key))]
        for key in missing_core:
            missing[key] += 1
        if missing_core:
            issue("missing_core_fields")
        pid = row.get("patient_id")
        decision_id = row.get("decision_id")
        if not isinstance(pid, str) or not pid.strip() or not isinstance(decision_id, str) or not decision_id.strip():
            issue("invalid_identifiers")
            continue
        patients.add(pid)
        if decision_id in decisions:
            issue("duplicate_decision_id")
        decisions.add(decision_id)
        partition = row.get("partition")
        if partition not in {"development", "calibration", "final_test", "external"}:
            issue("invalid_partition")
        else:
            partitions[pid].add(partition)
        day = row.get("decision_day")
        if not _number(day):
            issue("invalid_decision_day")
        covariates = row.get("covariates")
        if not isinstance(covariates, dict):
            issue("invalid_covariates")
            covariates = {}
        for field in draft["required_covariates"]:
            observed = covariates.get(field)
            if not isinstance(observed, dict) or not _present(observed.get("value")):
                missing[field] += 1
                continue
            measured, available = observed.get("measured_day"), observed.get("available_day")
            if not _number(measured) or not _number(available):
                issue("unknown_covariate_time:" + field)
            elif available < measured or (_number(day) and available > day):
                issue("invalid_covariate_availability:" + field)
        site, line, action = row.get("site_id"), row.get("line"), row.get("action_id")
        if not isinstance(site, str) or not isinstance(action, str) or not site.strip() or not action.strip():
            issue("invalid_site_or_action")
            continue
        if isinstance(line, bool) or not isinstance(line, int) or line < 1:
            issue("invalid_line")
            continue
        cell = support[(site, line, action)]
        cell["patients"].add(pid)
        cell["decisions"] += 1
        event = row.get("outcome_event")
        if event not in {"progression", "death", "response", "toxicity", "censored", "ongoing"}:
            issue("invalid_outcome_event")
        else:
            cell["events"][event] += 1
        followup = row.get("followup_days")
        if not _number(followup) or followup < 0:
            issue("invalid_followup")
        else:
            cell["followup"].append(followup)
        exposure = row.get("actual_exposure")
        if not isinstance(exposure, dict) or any(not _present(exposure.get(key)) for key in ("components", "cycle", "administration_day")):
            cell["dose_missing"] += 1
    overlap = sum(len(roles) > 1 for roles in partitions.values())
    if overlap:
        issues.append({"code": "patient_partition_overlap", "patients": overlap})
    cells = [{"site_id": site, "line": line, "action_id": action,
              "unique_patients": len(cell["patients"]), "decisions": cell["decisions"],
              "events": dict(cell["events"]), "actual_exposure_missing": cell["dose_missing"],
              "followup_days_range": [min(cell["followup"]), max(cell["followup"])] if cell["followup"] else None}
             for (site, line, action), cell in sorted(support.items())]
    return {"protocol": draft, "provenance": payload["provenance"],
            "records_requested": len(records), "unique_patients": len(patients),
            "missing_counts": dict(missing), "support_by_site_line_action": cells, "issues": issues,
            "clinical_release": False, "causal_identification_established": False,
            "limitations": ["Counts are feasibility descriptions, not positivity or sample-size certification.",
                            "No patient identifiers or covariate values are emitted; aggregates still require disclosure review.",
                            "Diagnosis eligibility, regimen legality, endpoint adjudication and safety need expert validation.",
                            "Exposure presence is checked, not its dose units, schedule or clinical validity."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=sorted(PROFILES), required=True)
    parser.add_argument("--input", type=Path)
    args = parser.parse_args()
    if args.input:
        def reject_constant(value):
            raise ValueError("Nonfinite JSON constant: " + value)
        payload = json.loads(args.input.read_text(), parse_constant=reject_constant)
        report = cohort_feasibility(payload, args.profile)
    else:
        report = protocol_draft(args.profile)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
