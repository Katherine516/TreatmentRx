"""Read-only analysis of frozen v2 workers; never refit or replace failures."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median

from treatmentrx.feedback.study_artifacts import atomic_json


def analyse(root):
    root = Path(root)
    manifest = json.loads((root/"manifest.json").read_text())
    summary = json.loads((root/"summary.json").read_text())
    attempts = [json.loads(p.read_text())["result"] for p in sorted((root/"workers").glob("*.json"))]
    records = [r["result"] for r in attempts if r["result"]]
    config = manifest["protocol"]
    result = {"source_sha256":manifest["source_sha256"],"protocol_sha256":manifest["protocol_sha256"],
              "summary":summary,"conditional_on_frozen_policy":True,"selected_model":None,
              "descriptive":{},"support":{},"paired_rmse":{},"terminal_agreement":{}}
    for method in config["methods"]:
        cells = {}
        for stage in config["stages"]:
            rows = [r for record in records for r in record["rows"] if r["method"]==method and r["stage"]==stage]
            errors = [p["estimation_error"] for r in rows for p in r["pairs"]]
            widths = [(p["upper"]-p["lower"])/2 for r in rows if r["interval_available"] for p in r["pairs"]]
            available = sum(r["interval_available"] for r in rows)
            cells[str(stage)] = {"intervals_available":available,"assessments_requested":config["replications"]*config["patients"],
                "coverage_given_availability":sum(r["all_pairs_point_covered"] for r in rows)/available if available else None,
                "signed_mean_contrast_error":sum(errors)/len(errors) if errors else None,
                "median_halfwidth_available":median(widths) if widths else None,
                "reference_unqualified":sum(not r["all_pairs_reference_qualified"] for r in rows),
                "recommendations":sum(r["recommended"] for r in rows),
                "below_margin_recommendations":sum(r["below_margin_recommendation"] for r in rows)}
        failures = Counter()
        for record in records:
            if method in record["fit_failures"]:
                failures[record["fit_failures"][method]["error"]] += 1
            for failure in record["bootstrap_failures"][method]:
                failures[failure["error"]] += 1
        result["descriptive"][method] = {"stages":cells,"failure_types":dict(failures)}
    for target in ("complete","retained"):
        bounded, integrated = "bounded_alt_"+target,"integrated_"+target
        squared = {m:[] for m in (bounded,integrated)}
        terminal_differences = []
        for record in records:
            matched = {m:{(r["patient"],r["stage"]):r for r in record["rows"] if r["method"]==m} for m in squared}
            for key in matched[bounded].keys() & matched[integrated].keys():
                left, right = matched[bounded][key],matched[integrated][key]
                if left["target_fingerprint"] != right["target_fingerprint"]:
                    raise ValueError("Compared scientific targets differ")
                if key[1] == 2:
                    terminal_differences.extend(abs(a["estimate"]-b["estimate"]) for a,b in zip(left["pairs"],right["pairs"]))
            if all(matched[m] for m in squared):
                for m in squared:
                    errors = [p["estimation_error"] for r in matched[m].values() if r["stage"]==1 for p in r["pairs"]]
                    squared[m].append(sum(e*e for e in errors)/len(errors))
        reduction = lambda values:1-math.sqrt(sum(values[integrated])/sum(values[bounded]))
        if squared[bounded]:
            gain = reduction(squared)
            n = len(squared[bounded])
            jackknife = [reduction({m:v[:i]+v[i+1:] for m,v in squared.items()}) for i in range(n)] if n>1 else []
            se = math.sqrt((n-1)/n*sum((v-sum(jackknife)/n)**2 for v in jackknife)) if jackknife else None
            result["paired_rmse"][target] = {"stage":1,"paired_datasets":n,"rmse_reduction_fraction":gain,
                "exploratory_delete_dataset_jackknife_se":se,"prespecified_25pct_prediction_met":gain>=.25}
        result["terminal_agreement"][target] = {"compared_point_contrasts":len(terminal_differences),
            "maximum_absolute_difference":max(terminal_differences,default=None)}
    plans = [r["support_planning"] for r in records]
    sizes = [p["planning_entry_n"] for p in plans if p["planning_entry_n"] is not None]
    result["support"] = {"datasets_without_finite_omission_plan":sum(p["planning_entry_n"] is None for p in plans),
        "median_planning_entry_n":median(sizes) if sizes else None,"maximum_planning_entry_n":max(sizes,default=None),
        "minimum_independent_transition_cell":min((c["independent_patients"] for p in plans for c in p["cells"]),default=None),
        "maximum_empirical_omission_union_bound":max((p["empirical_family_omission_union_bound"] for p in plans),default=None),
        "terminal_nonempty_cells_without_interior_outcomes":sum(c["independent_patients"]>0 and c["interior_outcomes"]==0
                                                               for p in plans for c in p["terminal_action_history_support"])}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    roots = [p for p in sorted(Path(args.root).iterdir()) if (p/"summary.json").exists()]
    atomic_json(args.output,{p.name:analyse(p) for p in roots})


if __name__ == "__main__":
    main()
