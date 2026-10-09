"""Read frozen robustness records; never tune or select fitted candidates."""
from __future__ import annotations

import argparse
from pathlib import Path

from analyse_retention_precision import evaluate
from treatmentrx.feedback.study_artifacts import atomic_json
from treatmentrx.simulation.retention_worlds import SCENARIOS


def evaluate_worlds(root):
    worlds = {name:evaluate(Path(root)/name) for name in SCENARIOS}
    for result in worlds.values():
        result.pop("prediction_checks")  # v4 hypotheses are not this study's hypotheses.
    full,group,large = "integrated_retained_full","integrated_retained_grouped","integrated_retained_aux_large"
    def metric(world,method):
        report = worlds[world]
        cell = report["summary"]["methods"][method]["by_stage"]["1"]
        return {"rmse":cell["contrast_rmse_completed"],"coverage":cell["point_reference_coverage_operational"],
            "halfwidth":report["descriptive"][method]["stages"]["1"]["median_halfwidth_available"],
            "probe_rmse":report["probability_probe_accuracy"][method]["all"]["rmse"]}
    # The screen's point fits must exist before these descriptive predictions
    # are adjudicated; missing fields raise rather than inventing a success.
    g,f = metric("group_violation",group),metric("group_violation",full)
    a,b = metric("auxiliary_followup",large),metric("auxiliary_followup",full)
    c,d = metric("auxiliary_case_mix",large),metric("auxiliary_case_mix",full)
    stage,base = metric("stage_shift",full),metric("baseline",full)
    predictions = {
        "P1_group_violation":{"met":g["rmse"]>=1.1*f["rmse"] or f["coverage"]-g["coverage"]>=.1-1e-12,
            "rmse_ratio":g["rmse"]/f["rmse"],"coverage_difference":g["coverage"]-f["coverage"]},
        "P2_auxiliary_followup":{"rmse_part_met":a["rmse"]>=1.2*b["rmse"],
            "width_part_met":a["halfwidth"]<b["halfwidth"],"rmse_ratio":a["rmse"]/b["rmse"],
            "halfwidth_ratio":a["halfwidth"]/b["halfwidth"]},
        "P3_case_mix_vs_followup":{"met":c["rmse"]/d["rmse"]<a["rmse"]/b["rmse"]
            and c["probe_rmse"]/d["probe_rmse"]<a["probe_rmse"]/b["probe_rmse"],
            "case_mix_value_ratio":c["rmse"]/d["rmse"],"followup_value_ratio":a["rmse"]/b["rmse"],
            "case_mix_probe_ratio":c["probe_rmse"]/d["probe_rmse"],"followup_probe_ratio":a["probe_rmse"]/b["probe_rmse"]},
        "P4_stage_shift":{"met":stage["probe_rmse"]>=1.2*base["probe_rmse"],
            "probe_rmse_ratio":stage["probe_rmse"]/base["probe_rmse"]},
        "P5_terminal_identity":{"met":all(w["terminal_bootstrap_check"]["maximum_absolute_difference"]==0
            and w["terminal_bootstrap_check"]["contrasts_compared"]>0 for w in worlds.values())}}
    return {"worlds":worlds,"predictions":predictions,"selected_model":None,"clinical_release":False,
            "scope":"small_prespecified_stress_screen_not_calibration_acceptance"}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    atomic_json(args.output,evaluate_worlds(args.root))
