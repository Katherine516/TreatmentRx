"""Conditional integration study adapted from the eedbf93 matched-policy runner.

The study runner is kept in an independent module because the earlier runner is
being revised concurrently for an ALT-history experiment. Both retain the same
reference, inference and failure-denominator rules.

The policy cohort, estimation cohort and assessment cohort are independent.
Every patient resample repeats outcome, censoring and backward regression fits;
the external policy stays frozen. There is no candidate selection or ensemble
weight learning in this study. Each requested attempt is durably retained.
"""
from __future__ import annotations

import argparse
from copy import copy
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from itertools import combinations
import json
import math
import random
import subprocess
import sys

from treatmentrx.estimation.bounded_continuation import FixedContinuationModel
from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel, normal_nodes
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel
from treatmentrx.estimation.stage_retention import return_probability
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.coverage_diagnosis import clamp_probability
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.continuation_support import support_plan
from treatmentrx.score_target import legacy_score_target
from treatmentrx.simulation.ra_cohort import generate_ra_cohort, TREATMENT_ARMS
from treatmentrx.simulation import retention_worlds

BASE_SEED = 202920081
INTEGRATION_NODES = 32  # 64 nodes after antithetic pairing.
AUDIT_NODES = 128  # 256 nodes; point-fit precision diagnostic.
METHODS = ("bounded_complete", "integrated_complete", "bounded_retained", "integrated_retained")
# Protocol v3 asks one question: is the retained target's undercoverage the
# retention multiplier? The oracle candidate substitutes the generator's own
# return probability inside this feedback study only.
RETENTION_METHODS = ("integrated_complete", "integrated_retained",
                     "integrated_retained_logistic", "integrated_retained_oracle_retention")
RETENTION_BASE_SEED = 203210081
PRECISION_BASE_SEED = 203310081
PRECISION_METHODS = ("integrated_complete", "integrated_retained",
    "integrated_retained_full", "integrated_retained_shrunk", "integrated_retained_grouped",
    "integrated_retained_aux_small", "integrated_retained_aux_large")
# This is a synthetic burden grouping, NOT an approved clinical route grouping.
SIMULATION_RETENTION_GROUPS = {a:"synthetic_high_burden" if a in ("IL-6 inhibitor","rituximab")
                              else "synthetic_other" for a in TREATMENT_ARMS}


class GeneratorRetention:
    """The generator's true P(return). Diagnostic only; never an estimator input.

    It answers what the retained-benefit fit would look like if retention were
    known exactly, so that whatever error remains belongs to the reward and
    transition fits. Passing it to a served or estimated model would be using
    simulator truth as data.
    """

    def continuation_probability(self, features, outcome, arm):
        from treatmentrx.simulation import ra_cohort as rc
        return 1.0 - rc.dropout_probability(features, outcome, arm)
STAGES = (1, 2)
PAIRS = tuple(combinations(sorted(TREATMENT_ARMS), 2))


def protocol(replications=20, cohort_size=400, patients=10, bootstrap_replicates=80,
             reference_draws=3200, base_seed=BASE_SEED, version="v1", scenario="baseline"):
    for key, value in (("replications", replications), ("cohort_size", cohort_size), ("patients", patients),
                       ("bootstrap_replicates", bootstrap_replicates), ("reference_draws", reference_draws)):
        if type(value) is not int or value < (2 if key in ("bootstrap_replicates", "reference_draws") else 1):
            raise ValueError(f"{key} must be a valid positive integer")
    if type(base_seed) is not int or base_seed < 0:
        raise ValueError("base_seed must be a nonnegative integer")
    if version not in ("v1","v2","v3","v4","v5","v6") or scenario not in ("baseline","stage_zero","weak_support","nonlinear_transition")+retention_worlds.SCENARIOS:
        raise ValueError("Unknown integration protocol or scenario")
    if version == "v5" and scenario not in retention_worlds.SCENARIOS:
        raise ValueError("v5 requires a retention robustness world")
    if version == "v6" and (scenario not in ("baseline","stage_shift","auxiliary_followup") or cohort_size<40):
        raise ValueError("v6 requires a declared stage/transport world and adequate calibration cohort")
    if version == "v2" and scenario not in ("baseline","stage_zero","weak_support","nonlinear_transition"):
        raise ValueError("v2 requires a continuation stress world")
    if version in ("v1","v3","v4") and scenario != "baseline":
        raise ValueError("Stress scenarios require the v2 protocol")
    config = {"version": "integrated-continuation-development-"+version, "replications": replications,
            "cohort_size": cohort_size, "patients": patients, "bootstrap_replicates": bootstrap_replicates,
            "reference_draws": reference_draws, "base_seed": base_seed, "methods": list(METHODS),
            "stages": list(STAGES), "policy": "independent_Q_pooled_greedy_snapshot",
            "interval": "normal_interval_from_full_patient_bootstrap_sd",
            "alpha": .05, "family": "15_unordered_pairs_per_patient_stage",
            "minimum_benefit": .02, "reference_error_budget": .002,
            "integration_nodes": 2*INTEGRATION_NODES, "integration_audit_nodes": 2*AUDIT_NODES,
            "integration_contrast_budget": .001,
            "reference_halfwidth_multiplier": 3.5, "bootstrap_failure_rule": "any_failed_draw_makes_interval_unavailable"}
    if version == "v2":
        if base_seed in (BASE_SEED,203010081):
            raise ValueError("v2 requires a fresh development seed, not a consumed or reserved block")
        config.update(methods=[kind+"_"+target for target in ("complete","retained")
                       for kind in ("linear_alt","bounded_alt","integrated")],
            scenario=scenario, bounded_solver="newton", stages=[0,1,2] if scenario!="baseline" else [1,2],
            integration_nodes=128 if scenario=="baseline" else 16,
            integration_audit_nodes=512 if scenario=="baseline" else 64,
            transition_alt_curve=20. if scenario=="nonlinear_transition" else 0.,
            comparison="same_data_ALT_history_vs_integration_no_selection",
            optimal_reference_computed=False)
    if version == "v3":
        if base_seed in (BASE_SEED,203010081,202930081,202940081,202950081,202960081,203110081):
            raise ValueError("v3 requires a fresh development seed, not a consumed or reserved block")
        config.update(methods=list(RETENTION_METHODS), scenario="baseline", bounded_solver="newton",
            stages=[1,2], integration_nodes=128, integration_audit_nodes=512, transition_alt_curve=0.,
            comparison="retention_multiplier_substitution_same_data_no_selection",
            oracle_use="feedback_diagnostic_only_never_an_estimator_input",
            optimal_reference_computed=False)
    if version in ("v4","v5","v6"):
        consumed = (202710071,202810081,202910081,202920081,202930081,202940081,
                    202950081,202960081,203010081,203110081,203210081)
        if version in ("v5","v6"):
            consumed += (PRECISION_BASE_SEED,)
        if version == "v6":
            consumed += tuple(203410081+100000*i for i in range(6))
        # Reject overlap anywhere in the requested triples, not only equality
        # with a historical block's first policy seed. Reserve 20,000 seeds for
        # each listed block, including the untouched confirmation block.
        requested_last = base_seed+10*(replications-1)+3
        if any(base_seed<=old+19999 and requested_last>=old for old in consumed):
            raise ValueError("v4 seed range overlaps consumed or reserved development/confirmation data")
        config.update(methods=list(PRECISION_METHODS),scenario="baseline",bounded_solver="newton",
            stages=[1,2],integration_nodes=256,integration_audit_nodes=1024,transition_alt_curve=0.,
            comparison="retention_precision_same_backbone_no_selection",optimal_reference_computed=False,
            retention_arm_penalty=.1,retention_probability_floor=.05,
            retention_groups=SIMULATION_RETENTION_GROUPS,
            grouping_id="synthetic_burden_v1_not_clinically_approved",
            auxiliary_retention_patients=4*cohort_size,
            auxiliary_seed_offset=3,oracle_use="feedback_probability_audit_only_not_fitted")
        if version in ("v5","v6"):
            config.update(scenario=scenario,retention_scenario=scenario,
                comparison="retention_group_and_transport_stress_no_selection",
                coverage_scope="small_development_screen_not_calibration_acceptance")
        if version == "v6":
            config.update(methods=list(stage_retention_study.METHODS),
                comparison="stage_conditioning_target_calibration_separate_weight_ablation_no_selection",
                target_calibration_small_patients=cohort_size//4,
                target_calibration_large_patients=cohort_size,
                calibration_bootstrap="stratified_nested_target_joint_with_main_independent_auxiliary",
                observation_window_id=stage_retention_study.WINDOW_ID,
                retention_stage_response_penalty=.1,retention_probability_audit_stages=[0,1])
            config.pop("retention_groups")
            config.pop("grouping_id")
    return config


def _precision_batch(cohort, auxiliary_small, auxiliary_large, policy, config):
    """Refit a shared backbone once, then each multiplier on its declared data.

    Copying a fitted backbone avoids identical duplicate work. Each bootstrap
    still refits every nuisance and each estimated retention model; no fit is
    carried over from the point estimate or a previous bootstrap draw.
    """
    models, failures = {},{}
    try:
        backbone = IntegratedContinuationModel(cohort,policy,policy.policy_id,
            target="complete_followup",integration_nodes=config["integration_nodes"]//2,bounded_solver="newton")
    except (ValueError,ArithmeticError) as exc:
        return {},{m:_failure("fit",exc) for m in config["methods"]}
    for method in config["methods"]:
        try:
            model = copy(backbone)
            model._cache = {}
            model.diagnostics = dict(backbone.diagnostics)
            if method != "integrated_complete":
                model.target = "retained"
            if method in ("integrated_complete","integrated_retained"):
                model.retention = backbone.censoring
            else:
                sample = auxiliary_small if method.endswith("aux_small") else auxiliary_large if method.endswith("aux_large") else cohort
                grouped = method.endswith("grouped")
                model.retention = PrecisionRetentionModel(sample,n_stages=3,
                    arm_penalty=config["retention_arm_penalty"] if method.endswith("shrunk") else 1e-4,
                    arm_groups=config["retention_groups"] if grouped else None,
                    grouping_id=config["grouping_id"] if grouped else None,
                    probability_floor=config["retention_probability_floor"])
            model.diagnostics.update(retention_model=method,
                retention_fit=getattr(model.retention,"diagnostics",None),
                shared_backbone_refitted_per_bootstrap=True)
            models[method] = model
        except (ValueError,ArithmeticError) as exc:
            failures[method] = _failure("fit",exc)
    return models,failures


def _retention_audit(models, profiles, config=None):
    """Feedback-only known-probability benchmark at fixed response probes.

    These probe responses are design points, not a patient outcome forecast.
    The true probability is never supplied to an estimated component.
    """
    from treatmentrx.simulation import ra_cohort as rc
    output = {}
    for method,model in models.items():
        if "_retained" not in method:
            continue
        rows = []
        for patient,stage,features in profiles:
            if stage==2:
                continue
            for arm in TREATMENT_ARMS:
                for response in (.3,.5,.7,.9):
                    estimate = return_probability(model.retention,features,response,arm,stage)
                    truth = 1-retention_worlds.dropout_probability(features,response,arm,stage,
                        (config or {}).get("retention_scenario","baseline"))
                    rows.append({"patient":patient,"stage":stage,"arm":arm,"response":response,
                        "estimate":estimate,"truth":truth,"error":estimate-truth,
                        "synthetic_group":SIMULATION_RETENTION_GROUPS[arm],"at_floor":estimate<=.05})
        output[method] = rows
    return output


def _fit(method, cohort, policy, config=None):
    config = config or {"methods":METHODS,"integration_nodes":2*INTEGRATION_NODES}
    if method not in config["methods"]:
        raise ValueError("Unknown prespecified integration-study candidate")
    target = "retained" if "_retained" in method else "complete_followup"
    if method.startswith("integrated_"):
        return IntegratedContinuationModel(cohort, policy, policy.policy_id, target=target,
                                           integration_nodes=config["integration_nodes"]//2,
                                           bounded_solver=config.get("bounded_solver","em"),
                                           retention="logistic" if method.endswith("_logistic") else "linear",
                                           retention_model=GeneratorRetention() if method.endswith("_oracle_retention") else None)
    return FixedContinuationModel(cohort, policy, policy.policy_id, target=target,
        alt_history="_alt_" in method, terminal_method="linear" if method.startswith("linear_") else "censored_normal",
        bounded_solver=config.get("bounded_solver","em"))


def _target(method):
    return qr.RETAINED if "_retained" in method else qr.COMPLETE_FOLLOWUP


def _predictions(model, profiles):
    values = [(model.raw_q(f, a, stage)-model.raw_q(f, b, stage))/(3-stage)
              for _, stage, f in profiles for a, b in PAIRS]
    if any(not math.isfinite(v) for v in values):
        raise ValueError("Candidate returned non-finite contrasts")
    return values


def _references(features, stage, policy, target, seed, draws, config=None):
    config = config or {}
    world = qr.World(transition_alt_curve=config.get("transition_alt_curve",0.),
                     retention_scenario=config.get("retention_scenario","baseline"))
    current = qr.action_paths(features, stage, 3, target, draws=draws, seed=seed, continuation=policy,world=world)
    optimal = qr.action_paths(features, stage, 3, target, draws=draws, seed=seed,world=world) if config.get("optimal_reference_computed",True) else None
    values, pairs = {}, {}
    for a, samples in current.items():
        values[a] = sum(samples)/len(samples)/(3-stage)
    for a, b in PAIRS:
        samples = [x-y for x,y in zip(current[a], current[b])]
        oracle_samples = [x-y for x,y in zip(optimal[a], optimal[b])] if optimal else None
        method = "exact" if stage == 2 else "monte_carlo"
        matched = qr._summarise(samples, 3-stage, method, policy.policy_id)
        best = qr._summarise(oracle_samples, 3-stage, method) if optimal else None
        gap = qr._summarise([x-y for x,y in zip(samples,oracle_samples)], 3-stage, method, policy.policy_id) if optimal else None
        pairs[(a,b)] = {"matched": asdict(matched), "optimal": asdict(best) if best else None,
                        "policy_contrast_gap": asdict(gap) if gap else None,
                        "clamp_probability": max(clamp_probability(features,a), clamp_probability(features,b))}
    return values, pairs


def _failure(kind, exc, **fields):
    return {"kind": kind, "type": type(exc).__name__, "error": str(exc), **fields}


def worker(seed, config):
    world = qr.World(transition_alt_curve=config.get("transition_alt_curve",0.))
    transition = lambda f,a,y,rng:qr.world_transition(f,a,y,rng,world)
    stage_transport = config["version"].endswith("v6")
    robustness = config["version"].endswith(("v5","v6"))
    def cohort(n, cohort_seed, dropout=True, auxiliary=False):
        if robustness:
            return retention_worlds.cohort(n,cohort_seed,config["retention_scenario"],auxiliary,dropout)
        return generate_ra_cohort(n,cohort_seed,dropout=dropout,transition_fn=transition)
    policy_cohort = cohort(config["cohort_size"], seed)
    policy_model = QLearningModel(policy_cohort, pooling_ridge=DEFAULT_POOLING_RIDGE, compute_covariance=False)
    if policy_model.n_stages != 3:
        raise ValueError("Policy training did not observe the prespecified three-stage horizon")
    policy = qr.freeze_q_policy(policy_model)
    estimation = cohort(config["cohort_size"], seed+1)
    precision = config["version"].endswith(("v4","v5","v6"))
    auxiliary = cohort(config["auxiliary_retention_patients"],seed+3,auxiliary=True) if precision else []
    small_auxiliary = auxiliary[:config["cohort_size"]]
    assessment = cohort(config["patients"], seed+2, dropout=False)
    profiles = [(t.patient_index, j, dict(t.stages[j].features)) for t in assessment for j in config["stages"]]
    probability_profiles = ([(t.patient_index,j,dict(t.stages[j].features)) for t in assessment for j in (0,1)]
                            if stage_transport else profiles)
    references = {(i,j,target): _references(f,j,policy,target,
                   qr.substream_seed(seed+2,"matched-reference",i,j), config["reference_draws"],config)
                  for i,j,f in profiles for target in qr.TARGETS}
    models, points, fit_failures, draws, bootstrap_failures = {}, {}, {}, {}, {}
    if stage_transport:
        models,fit_failures = stage_retention_study.batch(estimation,auxiliary,policy,config)
    elif precision:
        models,fit_failures = _precision_batch(estimation,small_auxiliary,auxiliary,policy,config)
    for method in config["methods"]:
        draws[method], bootstrap_failures[method] = [], []
        try:
            if method in fit_failures:
                continue
            candidate = models[method] if precision else _fit(method, estimation, policy,config)
            predictions = _predictions(candidate,profiles)
            models[method], points[method] = candidate, predictions
        except (ValueError, ArithmeticError) as exc:
            fit_failures[method] = _failure("fit",exc)
            models.pop(method,None)
    rng = random.Random(qr.substream_seed(seed,"conditional-bootstrap"))
    aux_small_rng = random.Random(qr.substream_seed(seed,"retention-aux-small-bootstrap"))
    aux_large_rng = random.Random(qr.substream_seed(seed,"retention-aux-large-bootstrap"))
    for replicate in range(config["bootstrap_replicates"]):
        sample = (stage_retention_study.joint_resample(estimation,config["target_calibration_small_patients"],rng)
                  if stage_transport else [estimation[rng.randrange(len(estimation))] for _ in estimation])
        if precision and models:
            small_sample = [small_auxiliary[aux_small_rng.randrange(len(small_auxiliary))] for _ in small_auxiliary]
            large_sample = [auxiliary[aux_large_rng.randrange(len(auxiliary))] for _ in auxiliary]
            if stage_transport:
                fitted_batch,batch_failures = stage_retention_study.batch(sample,large_sample,policy,dict(config,methods=list(models)))
            else:
                fitted_batch,batch_failures = _precision_batch(sample,small_sample,large_sample,policy,
                    dict(config,methods=list(models)))
        for method in models:
            try:
                if precision and method in batch_failures:
                    raise ValueError(batch_failures[method]["error"])
                fitted = fitted_batch[method] if precision else _fit(method,sample,policy,config)
                draws[method].append({"replicate": replicate, "values": _predictions(fitted,profiles),
                                      "terminal_sd": fitted.terminal.sd if hasattr(fitted,"terminal") else None})
            except (ValueError, ArithmeticError) as exc:
                bootstrap_failures[method].append(_failure("bootstrap",exc,replicate=replicate))
    rows = []
    critical = normal_critical_value(simultaneous_alpha(6))
    for method, model in models.items():
        usable = len(draws[method]) >= 2 and not bootstrap_failures[method]
        target = _target(method)
        for profile_index, (patient, stage, features) in enumerate(profiles):
            value_truth, truth_pairs = references[(patient,stage,target)]
            pair_rows, intervals = [], {}
            for pair_index,(a,b) in enumerate(PAIRS):
                column = profile_index*len(PAIRS)+pair_index
                point = points[method][column]
                replicate_values = [d["values"][column] for d in draws[method]]
                se = math.sqrt(sum((v-sum(replicate_values)/len(replicate_values))**2 for v in replicate_values)
                               /(len(replicate_values)-1)) if usable else None
                lower, upper = (point-critical*se,point+critical*se) if se is not None else (None,None)
                truth = truth_pairs[(a,b)]
                matched, optimal = truth["matched"]["value"], truth["optimal"]["value"] if truth["optimal"] else None
                halfwidth = config["reference_halfwidth_multiplier"]*truth["matched"]["monte_carlo_se"]
                covered = lower is not None and lower <= matched <= upper
                budget_ok = halfwidth <= config["reference_error_budget"]
                row = {"arm":a,"comparator":b,"estimate":point,"standard_error":se,
                       "lower":lower,"upper":upper,**truth,
                       "estimation_error":point-matched,"total_error_vs_optimal":point-optimal if optimal is not None else None,
                       "covered_point_reference":covered,"reference_precision_ok":budget_ok,
                       "covered_reference_band":lower is not None and lower <= matched-halfwidth and matched+halfwidth <= upper}
                pair_rows.append(row)
                intervals[(a,b)] = (lower,upper)
            leader = max(TREATMENT_ARMS,key=lambda a:model.raw_q(features,a,stage))
            bounds = []
            for other in TREATMENT_ARMS:
                if other == leader:
                    continue
                if (leader,other) in intervals:
                    bounds.append(intervals[(leader,other)][0])
                else:
                    limit = intervals[(other,leader)][1]
                    bounds.append(-limit if limit is not None else None)
            recommend = all(b is not None and b > config["minimum_benefit"] for b in bounds)
            minimum_gain = min(value_truth[leader]-v for a,v in value_truth.items() if a != leader)
            score = (model.score_target(stage) if hasattr(model,"score_target") else
                     legacy_score_target(stage,3,TREATMENT_ARMS,True,policy.policy_id,frozen_continuation=True))
            rows.append({"method":method,"target":target,"patient":patient,"stage":stage,"features":features,
                         "policy_id":policy.policy_id,"score_target":asdict(score),"target_fingerprint":score.fingerprint,
                         "interval_available":usable,
                         "all_pairs_point_covered":all(p["covered_point_reference"] for p in pair_rows),
                         "all_pairs_reference_qualified":all(p["reference_precision_ok"] for p in pair_rows),
                         "all_pairs_band_covered":all(p["covered_reference_band"] for p in pair_rows),
                         "recommended":recommend,"leader":leader,"minimum_matched_gain":minimum_gain,
                         "below_margin_recommendation":recommend and minimum_gain <= config["minimum_benefit"],
                         "pairs":pair_rows})
    integration_audit = {}
    for method, model in models.items():
        if not method.startswith("integrated_"):
            continue
        old_nodes = model.nodes
        model.nodes, model._cache = normal_nodes(config["integration_audit_nodes"]//2), {}
        refined = _predictions(model, profiles)
        model.nodes, model._cache = old_nodes, {}
        integration_audit[method] = [
            {"patient":patient,"stage":stage,
             "maximum_absolute_contrast_change":max(abs(refined[i*len(PAIRS)+k]-points[method][i*len(PAIRS)+k])
                                                   for k in range(len(PAIRS)))}
            for i,(patient,stage,_) in enumerate(profiles)]
    return {"retention_probability_audit":_retention_audit(models,probability_profiles,config) if precision else {},
            "auxiliary_retention_seed":seed+3 if precision else None,
            "auxiliary_retention_patients":len(auxiliary),
            "support_planning":support_plan(estimation,config["bootstrap_replicates"]),
            "integration_audit":integration_audit,"seed":seed,"policy_training_seed":seed,"estimation_seed":seed+1,"assessment_seed":seed+2,
            "policy_id":policy.policy_id,"assessment_requested_per_method":len(profiles),
            "fit_failures":fit_failures,"bootstrap_failures":bootstrap_failures,
            "bootstrap_accounting":{m:{"requested":config["bootstrap_replicates"],
                                      "attempted":config["bootstrap_replicates"] if m in models else 0,
                                      "completed":len(draws[m]),"failed":len(bootstrap_failures[m]),
                                      "not_attempted":config["bootstrap_replicates"] if m not in models else 0} for m in config["methods"]},
            "bootstrap_draws":draws,"fit_metadata":{m:{"support":getattr(v,"support",None),
                    "terminal_sd":v.terminal.sd if hasattr(v,"terminal") else None,
                    "terminal_iterations":v.terminal.iterations if hasattr(v,"terminal") else None,
                    "terminal_solver_diagnostics":getattr(v.terminal,"diagnostics",None) if hasattr(v,"terminal") else None,
                    "diagnostics":getattr(v,"diagnostics",None)} for m,v in models.items()},
            "rows":rows}


def summarise(results, failures, config):
    requested = config["replications"]*config["patients"]*len(config["stages"])
    report = {"protocol":config,"scope":"conditional_frozen_policy_development",
              "clinical_release":False,"confirmatory":False,"workers_requested":config["replications"],
              "workers_completed":len(results),"worker_failures":failures,"methods":{}}
    for method in config["methods"]:
        rows = [r for result in results for r in result["rows"] if r["method"] == method]
        cells = {}
        for stage in config["stages"]:
            selected = [r for r in rows if r["stage"] == stage]
            pairs = [p for r in selected for p in r["pairs"]]
            denom = config["replications"]*config["patients"]
            errors = [p["estimation_error"] for p in pairs]
            cells[str(stage)] = {"assessment_requested":denom,"assessment_completed":len(selected),
                "point_reference_coverage_operational":sum(r["all_pairs_point_covered"] for r in selected)/denom,
                "reference_band_coverage_operational":sum(r["all_pairs_band_covered"] for r in selected)/denom,
                "reference_qualified_share_operational":sum(r["all_pairs_reference_qualified"] for r in selected)/denom,
                "contrast_rmse_completed":math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
                "mean_absolute_policy_contrast_gap":sum(abs(p["policy_contrast_gap"]["value"]) for p in pairs)/len(pairs) if pairs and all(p["policy_contrast_gap"] for p in pairs) else None,
                "mean_absolute_estimation_error":sum(abs(e) for e in errors)/len(errors) if errors else None,
                "clamp_bins":{}}
            for name, lower, upper in (("under_1pct",0,.01),("1_to_10pct",.01,.1),("over_10pct",.1,1.01)):
                bucket = [p for p in pairs if lower <= p["clamp_probability"] < upper]
                cells[str(stage)]["clamp_bins"][name] = {"pairs":len(bucket),
                    "rmse":math.sqrt(sum(p["estimation_error"]**2 for p in bucket)/len(bucket)) if bucket else None}
            rates = [sum(r["all_pairs_point_covered"] for r in result["rows"] if r["method"]==method and r["stage"]==stage)
                     /config["patients"] for result in results]
            rates += [0.] * len(failures)
            cells[str(stage)]["coverage_monte_carlo_se"] = (
                math.sqrt(sum((v-sum(rates)/len(rates))**2 for v in rates)/(len(rates)*(len(rates)-1))) if len(rates)>1 else None)
        counts = [r["bootstrap_accounting"][method] for r in results]
        report["methods"][method] = {"assessment_requested":requested,"assessment_completed":len(rows),"by_stage":cells,
            "fit_failures":[{"seed":r["seed"],**r["fit_failures"][method]} for r in results if method in r["fit_failures"]],
            "bootstrap_counts":{k:sum(c[k] for c in counts) for k in ("requested","attempted","completed","failed","not_attempted")},
            "bootstrap_requested_in_failed_workers":len(failures)*config["bootstrap_replicates"],
            "recommendations":sum(r["recommended"] for r in rows),
            "below_margin_recommendations":sum(r["below_margin_recommendation"] for r in rows),
            "abstention_or_unavailable_share_operational":1-sum(r["recommended"] for r in rows)/requested}
        report["methods"][method]["bootstrap_counts"]["requested"] = config["replications"]*config["bootstrap_replicates"]
        report["methods"][method]["bootstrap_counts"]["not_attempted"] += len(failures)*config["bootstrap_replicates"]
    report["integration_precision"] = {}
    for method in config["methods"]:
        if not method.startswith("integrated_"):
            continue
        values = [row for result in results for row in result["integration_audit"].get(method,[])]
        report["integration_precision"][method] = {
            "assessments":len(values),"assessment_requested":requested,
            "over_budget":sum(r["maximum_absolute_contrast_change"]>config["integration_contrast_budget"] for r in values),
            "maximum_absolute_contrast_change":max((r["maximum_absolute_contrast_change"] for r in values),default=None)}
    for method in config["methods"]:
        report["methods"][method]["standardized_error"] = {
            str(stage): _standardized(results, method, stage) for stage in config["stages"]}
    report["paired_coverage"] = {}
    if config["version"].endswith(("v4","v5","v6")):
        for method in config["methods"]:
            if method in ("integrated_complete","integrated_retained_full"):
                continue
            for stage in config["stages"]:
                report["paired_coverage"][f"{method}_vs_integrated_retained_full_stage_{stage}"] = \
                    _paired(results,failures,config,method,"integrated_retained_full",stage)
        return report
    if config["version"].endswith("v3"):
        # Every retained variant against the default linear-retention fit.
        for method in ("integrated_retained_logistic", "integrated_retained_oracle_retention"):
            for stage in config["stages"]:
                report["paired_coverage"][f"{method}_vs_integrated_retained_stage_{stage}"] = \
                    _paired(results, failures, config, method, "integrated_retained", stage)
        return report
    for target in ("complete","retained"):
        for stage in config["stages"]:
            comparator = "bounded_alt_"+target if "bounded_alt_"+target in config["methods"] else "bounded_"+target
            if comparator not in config["methods"]:
                continue
            differences = [(sum(r["all_pairs_point_covered"] for r in result["rows"]
                                if r["method"]=="integrated_"+target and r["stage"]==stage)
                           -sum(r["all_pairs_point_covered"] for r in result["rows"]
                                if r["method"]==comparator and r["stage"]==stage))/config["patients"]
                           for result in results] + [0.]*len(failures)
            center = sum(differences)/config["replications"]
            count = len(differences)
            report["paired_coverage"][f"{target}_stage_{stage}"] = {
                "difference":center,
                "monte_carlo_se":math.sqrt(sum((d-center)**2 for d in differences)/(count*(count-1))) if count>1 else None}
    return report


def _standardized(results, method, stage):
    """(estimate - reference) / reported SE: a shift is bias, spread above 1 is width."""
    z = [p["estimation_error"]/p["standard_error"] for result in results for row in result["rows"]
         if row["method"] == method and row["stage"] == stage for p in row["pairs"] if p["standard_error"]]
    if len(z) < 2:
        return None
    mean = sum(z)/len(z)
    return {"pairs": len(z), "mean": mean, "sd": math.sqrt(sum((v-mean)**2 for v in z)/(len(z)-1))}


def _paired(results, failures, config, method, comparator, stage):
    differences = [(sum(r["all_pairs_point_covered"] for r in result["rows"] if r["method"]==method and r["stage"]==stage)
                    - sum(r["all_pairs_point_covered"] for r in result["rows"] if r["method"]==comparator and r["stage"]==stage))
                   / config["patients"] for result in results] + [0.]*len(failures)
    center = sum(differences)/config["replications"]
    count = len(differences)
    return {"difference": center,
            "monte_carlo_se": math.sqrt(sum((d-center)**2 for d in differences)/(count*(count-1))) if count > 1 else None}


def _run_one(seed,config):
    args = [sys.executable,"-m","treatmentrx.feedback.integrated_continuation_study","--worker","--base-seed",str(seed),
            "--cohort-size",str(config["cohort_size"]),"--patients",str(config["patients"]),
            "--bootstrap-replicates",str(config["bootstrap_replicates"]),"--reference-draws",str(config["reference_draws"])]
    args += ["--version",config["version"].rsplit("-",1)[-1],"--scenario",config.get("scenario","baseline")]
    try:
        completed = subprocess.run(args,capture_output=True,text=True,check=True,timeout=3600)
        return {"result":json.loads(completed.stdout),"failure":None}
    except (subprocess.SubprocessError,ValueError) as exc:
        return {"result":None,"failure":_failure("worker",exc,seed=seed,stderr=getattr(exc,"stderr",None))}


def run(config, output_dir, jobs=4):
    if type(jobs) is not int or jobs < 1:
        raise ValueError("jobs must be a positive integer")
    store = StudyStore(output_dir,config)
    records, pending = [], []
    for i in range(config["replications"]):
        seed = config["base_seed"]+10*i
        saved = store.read((seed,))
        if saved is None:
            pending.append(seed)
        else:
            records.append(saved)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run_one,seed,config):seed for seed in pending}
        for future in as_completed(futures):
            seed, record = futures[future], future.result()
            store.save((seed,),record)
            records.append(record)
            print(f"saved {seed}: {'completed' if record['result'] else 'failed'}",file=sys.stderr,flush=True)
    results = sorted([r["result"] for r in records if r["result"]],key=lambda r:r["seed"])
    failures = sorted([r["failure"] for r in records if r["failure"]],key=lambda r:r["seed"])
    summary = summarise(results,failures,config)
    store.finish(summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, default in (("replications",20),("cohort-size",400),("patients",10),("bootstrap-replicates",80),
                          ("reference-draws",3200),("base-seed",BASE_SEED),("jobs",4)):
        parser.add_argument("--"+name,type=int,default=default)
    parser.add_argument("--output-dir")
    parser.add_argument("--version",choices=("v1","v2","v3","v4","v5","v6"),default="v1")
    parser.add_argument("--scenario",choices=("baseline","stage_zero","weak_support","nonlinear_transition")+retention_worlds.SCENARIOS[1:],default="baseline")
    parser.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    args = parser.parse_args()
    config = protocol(args.replications,args.cohort_size,args.patients,args.bootstrap_replicates,args.reference_draws,args.base_seed,args.version,args.scenario)
    if args.worker:
        result = worker(args.base_seed,config)
    else:
        if not args.output_dir:
            parser.error("--output-dir is required to retain every attempt")
        result = run(config,args.output_dir,args.jobs)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
