"""Paired development study of inference conditional on an independent policy.

The policy cohort, estimation cohort and assessment cohort are independent.
Every patient resample repeats outcome, censoring and backward regression fits;
the external policy stays frozen. There is no candidate selection or ensemble
weight learning in this study. Each requested attempt is durably retained.
"""
from __future__ import annotations

import argparse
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
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.coverage_diagnosis import clamp_probability
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.score_target import legacy_score_target
from treatmentrx.simulation.ra_cohort import generate_ra_cohort, TREATMENT_ARMS

BASE_SEED = 202910081
METHODS = ("q_fixed_complete", "linear_complete", "bounded_complete", "linear_retained", "bounded_retained")
# Protocol v2 adds paired candidates whose earlier-stage blip also carries
# current ALT (see `bounded_continuation._basis`). The v1 candidates are run
# unchanged beside them, on the same resamples, so every comparison is paired.
ALT_METHODS = ("linear_complete_alt", "bounded_complete_alt")
PROTOCOL_METHODS = {"v1": METHODS, "v2": METHODS + ALT_METHODS}
ALT_BASE_SEED = 203110081
STAGES = (1, 2)
PAIRS = tuple(combinations(sorted(TREATMENT_ARMS), 2))


def protocol(replications=20, cohort_size=400, patients=10, bootstrap_replicates=80,
             reference_draws=1600, base_seed=BASE_SEED, version="v1"):
    for key, value in (("replications", replications), ("cohort_size", cohort_size), ("patients", patients),
                       ("bootstrap_replicates", bootstrap_replicates), ("reference_draws", reference_draws)):
        if type(value) is not int or value < (2 if key in ("bootstrap_replicates", "reference_draws") else 1):
            raise ValueError(f"{key} must be a valid positive integer")
    if type(base_seed) is not int or base_seed < 0:
        raise ValueError("base_seed must be a nonnegative integer")
    if version not in PROTOCOL_METHODS:
        raise ValueError(f"version must be one of {sorted(PROTOCOL_METHODS)}")
    config = {"version": f"matched-continuation-development-{version}", "replications": replications,
            "cohort_size": cohort_size, "patients": patients, "bootstrap_replicates": bootstrap_replicates,
            "reference_draws": reference_draws, "base_seed": base_seed, "methods": list(PROTOCOL_METHODS[version]),
            "stages": list(STAGES), "policy": "independent_Q_pooled_greedy_snapshot",
            "interval": "normal_interval_from_full_patient_bootstrap_sd",
            "alpha": .05, "family": "15_unordered_pairs_per_patient_stage",
            "minimum_benefit": .02, "reference_error_budget": .002,
            "reference_halfwidth_multiplier": 3.5, "bootstrap_failure_rule": "any_failed_draw_makes_interval_unavailable"}
    if version == "v2":
        # Recorded only for v2, so a v1 configuration is byte-identical to before.
        config["history_terms"] = "raw current ALT in the earlier-stage blip for *_alt candidates"
    return config


def _fit(method, cohort, policy):
    if method == "q_fixed_complete":
        support = {str(j): {a: sum(len(t.stages)>j and t.stages[j].arm==a and
                    (j==2 or len(t.stages)>j+1) for t in cohort) for a in TREATMENT_ARMS} for j in range(3)}
        if any(min(counts.values())<5 for counts in support.values()):
            raise ValueError(f"Insufficient action-history support for fixed Q: {support}")
        model = QLearningModel(cohort, pooling_ridge=DEFAULT_POOLING_RIDGE,
                              continuation_policy=policy, continuation_id=policy.policy_id,
                              compute_covariance=False)
        model.support = support
        return model
    if method not in METHODS + ALT_METHODS:
        raise ValueError("Unknown prespecified candidate")
    alt_history = method.endswith("_alt")
    terminal, target = (method[:-len("_alt")] if alt_history else method).split("_")
    return FixedContinuationModel(cohort, policy, policy.policy_id,
                                  target="complete_followup" if target == "complete" else "retained",
                                  terminal_method="linear" if terminal == "linear" else "censored_normal",
                                  alt_history=alt_history)


def _target(method):
    return qr.RETAINED if method.endswith("retained") else qr.COMPLETE_FOLLOWUP


def _predictions(model, profiles):
    values = [(model.raw_q(f, a, stage)-model.raw_q(f, b, stage))/(3-stage)
              for _, stage, f in profiles for a, b in PAIRS]
    if any(not math.isfinite(v) for v in values):
        raise ValueError("Candidate returned non-finite contrasts")
    return values


def _references(features, stage, policy, target, seed, draws):
    current = qr.action_paths(features, stage, 3, target, draws=draws, seed=seed, continuation=policy)
    optimal = qr.action_paths(features, stage, 3, target, draws=draws, seed=seed)
    values, pairs = {}, {}
    for a, samples in current.items():
        values[a] = sum(samples)/len(samples)/(3-stage)
    for a, b in PAIRS:
        samples = [x-y for x,y in zip(current[a], current[b])]
        oracle_samples = [x-y for x,y in zip(optimal[a], optimal[b])]
        method = "exact" if stage == 2 else "monte_carlo"
        matched = qr._summarise(samples, 3-stage, method, policy.policy_id)
        best = qr._summarise(oracle_samples, 3-stage, method)
        gap = qr._summarise([x-y for x,y in zip(samples,oracle_samples)], 3-stage, method, policy.policy_id)
        pairs[(a,b)] = {"matched": asdict(matched), "optimal": asdict(best),
                        "policy_contrast_gap": asdict(gap),
                        "clamp_probability": max(clamp_probability(features,a), clamp_probability(features,b))}
    return values, pairs


def _failure(kind, exc, **fields):
    return {"kind": kind, "type": type(exc).__name__, "error": str(exc), **fields}


def worker(seed, config):
    policy_cohort = generate_ra_cohort(config["cohort_size"], seed)
    policy_model = QLearningModel(policy_cohort, pooling_ridge=DEFAULT_POOLING_RIDGE, compute_covariance=False)
    if policy_model.n_stages != 3:
        raise ValueError("Policy training did not observe the prespecified three-stage horizon")
    policy = qr.freeze_q_policy(policy_model)
    estimation = generate_ra_cohort(config["cohort_size"], seed+1)
    assessment = generate_ra_cohort(config["patients"], seed+2, dropout=False)
    profiles = [(t.patient_index, j, dict(t.stages[j].features)) for t in assessment for j in STAGES]
    references = {(i,j,target): _references(f,j,policy,target,
                   qr.substream_seed(seed+2,"matched-reference",i,j), config["reference_draws"])
                  for i,j,f in profiles for target in qr.TARGETS}
    models, points, fit_failures, draws, bootstrap_failures = {}, {}, {}, {}, {}
    for method in config["methods"]:
        draws[method], bootstrap_failures[method] = [], []
        try:
            candidate = _fit(method, estimation, policy)
            predictions = _predictions(candidate,profiles)
            models[method], points[method] = candidate, predictions
        except (ValueError, ArithmeticError) as exc:
            fit_failures[method] = _failure("fit",exc)
    rng = random.Random(qr.substream_seed(seed,"conditional-bootstrap"))
    for replicate in range(config["bootstrap_replicates"]):
        sample = [estimation[rng.randrange(len(estimation))] for _ in estimation]
        for method in models:
            try:
                fitted = _fit(method,sample,policy)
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
                matched, optimal = truth["matched"]["value"], truth["optimal"]["value"]
                halfwidth = config["reference_halfwidth_multiplier"]*truth["matched"]["monte_carlo_se"]
                covered = lower is not None and lower <= matched <= upper
                budget_ok = halfwidth <= config["reference_error_budget"]
                row = {"arm":a,"comparator":b,"estimate":point,"standard_error":se,
                       "lower":lower,"upper":upper,**truth,
                       "estimation_error":point-matched,"total_error_vs_optimal":point-optimal,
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
            rows.append({"method":method,"target":target,"patient":patient,"stage":stage,
                         "features":dict(features),
                         "policy_id":policy.policy_id,"score_target":asdict(score),"target_fingerprint":score.fingerprint,
                         "interval_available":usable,
                         "all_pairs_point_covered":all(p["covered_point_reference"] for p in pair_rows),
                         "all_pairs_reference_qualified":all(p["reference_precision_ok"] for p in pair_rows),
                         "all_pairs_band_covered":all(p["covered_reference_band"] for p in pair_rows),
                         "recommended":recommend,"leader":leader,"minimum_matched_gain":minimum_gain,
                         "below_margin_recommendation":recommend and minimum_gain <= config["minimum_benefit"],
                         "pairs":pair_rows})
    return {"seed":seed,"policy_training_seed":seed,"estimation_seed":seed+1,"assessment_seed":seed+2,
            "policy_id":policy.policy_id,"assessment_requested_per_method":len(profiles),
            "fit_failures":fit_failures,"bootstrap_failures":bootstrap_failures,
            "bootstrap_accounting":{m:{"requested":config["bootstrap_replicates"],
                                      "attempted":config["bootstrap_replicates"] if m in models else 0,
                                      "completed":len(draws[m]),"failed":len(bootstrap_failures[m]),
                                      "not_attempted":config["bootstrap_replicates"] if m not in models else 0} for m in config["methods"]},
            "bootstrap_draws":draws,"fit_metadata":{m:{"support":getattr(v,"support",None),
                    "terminal_sd":v.terminal.sd if hasattr(v,"terminal") else None,
                    "terminal_iterations":v.terminal.iterations if hasattr(v,"terminal") else None} for m,v in models.items()},
            "rows":rows}


def summarise(results, failures, config):
    requested = config["replications"]*config["patients"]*len(STAGES)
    report = {"protocol":config,"scope":"conditional_frozen_policy_development",
              "clinical_release":False,"confirmatory":False,"workers_requested":config["replications"],
              "workers_completed":len(results),"worker_failures":failures,"methods":{}}
    for method in config["methods"]:
        rows = [r for result in results for r in result["rows"] if r["method"] == method]
        cells = {}
        for stage in STAGES:
            selected = [r for r in rows if r["stage"] == stage]
            pairs = [p for r in selected for p in r["pairs"]]
            denom = config["replications"]*config["patients"]
            errors = [p["estimation_error"] for p in pairs]
            cells[str(stage)] = {"assessment_requested":denom,"assessment_completed":len(selected),
                "point_reference_coverage_operational":sum(r["all_pairs_point_covered"] for r in selected)/denom,
                "reference_band_coverage_operational":sum(r["all_pairs_band_covered"] for r in selected)/denom,
                "reference_qualified_share_operational":sum(r["all_pairs_reference_qualified"] for r in selected)/denom,
                "contrast_rmse_completed":math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
                "mean_absolute_policy_contrast_gap":sum(abs(p["policy_contrast_gap"]["value"]) for p in pairs)/len(pairs) if pairs else None,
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
            "abstention_or_unavailable_share_operational":1-sum(r["recommended"] for r in rows)/requested,
            "history_diagnostics":{str(stage):alt_history_diagnostic(rows,stage) for stage in STAGES}}
        report["methods"][method]["bootstrap_counts"]["requested"] = config["replications"]*config["bootstrap_replicates"]
        report["methods"][method]["bootstrap_counts"]["not_attempted"] += len(failures)*config["bootstrap_replicates"]
    return report


def _correlation(xs, ys):
    if len(xs) < 3:
        return None
    mx, my = sum(xs)/len(xs), sum(ys)/len(ys)
    sx = math.sqrt(sum((x-mx)**2 for x in xs))
    sy = math.sqrt(sum((y-my)**2 for y in ys))
    return sum((x-mx)*(y-my) for x, y in zip(xs, ys))/(sx*sy) if sx and sy else None


def alt_history_diagnostic(rows, stage):
    """Does a contrast's error move with the patient's current ALT?

    A hepatotoxic arm's delayed cost depends on current ALT, so if a candidate
    cannot represent that, the error of every hepatotoxic-versus-other contrast
    tracks ALT. Errors are oriented as (hepatotoxic arm minus the other) and
    correlated with current ALT. Pairs where both or neither arm is hepatotoxic
    are the control: their delayed costs cancel or are absent. Rows from a v1
    run carry no features and return None.
    """
    from treatmentrx.simulation.ra_cohort import HEPATOTOXIC_ARMS

    exposed, control = ([], []), ([], [])
    for row in rows:
        if row["stage"] != stage or "features" not in row:
            continue
        alt = row["features"]["alt"]
        for pair in row["pairs"]:
            a_hep, b_hep = pair["arm"] in HEPATOTOXIC_ARMS, pair["comparator"] in HEPATOTOXIC_ARMS
            error = pair["estimation_error"]
            if a_hep != b_hep:
                exposed[0].append(alt)
                exposed[1].append(error if a_hep else -error)
            else:
                control[0].append(alt)
                control[1].append(error)
    if not exposed[0]:
        return None
    return {"hepatotoxic_vs_other_pairs": len(exposed[0]),
            "corr_error_with_current_alt": _correlation(*exposed),
            "control_pairs": len(control[0]),
            "control_corr_error_with_current_alt": _correlation(*control),
            "mean_oriented_error": sum(exposed[1])/len(exposed[1])}


def _run_one(seed,config):
    args = [sys.executable,"-m","treatmentrx.feedback.matched_continuation_study","--worker","--base-seed",str(seed),
            "--cohort-size",str(config["cohort_size"]),"--patients",str(config["patients"]),
            "--bootstrap-replicates",str(config["bootstrap_replicates"]),"--reference-draws",str(config["reference_draws"]),
            "--protocol-version",config["version"].rsplit("-",1)[-1]]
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
                          ("reference-draws",1600),("base-seed",BASE_SEED),("jobs",4)):
        parser.add_argument("--"+name,type=int,default=default)
    parser.add_argument("--protocol-version", choices=sorted(PROTOCOL_METHODS), default="v1")
    parser.add_argument("--output-dir")
    parser.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    args = parser.parse_args()
    config = protocol(args.replications,args.cohort_size,args.patients,args.bootstrap_replicates,args.reference_draws,
                      args.base_seed,args.protocol_version)
    if args.worker:
        result = worker(args.base_seed,config)
    else:
        if not args.output_dir:
            parser.error("--output-dir is required to retain every attempt")
        result = run(config,args.output_dir,args.jobs)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
