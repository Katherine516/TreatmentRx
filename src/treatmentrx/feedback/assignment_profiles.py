"""Paired fresh-seed assignment calibration and independent profile audit."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from treatmentrx.feedback.sequential_revision import _point_errors
from treatmentrx.feedback.uncertainty_validation import (
    ValidationProtocol, _replication, failure_result, prepare_replication, summarize,
)

PROCEDURES = dict(fixed_assignment="selected_stable", selected_assignment="selected_calibrated")


@dataclass(frozen=True)
class AssignmentProfileProtocol:
    patients: int = 2400
    scenarios: tuple = ("baseline", "rare_high_dose", "omitted_modifier")
    replications: int = 3
    bootstrap: int = 19
    seed: int = 20351119

    def validation(self):
        return ValidationProtocol(patients=self.patients, scenarios=self.scenarios,
            replications=self.replications, bootstrap=self.bootstrap, seed=self.seed,
            inference_spec="selected_calibrated", overlap_rule="wilson_local", profile_checks=True,
            version="assignment-profile-development-v1")

    def manifest(self):
        config = self.validation()
        old = {seed+i*100003 for seed,count in ((20261001,20),(20261117,20),(20261203,20),
            (20270123,12),(20270211,50),(20270301,200)) for i in range(count)}
        old |= {seed+j*10000019+i*100003 for seed in (20330927,20341013) for j in range(2) for i in range(3)}
        if old & {self.seed+i*100003 for i in range(self.replications)}:
            raise ValueError("Fresh seeds required")
        from treatmentrx.estimation.assignment_calibration import RIDGES, TEMPERATURES
        from treatmentrx.estimation.profile_adequacy import ProfileCheckSpec
        return dict(config=asdict(self), validation=config.manifest(), procedures=PROCEDURES,
            assignment_candidates=dict(ridge=RIDGES, temperature=TEMPERATURES),
            assignment_selection="Stage-specific 3-fold log loss in policy-development patients; nested 3x3-fold diagnostics",
            refitting="Freeze selected ridge/temperature; refit coefficients in allowed nuisance folds and patient bootstraps",
            comparator="Both use the same modifier-aware assignment basis everywhere; fixed comparator ridge .25, temperature 1",
            profile_check=asdict(ProfileCheckSpec()),
            profile_target="Independent neighborhood-average sequential residual contrast; approximate Bonferroni t equivalence screen, not pointwise validation",
            neighborhood="Same sex, modifier and feasible menu; RMS standardized distance <=1 over other five histories",
            missing_evidence="Every feasible pair must pass equivalence; unsupported/inconclusive/detected-bias => first-stage review",
            decision_ablation="Record decisions before and after profile guard; terminal decisions unchanged",
            assignment_audit="Final-test log loss, Brier and reliability; simulator-only probability error and false support clearance/rejection",
            support="Raw probability floor .05 unchanged; no clipping or audit-driven refitting",
            seed_schedule="seed + replication*100003; paired scenarios and procedures",
            purpose="Development diagnostic only; no independent locked assessment or clinical validation",
            clinical_release=False)


def _paired(task):
    protocol, scenario, index = task
    config = protocol.validation()
    try:
        prepared = prepare_replication(config, scenario, index)
    except (ValueError, ArithmeticError) as error:
        return {name: failure_result(config,index,error) for name in PROCEDURES}
    return {name: _replication(replace(config,inference_spec=selector),scenario,index,prepared)
            for name,selector in PROCEDURES.items()}


def summary(rows, config):
    report = {}
    common = [r for r in rows if all("point" in r[name]["inference"] for name in PROCEDURES)]
    for name in PROCEDURES:
        values = [r[name] for r in rows]
        status = {}
        for r in values:
            for probe in r.get("profile_audit",{}).get("profiles",{}).values():
                status[probe["status"]] = status.get(probe["status"],0)+1
        assignment = []
        for stage in (0,1):
            cells = [r["assignment_locked_diagnostics"][stage] for r in values if "assignment_locked_diagnostics" in r]
            assignment.append(dict(stage=stage, datasets=len(cells),
                mean_log_loss=sum(c["observed_scores"]["log_loss"] for c in cells)/len(cells) if cells else None,
                mean_brier=sum(c["observed_scores"]["brier"] for c in cells)/len(cells) if cells else None,
                false_clear_pairs=sum(c["false_clear_pairs"] for c in cells),
                truly_low_pairs=sum(c["truly_low_pairs"] for c in cells),
                false_reject_pairs=sum(c["false_reject_pairs"] for c in cells),
                truly_supported_pairs=sum(c["truly_supported_pairs"] for c in cells)))
        report[name] = dict(metrics=summarize(values,config), assignment=assignment,
            paired_point_errors=_point_errors([r[name] for r in common]), common_point_fit_datasets=len(common),
            profile_status_counts=status, missing_profile_audit_datasets=sum("profile_audit" not in r for r in values),
            model_selection_supported=sum(r.get("inference_selection",{}).get("selection_support_passed",False) for r in values),
            usable_inference=sum(r["selection_support_passed"] and r["methods"]["split_bootstrap_max"]["interval_available"] for r in values),
            before_guard_recommendations=sum(p.get("decision_before_profile_check",p["decision"])["status"] == "research_recommend"
                for r in values for p in r["methods"]["split_bootstrap_max"]["probes"]),
            selected=[r.get("assignment_specifications") for r in values])
    return report


def run_study(protocol, output, workers=3, progress=None):
    path=Path(output)
    paths=[path,path.with_suffix(".json"),path.with_suffix(".protocol.json")]
    if path.suffix != ".html" or any(p.exists() for p in paths):
        raise ValueError("Choose a fresh HTML output path")
    if type(workers) is not int or workers not in range(1,5):
        raise ValueError("Use 1–4 workers")
    manifest=protocol.manifest()
    root=Path(__file__).resolve().parents[1]
    manifest["source_hashes"]={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ("estimation","simulation","feedback") for p in sorted((root/folder).glob("*.py"))}
    manifest["protocol_hash"]=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    path.parent.mkdir(parents=True,exist_ok=True)
    paths[2].write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    report=dict(protocol=manifest,cells={},status="running",clinical_release=False)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for scenario in protocol.scenarios:
            rows=[]
            for row in pool.map(_paired,[(protocol,scenario,i) for i in range(protocol.replications)]):
                rows.append(row)
                if progress:
                    progress(f"{scenario}: {len(rows)}/{protocol.replications} paired datasets")
            report["cells"][scenario]=dict(replications=rows,summary=summary(rows,protocol.validation()))
            paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    report["status"]="completed_development_diagnostic"
    paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    table=[]
    for scenario,cell in report["cells"].items():
        for name,row in cell["summary"].items():
            metric=row["metrics"]["split_bootstrap_max"]
            table.append(f'<tr><td>{scenario}</td><td>{name}</td><td>{row["model_selection_supported"]}/{protocol.replications}</td>'
                f'<td>{row["usable_inference"]}/{protocol.replications}</td><td>{metric["simultaneous_coverage"]["events"]}/{protocol.replications}</td>'
                f'<td>{row["before_guard_recommendations"]} → {metric["recommendation_count"]}</td>'
                f'<td>{html.escape(str(row["profile_status_counts"]))}</td></tr>')
    body='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Assignment and local contrast diagnostics</title><style>body{max-width:1250px;margin:40px auto;padding:0 20px;font:16px/1.6 system-ui;color:#193044}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #ccd;padding:8px;text-align:left}.table{overflow-x:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}aside{background:#fff2d7;padding:16px}</style>
<h1>Assignment calibration and independent profile checks</h1><aside>Synthetic research only. Small development study; no clinical authorization or calibrated-coverage claim.</aside>
<p>Paired procedures share frozen policies, partitions, outcome model candidates and profile guards. Assignment regularization and temperature are selected using development assignment labels only. Hyperparameters remain frozen in inference and patient bootstraps.</p>
<p>Audit patients never select models or tune confidence bands. First-stage recommendations require every local dose contrast to satisfy an approximate equivalence screen. Unsupported or imprecise neighborhoods remain under review. Neighborhood equivalence does not establish pointwise coverage.</p>
<div class="table"><table><tr><th>Scenario</th><th>Assignment</th><th>Model selection supported</th><th>Usable inference before profile guard</th><th>Family coverage</th><th>Recommendations before → after guard</th><th>Profile audit statuses</th></tr>'''
    body+=''.join(table)+'</table></div><h2>Full measured summaries</h2><pre>'+html.escape(json.dumps({s:c['summary'] for s,c in report['cells'].items()},indent=2))+'</pre>'
    body+='<h2>Protocol recorded before simulation</h2><pre>'+html.escape(json.dumps(manifest,indent=2))+'</pre></html>'
    path.write_text(body,encoding="utf-8")
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",default="artifacts/assignment_profile_development.html")
    parser.add_argument("--workers",type=int,default=3)
    args=parser.parse_args()
    result=run_study(AssignmentProfileProtocol(),args.output,args.workers,progress=lambda s:print(s,flush=True))
    print(result["status"])


if __name__ == "__main__":
    main()
