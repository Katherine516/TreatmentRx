"""Version-2 paired inference comparison and dose-support planning study.

All specifications, seeds and grid cells are recorded before simulation. This
does not select a winner from final-test coverage or enable clinical release.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import statistics
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from treatmentrx.estimation.inference_design import InferenceDesign, INFERENCE_SPECS, NONLINEAR_TERMS, MODIFIER_TERMS
from treatmentrx.estimation.model_registry import MANDATORY
from treatmentrx.estimation.policy_evaluation import FrozenPolicy, fit_policy_evaluation
from treatmentrx.estimation.regimen_study import fit_propensities, raw_probabilities, effective_size, SUPPORT_FLOOR, MIN_LOCAL_COUNT
from treatmentrx.feedback.uncertainty_validation import (
    ValidationProtocol, METHODS, probes, split_patients, summarize, wilson, _replication, prepare_replication,
)
from treatmentrx.simulation.dose_cohort import ARMS, A_LOW, A_HIGH, CATALOG, feasible_actions
from treatmentrx.simulation.uncertainty_scenarios import Scenario, SCENARIOS


@dataclass(frozen=True)
class RevisionProtocol:
    patients: int = 600
    replications: int = 20
    bootstrap: int = 99
    seed: int = 20261117
    support_seed: int = 20261203
    support_replications: int = 20
    sample_sizes: tuple[int, ...] = (600, 2000, 6000)
    dose_multipliers: tuple[float, ...] = (.02, .1, 1.)
    scenarios: tuple[str, ...] = SCENARIOS
    version: str = "dose-inference-specification-v2"

    def __post_init__(self):
        self.inference_protocol("linear")
        if (type(self.support_seed) is not int or type(self.support_replications) is not int
                or self.support_replications < 2 or not self.sample_sizes or not self.dose_multipliers
                or len(set(self.sample_sizes)) != len(self.sample_sizes)
                or len(set(self.dose_multipliers)) != len(self.dose_multipliers)
                or any(type(n) is not int or n < 120 for n in self.sample_sizes)
                or any(isinstance(m, bool) or not math.isfinite(m) or m <= 0 for m in self.dose_multipliers)):
            raise ValueError("Invalid support study grid")
        # Fresh relative to the previous completed diagnostic protocol; also
        # keep support-planning cohorts out of the inference evaluation.
        old = {20261001+100003*i for i in range(20)}
        evaluation = {self.seed+100003*i for i in range(self.replications)}
        support = {self.support_seed+100003*i for i in range(self.support_replications)}
        if evaluation & old or support & (old | evaluation):
            raise ValueError("Evaluation/support seed schedules must be fresh and disjoint")

    def inference_protocol(self, specification):
        return ValidationProtocol(patients=self.patients, replications=self.replications,
            bootstrap=self.bootstrap, seed=self.seed, scenarios=self.scenarios,
            version=self.version, inference_spec=specification)

    def manifest(self):
        return dict(config=asdict(self), comparison="Paired datasets and identical frozen policy across specifications",
            inference_specifications={s: list(("intercept",)+MANDATORY+
                (NONLINEAR_TERMS if s != "linear" else ())+
                (MODIFIER_TERMS if s == "nonlinear_modifier" else ())) for s in INFERENCE_SPECS},
            primary_specification="nonlinear_modifier", reference_specification="linear",
            intermediate_specification="nonlinear", outcome_driven_selection=False,
            scope="Fixed finite probe family; conditional model-based inference; synthetic research only",
            base_protocol=self.inference_protocol("nonlinear_modifier").manifest(),
            dose_catalog=[asdict(a) | {"action_id": a.action_id} for a in CATALOG],
            support_estimand="Point-fit availability and decision-time overlap, not coverage or clinical power",
            planning_count_per_action_stage=65,
            planning_count_rationale="Heuristic 5 x 13 coefficients for the richest basis, not a theorem or power calculation",
            planning_probability="Binomial count proxy: each of six action/stage cells reaches target with 1-0.05/6 probability",
            support_fit_policy="Prespecified always-A-low feasible benchmark; support grid does not tune policies",
            support_rule="All feasible comparators, raw propensity >=0.05, count/ESS >=5, predecision covariate range",
            missing_modifier="Reject; never impute a modifier or import simulation truth into fitting",
            clinical_release=False)


def paired_replication(task):
    protocol, scenario, index = task
    base = protocol.inference_protocol("linear")
    try:
        prepared = prepare_replication(base, scenario, index)
    except (ValueError, ArithmeticError):
        # The existing wrapper records the reason and retains the denominator.
        return {s: _replication(protocol.inference_protocol(s), scenario, index) for s in INFERENCE_SPECS}
    return {s: _replication(protocol.inference_protocol(s), scenario, index, prepared) for s in INFERENCE_SPECS}


def minimum_binomial_n(probability, target=65, confidence=1-.05/6):
    """Independent-patient count planning proxy, not a clinical sample size."""
    if not 0 < probability <= 1 or type(target) is not int or target < 1 or not 0 < confidence < 1:
        raise ValueError("Invalid binomial planning inputs")
    if probability == 1:
        return target
    def enough(n):
        term = math.exp(n*math.log1p(-probability))
        cumulative = term
        for k in range(1, min(target, n+1)):
            term *= (n-k+1)/k * probability/(1-probability)
            cumulative += term
        return cumulative <= 1-confidence
    lo, hi = target-1, max(target, math.ceil(target/probability))
    while not enough(hi):
        hi *= 2
    while hi-lo > 1:
        middle = (lo+hi)//2
        if enough(middle):
            hi = middle
        else:
            lo = middle
    return hi


def support_replication(task):
    protocol, n, multiplier, index = task
    seed = protocol.support_seed+100003*index
    scenario = Scenario("baseline", high_dose_multiplier=multiplier)
    _, inference, _ = split_patients(scenario.cohort(n, seed), seed+7)
    counts = {f"{a}:stage-{j}": sum(p.stages[j].arm == a for p in inference) for j in (0, 1) for a in ARMS}
    result = dict(seed=seed, inference_patients=len(inference), counts=counts,
                  fit_available=False, planning_count_met=all(c >= 65 for c in counts.values()), probes=[])
    design = InferenceDesign.fit(inference, "nonlinear_modifier")
    try:
        fit_policy_evaluation(inference, FrozenPolicy({}, {"fixed:"+A_LOW: 1.}), inference_spec="nonlinear_modifier")
        result["fit_available"] = True
    except (ValueError, ArithmeticError) as error:
        result["fit_error"] = str(error)
    try:
        propensity = fit_propensities(inference)
    except (ValueError, ArithmeticError) as error:
        result["propensity_error"] = str(error)
        propensity = None
    for name, features, stage in probes():
        menu = feasible_actions(features, stage)
        query = design.support_vector(features)
        nearby = [p.stages[stage] for p in inference if math.sqrt(sum((a-b)**2 for a,b in
            zip(query, design.support_vector(p.stages[stage].features)))/len(query)) <= 1.]
        in_range = all(min(p.stages[stage].features[k] for p in inference) <= features[k] <=
            max(p.stages[stage].features[k] for p in inference) for k in design.support_names)
        estimated = raw_probabilities(propensity[stage], features, stage) if propensity else {}
        true = scenario.probabilities(features, stage)  # Diagnostic only, never used for decisions.
        actions = {}
        for action in menu:
            local = [s for s in nearby if s.arm == action]
            weights = [1/max(raw_probabilities(propensity[stage], s.features, stage)[action], 1e-12)
                       for s in local] if propensity else []
            ess = effective_size(weights)
            passed = bool(propensity and propensity[stage].fit.converged and in_range
                          and estimated[action] >= SUPPORT_FLOOR and len(local) >= MIN_LOCAL_COUNT and ess >= MIN_LOCAL_COUNT)
            actions[action] = dict(count=len(local), effective_count=ess, raw_propensity=estimated.get(action),
                                   true_propensity_diagnostic=true[action], support_passed=passed)
        result["probes"].append(dict(probe=name, stage=stage, actions=actions,
            all_actions_supported=all(a["support_passed"] for a in actions.values())))
    return result


def summarize_support(rows):
    counts = {}
    total = sum(r["inference_patients"] for r in rows)
    for key in rows[0]["counts"]:
        observed = [r["counts"][key] for r in rows]
        prevalence = sum(observed)/total
        counts[key] = dict(mean=statistics.mean(observed), minimum=min(observed), maximum=max(observed),
            estimated_marginal_frequency=prevalence,
            planning_inference_n=minimum_binomial_n(prevalence) if prevalence else None)
    requirements = [c["planning_inference_n"] for c in counts.values()]
    per_probe = {}
    for name, _, stage in probes():
        cells = [next(p for p in r["probes"] if p["probe"] == name and p["stage"] == stage) for r in rows]
        actions = {}
        for action in cells[0]["actions"]:
            values = [c["actions"][action] for c in cells]
            probabilities = [v["raw_propensity"] for v in values if v["raw_propensity"] is not None]
            actions[action] = dict(mean_local_count=statistics.mean(v["count"] for v in values),
                mean_local_ess=statistics.mean(v["effective_count"] for v in values),
                mean_raw_propensity=statistics.mean(probabilities) if probabilities else None,
                true_propensity_diagnostic=values[0]["true_propensity_diagnostic"],
                support_rate=wilson(sum(v["support_passed"] for v in values), len(values)))
        per_probe[f"{name}:stage-{stage}"] = dict(
            all_actions_support=wilson(sum(c["all_actions_supported"] for c in cells),len(cells)), actions=actions)
    return dict(point_fit_availability=wilson(sum(r["fit_available"] for r in rows),len(rows)),
        planning_count_met=wilson(sum(r["planning_count_met"] for r in rows),len(rows)),
        counts=counts, per_probe=per_probe,
        count_only_total_cohort_proxy=math.ceil(max(requirements)/.3) if all(requirements) else None,
        warning="Plug-in marginal-frequency count proxy only; does not ensure local overlap, bootstrap availability, coverage or clinical power",
        clinical_release=False)


def run_revision(protocol, output, workers=4, progress=print):
    path = Path(output)
    if path.suffix != ".html" or type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError("Use an HTML output and 1–4 workers")
    paths = [path, path.with_suffix('.json'), path.with_suffix('.protocol.json')]
    if any(p.exists() for p in paths):
        raise ValueError("Choose a fresh output path; no study artifacts are overwritten")
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = protocol.manifest()
    root = Path(__file__).resolve().parents[1]
    manifest['source_hashes'] = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ('estimation','simulation','feedback') for p in sorted((root/folder).glob('*.py'))}
    manifest['execution_workers'] = workers
    manifest['protocol_hash'] = hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    paths[2].write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    report = dict(protocol=manifest,status='running',scenarios={},dose_support={},clinical_release=False)
    def checkpoint():
        paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for scenario in protocol.scenarios:
            runs = []
            for i, row in enumerate(pool.map(paired_replication, [(protocol,scenario,i) for i in range(protocol.replications)])):
                runs.append(row)
                progress(f"{scenario}: {i+1}/{protocol.replications} paired datasets",flush=True)
            report['scenarios'][scenario] = {
                s: dict(summary=summarize([r[s] for r in runs],protocol.inference_protocol(s)),
                        replications=[r[s] for r in runs]) for s in INFERENCE_SPECS}
            checkpoint()
        for multiplier in protocol.dose_multipliers:
            for n in protocol.sample_sizes:
                rows = list(pool.map(support_replication,[(protocol,n,multiplier,i) for i in range(protocol.support_replications)]))
                report['dose_support'][f"n={n};multiplier={multiplier}"] = dict(
                    total_patients=n, multiplier=multiplier,summary=summarize_support(rows),replications=rows)
                checkpoint()
                progress(f"dose support: n={n}, multiplier={multiplier}, {len(rows)} datasets",flush=True)
    report['status'] = 'completed_diagnostic_study'
    report['automatic_release_prohibited'] = True
    report['preliminary_research_criteria_passed'] = set(protocol.scenarios)==set(SCENARIOS) and all(
        scenario['nonlinear_modifier']['summary'][method]['preliminary_research_criteria_passed']
        for scenario in report['scenarios'].values() for method in METHODS)
    checkpoint()
    render_report(report, paths[0])
    return report


def render_report(report,path):
    body = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        '<title>Dose inference revision study</title><style>body{font:16px/1.5 system-ui;max-width:1200px;margin:32px auto;padding:0 20px;color:#193044}table{border-collapse:collapse;font-size:13px;width:100%}td,th{border:1px solid #bbc;padding:7px;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}.warning{background:#fff0d6;padding:16px}h2{margin-top:36px}</style>',
        '<h1>Nonlinear and effect-modifier inference: fresh-seed evaluation</h1>',
        '<p class="warning">Synthetic diagnostic study. No clinical authorization. All specifications were fixed before evaluation. No winning method is selected from these results.</p>',
        '<p>Paired datasets, identical frozen continuation policies, independent development/inference/test splits. Confidence bands cover 14 fixed contrasts, not all future patients. Missing intervals count as coverage failures.</p>',
        '<h2>Inference comparison</h2><table><tr><th>Scenario</th><th>Basis</th><th>Band</th><th>Family coverage (95% MC interval)</th><th>Datasets with false recommendation</th><th>Available</th><th>Abstention</th></tr>']
    for scenario, variants in report['scenarios'].items():
        for spec, variant in variants.items():
            for method,s in variant['summary'].items():
                c,f,a = (s[k] for k in ('simultaneous_coverage','false_recommendation_family_rate','interval_availability'))
                lo,hi=c['interval']
                body.append(f'<tr><td>{html.escape(scenario)}</td><td>{spec}</td><td>{method}</td><td>{c["events"]}/{c["n"]} ({lo:.1%}–{hi:.1%})</td><td>{f["events"]}/{f["n"]}</td><td>{a["events"]}/{a["n"]}</td><td>{s["abstention_rate"]:.1%}</td></tr>')
    body.append('</table><h2>Dose-specific data requirements</h2><p>Multiplier changes high-dose assignment odds, not the dose amount. Counts are per inference partition (30% of the total cohort). The planning target is 65 patients per action/stage, a heuristic of five times the 13 coefficients. The binomial cohort proxy is not a coverage or power guarantee. More patients do not fix a propensity below 0.05.</p><table><tr><th>Total N</th><th>High-dose multiplier</th><th>Point fits available</th><th>All counts ≥65</th><th>Count-only cohort proxy</th></tr>')
    for cell in report['dose_support'].values():
        s=cell['summary'];a=s['point_fit_availability'];c=s['planning_count_met']
        body.append(f'<tr><td>{cell["total_patients"]}</td><td>{cell["multiplier"]}</td><td>{a["events"]}/{a["n"]}</td><td>{c["events"]}/{c["n"]}</td><td>{s["count_only_total_cohort_proxy"]}</td></tr>')
    body.append('</table><p>Full action/stage counts, local effective counts, estimated and diagnostic true propensities, Monte Carlo intervals, and probe-level support are retained in the companion JSON.</p><h2>Interpretation</h2><p>Nonlinear terms and recorded modifiers can reduce specification bias but do not guarantee correct continuation values, transportability, or calibrated bands. Censoring, rescue, death, unknown modifiers, and real clinical dosing remain outside this study. No clinical release flag can be enabled by this report.</p><h2>Recorded protocol</h2><pre>')
    body.append(html.escape(json.dumps(report['protocol'],indent=2))+'</pre></html>')
    Path(path).write_text(''.join(body),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='artifacts/uncertainty_revision_v2.html')
    parser.add_argument('--workers',type=int,choices=range(1,5),default=4)
    args=parser.parse_args()
    report=run_revision(RevisionProtocol(),args.output,args.workers)
    print(json.dumps(dict(status=report['status'],report=str(Path(args.output).resolve()),clinical_release=False)))


if __name__=='__main__':
    main()
