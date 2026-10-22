"""Close the breast engineering record only after regression and integrity pass."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil

from treatmentrx.feedback.breast_readiness import audit_cohort, protocol_status
from breast_focus_workflow import REPO, inventory, verify_prior, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    regression = json.loads((root/"regression/summary.json").read_text())
    if regression["failed_files"] or not regression["source_and_tests_unchanged"]:
        raise ValueError("Regression has not passed cleanly")
    summary = json.loads((root/"summary.json").read_text())
    analysis = json.loads((root/"derived_analysis.json").read_text())
    if summary["failed"] or not analysis["raw_reconstruction"] or analysis["records"] != summary["planned"]:
        raise ValueError("Incomplete study or reconstruction")
    run = json.loads((root/"run_plan.json").read_text())
    for name, digest in run["source"].items():
        if hashlib.sha256((REPO/name).read_bytes()).hexdigest() != digest:
            raise ValueError("Frozen study source changed")
    if inventory([root/"records", root/"source"]) != json.loads((root/"study_checksums.json").read_text()):
        raise ValueError("Archived study changed")
    protocol = protocol_status(json.loads((REPO/"examples/breast_focus_protocol_v1.json").read_text()))
    cohort = audit_cohort(json.loads((REPO/"examples/breast_decision_audit_template.json").read_text()))
    if protocol["documentation_complete"] or cohort["structural_pass"]:
        raise ValueError("Unreviewed/empty examples unexpectedly passed")
    output = root/"handoff"
    output.mkdir(exist_ok=False)
    for folder, pattern in (("docs", "BREAST_*20261020.md"), ("examples", "breast*.json"),
                            ("tests", "test_breast_focus.py"), ("scripts", "*breast*.py")):
        for path in (REPO/folder).glob(pattern):
            dest = output/folder/path.name
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(path, dest)
    skipped = [r["file"] for r in regression["records"]
               if "skipped=" in (root/"regression"/(Path(r["file"]).stem+".log")).read_text()]
    verification = dict(regression_tests=regression["tests"], regression_files=regression["files"],
                        files_reporting_skips=skipped, failed_files=[], raw_reconstruction=True,
                        cohorts_complete=summary["planned"], failed_cohorts=0,
                        historical_non_bytecode_files_unchanged=verify_prior(root),
                        frozen_source_unchanged=True, baseline_pin_tests_passed=True,
                        clinical_decisions_pending=len(protocol["unresolved_decisions"]),
                        reviewer_records_pending=len(protocol["undocumented_reviews"]),
                        empty_cohort_rejected=True, serving_changed=False,
                        clinical_release=False, confirmation_launched=False,
                        breast_clinical_model_trained=False)
    write(root/"final_verification.json", verification)
    write(root/"artifact_inventory.json", inventory([root]))
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
