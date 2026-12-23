"""Read frozen robustness records; never tune or select fitted candidates."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from analyse_retention_precision import evaluate
from treatmentrx.feedback.study_artifacts import atomic_json
from treatmentrx.simulation.retention_worlds import SCENARIOS


def recommendation_reference_status(row, margin, multiplier):
    """Sensitivity of a recommendation's label to reference Monte Carlo error."""
    if not row["recommended"]:
        return "not_recommended"
    bounds = []
    for pair in row["pairs"]:
        if row["leader"] not in (pair["arm"],pair["comparator"]):
            continue
        sign = 1 if pair["arm"]==row["leader"] else -1
        value = sign*pair["matched"]["value"]
        half = multiplier*pair["matched"]["monte_carlo_se"]
        bounds.append((value-half,value+half))
    if len(bounds)!=5:
        raise ValueError("A recommendation must have five leader comparisons")
    if any(upper<=margin for _,upper in bounds):
        return "below_margin_even_at_reference_upper_band"
    if all(lower>margin for lower,_ in bounds):
        return "above_margin_even_at_reference_lower_band"
    return "reference_band_straddles_margin"


def add_descriptive_checks(root,result):
    records = [json.loads(p.read_text())["result"]["result"] for p in sorted((Path(root)/"workers").glob("*.json"))]
    records = [r for r in records if r is not None]
    config = result["summary"]["protocol"]
    result["recommendation_reference_sensitivity"] = {}
    result["probability_probe_by_arm"] = {}
    for method in config["methods"]:
        counts = {k:0 for k in ("not_recommended","below_margin_even_at_reference_upper_band",
                  "above_margin_even_at_reference_lower_band","reference_band_straddles_margin")}
        for r in records:
            for row in r["rows"]:
                if row["method"]==method and row["stage"]==1:
                    counts[recommendation_reference_status(row,config["minimum_benefit"],config["reference_halfwidth_multiplier"])] += 1
        result["recommendation_reference_sensitivity"][method] = counts
        probes = [p for r in records for p in r["retention_probability_audit"].get(method,[])]
        by_arm = {}
        for arm in sorted({p["arm"] for p in probes}):
            errors = [p["error"] for p in probes if p["arm"]==arm]
            by_arm[arm] = {"probes":len(errors),"rmse":math.sqrt(sum(e*e for e in errors)/len(errors)),
                           "mean_signed_error":sum(errors)/len(errors)}
        result["probability_probe_by_arm"][method] = by_arm
    result["additional_descriptive_scope"] = "Reference-band sensitivity and correlated fixed-grid arm probes; no change to primary predictions"


def evaluate_worlds(root):
    worlds = {name:evaluate(Path(root)/name) for name in SCENARIOS}
    for name,result in worlds.items():
        result.pop("prediction_checks")  # v4 hypotheses are not this study's hypotheses.
        add_descriptive_checks(Path(root)/name,result)
    full,group,large = "integrated_retained_full","integrated_retained_grouped","integrated_retained_aux_large"
    def metric(world,method):
        report = worlds[world]
        cell = report["summary"]["methods"][method]["by_stage"]["1"]
        return {"rmse":cell["contrast_rmse_completed"],"coverage":cell["point_reference_coverage_operational"],
            "halfwidth":report["descriptive"][method]["stages"]["1"]["median_halfwidth_available"],
            "probe_rmse":report["probability_probe_accuracy"].get(method,{}).get("all",{}).get("rmse")}
    # Missing fits remain in operational denominators, but cannot adjudicate
    # accuracy/width predictions. Do not crash or turn missing evidence into a win.
    g,f = metric("group_violation",group),metric("group_violation",full)
    a,b = metric("auxiliary_followup",large),metric("auxiliary_followup",full)
    c,d = metric("auxiliary_case_mix",large),metric("auxiliary_case_mix",full)
    stage,base = metric("stage_shift",full),metric("baseline",full)
    unavailable = {"met":None,"status":"unavailable_due_to_missing_or_zero_denominator_metrics"}
    ready = lambda values: all(v is not None and v>0 for v in values)
    predictions = {
        "P1_group_violation":{"met":g["rmse"]>=1.1*f["rmse"] or f["coverage"]-g["coverage"]>=.1-1e-12,
            "rmse_ratio":g["rmse"]/f["rmse"],"coverage_difference":g["coverage"]-f["coverage"]}
            if ready((f["rmse"],)) and g["rmse"] is not None else dict(unavailable),
        "P2_auxiliary_followup":{"rmse_part_met":a["rmse"]>=1.2*b["rmse"],
            "width_part_met":a["halfwidth"]<b["halfwidth"],"rmse_ratio":a["rmse"]/b["rmse"],
            "halfwidth_ratio":a["halfwidth"]/b["halfwidth"]}
            if ready((b["rmse"],b["halfwidth"])) and a["rmse"] is not None and a["halfwidth"] is not None else dict(unavailable),
        "P3_case_mix_vs_followup":{"met":c["rmse"]/d["rmse"]<a["rmse"]/b["rmse"]
            and c["probe_rmse"]/d["probe_rmse"]<a["probe_rmse"]/b["probe_rmse"],
            "case_mix_value_ratio":c["rmse"]/d["rmse"],"followup_value_ratio":a["rmse"]/b["rmse"],
            "case_mix_probe_ratio":c["probe_rmse"]/d["probe_rmse"],"followup_probe_ratio":a["probe_rmse"]/b["probe_rmse"]}
            if ready((d["rmse"],b["rmse"],d["probe_rmse"],b["probe_rmse"]))
            and all(v is not None for v in (c["rmse"],a["rmse"],c["probe_rmse"],a["probe_rmse"])) else dict(unavailable),
        "P4_stage_shift":{"met":stage["probe_rmse"]>=1.2*base["probe_rmse"],
            "probe_rmse_ratio":stage["probe_rmse"]/base["probe_rmse"]}
            if ready((base["probe_rmse"],)) and stage["probe_rmse"] is not None else dict(unavailable),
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
