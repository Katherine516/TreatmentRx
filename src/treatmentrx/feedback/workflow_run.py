"""Repeatable, local-only end-to-end checks for both research workflows.

Run after `treatmentrx.cli regimens`; this consumes a frozen study, never trains
against its test set, and writes machine-readable audit results, not approvals.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from dataclasses import asdict, is_dataclass
from pathlib import Path

from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.estimation.model_registry import MANDATORY
from treatmentrx.estimation.regimen_study import example_patient, load_bundle, save_bundle
from treatmentrx.feedback.audit import full_audit
from treatmentrx.orchestrator import TreatmentRxOrchestrator


def workflow_run(study_path):
    study = load_bundle(study_path)
    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    legacy = orchestrator.run(sample_ra_bundle())
    audit = full_audit()
    scenarios = {"baseline": example_patient(),
                 "low_renal": dict(example_patient(), renal=.3),
                 "high_toxicity": dict(example_patient(), toxicity=.8),
                 "out_of_distribution": dict(example_patient(), age=1000.)}
    decisions, failures = {}, []
    for name, features in scenarios.items():
        for stage in (0, 1):
            result = orchestrator.run_regimen_research(study, features, stage)
            key = f"{name}:stage-{stage}"
            checks = dict(research_gate_closed=result["recommended_action"] is None,
                          candidate_is_feasible=result["research_candidate"] in result["feasible_actions"],
                          all_proposals_feasible=all(p["action"] in result["feasible_actions"]
                                                    for p in result["model_proposals"].values()),
                          every_feasible_comparator_retained=set(result["minimum_benefit_rule"]["required_comparators"])
                              == set(result["feasible_actions"]) - {result["research_candidate"]})
            if not all(checks.values()):
                failures.append(key)
            decisions[key] = dict(checks=checks, result=result)
    rejected = {}
    for feature in MANDATORY:
        row = example_patient()
        del row[feature]
        try:
            study.decide(row)
            rejected[feature] = False
        except ValueError:
            rejected[feature] = True
    for stage in (True, 0.0, "0", -1, 2):
        try:
            study.decide(example_patient(), stage)
            rejected[repr(stage)] = False
        except ValueError:
            rejected[repr(stage)] = True
    with tempfile.TemporaryDirectory() as directory:
        saved = Path(directory) / "frozen.json"
        save_bundle(study, saved)
        reloaded = load_bundle(saved)
        roundtrip = reloaded.decide(example_patient()) == study.decide(example_patient())
    return dict(
        scope="Synthetic regression audit only; no clinical validation or authorization",
        legacy_demo=dict(status=legacy.status.value, recommended_arm=legacy.recommended_arm,
                         validation=asdict(legacy.validation) if is_dataclass(legacy.validation) else legacy.validation),
        legacy_layer_audit=audit,
        dose_study_manifest=study.manifest,
        dose_scenarios=decisions,
        malformed_input_rejections=rejected,
        artifact_roundtrip_exact=roundtrip,
        dose_workflow_checks_passed=not failures and all(rejected.values()) and roundtrip,
        failed_scenarios=failures,
        release_gate="review only; treatment-effect inference and external validation still required",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", default="artifacts/workflow_run_dose_case.model.json")
    parser.add_argument("--output", default="artifacts/workflow_run_audit.json")
    args = parser.parse_args()
    if Path(args.output).resolve() == Path(args.study).resolve():
        parser.error("Audit output cannot overwrite the study")
    result = workflow_run(args.study)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, default=str, allow_nan=False), encoding="utf-8")
    print(json.dumps(dict(report=str(output.resolve()),
                         dose_workflow_checks_passed=result["dose_workflow_checks_passed"],
                         scenarios=len(result["dose_scenarios"]),
                         invalid_inputs_rejected=sum(result["malformed_input_rejections"].values())), indent=2))
    if not result["dose_workflow_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
