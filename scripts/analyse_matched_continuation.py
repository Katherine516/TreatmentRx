"""Post-run paired diagnostics from saved workers; never fits a model."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def mean_se(values):
    center = sum(values)/len(values)
    se = math.sqrt(sum((x-center)**2 for x in values)/(len(values)*(len(values)-1))) if len(values)>1 else None
    return {"mean":center,"monte_carlo_se":se,
            "approximate_95pct_interval":[center-1.96*se,center+1.96*se] if se is not None else None}


def analyse(root):
    root = Path(root)
    summary = json.loads((root/"summary.json").read_text())
    records = [json.loads(path.read_text())["result"] for path in sorted((root/"workers").glob("*.json"))]
    workers = sorted([r["result"] for r in records if r["result"] is not None],key=lambda r:r["seed"])
    out = {"scope":"posthoc_analysis_of_prespecified_development_results",
           "summary_sha256":hashlib.sha256((root/"summary.json").read_bytes()).hexdigest(),
           "source_sha256":json.loads((root/"manifest.json").read_text())["source_sha256"],
           "workers":len(workers),"paired_complete":{},"uncertainty":{},"terminal_sd":{}}
    for stage in (1,2):
        paired_rates, mse_groups = [], []
        for result in workers:
            rows = {method:[r for r in result["rows"] if r["method"]==method and r["stage"]==stage]
                    for method in ("linear_complete","bounded_complete")}
            if not all(rows.values()):
                continue
            paired_rates.append((sum(r["all_pairs_point_covered"] for r in rows["bounded_complete"])
                                 -sum(r["all_pairs_point_covered"] for r in rows["linear_complete"]))
                                /summary["protocol"]["patients"])
            pairs = {method:[p for r in values for p in r["pairs"] if p["clamp_probability"]>=.1]
                     for method,values in rows.items()}
            mse_groups.append({method:(sum(p["estimation_error"]**2 for p in values),len(values))
                               for method,values in pairs.items()})
        def reduction(groups):
            mse = {m:sum(g[m][0] for g in groups)/sum(g[m][1] for g in groups)
                   for m in ("linear_complete","bounded_complete")}
            return 1-math.sqrt(mse["bounded_complete"]/mse["linear_complete"])
        ratio = reduction(mse_groups)
        jack = [reduction(mse_groups[:i]+mse_groups[i+1:]) for i in range(len(mse_groups))]
        center = sum(jack)/len(jack)
        se = math.sqrt((len(jack)-1)/len(jack)*sum((x-center)**2 for x in jack))
        out["paired_complete"][str(stage)] = {
            "coverage_difference":mean_se(paired_rates),"high_clamp_rmse_reduction":ratio,
            "jackknife_se_of_reduction":se,"approximate_95pct_interval_of_reduction":[ratio-1.96*se,ratio+1.96*se]}
    for method in summary["methods"]:
        out["uncertainty"][method] = {}
        for stage in (1,2):
            pairs = [p for w in workers for r in w["rows"] if r["method"]==method and r["stage"]==stage for p in r["pairs"]]
            widths = [(p["upper"]-p["lower"])/2 for p in pairs if p["lower"] is not None]
            out["uncertainty"][method][str(stage)] = {"median_interval_halfwidth":median(widths) if widths else None,
                "maximum_reference_halfwidth":max(3.5*p["matched"]["monte_carlo_se"] for p in pairs) if pairs else None}
        sd = [w["fit_metadata"].get(method,{}).get("terminal_sd") for w in workers]
        sd = [s for s in sd if s is not None]
        if sd:
            out["terminal_sd"][method] = {"mean":sum(sd)/len(sd),"minimum":min(sd),"maximum":max(sd)}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study_dir")
    print(json.dumps(analyse(parser.parse_args().study_dir),indent=2,allow_nan=False))
