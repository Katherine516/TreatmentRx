"""Prespecified repeated-dataset validation of the dose decision rule.

The protocol is written BEFORE generating data. The main outputs are failures,
coverage and abstention, not a calibration flag that unlocks patient treatment.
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
from contextlib import nullcontext
from dataclasses import asdict, dataclass
from itertools import repeat
from pathlib import Path

from treatmentrx.estimation.model_registry import MANDATORY, candidate_registry
from treatmentrx.estimation.inference_design import ALL_INFERENCE_SPECS
from treatmentrx.estimation.sequential_value import ALL_SEQUENTIAL_SPECS
from treatmentrx.estimation.policy_evaluation import FrozenPolicy, simultaneous_intervals, minimum_benefit_rule
from treatmentrx.estimation.regimen_study import (
    effective_size, evaluate_policy, fit_library, fit_propensities, raw_probabilities,
    select_policy, SUPPORT_FLOOR, MIN_LOCAL_COUNT,
)
from treatmentrx.simulation.dose_cohort import feasible_actions
from treatmentrx.simulation.uncertainty_scenarios import Scenario, SCENARIOS, SCENARIO_VERSION

METHODS = ("split_bootstrap_max", "split_bootstrap_bonferroni")
SEQUENTIAL_SELECTORS = ("selected_sequential", "selected_stable_pair", "selected_stable", "selected_calibrated", "selected_boundary", "selected_contrast")


@dataclass(frozen=True)
class ValidationProtocol:
    patients: int = 600
    replications: int = 20
    bootstrap: int = 99
    seed: int = 20261001
    scenarios: tuple[str, ...] = SCENARIOS
    alpha: float = .05
    minimum_benefit: float = .02
    minimum_replications_for_assessment: int = 200
    minimum_bootstrap_for_assessment: int = 499
    coverage_lower_tolerance: float = .90
    false_recommendation_upper_tolerance: float = .10
    version: str = "honest-dose-uncertainty-v1"
    inference_spec: str = "linear"
    overlap_rule: str = "raw"
    profile_checks: bool = False

    def __post_init__(self):
        if type(self.profile_checks) is not bool or (self.profile_checks and self.inference_spec not in ("selected_stable", "selected_calibrated", "selected_boundary", "selected_contrast", "switching_continuation")):
            raise ValueError("Profile checks require a stable sequential selector")
        if self.inference_spec not in ALL_INFERENCE_SPECS + ALL_SEQUENTIAL_SPECS + ("selected_modifier",) + SEQUENTIAL_SELECTORS:
            raise ValueError("Unknown inference specification")
        if self.overlap_rule not in ("raw", "wilson_local"):
            raise ValueError("Unknown overlap rule")
        if any(type(v) is not int for v in (self.patients, self.replications, self.bootstrap, self.seed)):
            raise ValueError("Integer run sizes and seed required")
        if self.patients < 120 or self.replications < 2 or self.bootstrap < 19:
            raise ValueError("Need >=120 patients, >=2 independent replications and >=19 bootstrap draws")
        if not self.scenarios or len(set(self.scenarios)) != len(self.scenarios) or set(self.scenarios) - set(SCENARIOS):
            raise ValueError("Unknown or duplicate scenarios")
        if not 0 < self.alpha < 1 or not math.isfinite(self.minimum_benefit) or self.minimum_benefit < 0:
            raise ValueError("Invalid alpha or clinical-benefit margin")

    def manifest(self):
        return dict(config=asdict(self), scenario_version=SCENARIO_VERSION,
                    registry=[asdict(s) | {"model_id": s.model_id} for s in candidate_registry()],
                    probes=[dict(name=n, features=x, stage=j) for n, x, j in probes()],
                    split=("25% policy and assignment selection; 25% sequential selection; 30% inference; 10% profile audit; 10% final test"
                           if self.profile_checks else
                           "25% policy learning; 25% sequential model selection; 30% honest inference; 20% final test"
                           if self.inference_spec in SEQUENTIAL_SELECTORS + ("switching_continuation",) else
                           "50% development selection; 30% honest inference; 20% locked policy evaluation"),
                    methods=list(METHODS), target="Conditional action contrasts under the development-selected frozen continuation",
                    multiplicity="All unordered feasible pairs at all prespecified probes and both stages",
                    truth="Exact enumeration of a three-point transition distribution",
                    population_shift="Baseline selection population; older/lower-renal inference and final-test populations",
                    inference="Patient bootstrap of both FQE stages, continuation held fixed; prespecified outcome-model dependent",
                    repeated_dataset_unit="One freshly generated independent cohort, including re-selection of the policy",
                    primary_error="Any false research recommendation in the entire probe family per dataset",
                    unavailable_intervals="Count as coverage failure and review; never drop failed datasets or resamples",
                    subgroup_reporting="Probe and stage descriptive metrics; no subgroup efficacy claim",
                    clinical_release=False)


def probes():
    profiles = {
        "high_activity": dict(activity=.82, age=64., sex=1., prior_response=.35, renal=.72, toxicity=.18, modifier=1.),
        "low_activity": dict(activity=.20, age=60., sex=0., prior_response=.35, renal=.65, toxicity=.18, modifier=-1.),
        "low_renal": dict(activity=.70, age=64., sex=1., prior_response=.35, renal=.30, toxicity=.18, modifier=1.),
    }
    return [(name, features, stage) for stage in (0, 1) for name, features in profiles.items()]


def split_patients(cohort, seed):
    if len({p.patient_index for p in cohort}) != len(cohort):
        raise ValueError("Patient identities must be unique before splitting")
    rows = list(cohort)
    random.Random(seed).shuffle(rows)
    n = len(rows)
    return rows[:n//2], rows[n//2:int(.8*n)], rows[int(.8*n):]


def wilson(successes, total):
    if not total:
        return dict(n=0, events=0, rate=None, interval=None)
    z, p = 1.959963984540054, successes/total
    denominator = 1+z*z/total
    center = (p+z*z/(2*total))/denominator
    half = z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/denominator
    return dict(n=total, events=successes, rate=p, interval=[max(0., center-half), min(1., center+half)])


def probe_support(cohort, propensity, model, features, stage, overlap_rule="raw"):
    if overlap_rule not in ("raw", "wilson_local"):
        raise ValueError("Unknown overlap rule")
    probabilities = raw_probabilities(propensity[stage], features, stage)
    query = model.design.support_vector(features)
    nearby = [p.stages[stage] for p in cohort if math.sqrt(sum((a-b)**2 for a, b in
              zip(query, model.design.support_vector(p.stages[stage].features)))/len(query)) <= 1.0]
    in_range = all(min(p.stages[stage].features[k] for p in cohort) <= features[k] <=
                   max(p.stages[stage].features[k] for p in cohort) for k in model.design.support_names)
    support = {}
    for action in feasible_actions(features, stage):
        weights = [1/max(raw_probabilities(propensity[stage], s.features, stage)[action], 1e-12)
                   for s in nearby if s.arm == action]
        local_lower = (wilson(sum(s.arm == action for s in nearby), len(nearby))["interval"][0]
                       if nearby else 0.)
        support[action] = (in_range and propensity[stage].fit.converged
                           and probabilities[action] >= SUPPORT_FLOOR and len(weights) >= MIN_LOCAL_COUNT
                           and effective_size(weights) >= MIN_LOCAL_COUNT
                           and (overlap_rule == "raw" or local_lower >= SUPPORT_FLOOR))
    return support


def _replication(protocol, scenario_name, index, prepared=None, *, audit_override=None):
    try:
        return _run_replication(protocol, scenario_name, index, prepared, audit_override=audit_override)
    except (ValueError, ArithmeticError) as error:
        return failure_result(protocol,index,error)


def failure_result(protocol,index,error):
    """Numerical/support failures remain in the independent-dataset denominator."""
    rows = [dict(probe=name, stage=stage, covered=False, support={},
                 decision=dict(status="review", candidate=None, clinical_authorization=False),
                 true_values=None, true_minimum_gap=None, false_recommendation=False, regret=None)
            for name, _, stage in probes()]
    failed = dict(family_covered=False, interval_available=False, any_false_recommendation=False,
                  recommendations=0, mean_width=None, probes=rows)
    return dict(replication=index, seed=protocol.seed+100003*index,
                selected_model=None, selection_support_passed=False,
                inference=dict(status="unavailable_pipeline", reason=f"{type(error).__name__}: {error}"),
                methods={method: failed for method in METHODS}, clinical_release=False)


def prepare_replication(protocol, scenario_name, index):
    scenario = Scenario(scenario_name)
    # Paired seed schedule across scenarios, independent cohorts across repeats.
    seed = protocol.seed + 100003*index
    development, inference, final_test = split_patients(scenario.cohort(protocol.patients, seed), seed+7)
    if scenario_name == "population_shift":
        baseline = {p.patient_index: p for p in Scenario("baseline").cohort(protocol.patients, seed+19)}
        development = [baseline[p.patient_index] for p in development]
    specs = candidate_registry()
    policy_development = development
    if protocol.inference_spec in SEQUENTIAL_SELECTORS + ("switching_continuation",):
        policy_development, _ = sequential_development_split(development)
    winner, weights, ranking = select_policy(policy_development, specs)
    models, _ = fit_library(policy_development, specs)
    policy = FrozenPolicy(models, weights)
    propensity = fit_propensities(inference)
    return development, inference, final_test, winner, weights, ranking, models, policy, propensity


def sequential_development_split(development):
    """Deterministic partition after the seeded outer shuffle; no outcome use."""
    return development[::2], development[1::2]


def _run_replication(protocol, scenario_name, index, prepared=None, *, audit_override=None):
    scenario = Scenario(scenario_name)
    seed = protocol.seed + 100003*index
    (development, inference, final_test, winner, weights, ranking, models, policy, propensity) = (
        prepared if prepared is not None else prepare_replication(protocol, scenario_name, index))
    if audit_override is not None:
        ids={p.patient_index for p in audit_override}
        existing={p.patient_index for p in development+inference+final_test}
        if not protocol.profile_checks or not ids or len(ids)!=len(audit_override) or ids & existing:
            raise ValueError("Independent audit must be unique, nonempty and disjoint from development, inference and final test")
    selected_spec = protocol.inference_spec
    selection = None
    assignment_specs, assignment_report = None, None
    if protocol.profile_checks or selected_spec in ("selected_calibrated", "selected_boundary", "selected_contrast", "switching_continuation"):
        from treatmentrx.estimation.assignment_calibration import (
            AssignmentSpec, fit_assignment, select_assignment_specifications,
        )
        assignment_specs = (AssignmentSpec(), AssignmentSpec())
        if selected_spec in ("selected_calibrated", "selected_boundary", "selected_contrast", "switching_continuation"):
            assignment_specs, assignment_report = select_assignment_specifications(sequential_development_split(development)[0])
    audit_patients = []
    if protocol.profile_checks:
        if audit_override is None:
            audit_patients, final_test = final_test[::2], final_test[1::2]
        else:
            audit_patients=audit_override
    if selected_spec == "selected_modifier":
        from treatmentrx.estimation.inference_selection import select_inference_specification
        selected_spec, selection = select_inference_specification(development)
    elif selected_spec in SEQUENTIAL_SELECTORS + ("switching_continuation",):
        from treatmentrx.estimation.sequential_selection import select_sequential_specification
        policy_development, selection_development = sequential_development_split(development)
        mode = dict(selected_sequential="v1", selected_stable_pair="stable_pair", selected_stable="stable", selected_calibrated="stable", selected_boundary="boundary", selected_contrast="contrast", switching_continuation="boundary_only")[selected_spec]
        options = dict(assignment_specs=assignment_specs) if assignment_specs is not None else {}
        selected_spec, selection = select_sequential_specification(selection_development, policy,
            policy_patient_ids=[p.patient_index for p in policy_development], mode=mode, **options)
    development_ids = {p.patient_index for p in development}
    result = dict(replication=index, seed=seed, selected_model=winner,
                  selected_inference_spec=selected_spec,
                  selection_support_passed=(ranking[winner]["selection_support_passed"]
                                            and (assignment_report is None or assignment_report["support_passed"])
                                            and (selection is None or selection["selection_support_passed"])),
                  policy_fingerprint=policy.fingerprint,
                  partitions={"development": sorted(development_ids),
                              "inference": sorted(p.patient_index for p in inference),
                              "final_test": sorted(p.patient_index for p in final_test)}, methods={})
    if assignment_specs is not None:
        result["assignment_specifications"] = [asdict(s) for s in assignment_specs]
        result["assignment_selection"] = assignment_report
    if protocol.profile_checks:
        result["partitions"]["profile_audit"] = sorted(p.patient_index for p in audit_patients)
    if assignment_specs is not None:
        try:
            propensity = tuple(fit_assignment(inference, j, assignment_specs[j]) for j in (0, 1))
        except (ValueError, ArithmeticError) as error:
            result.update({k: v for k, v in failure_result(protocol, index, error).items()
                           if k in ("inference", "methods", "clinical_release", "selection_support_passed")})
            return result
    if selection is not None:
        from treatmentrx.estimation.inference_selection import design_diagnostics
        result["selected_inference_spec"] = selected_spec
        result["inference_selection"] = selection
        if selected_spec not in ALL_SEQUENTIAL_SPECS:
            result["inference_design_diagnostics"] = design_diagnostics(inference, selected_spec)
    try:
        options = dict(assignment_specs=assignment_specs) if assignment_specs is not None else {}
        model, bands = simultaneous_intervals(inference, policy, probes(), replicates=protocol.bootstrap,
            alpha=protocol.alpha, seed=seed+31, development_ids=development_ids, inference_spec=selected_spec, **options)
    except ValueError as error:
        model, bands = None, dict(status="unavailable_fit", reason=str(error), methods={})
    result["inference"] = bands
    if protocol.profile_checks:
        from treatmentrx.estimation.profile_adequacy import local_contrast_checks
        try:
            if model is None:
                raise ValueError("No fitted sequential model for profile audit")
            result["profile_audit"] = local_contrast_checks(model, policy, audit_patients, propensity,
                probes(), forbidden_ids=development_ids)
        except (ValueError, ArithmeticError) as error:
            result["profile_audit"] = dict(profiles={name: dict(status="unsupported", passed=False,
                reason=str(error)) for name,x,j in probes() if j == 0}, clinical_release=False)
    # The locked test is evaluated only after selection, inference, and interval
    # construction. Its value cannot select the policy or tune the bands.
    if model is not None:
        try:
            evaluation = evaluate_policy(final_test, models, propensity, weights, outcome_model=model)
            evaluation.pop("scores")
            evaluation.pop("path_weights")
        except (ValueError, ArithmeticError) as error:
            evaluation = dict(status="unavailable_policy_value", reason=str(error))
        result["locked_policy_evaluation"] = evaluation
    truths = {(name, stage): scenario.true_values(policy, x, stage) for name, x, stage in probes()}
    if assignment_specs is not None:
        result["assignment_locked_diagnostics"] = assignment_diagnostics(final_test, propensity, scenario)
    for method in METHODS:
        valid = method in bands["methods"]
        covered, widths = valid, []
        details = []
        for name, features, stage in probes():
            truth = truths[name, stage]
            menu = tuple(truth)
            intervals = {}
            if valid:
                for pair, interval in zip(bands["family"], bands["methods"][method]["intervals"]):
                    if pair[:2] == [name, stage]:
                        intervals[pair[2], pair[3]] = interval
                        widths.append(interval[1]-interval[0])
            local_covered = bool(intervals) and all(lo <= truth[a]-truth[b] <= hi
                               for (a, b), (lo, hi) in intervals.items())
            covered = covered and local_covered
            if model is not None:
                raw = model.values(features, stage)
                values = {a: raw[a]/(2-stage) for a in menu}
                support = probe_support(inference, propensity, model, features, stage, protocol.overlap_rule)
                if not result["selection_support_passed"]:
                    support = {a: False for a in menu}
                decision = minimum_benefit_rule(values, menu, intervals, support, protocol.minimum_benefit)
            else:
                support = {a: False for a in menu}
                decision = dict(status="review", candidate=None, minimum_lower=None,
                                required_comparators=list(menu), clinical_authorization=False)
            before_check = dict(decision)
            profile_status = None
            if protocol.profile_checks and stage == 0:
                audit = result["profile_audit"]["profiles"][name]
                profile_status = audit["status"]
                if not audit["passed"]:
                    decision = dict(decision, status="review", profile_check_passed=False)
            committed = decision["status"] == "research_recommend"
            leader = decision["candidate"]
            true_gap = min(truth[leader]-truth[b] for b in menu if b != leader) if leader else None
            details.append(dict(probe=name, stage=stage, covered=local_covered, support=support,
                                decision=decision, true_values=truth, true_minimum_gap=true_gap,
                                decision_before_profile_check=before_check, profile_status=profile_status,
                                false_recommendation=committed and true_gap <= protocol.minimum_benefit,
                                regret=max(truth.values())-truth[leader] if leader else None))
        result["methods"][method] = dict(family_covered=covered, interval_available=valid,
            any_false_recommendation=any(d["false_recommendation"] for d in details),
            recommendations=sum(d["decision"]["status"] == "research_recommend" for d in details),
            mean_width=statistics.mean(widths) if widths else None, probes=details)
    return result


def assignment_diagnostics(patients, models, scenario):
    """Simulation-only locked audit; oracle probabilities NEVER enter fitting."""
    from treatmentrx.estimation.assignment_calibration import probability_scores
    report = []
    for stage in (0, 1):
        rows, false_clear, false_reject, truly_low, truly_supported = [], 0, 0, 0, 0
        squared_errors = []
        for p in patients:
            s = p.stages[stage]
            estimated = raw_probabilities(models[stage], s.features, stage)
            truth = scenario.probabilities(s.features, stage)
            rows.append((p.patient_index, s.arm, estimated))
            for a in feasible_actions(s.features, stage):
                squared_errors.append((estimated[a]-truth[a])**2)
                low = truth[a] < SUPPORT_FLOOR
                truly_low += low
                truly_supported += not low
                false_clear += low and estimated[a] >= SUPPORT_FLOOR
                false_reject += not low and estimated[a] < SUPPORT_FLOOR
        report.append(dict(stage=stage, observed_scores=probability_scores(rows),
            feasible_pair_probability_rmse=math.sqrt(statistics.mean(squared_errors)),
            false_clear_pairs=false_clear, truly_low_pairs=truly_low,
            false_reject_pairs=false_reject, truly_supported_pairs=truly_supported,
            note="Descriptive correlated action-history pairs; no independent-pair confidence interval"))
    return report


def summarize(replications, protocol):
    summaries = {}
    for method in METHODS:
        rows = [r["methods"][method] for r in replications]
        coverage = wilson(sum(r["family_covered"] for r in rows), len(rows))
        false_family = wilson(sum(r["any_false_recommendation"] for r in rows), len(rows))
        widths = [r["mean_width"] for r in rows if r["mean_width"] is not None]
        probe_rows = [p for r in rows for p in r["probes"]]
        recommendations = sum(r["recommendations"] for r in rows)
        # Wilson intervals use independent DATASETS. Probe observations within
        # a dataset are correlated and are not pooled into fake binomial CIs.
        per_probe = {}
        for name, _, stage in probes():
            cell = [p for p in probe_rows if p["probe"] == name and p["stage"] == stage]
            per_probe[f"{name}:stage-{stage}"] = dict(coverage=wilson(sum(p["covered"] for p in cell), len(cell)),
                false_recommendations=wilson(sum(p["false_recommendation"] for p in cell), len(cell)),
                abstention_rate=sum(p["decision"]["status"] == "review" for p in cell)/len(cell))
        eligible = (len(rows) >= protocol.minimum_replications_for_assessment
                    and protocol.bootstrap >= protocol.minimum_bootstrap_for_assessment)
        summaries[method] = dict(simultaneous_coverage=coverage, false_recommendation_family_rate=false_family,
            interval_availability=wilson(sum(r["interval_available"] for r in rows), len(rows)),
            recommendation_count=recommendations, abstention_rate=1-recommendations/len(probe_rows),
            conditional_false_recommendation_rate=(sum(p["false_recommendation"] for p in probe_rows)/recommendations
                                                   if recommendations else None),
            mean_interval_width=statistics.mean(widths) if widths else None,
            mean_candidate_regret=statistics.mean([p["regret"] for p in probe_rows if p["regret"] is not None])
                if any(p["regret"] is not None for p in probe_rows) else None,
            conditional_error_note="Descriptive pooled-probe rate; no independent-probe binomial CI",
            per_probe=per_probe, assessment_sized=eligible,
            preliminary_research_criteria_passed=eligible and coverage["interval"][0] >= protocol.coverage_lower_tolerance
                and false_family["interval"][1] <= protocol.false_recommendation_upper_tolerance,
            clinical_release=False)
    return summaries


def run_validation(protocol, output, progress=None, workers=1):
    if type(workers) is not int or workers not in range(1, 5):
        raise ValueError("Use between one and four workers")
    path = Path(output)
    if path.suffix.lower() != ".html":
        raise ValueError("Validation report must end in .html")
    paths = [path, path.with_suffix(".json"), path.with_suffix(".protocol.json")]
    if any(p.exists() for p in paths):
        raise ValueError("Choose a fresh output path; validation results/protocols are not overwritten")
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = protocol.manifest()
    manifest["execution_workers"] = workers
    # Bind the preregistered protocol to the relevant implementation, not only
    # human-readable settings. Any code/config change creates another run ID.
    source_root = Path(__file__).resolve().parents[1]
    manifest["source_hashes"] = {str(p.relative_to(source_root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for directory in ("estimation", "simulation", "feedback")
        for p in sorted((source_root/directory).glob("*.py"))}
    fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    manifest["protocol_hash"] = fingerprint
    paths[2].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    report = dict(protocol=manifest, scenarios={}, clinical_release=False,
                  status="running", automatic_release_prohibited=True)
    # Ordered map makes outputs independent of worker completion order. Worker
    # count is execution metadata, not a change in seeds or scientific settings.
    with (ProcessPoolExecutor(max_workers=workers) if workers > 1 else nullcontext(None)) as pool:
        for scenario in protocol.scenarios:
            results = []
            runs = (pool.map(_replication, repeat(protocol), repeat(scenario), range(protocol.replications))
                    if pool else (_replication(protocol, scenario, i) for i in range(protocol.replications)))
            for index, result in enumerate(runs):
                results.append(result)
                if progress:
                    progress(f"{scenario}: {index+1}/{protocol.replications} datasets completed")
            report["scenarios"][scenario] = dict(summary=summarize(results, protocol), replications=results)
            paths[1].write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    report["status"] = "completed_diagnostic_study"
    report["all_scenarios_run"] = set(protocol.scenarios) == set(SCENARIOS)
    report["preliminary_research_criteria_passed"] = report["all_scenarios_run"] and all(
        s["summary"][m]["preliminary_research_criteria_passed"] for s in report["scenarios"].values() for m in METHODS)
    paths[1].write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    rows = []
    for name, scenario in report["scenarios"].items():
        for method, summary in scenario["summary"].items():
            def rate(key):
                cell = summary[key]
                lo, hi = cell["interval"]
                return f"{cell['events']}/{cell['n']} ({cell['rate']:.1%}; MC interval {lo:.1%}–{hi:.1%})"
            rows.append(f"<tr><td>{html.escape(name)}</td><td>{html.escape(method)}</td><td>{rate('simultaneous_coverage')}</td>"
                        f"<td>{rate('false_recommendation_family_rate')}</td><td>{summary['abstention_rate']:.1%}</td></tr>")
    body = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Dose uncertainty validation</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>body{max-width:1150px;margin:40px auto;padding:0 20px;font:16px/1.55 system-ui;color:#193044}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{border:1px solid #ccd;padding:8px;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef3f8;padding:14px}
.warning{background:#fff2d7;border-left:5px solid #ad6a00;padding:16px}</style><h1>Honest-split dose uncertainty validation</h1>
<p class="warning">Synthetic research only. No clinical authorization. These experiments evaluate provisional model-based confidence bands; they do not certify them.</p>
<h2>Design</h2><p>Separate patient splits for policy selection, fixed-continuation effect inference and locked policy evaluation.
All dose contrasts use the same frozen future policy. Whole-patient bootstraps refit both inference stages.
Simulator truth is enumerated exactly. Simultaneous coverage concerns a fixed finite probe family—not every possible patient.</p>
<h2>Measured results</h2><p>Coverage counts failed/unavailable intervals as failures. Error rates count independent datasets with any false research recommendation.
MC intervals are Wilson intervals over datasets. An all-review system can have zero false recommendations without valid confidence intervals.</p>
<table><tr><th>Scenario</th><th>Method</th><th>Family coverage</th><th>Any false recommendation</th><th>Abstention</th></tr>"""
    body += "".join(rows) + "</table><h2>Protocol recorded before simulation</h2><pre>" + html.escape(json.dumps(manifest, indent=2)) + "</pre>"
    body += "<h2>Interpretation boundary</h2><p>Honest splitting removes selection-data reuse. It does not repair nonlinear or omitted effect models, weak support, or transport failure. "
    body += "Small runs are diagnostic only; at least 200 datasets per scenario and 499 resamples are required even to assess the prespecified preliminary research tolerances. "
    body += "Neither those tolerances nor this report enable clinical recommendations. Death, censoring and rescue strategies remain outside this complete-case protocol.</p></html>"
    path.write_text(body, encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patients", type=int, default=600)
    parser.add_argument("--replications", type=int, default=20)
    parser.add_argument("--bootstrap", type=int, default=99)
    parser.add_argument("--seed", type=int, default=20261001)
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=list(SCENARIOS))
    parser.add_argument("--output", default="artifacts/uncertainty_validation.html")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--inference-spec", choices=ALL_INFERENCE_SPECS + ALL_SEQUENTIAL_SPECS +
                        ("selected_modifier",) + SEQUENTIAL_SELECTORS, default="linear")
    parser.add_argument("--overlap-rule", choices=("raw", "wilson_local"), default="raw")
    parser.add_argument("--profile-checks", action="store_true")
    args = parser.parse_args()
    protocol = ValidationProtocol(args.patients, args.replications, args.bootstrap, args.seed, tuple(args.scenarios),
        inference_spec=args.inference_spec, overlap_rule=args.overlap_rule, profile_checks=args.profile_checks,
        version=("sequential-value-v2" if args.inference_spec in ("selected_stable", "selected_stable_pair") else
                 "sequential-value-v1" if args.inference_spec == "selected_sequential" else "honest-dose-uncertainty-v1"))
    report = run_validation(protocol, args.output, progress=lambda text: print(text, flush=True), workers=args.workers)
    print(json.dumps(dict(report=str(Path(args.output).resolve()), status=report["status"], clinical_release=False), indent=2))


if __name__ == "__main__":
    main()
