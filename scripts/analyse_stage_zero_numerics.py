"""Summarize saved numerical resolution diagnostics without refitting."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from treatmentrx.feedback.study_artifacts import atomic_json


def analyse(root):
    root = Path(root)
    manifest = json.loads((root/"manifest.json").read_text())
    saved = json.loads((root/"summary.json").read_text())
    records = [r["result"] for r in saved["records"] if r["result"] is not None]
    rows = [row for r in records for row in r["rows"]]
    budget = saved["protocol"]["budget"]
    comparisons = {}
    for name in ("nested16","nested64","joint256","joint1024","shiftA4096","shiftB4096"):
        changes = [r["estimates"][name]["maximum_contrast_difference_from_joint4096"] for r in rows]
        comparisons[name] = {"assessments":len(changes),"requested":8,
            "maximum_absolute_contrast_change":max(changes,default=None),
            "over_budget":sum(v>budget for v in changes),
            "total_seconds":sum(r["estimates"][name]["seconds"] for r in rows)}
    comparisons["joint4096"] = {"total_seconds":sum(r["estimates"]["joint4096"]["seconds"] for r in rows)}
    cells = [c for r in records for c in r["fine_terminal_support"]]
    penalty_changes = {ridge:max((abs(x-y) for r in records
        for x,y in zip(r["terminal_penalty_contrasts"][ridge],r["terminal_penalty_contrasts"]["1e-06"])),default=None)
        for ridge in ("1e-08","0.0001")}
    return {"source_sha256":manifest["source_sha256"],"protocol":saved["protocol"],
        "workers_requested":2,"workers_completed":len(records),
        "failures":[r["failure"] for r in saved["records"] if r["failure"]],
        "comparisons_to_joint4096":comparisons,
        "fine_terminal_support":{"cells":len(cells),"empty":sum(c["empty"] for c in cells),
            "endpoint_only":sum(c["endpoint_only"] for c in cells),
            "minimum_nonempty_independent_patients":min((c["independent_patients"] for c in cells if not c["empty"]),default=None)},
        "minimum_transition_cell":min((c["independent_patients"] for r in records for c in r["support"]["cells"]),default=None),
        "terminal_ridge_contrast_sensitivity":penalty_changes,
        "all_refinement_checks_within_budget":len(rows)==8 and all(comparisons[n]["over_budget"]==0
            for n in ("joint1024","shiftA4096","shiftB4096")),
        "clinical_release":False,"default_integration_changed":False,
        "scope":"empirical_resolution_check_not_absolute_error_bound_or_statistical_calibration"}


def analyse_historical(root):
    root = Path(root)
    manifest = json.loads((root/"manifest.json").read_text())
    saved = json.loads((root/"summary.json").read_text())
    records = [r for r in saved["records"] if r["result"] is not None]
    worlds = {}
    for name in ("stage_zero","weak_support","nonlinear_transition"):
        rows = [row for r in records if r["world"]==name for row in r["result"]["rows"]]
        worlds[name] = {"requested":4,"completed":len(rows),
            "maximum_original_point_drift":max((r["historical_point_drift"] for r in rows),default=None),
            "old_nested_refinement_over_budget":sum(r["historical_16_to_64_node_change"]>.001 for r in rows),
            "original16_vs_joint4096_maximum":max((r["historical_16_to_joint4096_change"] for r in rows),default=None),
            "refinements":{kind:{"over_budget":sum(r["estimates"][kind]["maximum_contrast_difference_from_joint4096"]>.001 for r in rows),
                "maximum":max((r["estimates"][kind]["maximum_contrast_difference_from_joint4096"] for r in rows),default=None)}
                for kind in ("joint256","joint1024","shiftA4096","shiftB4096")}}
    return {"source_sha256":manifest["source_sha256"],"worlds":worlds,"workers_completed":len(records),
        "workers_requested":6,"failures":[r for r in saved["records"] if r["failure"]],
        "scope":"selected_historical_numerical_regression_not_fresh_validation","clinical_release":False}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--output",required=True)
    parser.add_argument("--historical",action="store_true")
    args = parser.parse_args()
    atomic_json(args.output,(analyse_historical if args.historical else analyse)(args.root))
