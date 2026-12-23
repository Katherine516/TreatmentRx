"""Analyse frozen retention-precision records without refitting any candidate."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import median

from analyse_continuation_stability import analyse
from treatmentrx.feedback.study_artifacts import atomic_json


def ratio_summary(pairs, square_root=False):
    """Paired dataset-level ratio and exploratory delete-dataset jackknife SE."""
    if not pairs:
        return None
    def ratio(values):
        denominator = sum(v[1] for v in values)
        if denominator<=0:
            raise ValueError("Nonpositive comparison denominator")
        answer = sum(v[0] for v in values)/denominator
        return math.sqrt(answer) if square_root else answer
    center = ratio(pairs)
    n = len(pairs)
    jack = [ratio(pairs[:i]+pairs[i+1:]) for i in range(n)] if n>1 else []
    error = math.sqrt((n-1)/n*sum((v-sum(jack)/n)**2 for v in jack)) if jack else None
    return {"paired_datasets":n,"ratio":center,"exploratory_dataset_jackknife_se":error}


def evaluate(root):
    root = Path(root)
    output = analyse(root)
    output.pop("paired_rmse",None)
    output.pop("terminal_agreement",None)
    config = output["summary"]["protocol"]
    records = [json.loads(p.read_text())["result"]["result"] for p in sorted((root/"workers").glob("*.json"))]
    records = [r for r in records if r is not None]
    output["probability_probe_accuracy"] = {}
    for method in config["methods"]:
        probes = [p for r in records for p in r["retention_probability_audit"].get(method,[])]
        if not probes:
            continue
        groups = {"all":probes}
        groups.update({group:[p for p in probes if p["synthetic_group"]==group] for group in ("synthetic_high_burden","synthetic_other")})
        groups.update({"response_"+str(y):[p for p in probes if p["response"]==y] for y in (.3,.5,.7,.9)})
        output["probability_probe_accuracy"][method] = {name:{"probes":len(rows),
            "rmse":math.sqrt(sum(p["error"]**2 for p in rows)/len(rows)),
            "signed_mean_error":sum(p["error"] for p in rows)/len(rows),
            "mean_absolute_error":sum(abs(p["error"]) for p in rows)/len(rows),
            "floor_count":sum(p["at_floor"] for p in rows)} for name,rows in groups.items()}
    output["paired_precision"] = {}
    for method in config["methods"]:
        if method in ("integrated_complete","integrated_retained_full"):
            continue
        comparator = "integrated_retained_aux_small" if method.endswith("aux_large") else "integrated_retained_full"
        mse, width, probability = [],[],[]
        for record in records:
            rows = {m:[r for r in record["rows"] if r["method"]==m and r["stage"]==1] for m in (method,comparator)}
            if not all(rows.values()):
                continue
            if {r["patient"] for r in rows[method]}!={r["patient"] for r in rows[comparator]}:
                raise ValueError("Comparison patient sets differ")
            if {r["target_fingerprint"] for r in rows[method]}!={r["target_fingerprint"] for r in rows[comparator]}:
                raise ValueError("Comparison scientific targets differ")
            mse.append(tuple(sum(p["estimation_error"]**2 for r in rows[m] for p in r["pairs"])/(len(rows[m])*15) for m in (method,comparator)))
            if all(r["interval_available"] for values in rows.values() for r in values):
                width.append(tuple(median((p["upper"]-p["lower"])/2 for r in rows[m] for p in r["pairs"]) for m in (method,comparator)))
            probes = {m:record["retention_probability_audit"].get(m,[]) for m in (method,comparator)}
            if all(probes.values()):
                probability.append(tuple(sum(p["error"]**2 for p in probes[m])/len(probes[m]) for m in (method,comparator)))
        output["paired_precision"][method] = {"comparator":comparator,"stage":1,
            "value_rmse_ratio":ratio_summary(mse,True),"probability_probe_rmse_ratio":ratio_summary(probability,True),
            "mean_dataset_median_halfwidth_ratio":ratio_summary(width)}
    # Verify every common successful terminal draw, not just the point means.
    checked,maximum = 0,0.
    for record in records:
        anchor = "integrated_complete"
        anchors = {d["replicate"]:d["values"] for d in record["bootstrap_draws"][anchor]}
        for method in config["methods"]:
            if method==anchor:
                continue
            for draw in record["bootstrap_draws"][method]:
                reference = anchors.get(draw["replicate"])
                if reference is None:
                    continue
                for i in range(config["patients"]):
                    for k in range(15):
                        index = (2*i+1)*15+k
                        maximum = max(maximum,abs(reference[index]-draw["values"][index]))
                        checked += 1
    output["terminal_bootstrap_check"] = {"contrasts_compared":checked,"maximum_absolute_difference":maximum}
    full = "integrated_retained_full"
    output["prediction_checks"] = {}
    for label,method,threshold in (("P1","integrated_retained_shrunk",.9),("P2","integrated_retained_grouped",.8)):
        pair = output["paired_precision"][method]
        rmse = pair["value_rmse_ratio"]
        current = output["descriptive"][method]["stages"]["1"]["median_halfwidth_available"]
        reference = output["descriptive"][full]["stages"]["1"]["median_halfwidth_available"]
        width = current/reference if current is not None and reference else None
        coverage = output["summary"]["methods"][method]["by_stage"]["1"]["point_reference_coverage_operational"]
        qualified = rmse is not None and width is not None
        met = qualified and rmse["ratio"]<=threshold and width<=threshold and (label!="P2" or coverage>=.9)
        refuted = qualified and (rmse["ratio"]>1 or width>1 or (label=="P2" and coverage<.9))
        output["prediction_checks"][label] = {"met":bool(met),"refuted":bool(refuted),
            "rmse_ratio":rmse["ratio"] if rmse else None,"pooled_median_halfwidth_ratio":width,
            "coverage_operational":coverage}
    large = "integrated_retained_aux_large"
    small = "integrated_retained_aux_small"
    pair = output["paired_precision"][large]
    rmse,probe = pair["value_rmse_ratio"],pair["probability_probe_rmse_ratio"]
    num = output["descriptive"][large]["stages"]["1"]["median_halfwidth_available"]
    den = output["descriptive"][small]["stages"]["1"]["median_halfwidth_available"]
    width = num/den if num is not None and den else None
    qualified = rmse is not None and probe is not None and width is not None
    output["prediction_checks"]["P3"] = {"met":bool(qualified and rmse["ratio"]<=.8 and probe["ratio"]<=.8 and width<=1),
        "refuted":bool(qualified and (rmse["ratio"]>1 or probe["ratio"]>1 or width>1)),
        "value_rmse_ratio":rmse["ratio"] if rmse else None,"probe_rmse_ratio":probe["ratio"] if probe else None,
        "pooled_median_halfwidth_ratio":width}
    output["probability_probe_scope"] = "Fixed response grid, not a population-weighted error or independent probe sample"
    output["clinical_grouping_approved"] = False
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    atomic_json(args.output,evaluate(args.root))
