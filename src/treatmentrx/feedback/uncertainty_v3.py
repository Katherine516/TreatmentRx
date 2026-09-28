"""Development-selected inference, stress-size study and locked assessment.

The protocol and implementation hashes are written before data generation.
Pilot, overlap-audit and locked cohorts have disjoint seed schedules. The
locked analysis runs even when the pilot exposes a failure; it cannot tune the
already fixed selection and overlap rules.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from types import SimpleNamespace

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.inference_selection import CANDIDATES
from treatmentrx.estimation.model_registry import candidate_registry
from treatmentrx.estimation.policy_evaluation import FrozenPolicy
from treatmentrx.estimation.regimen_study import fit_library, fit_propensities, select_policy
from treatmentrx.feedback.uncertainty_validation import (
    METHODS, ValidationProtocol, _replication, prepare_replication, probe_support,
    probes, split_patients, summarize, wilson, failure_result,
)
from treatmentrx.simulation.dose_cohort import A_LOW, feasible_actions
from treatmentrx.simulation.uncertainty_scenarios import SCENARIOS, Scenario


@dataclass(frozen=True)
class V3Protocol:
    pilot_seed: int = 20270123
    overlap_seed: int = 20270211
    locked_seed: int = 20270301
    pilot_scenarios: tuple[str, ...] = ("delayed_harm", "population_shift", "omitted_modifier")
    pilot_sizes: tuple[int, ...] = (600, 2000, 6000)
    pilot_replications: int = 12
    pilot_bootstrap: int = 49
    overlap_sizes: tuple[int, ...] = (600, 2000, 6000)
    overlap_multipliers: tuple[float, ...] = (.02, .1, 1.)
    overlap_replications: int = 50
    locked_scenarios: tuple[str, ...] = SCENARIOS
    locked_patients: int = 600
    locked_replications: int = 200
    locked_bootstrap: int = 499
    version: str = "dose-uncertainty-v3-development-selected"

    def __post_init__(self):
        if any(type(x) is not int for x in (self.pilot_seed,self.overlap_seed,self.locked_seed,
                self.pilot_replications,self.pilot_bootstrap,self.overlap_replications,
                self.locked_patients,self.locked_replications,self.locked_bootstrap)):
            raise ValueError("Integer seeds and run sizes required")
        if (self.pilot_replications < 2 or self.pilot_bootstrap < 19 or self.overlap_replications < 2
                or self.locked_replications < 2 or self.locked_bootstrap < 19 or self.locked_patients < 120):
            raise ValueError("Insufficient run sizes")
        if (not self.pilot_sizes or not self.overlap_sizes or any(type(n) is not int or n < 600 for n in
                self.pilot_sizes+self.overlap_sizes) or len(set(self.pilot_sizes)) != len(self.pilot_sizes)
                or len(set(self.overlap_sizes)) != len(self.overlap_sizes)
                or any(s not in SCENARIOS for s in self.pilot_scenarios+self.locked_scenarios)
                or len(set(self.pilot_scenarios)) != len(self.pilot_scenarios)
                or len(set(self.locked_scenarios)) != len(self.locked_scenarios)
                or not self.overlap_multipliers or len(set(self.overlap_multipliers)) != len(self.overlap_multipliers)
                or any(isinstance(x,bool) or not math.isfinite(x) or x <= 0 for x in self.overlap_multipliers)):
            raise ValueError("Invalid scenario or grid")
        old = {20261001+100003*i for i in range(20)} | {20261117+100003*i for i in range(20)}
        schedules = [{seed+100003*i for i in range(n)} for seed,n in (
            (self.pilot_seed,self.pilot_replications),
            (self.overlap_seed,self.overlap_replications),
            (self.locked_seed,self.locked_replications))]
        if any(x & old for x in schedules) or any(schedules[i] & schedules[j]
                for i in range(3) for j in range(i+1,3)):
            raise ValueError("All seed schedules must be fresh and disjoint")

    def validation(self, *, phase, patients):
        seed, repeats, draws, scenarios = ((self.pilot_seed,self.pilot_replications,self.pilot_bootstrap,self.pilot_scenarios)
            if phase == "pilot" else (self.locked_seed,self.locked_replications,self.locked_bootstrap,self.locked_scenarios))
        return ValidationProtocol(patients=patients,replications=repeats,bootstrap=draws,seed=seed,
            scenarios=scenarios,version=self.version+":"+phase,
            inference_spec="selected_modifier",overlap_rule="wilson_local")

    def manifest(self):
        return dict(config=asdict(self), selected_specifications=list(CANDIDATES),
            complexity_selection="3-fold patient-out-of-fold immediate-reward loss, rich basis only if paired improvement > 1 SE",
            essential_covariates="Six mandatory history variables plus measured modifier in both candidate bases",
            development_policy_patients=300,
            pilot_target="Same selected 300-patient policy development size at every total N; extra development rows reserved",
            pilot="Fresh-seed sample-size by scenario study with full FQE bootstrap, all failure datasets retained",
            overlap="Compare fitted raw 0.05 screen with 95% Wilson lower bound of neighborhood action frequency",
            overlap_truth="Known simulation propensity used only to count false-clear and false-denial events",
            locked="Full seven-scenario assessment; outcome cannot select a basis, threshold or target population",
            locked_minimum="200 datasets/scenario and 499 trajectory bootstrap draws per available dataset",
            unconditional_family="All 14 prespecified feasible contrasts; unavailable intervals count as coverage failures",
            clinical_release=False,automatic_release_prohibited=True)


def _prepare_pilot(protocol, scenario_name, index, total_n):
    validation = protocol.validation(phase="pilot",patients=total_n)
    if total_n == 600:
        return prepare_replication(validation,scenario_name,index)
    seed = validation.seed+100003*index
    development_pool,inference,final_test = split_patients(Scenario(scenario_name).cohort(total_n,seed),seed+7)
    development = development_pool[:300]
    if scenario_name == "population_shift":
        baseline = {p.patient_index:p for p in Scenario("baseline").cohort(total_n,seed+19)}
        development = [baseline[p.patient_index] for p in development]
    specs = candidate_registry()
    winner, weights, ranking = select_policy(development,specs)
    models,_ = fit_library(development,specs)
    policy = FrozenPolicy(models,weights)
    propensity = fit_propensities(inference)
    return development,inference,final_test,winner,weights,ranking,models,policy,propensity


def _pilot_dataset(task):
    protocol,scenario,n,index = task
    validation = protocol.validation(phase="pilot",patients=n)
    try:
        prepared = _prepare_pilot(protocol,scenario,index,n)
    except (ValueError,ArithmeticError) as error:
        return failure_result(validation,index,error)
    return _replication(validation,scenario,index,prepared)


def _locked_dataset(task):
    protocol,scenario,index = task
    return _replication(protocol.validation(phase="locked",patients=protocol.locked_patients),scenario,index)


def _overlap_dataset(task):
    protocol,n,multiplier,index = task
    seed = protocol.overlap_seed+100003*index
    scenario = Scenario("baseline",high_dose_multiplier=multiplier)
    _,inference,_ = split_patients(scenario.cohort(n,seed),seed+7)
    out = dict(replication=index,seed=seed,probes=[],status="ok")
    try:
        propensity = fit_propensities(inference)
        design = InferenceDesign.fit(inference,"linear_modifier")
        model = SimpleNamespace(design=design)
    except (ValueError,ArithmeticError) as error:
        out["status"] = "unavailable_propensity"
        out["reason"] = str(error)
        return out
    for name,features,stage in probes():
        truth = scenario.probabilities(features,stage)
        raw = probe_support(inference,propensity,model,features,stage,"raw")
        conservative = probe_support(inference,propensity,model,features,stage,"wilson_local")
        out["probes"].append(dict(name=name,stage=stage,
            actions={a:dict(true_propensity=truth[a],true_below_floor=truth[a] < .05,
                raw_clear=bool(raw[a]),wilson_clear=bool(conservative[a]))
                for a in feasible_actions(features,stage)}))
    return out


def _summarize_overlap(rows):
    result = {}
    for rule,field in (("raw","raw_clear"),("wilson_local","wilson_clear")):
        below = [(r,a) for r in rows if r["status"] == "ok" for p in r["probes"]
                 for a in p["actions"].values() if a["true_below_floor"]]
        above = [(r,a) for r in rows if r["status"] == "ok" for p in r["probes"]
                 for a in p["actions"].values() if not a["true_below_floor"]]
        # The dataset is the independent unit. Probe/actions within a dataset
        # are correlated and are never used as a binomial CI denominator.
        false_clear = sum(any(a[field] and a["true_below_floor"] for p in r["probes"]
                              for a in p["actions"].values()) for r in rows if r["status"]=="ok")
        nonclear_above_floor = sum(r["status"]!="ok" or any(not a[field] and not a["true_below_floor"]
                             for p in r["probes"] for a in p["actions"].values()) for r in rows)
        result[rule] = dict(any_false_clear=wilson(false_clear,len(rows)),
            any_nonclear_above_floor=wilson(nonclear_above_floor,len(rows)),
            descriptive_false_clear_actions=sum(a[field] for _,a in below),
            descriptive_below_floor_actions=len(below),
            descriptive_true_supported_actions=sum(a[field] for _,a in above),
            descriptive_at_or_above_floor_actions=len(above))
    return dict(rules=result,fit_availability=wilson(sum(r["status"]=="ok" for r in rows),len(rows)),
        clinical_release=False)


def _source_hashes():
    root=Path(__file__).resolve().parents[1]
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ("estimation","simulation","feedback")
        for p in sorted((root/folder).glob("*.py"))}


def run_v3(protocol,output,*,workers=4,resume=False,progress=None):
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError("Use 1–4 workers")
    path=Path(output)
    if path.suffix.lower() != ".html":
        raise ValueError("HTML output required")
    results=path.with_suffix(".json")
    manifest_path=path.with_suffix(".protocol.json")
    if resume:
        if not results.exists() or not manifest_path.exists():
            raise ValueError("No incomplete study to resume")
        manifest=json.loads(manifest_path.read_text())
        report=json.loads(results.read_text())
        if (report["status"]=="completed" or manifest["config"]!=json.loads(json.dumps(asdict(protocol)))
                or manifest["source_hashes"]!=_source_hashes()):
            raise ValueError("Completed or mismatched study cannot be resumed")
    else:
        if any(p.exists() for p in (path,results,manifest_path)):
            raise ValueError("Choose a fresh output path")
        path.parent.mkdir(parents=True,exist_ok=True)
        manifest=protocol.manifest()
        manifest["source_hashes"]=_source_hashes()
        manifest["execution_workers"]=workers
        manifest["protocol_hash"]=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
        manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        report=dict(protocol=manifest,status="pilot",pilot={},overlap={},locked={},
            clinical_release=False,automatic_release_prohibited=True)
    def checkpoint():
        temporary=results.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
        temporary.replace(results)
    checkpoint()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for scenario in protocol.pilot_scenarios:
            for n in protocol.pilot_sizes:
                key=f"{scenario}:n={n}"
                cell=report["pilot"].setdefault(key,dict(scenario=scenario,patients=n,replications=[]))
                start=len(cell["replications"])
                tasks=((protocol,scenario,n,i) for i in range(start,protocol.pilot_replications))
                for row in pool.map(_pilot_dataset,tasks):
                    cell["replications"].append(row)
                    if len(cell["replications"])%4==0:checkpoint()
                cell["summary"]=summarize(cell["replications"],protocol.validation(phase="pilot",patients=n))
                cell["selected_specifications"]={s:sum(r.get("selected_inference_spec")==s for r in cell["replications"])
                                                  for s in CANDIDATES}
                checkpoint()
                if progress:progress(f"pilot {key}: {len(cell['replications'])}/{protocol.pilot_replications}")
        report["status"]="overlap"
        checkpoint()
        for multiplier in protocol.overlap_multipliers:
            for n in protocol.overlap_sizes:
                key=f"n={n};multiplier={multiplier}"
                cell=report["overlap"].setdefault(key,dict(patients=n,multiplier=multiplier,replications=[]))
                start=len(cell["replications"])
                tasks=((protocol,n,multiplier,i) for i in range(start,protocol.overlap_replications))
                for row in pool.map(_overlap_dataset,tasks):
                    cell["replications"].append(row)
                    if len(cell["replications"])%10==0:checkpoint()
                cell["summary"]=_summarize_overlap(cell["replications"])
                checkpoint()
                if progress:progress(f"overlap {key}: {len(cell['replications'])}/{protocol.overlap_replications}")
        report["status"]="locked"
        checkpoint()
        for scenario in protocol.locked_scenarios:
            cell=report["locked"].setdefault(scenario,dict(replications=[]))
            start=len(cell["replications"])
            tasks=((protocol,scenario,i) for i in range(start,protocol.locked_replications))
            for row in pool.map(_locked_dataset,tasks):
                cell["replications"].append(row)
                if len(cell["replications"])%10==0:
                    checkpoint()
                    if progress:progress(f"locked {scenario}: {len(cell['replications'])}/{protocol.locked_replications}")
            cell["summary"]=summarize(cell["replications"],protocol.validation(phase="locked",patients=protocol.locked_patients))
            cell["selected_specifications"]={s:sum(r.get("selected_inference_spec")==s for r in cell["replications"])
                                              for s in CANDIDATES}
            checkpoint()
    if manifest["source_hashes"]!=_source_hashes():
        raise ValueError("Scientific source files changed during the study")
    report["status"]="completed"
    report["assessment_sized"]=(protocol.locked_replications>=200 and protocol.locked_bootstrap>=499
        and set(protocol.locked_scenarios)==set(SCENARIOS))
    report["preliminary_research_criteria_passed"]=(report["assessment_sized"] and all(
        cell["summary"][method]["preliminary_research_criteria_passed"]
        for cell in report["locked"].values() for method in METHODS))
    checkpoint()
    render_v3(report,path)
    return report


def render_v3(report,path):
    body=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Dose uncertainty v3</title>',
        '<meta name="viewport" content="width=device-width,initial-scale=1"><style>body{max-width:1200px;margin:32px auto;padding:0 18px;font:16px/1.5 system-ui;color:#193044}table{border-collapse:collapse;width:100%;font-size:13px}th,td{border:1px solid #ccd;padding:7px;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}aside{padding:16px;background:#fff0d6}</style>',
        '<h1>Development-selected dose inference</h1><aside>Synthetic research only. No clinical authorization. The locked results cannot tune this protocol.</aside>',
        '<h2>Targeted sample-size and coverage pilot</h2><table><tr><th>Scenario</th><th>Total N</th><th>Band</th><th>Family coverage</th><th>Availability</th><th>Any false recommendation</th><th>Abstention</th></tr>']
    def rate(row):return f'{row["events"]}/{row["n"]}'
    for cell in report['pilot'].values():
        for method,s in cell['summary'].items():
            body.append(f'<tr><td>{html.escape(cell["scenario"])}</td><td>{cell["patients"]}</td><td>{html.escape(method)}</td><td>{rate(s["simultaneous_coverage"])}</td><td>{rate(s["interval_availability"])}</td><td>{rate(s["false_recommendation_family_rate"])}</td><td>{s["abstention_rate"]:.1%}</td></tr>')
    body.append('</table><h2>Overlap screen audit</h2><table><tr><th>N</th><th>Multiplier</th><th>Screen</th><th>Any false clearance</th><th>Any non-clearance above propensity floor</th></tr>')
    for cell in report['overlap'].values():
        for rule,s in cell['summary']['rules'].items():
            body.append(f'<tr><td>{cell["patients"]}</td><td>{cell["multiplier"]}</td><td>{rule}</td><td>{rate(s["any_false_clear"])}</td><td>{rate(s["any_nonclear_above_floor"])}</td></tr>')
    body.append('</table><h2>Locked assessment</h2><table><tr><th>Scenario</th><th>Band</th><th>Family coverage</th><th>95% MC coverage interval</th><th>Availability</th><th>Any false recommendation</th><th>Abstention</th></tr>')
    for name,cell in report['locked'].items():
        for method,s in cell['summary'].items():
            c=s['simultaneous_coverage'];lo,hi=c['interval']
            body.append(f'<tr><td>{html.escape(name)}</td><td>{html.escape(method)}</td><td>{rate(c)}</td><td>{lo:.1%}–{hi:.1%}</td><td>{rate(s["interval_availability"])}</td><td>{rate(s["false_recommendation_family_rate"])}</td><td>{s["abstention_rate"]:.1%}</td></tr>')
    body.append('</table><h2>Protocol recorded before data generation</h2><pre>'+html.escape(json.dumps(report['protocol'],indent=2))+'</pre></html>')
    Path(path).write_text(''.join(body),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='artifacts/uncertainty_v3.html')
    parser.add_argument('--workers',type=int,choices=range(1,5),default=4)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    report=run_v3(V3Protocol(),args.output,workers=args.workers,resume=args.resume,
                  progress=lambda message:print(message,flush=True))
    print(json.dumps(dict(status=report['status'],report=str(Path(args.output).resolve()),
        clinical_release=False,preliminary_research_criteria_passed=report['preliminary_research_criteria_passed'])))


if __name__=='__main__':main()
