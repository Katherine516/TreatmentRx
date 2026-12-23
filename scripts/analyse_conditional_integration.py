"""Describe saved integration-study workers without refitting or selecting models.

The ALT correlation and paired RMSE jackknife are exploratory diagnostics.
Requested-denominator coverage remains the prespecified summary's quantity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def correlation(xs, ys):
    if len(xs)<3:
        return None
    mx, my = sum(xs)/len(xs), sum(ys)/len(ys)
    denominator = math.sqrt(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))
    return sum((x-mx)*(y-my) for x,y in zip(xs,ys))/denominator if denominator else None


def analyse(root):
    root = Path(root)
    summary = json.loads((root/"summary.json").read_text())
    records = [json.loads(p.read_text())["result"] for p in sorted((root/"workers").glob("*.json"))]
    workers = [record["result"] for record in records if record["result"] is not None]
    output = {"scope":"posthoc_saved_worker_diagnostics",
              "summary_sha256":hashlib.sha256((root/"summary.json").read_bytes()).hexdigest(),
              "source_sha256":json.loads((root/"manifest.json").read_text())["source_sha256"],
              "workers_requested":summary["workers_requested"],"workers_completed":len(workers),
              "methods":{},"paired_rmse":{},"failed_draws":[]}
    hepatotoxic = {"JAK-inhibitor","methotrexate-optimization"}
    for method in summary["methods"]:
        output["methods"][method] = {}
        for stage in (1,2):
            rows = [r for w in workers for r in w["rows"] if r["method"]==method and r["stage"]==stage]
            pairs = [p for r in rows for p in r["pairs"]]
            widths = [(p["upper"]-p["lower"])/2 for p in pairs if p["lower"] is not None]
            available = [r for r in rows if r["interval_available"]]
            exposed, control, by_pair = [], [], {}
            for row in rows:
                for pair in row["pairs"]:
                    by_pair.setdefault(pair["arm"]+" vs "+pair["comparator"],[]).append(pair["estimation_error"])
                    a, b = pair["arm"] in hepatotoxic, pair["comparator"] in hepatotoxic
                    if a != b:
                        exposed.append((row["features"]["alt"],pair["estimation_error"] if a else -pair["estimation_error"]))
                    else:
                        control.append((row["features"]["alt"],pair["estimation_error"]))
            output["methods"][method][str(stage)] = {
                "assessment_completed":len(rows),"interval_available":len(available),
                "coverage_conditional_on_available":sum(r["all_pairs_point_covered"] for r in available)/len(available) if available else None,
                "median_interval_halfwidth_available":median(widths) if widths else None,
                "recommendations":sum(r["recommended"] for r in rows),
                "below_margin_recommendations":sum(r["below_margin_recommendation"] for r in rows),
                "maximum_reference_halfwidth":max((3.5*p["matched"]["monte_carlo_se"] for p in pairs),default=None),
                "mean_signed_error_by_pair":{key:sum(values)/len(values) for key,values in by_pair.items()},
                "exploratory_alt_diagnostic":{
                    "hepatotoxic_vs_other_pairs":len(exposed),
                    "correlation":correlation([x for x,y in exposed],[y for x,y in exposed]),
                    "control_pairs":len(control),
                    "control_correlation":correlation([x for x,y in control],[y for x,y in control])}}
        for worker in workers:
            output["failed_draws"].extend({"seed":worker["seed"],"method":method,**f}
                                         for f in worker["bootstrap_failures"][method])
    for target in ("complete","retained"):
        groups = []
        for worker in workers:
            item = {}
            for method in ("bounded_"+target,"integrated_"+target):
                errors = [p["estimation_error"] for r in worker["rows"] if r["method"]==method and r["stage"]==1 for p in r["pairs"]]
                item[method] = (sum(e*e for e in errors),len(errors))
            if all(count for total,count in item.values()):
                groups.append(item)
        def reduction(values):
            mse = {m:sum(g[m][0] for g in values)/sum(g[m][1] for g in values)
                   for m in ("bounded_"+target,"integrated_"+target)}
            return 1-math.sqrt(mse["integrated_"+target]/mse["bounded_"+target])
        if len(groups)>2:
            value = reduction(groups)
            jack = [reduction(groups[:i]+groups[i+1:]) for i in range(len(groups))]
            center = sum(jack)/len(jack)
            se = math.sqrt((len(jack)-1)/len(jack)*sum((x-center)**2 for x in jack))
            output["paired_rmse"][target] = {"completed_paired_fits":len(groups),"stage1_reduction":value,
                "jackknife_se":se,"approximate_95pct_interval":[value-1.96*se,value+1.96*se]}
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study_dir")
    print(json.dumps(analyse(parser.parse_args().study_dir),indent=2,allow_nan=False))
