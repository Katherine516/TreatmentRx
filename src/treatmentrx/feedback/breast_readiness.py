"""Research-only breast protocol and decision-record audit; never a fitting gate.

Structural checks do not adjudicate pathology, exchangeability, dose legality or
clinical safety. Reports contain aggregate counts/codes, not patient identifiers
or observed values. Institutional small-cell disclosure review still applies.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path


DECISIONS = (
    "population_and_eligibility", "line_transition", "time_zero_and_assignment_window",
    "action_catalog_and_reference", "endpoint_direction_and_horizon", "intercurrent_events",
    "confounding_and_observation_model", "safety_and_freshness",
    "primary_comparator_and_loss_tolerance", "sample_size_and_support",
    "source_and_access", "evaluation_partitions",
)
REVIEWERS = ("breast_oncologist", "biostatistician", "data_custodian")
COVARIATES = (
    "age", "disease_setting", "er", "pr", "her2", "performance_status",
    "organ_function", "prior_treatments", "disease_burden",
)
PARTITIONS = ("development", "selection", "final_test", "external")


def present(value):
    return value is not None and value != "" and value != [] and value != {}


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()


def protocol_status(payload):
    if not isinstance(payload, dict) or payload.get("schema_version") != "breast-focus-protocol-v1":
        raise ValueError("Expected breast-focus-protocol-v1")
    if payload.get("clinical_release") is not False or payload.get("confirmation_authorized") is not False:
        raise ValueError("This research checker cannot authorize clinical release or confirmation")
    if payload.get("intended_use") != "retrospective_research_only":
        raise ValueError("Only retrospective research is in scope")
    if not text(payload.get("protocol_id")):
        raise ValueError("Protocol identifier required")
    if type(payload.get("number_of_clinical_decisions")) is not int or payload["number_of_clinical_decisions"] != 1:
        raise ValueError("A sequential clinical protocol requires separate review")
    decisions, reviews = payload.get("decisions"), payload.get("reviews")
    if not isinstance(decisions, dict) or not isinstance(reviews, dict):
        raise ValueError("Decision and review maps required")
    missing = [key for key in DECISIONS if not text(decisions.get(key))]
    pending = []
    for role in REVIEWERS:
        review = reviews.get(role)
        if not isinstance(review, dict) or any(not text(review.get(k)) for k in
                ("reviewer", "date", "protocol_id", "evidence_reference")) or \
                review.get("protocol_id") != payload.get("protocol_id"):
            pending.append(role)
    return dict(protocol_sha256=fingerprint(payload), unresolved_decisions=missing,
                undocumented_reviews=pending,
                documentation_complete=not missing and not pending,
                approval_authenticity_verified=False, fitting_authorized=False,
                clinical_release=False, confirmation_authorized=False)


def audit_cohort(payload):
    """Validate a single-landmark extract without importing it into serving.

    Endpoint times are relative days and must be explicitly adjudicated. Event
    arrays retain death, progression, loss and toxicity separately. No survival
    endpoint is computed here, and complete-case filtering is never performed.
    """
    if not isinstance(payload, dict) or payload.get("schema_version") != "breast-decision-audit-v1":
        raise ValueError("Expected breast-decision-audit-v1")
    if payload.get("provenance") not in ("synthetic", "deidentified_observational", "randomized_trial"):
        raise ValueError("Explicit provenance required")
    rows, catalog = payload.get("records"), payload.get("action_catalog")
    if not isinstance(rows, list) or not isinstance(catalog, list):
        raise ValueError("Records and versioned action catalog required")
    if not text(payload.get("catalog_version")) or not text(payload.get("protocol_id")):
        raise ValueError("Protocol and catalog identifiers required")
    if any(not text(a) for a in catalog) or len(catalog) != len(set(catalog)) or len(catalog) < 2:
        raise ValueError("At least two distinct action identifiers required")
    issues, missing, events = Counter(), Counter(), Counter()
    partitions, ids, support, site_counts = defaultdict(set), set(), defaultdict(set), Counter()
    seen_patients = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            issues["invalid_record"] += 1
            continue
        pid, did = row.get("patient_id"), row.get("decision_id")
        if not text(pid) or not text(did):
            issues["invalid_identifiers"] += 1
            continue
        if did in ids:
            issues["duplicate_decision"] += 1
        ids.add(did)
        if pid in seen_patients:
            issues["multiple_landmarks_in_single_decision_pilot"] += 1
        seen_patients.add(pid)
        part, site = row.get("partition"), row.get("site_id")
        if part not in PARTITIONS:
            issues["invalid_partition"] += 1
        else:
            partitions[pid].add(part)
        if not text(site):
            issues["invalid_site"] += 1
        else:
            site_counts[site] += 1
        day = row.get("decision_day")
        if not number(day):
            issues["invalid_decision_day"] += 1
        if row.get("eligibility_adjudicated") is not True:
            issues["eligibility_unadjudicated"] += 1
        if type(row.get("line")) is not int or row["line"] < 1:
            issues["invalid_line"] += 1
        cov = row.get("covariates")
        cov = cov if isinstance(cov, dict) else {}
        for key in COVARIATES:
            value = cov.get(key)
            if not isinstance(value, dict) or not present(value.get("value")):
                missing[key] += 1
                continue
            measured, available = value.get("measured_day"), value.get("available_day")
            if not number(measured) or not number(available):
                issues["unknown_covariate_time"] += 1
            elif available < measured or (number(day) and available > day):
                issues["post_decision_or_inconsistent_covariate"] += 1
        feasible = row.get("feasible_actions")
        action = row.get("action_id")
        valid_feasible = (isinstance(feasible, list) and bool(feasible)
                          and all(text(a) and a in catalog for a in feasible)
                          and len(set(feasible)) == len(feasible))
        if not valid_feasible:
            issues["invalid_feasible_actions"] += 1
        if not text(action) or action not in catalog:
            issues["unknown_action"] += 1
        elif not valid_feasible or action not in feasible:
            issues["administered_action_not_feasible"] += 1
        else:
            support[(part if part in PARTITIONS else "invalid", action)].add(pid)
        if not text(row.get("assignment_reason")):
            missing["assignment_reason"] += 1
        for key in ("planned_exposure", "actual_exposure"):
            exposure = row.get(key)
            if not isinstance(exposure, dict) or any(not text(exposure.get(k)) for k in
                    ("regimen_id", "dose_unit", "route", "schedule")) or \
                    not number(exposure.get("dose")) or exposure["dose"] <= 0:
                issues["invalid_" + key] += 1
            elif exposure["regimen_id"] != action:
                issues["exposure_action_disagreement"] += 1
            if key == "actual_exposure":
                at = exposure.get("administration_day") if isinstance(exposure, dict) else None
                if not number(at) or (number(day) and at < day):
                    issues["invalid_administration_time"] += 1
                elif number(day) and at > day:
                    issues["assignment_grace_period_requires_review"] += 1
        endpoint = row.get("endpoint")
        if not isinstance(endpoint, dict) or not text(endpoint.get("name")) or \
                not text(endpoint.get("unit")) or not number(endpoint.get("assessment_day")) or \
                (number(day) and endpoint["assessment_day"] <= day):
            issues["invalid_endpoint"] += 1
        else:
            if endpoint.get("adjudicated") is not True:
                issues["endpoint_unadjudicated"] += 1
            if endpoint.get("observed") is True:
                if not number(endpoint.get("value")):
                    issues["invalid_observed_endpoint"] += 1
            elif endpoint.get("observed") is False:
                if endpoint.get("value") is not None or not text(endpoint.get("missing_reason")):
                    issues["invalid_missing_endpoint"] += 1
                missing["endpoint"] += 1
            else:
                issues["unknown_endpoint_observation"] += 1
        history = row.get("events")
        if not isinstance(history, list):
            issues["missing_event_history"] += 1
        else:
            death_times = []
            for event in history:
                if not isinstance(event, dict) or event.get("kind") not in (
                        "progression", "death", "toxicity", "switch", "discontinuation", "observation_loss") \
                        or not number(event.get("day")) or (number(day) and event["day"] < day):
                    issues["invalid_event"] += 1
                    continue
                events[event["kind"]] += 1
                if event["kind"] == "death":
                    death_times.append(event["day"])
            if death_times and isinstance(endpoint, dict) and endpoint.get("observed") is True and \
                    endpoint.get("kind") == "biomarker" and number(endpoint.get("assessment_day")) and \
                    endpoint["assessment_day"] > min(death_times):
                issues["biomarker_after_death"] += 1
    if not rows:
        issues["empty_cohort"] += 1
    issues["patient_partition_overlap"] += sum(len(p) > 1 for p in partitions.values())
    issues = {k: n for k, n in sorted(issues.items()) if n}
    return dict(records_requested=len(rows), unique_patients=len(seen_patients),
                missing_counts=dict(missing), issue_counts=issues, event_counts=dict(events),
                site_count=len(site_counts),
                action_support=[dict(partition=p, action_id=a, patients=len(support[(p, a)]))
                                for p in PARTITIONS for a in catalog],
                structural_pass=not issues and not missing,
                clinical_release=False, fitting_authorized=False,
                causal_identification_established=False,
                limitations=["Structural only; receptor semantics, dose units and eligibility need expert review.",
                             "Counts do not certify positivity, precision or representative sampling.",
                             "Aggregate output still requires small-cell disclosure review."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--cohort", type=Path)
    args = parser.parse_args()
    def read(path):
        def reject(value):
            raise ValueError("Nonfinite JSON constant: " + value)
        return json.loads(path.read_text(), parse_constant=reject)
    report = {"protocol": protocol_status(read(args.protocol))}
    if args.cohort:
        cohort = read(args.cohort)
        if cohort.get("protocol_id") != read(args.protocol).get("protocol_id"):
            raise ValueError("Cohort and review protocol identifiers differ")
        report["cohort"] = audit_cohort(cohort)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
