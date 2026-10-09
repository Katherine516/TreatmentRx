"""Read frozen v6 records; score prespecified predictions without model selection."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import median

from analyse_continuation_stability import analyse
from analyse_retention_precision import ratio_summary
from analyse_retention_robustness import recommendation_reference_status
from treatmentrx.feedback.study_artifacts import atomic_json

WORLDS = ("baseline","stage_shift","auxiliary_followup")
PREFIX = "integrated_retained_"
COMPARISONS = (("stage","full"),("stage_response","stage"),("stage_weights","stage"),
               ("aux_stage","stage"),("aux_calibrated","aux_stage"),
               ("aux_calibrated_small","aux_calibrated"),("aux_calibrated","stage"))


def evaluate(root):
    root = Path(root)
    output = analyse(root)
    output.pop("paired_rmse")
    output.pop("terminal_agreement")
    config = output["summary"]["protocol"]
    if not config["version"].endswith("v6"):
        raise ValueError("Only frozen v6 records are comparable in this analysis")
    attempts = [json.loads(p.read_text())["result"] for p in sorted((root/"workers").glob("*.json"))]
    if len(attempts)!=config["replications"]:
        raise ValueError("Every requested worker attempt must be recorded before analysis")
    records = [r["result"] for r in attempts if r["result"] is not None]
    output["probability_by_stage"],output["recommendation_reference_sensitivity"] = {},{}
    for method in config["methods"]:
        cells,sensitivity = {},{}
        for stage in (0,1):
            probes = [p for r in records for p in r["retention_probability_audit"].get(method,[]) if p["stage"]==stage]
            errors = [p["error"] for p in probes]
            cells[str(stage)] = {"probes":len(errors),"requested":config["replications"]*config["patients"]*24 if "retained" in method else 0,
                "rmse":math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
                "mean_signed_error":sum(errors)/len(errors) if errors else None,
                "at_floor":sum(p["at_floor"] for p in probes)}
        for stage in config["stages"]:
            counts = {k:0 for k in ("not_recommended","below_margin_even_at_reference_upper_band",
                "above_margin_even_at_reference_lower_band","reference_band_straddles_margin")}
            for r in records:
                for row in r["rows"]:
                    if row["method"]==method and row["stage"]==stage:
                        counts[recommendation_reference_status(row,config["minimum_benefit"],config["reference_halfwidth_multiplier"])] += 1
            sensitivity[str(stage)] = counts
        output["probability_by_stage"][method] = cells
        output["recommendation_reference_sensitivity"][method] = sensitivity
    output["paired_comparisons"] = {}
    for candidate,comparator in COMPARISONS:
        methods = (PREFIX+candidate,PREFIX+comparator)
        mse,width,probe,coverage = [],[],[],[]
        for r in records:
            rows = {m:[v for v in r["rows"] if v["method"]==m and v["stage"]==1] for m in methods}
            # Failure-aware paired coverage counts missing candidate rows as zero.
            coverage.append((sum(v["all_pairs_point_covered"] for v in rows[methods[0]])
                             -sum(v["all_pairs_point_covered"] for v in rows[methods[1]]))/config["patients"])
            if not all(rows.values()):
                continue
            for field in ("patient","target_fingerprint"):
                if {v[field] for v in rows[methods[0]]}!={v[field] for v in rows[methods[1]]}:
                    raise ValueError("Paired comparison has incompatible patients or targets")
            mse.append(tuple(sum(p["estimation_error"]**2 for v in rows[m] for p in v["pairs"])/(15*len(rows[m])) for m in methods))
            if all(v["interval_available"] for values in rows.values() for v in values):
                width.append(tuple(median((p["upper"]-p["lower"])/2 for v in rows[m] for p in v["pairs"]) for m in methods))
            probes = {m:[p for p in r["retention_probability_audit"][m] if p["stage"]==1] for m in methods}
            probe.append(tuple(sum(p["error"]**2 for p in probes[m])/len(probes[m]) for m in methods))
        coverage += [0.]*(config["replications"]-len(records))
        center = sum(coverage)/len(coverage)
        output["paired_comparisons"][candidate+"_vs_"+comparator] = {
            "stage":1,"value_rmse_ratio":ratio_summary(mse,True),
            "probe_rmse_ratio":ratio_summary(probe,True),"mean_dataset_median_halfwidth_ratio":ratio_summary(width),
            "coverage_difference":center,"coverage_difference_mcse":math.sqrt(sum((v-center)**2 for v in coverage)/(len(coverage)*(len(coverage)-1))) if len(coverage)>1 else None}
    checks = {"shared":{"count":0,"maximum_absolute_difference":0.},"weight_ablation":{"count":0,"maximum_absolute_difference":0.}}
    for r in records:
        anchors = {d["replicate"]:d["values"] for d in r["bootstrap_draws"]["integrated_complete"]}
        for method in config["methods"]:
            if method=="integrated_complete":
                continue
            cell = checks["weight_ablation" if method==PREFIX+"stage_weights" else "shared"]
            for draw in r["bootstrap_draws"][method]:
                anchor = anchors.get(draw["replicate"])
                if anchor is None:
                    continue
                for i in range(config["patients"]):
                    for k in range(15):
                        index = (2*i+1)*15+k
                        cell["count"] += 1
                        cell["maximum_absolute_difference"] = max(cell["maximum_absolute_difference"],abs(anchor[index]-draw["values"][index]))
    output["terminal_bootstrap_checks"] = checks
    return output


def predictions(worlds):
    def ratio(world,comparison,key):
        cell = worlds[world]["paired_comparisons"][comparison][key]
        return cell["ratio"] if cell else None
    def score(value,test):
        return {"value":value,"met":None if value is None else test(value)}
    def width(world,method):
        return worlds[world]["descriptive"][PREFIX+method]["stages"]["1"]["median_halfwidth_available"]
    small,large = width("auxiliary_followup","aux_calibrated_small"),width("auxiliary_followup","aux_calibrated")
    return {
        "P1_stage_shift":{"value":score(ratio("stage_shift","stage_vs_full","value_rmse_ratio"),lambda v:v<=.9),
            "probability":score(ratio("stage_shift","stage_vs_full","probe_rmse_ratio"),lambda v:v<=.85)},
        "P2_auxiliary_calibration":{"value":score(ratio("auxiliary_followup","aux_calibrated_vs_aux_stage","value_rmse_ratio"),lambda v:v<=.9),
            "probability":score(ratio("auxiliary_followup","aux_calibrated_vs_aux_stage","probe_rmse_ratio"),lambda v:v<=.9)},
        "P3_small_calibration_width":score(small/large if small is not None and large else None,lambda v:v>=1.1),
        "P4_weight_ablation":score(ratio("stage_shift","stage_weights_vs_stage","value_rmse_ratio"),lambda v:abs(v-1)<.1),
        "P5_response_complexity":score(ratio("baseline","stage_response_vs_stage","value_rmse_ratio"),lambda v:v>.9),
        "P6_shared_terminal_identity":{"met":all(w["terminal_bootstrap_checks"]["shared"]["count"]>0 and
            w["terminal_bootstrap_checks"]["shared"]["maximum_absolute_difference"]==0 for w in worlds.values())}}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    worlds = {world:evaluate(Path(args.root)/world) for world in WORLDS}
    atomic_json(args.output,{"worlds":worlds,"predictions":predictions(worlds),
        "selected_model":None,"clinical_release":False,"confirmatory":False,
        "scope":"small_stage_and_transport_development_screen_conditional_on_frozen_policy"})
