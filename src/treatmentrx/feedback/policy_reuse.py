"""One cohort, three ways to learn the continuation policy: does reusing data break inference?

Every qualification so far (`STAGE_INFERENCE_RESULTS_20261010.md`,
`POLICY_VARIATION_RESULTS_20261011.md`, `STAGE_ZERO_INFERENCE_RESULTS_20261011.md`)
learned the frozen continuation policy on a cohort independent of the one the
contrasts were estimated on. A real deployment has one cohort. It can either:

* **same_data** - learn the policy and estimate the contrasts on the same N
  patients. The policy then chases noise in the same outcomes the continuation
  values are fitted to (a winner's-curse coupling the frozen-policy bootstrap
  cannot see); or
* **split** - learn the policy on a random half and estimate on the other half,
  which is valid by construction but leaves N/2 for estimation.

`independent` (policy from a separate cohort of N, estimation on the same N
patients as `same_data`) is the qualified design, run alongside as the
reference. Pairing it with `same_data` on identical estimation data isolates the
effect of reuse. Each design's contrasts are scored against references for its
own learned policy, so every comparison is of the same conditional target type.
Research only; nothing is promoted.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import math
import random
import sys

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha, student_t_critical_value
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.feedback import integrated_continuation_study as continuation
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import stage_zero_inference as sz
from treatmentrx.feedback.continuation_support import arm_support_by_stage
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.terminal_inference import _mean_se, _quantile, _sd
from treatmentrx.simulation import retention_worlds

VERSION = "policy-reuse-v1"
DESIGNS = ("independent", "same_data", "split")
SIZES = (800, 1600)
BLOCKS = {800: 205030091, 1600: 205050091}
PROTECTED_BLOCKS = sz.PROTECTED_BLOCKS+(205010091,)
METHODS = si.METHODS
TARGETS = si.TARGETS
STAGES = (0, 1)


def protocol(sizes=SIZES, datasets=30, bootstrap_replicates=40, panel_patients=12, reference_draws=8000,
             joint_paths=512, audit_paths=4096, audit_datasets=3, integration_nodes=64, minimum_benefit=.02,
             blocks=None):
    blocks = dict(BLOCKS if blocks is None else blocks)
    for key, value in (("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("panel_patients", panel_patients), ("reference_draws", reference_draws),
                       ("integration_nodes", integration_nodes)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if (not sizes or any(type(n) is not int or n < 200 or n % 2 or n not in blocks for n in sizes)
            or 10*datasets > 19990 or type(joint_paths) is not int or joint_paths % 2 or joint_paths < 16
            or audit_paths <= joint_paths or type(audit_datasets) is not int or not 0 <= audit_datasets <= datasets):
        raise ValueError("Even declared sizes with blocks, an in-block dataset count and a finer audit rule required")
    chosen = [blocks[n] for n in sizes]
    if any(abs(a-b) < 20000 for i, a in enumerate(chosen) for b in chosen[i+1:]):
        raise ValueError("Size blocks must not overlap one another")
    for block in chosen:
        if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
            raise ValueError("Policy-reuse block overlaps consumed or reserved data")
    step1 = si.protocol()
    alpha = simultaneous_alpha(6)
    return {"version": VERSION, "scope": "single_cohort_policy_learning_designs_no_selection",
            "clinical_release": False, "confirmatory": False, "world": "retention_worlds_baseline",
            "sizes": list(sizes), "blocks": {str(n): blocks[n] for n in sizes}, "designs": list(DESIGNS),
            "datasets": datasets, "bootstrap_replicates": bootstrap_replicates, "methods": list(METHODS),
            "stages": list(STAGES), "panel_seed": step1["panel_seed"], "panel_patients": panel_patients,
            "reference_draws": reference_draws, "joint_paths": joint_paths, "audit_paths": audit_paths,
            "audit_datasets": audit_datasets, "integration_nodes": integration_nodes,
            "policy_learning": "QLearningModel_pooled_greedy_frozen_snapshot",
            "split_rule": "seeded_shuffle_first_half_policy_second_half_estimation",
            "bootstrap": "estimation_cohort_resampled_policy_held_fixed",
            "retention_probability_floor": .05, "observation_window_id": step1["observation_window_id"],
            "retention_stage_response_penalty": .1, "integration_contrast_budget": .001,
            "reference_error_budget": .002, "reference_halfwidth_multiplier": 3.5,
            "minimum_benefit": minimum_benefit, "alpha_per_pair": alpha,
            "normal_critical": normal_critical_value(alpha),
            "t_critical": student_t_critical_value(alpha, bootstrap_replicates-1),
            "predictions": {
                "R1_independent_coverage_at_least_every_cell": .94,
                "R2_same_minus_independent_coverage_within_at_800": .02,
                "R3_split_coverage_at_least_at_1600_every_cell": .93,
                "R4_split_over_same_halfwidth_at_least": 1.30,
                "R5_split_recommendations_below_same_at_each_size": True,
                "R6_audit_max_contrast_change_at_most": .0005}}


def panel(config):
    cohort = retention_worlds.cohort(config["panel_patients"], config["panel_seed"], "baseline", dropout=False)
    return [(t.patient_index, j, dict(t.stages[j].features)) for t in cohort for j in STAGES]


def learn_policy(cohort):
    model = QLearningModel(cohort, pooling_ridge=DEFAULT_POOLING_RIDGE, compute_covariance=False)
    if model.n_stages != 3:
        raise ValueError("Policy training did not observe the prespecified three-stage horizon")
    return qr.freeze_q_policy(model), model


def cohorts(size, index, design, config):
    """(policy cohort, estimation cohort) for one design; same_data and independent share estimation."""
    seed = config["blocks"][str(size)]+10*index
    main = retention_worlds.cohort(size, seed+1, "baseline")
    if design == "same_data":
        return main, main, seed
    if design == "independent":
        return retention_worlds.cohort(size, seed+2, "baseline"), main, seed
    order = list(range(size))
    random.Random(qr.substream_seed(seed, "policy-reuse-split")).shuffle(order)
    half = size//2
    return [main[i] for i in order[:half]], [main[i] for i in order[half:]], seed


def references(policy, size, index, design, config):
    out = {m: [] for m in METHODS}
    for patient, stage, features in panel(config):
        for method, target in TARGETS.items():
            seed = qr.substream_seed(config["blocks"][str(size)], "policy-reuse-reference", index, design,
                                     patient, stage, target)
            paths = qr.action_paths(features, stage, 3, target, draws=config["reference_draws"], seed=seed,
                                    continuation=policy)
            for a, b in continuation.PAIRS:
                summary = qr._summarise([x-y for x, y in zip(paths[a], paths[b])], 3-stage, "monte_carlo",
                                        policy.policy_id)
                out[method].append({"value": summary.value, "monte_carlo_se": summary.monte_carlo_se})
    return out


def worker(size, index, design, config):
    policy_cohort, estimation, seed = cohorts(size, index, design, config)
    policy, q_model = learn_policy(policy_cohort)
    profiles = panel(config)
    models, failures = sz._fit(estimation, policy, config)
    point = sz.points(models, failures, profiles, config)
    audit = None
    if index < config["audit_datasets"]:
        stage0 = [p for p in profiles if p[1] == 0]
        coarse = sz.points(models, failures, stage0, config)
        fine = sz.points(models, failures, stage0, config, config["audit_paths"])
        audit = {m: (max(abs(a-b) for a, b in zip(coarse[m], fine[m]))
                     if coarse[m] is not None and fine[m] is not None else None) for m in METHODS}
    rng = random.Random(qr.substream_seed(seed, "policy-reuse-bootstrap", design))
    draws = {m: [] for m in METHODS}
    for _ in range(config["bootstrap_replicates"]):
        sample = [estimation[rng.randrange(len(estimation))] for _ in estimation]
        try:
            fitted, fit_failures = sz._fit(sample, policy, config)
            values = sz.points(fitted, fit_failures, profiles, config)
        except (ValueError, ArithmeticError):
            values = {m: None for m in METHODS}
        for m in METHODS:
            draws[m].append(values[m])
    sds = {m: ([_sd([d[k] for d in draws[m]]) for k in range(len(point[m]))]
               if point[m] is not None and all(d is not None for d in draws[m]) else None) for m in METHODS}
    stage2_states = [dict(t.stages[2].features) for t in
                     retention_worlds.cohort(config["panel_patients"], config["panel_seed"], "baseline", dropout=False)]
    return {"size": size, "index": index, "design": design, "seed": seed, "policy_id": policy.policy_id,
            "policy_cohort_size": len(policy_cohort), "estimation_size": len(estimation),
            "point": point, "bootstrap_sd": sds, "references": references(policy, size, index, design, config),
            "bootstrap_failures": {m: sum(d is None for d in draws[m]) for m in METHODS}, "fit_failures": failures,
            "integration_audit_max_change": audit,
            "stage2_arms_chosen": [policy(x, 2) for x in stage2_states],
            "estimation_stage2_minimum_arm_support": arm_support_by_stage(estimation)["2"]["minimum"]}


def keys(config):
    return [(n, i, d) for n in config["sizes"] for i in range(config["datasets"]) for d in DESIGNS]


def _run(key, config):
    try:
        return {"result": worker(*key, config), "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def _score(result, method, stage, profiles, config):
    """Family coverage, errors, half-widths and recommendations for one dataset cell."""
    pairs = len(continuation.PAIRS)
    point, sds = result["point"][method], result["bootstrap_sd"][method]
    truth = [r["value"] for r in result["references"][method]]
    groups = [i for i, p in enumerate(profiles) if p[1] == stage]
    out = {"covered": 0, "covered_normal": 0, "errors": [], "widths": [], "recommended": 0, "below_margin": 0,
           "max_reference_se": max(r["monte_carlo_se"] for r in result["references"][method])}
    if point is None:
        return out
    for g in groups:
        columns = range(g*pairs, (g+1)*pairs)
        out["errors"] += [point[k]-truth[k] for k in columns]
        if sds is None:
            continue
        out["widths"] += [config["t_critical"]*sds[k] for k in columns]
        out["covered"] += all(abs(point[k]-truth[k]) <= config["t_critical"]*sds[k] for k in columns)
        out["covered_normal"] += all(abs(point[k]-truth[k]) <= config["normal_critical"]*sds[k] for k in columns)
        # Leader by point estimate; recommend only if every leader-vs-other lower bound clears the margin.
        score = {a: 0. for a in TREATMENT_ARMS}
        for k, (a, b) in zip(columns, continuation.PAIRS):
            score[a] += point[k]
            score[b] -= point[k]
        leader = max(TREATMENT_ARMS, key=lambda a: score[a])
        bounds, gains = [], []
        for k, (a, b) in zip(columns, continuation.PAIRS):
            if leader in (a, b):
                sign = 1. if leader == a else -1.
                bounds.append(sign*point[k]-config["t_critical"]*sds[k])
                gains.append(sign*truth[k])
        if all(b > config["minimum_benefit"] for b in bounds):
            out["recommended"] += 1
            out["below_margin"] += min(gains) <= config["minimum_benefit"]
    return out


def summarise(records, config):
    profiles = panel(config)
    n_profiles = sum(1 for p in profiles if p[1] == 0)
    results = {tuple(r["key"]): r["result"] for r in records if r["result"]}
    out = {"protocol": config, "clinical_release": False, "confirmatory": False, "selected_design": None,
           "worker_failures": [r["failure"] for r in records if r["failure"]], "cells": {}, "paired": {}}
    per_dataset = {}
    for n in config["sizes"]:
        for design in DESIGNS:
            for method in METHODS:
                for stage in STAGES:
                    rates, rates_z, errors, widths, recs, below, signed, ref_se = [], [], [], [], 0, 0, [], 0.
                    for i in range(config["datasets"]):
                        result = results.get((n, i, design))
                        if result is None:
                            rates.append(0.)
                            rates_z.append(0.)
                            continue
                        s = _score(result, method, stage, profiles, config)
                        rates.append(s["covered"]/n_profiles)
                        rates_z.append(s["covered_normal"]/n_profiles)
                        errors += s["errors"]
                        widths += s["widths"]
                        recs += s["recommended"]
                        below += s["below_margin"]
                        ref_se = max(ref_se, s["max_reference_se"])
                        if s["errors"]:
                            signed.append(sum(s["errors"])/len(s["errors"]))
                    key = f"{n}/{design}/{method}/stage{stage}"
                    per_dataset[key] = rates
                    mean, mcse = _mean_se(rates)
                    out["cells"][key] = {
                        "datasets_completed": sum(1 for i in range(config["datasets"]) if (n, i, design) in results),
                        "family_coverage_t": mean, "dataset_mcse": mcse,
                        "family_coverage_normal": _mean_se(rates_z)[0],
                        "contrast_rmse": math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
                        "mean_signed_error": sum(errors)/len(errors) if errors else None,
                        "signed_error_mcse": _mean_se(signed)[1] if len(signed) > 1 else None,
                        "median_halfwidth_t": _quantile(widths, .5) if widths else None,
                        "recommendations": recs, "below_margin_recommendations": below,
                        "assessments": config["datasets"]*n_profiles,
                        "reference_budget_met": config["reference_halfwidth_multiplier"]*ref_se <= config["reference_error_budget"]}
        for method in METHODS:
            for stage in STAGES:
                for a, b in (("same_data", "independent"), ("split", "same_data"), ("split", "independent")):
                    x, y = per_dataset[f"{n}/{a}/{method}/stage{stage}"], per_dataset[f"{n}/{b}/{method}/stage{stage}"]
                    mean, mcse = _mean_se([u-v for u, v in zip(x, y)])
                    out["paired"][f"{n}/{a}_minus_{b}/{method}/stage{stage}"] = {"coverage_difference": mean,
                                                                                "dataset_mcse": mcse}
        agreement = []
        for i in range(config["datasets"]):
            same, indep = results.get((n, i, "same_data")), results.get((n, i, "independent"))
            if same and indep:
                agreement.append(sum(x == y for x, y in zip(same["stage2_arms_chosen"], indep["stage2_arms_chosen"]))
                                 / len(same["stage2_arms_chosen"]))
        out.setdefault("policy_agreement_same_vs_independent", {})[str(n)] = sum(agreement)/len(agreement) if agreement else None
    audits = [r["integration_audit_max_change"] for r in results.values() if r["integration_audit_max_change"]]
    out["integration_audit"] = {m: max((a[m] for a in audits if a.get(m) is not None), default=None) for m in METHODS}
    out["integration_audit_count"] = len(audits)
    out["predictions"] = predictions(out, config)
    return out


def predictions(summary, config):
    p, cells = config["predictions"], summary["cells"]

    def cov(n, design, method, stage):
        return cells[f"{n}/{design}/{method}/stage{stage}"]["family_coverage_t"]
    out = {"R1": all(cov(n, "independent", m, s) >= p["R1_independent_coverage_at_least_every_cell"]
                     for n in config["sizes"] for m in METHODS for s in STAGES)}
    if 800 in config["sizes"]:
        out["R2"] = all(abs(cov(800, "same_data", m, s)-cov(800, "independent", m, s))
                        <= p["R2_same_minus_independent_coverage_within_at_800"] for m in METHODS for s in STAGES)
    if 1600 in config["sizes"]:
        out["R3"] = all(cov(1600, "split", m, s) >= p["R3_split_coverage_at_least_at_1600_every_cell"]
                        for m in METHODS for s in STAGES)
    ratios = [cells[f"{n}/split/{m}/stage{s}"]["median_halfwidth_t"]/cells[f"{n}/same_data/{m}/stage{s}"]["median_halfwidth_t"]
              for n in config["sizes"] for m in METHODS for s in STAGES
              if cells[f"{n}/split/{m}/stage{s}"]["median_halfwidth_t"] and cells[f"{n}/same_data/{m}/stage{s}"]["median_halfwidth_t"]]
    out["R4"] = bool(ratios) and min(ratios) >= p["R4_split_over_same_halfwidth_at_least"]
    out["R5"] = all(sum(cells[f"{n}/split/{m}/stage{s}"]["recommendations"] for m in METHODS for s in STAGES)
                    < sum(cells[f"{n}/same_data/{m}/stage{s}"]["recommendations"] for m in METHODS for s in STAGES)
                    for n in config["sizes"])
    audit = [v for v in summary["integration_audit"].values() if v is not None]
    out["R6"] = (None if summary["integration_audit_count"] < config["audit_datasets"]*len(config["sizes"])*len(DESIGNS)
                 else max(audit) <= p["R6_audit_max_contrast_change_at_most"])
    return out


def run(output_dir, config, jobs=8):
    if type(jobs) is not int or jobs < 1:
        raise ValueError("jobs must be a positive integer")
    store = StudyStore(output_dir, config)
    records, pending = [], []
    for key in keys(config):
        saved = store.read(key)
        if saved is None:
            pending.append(key)
        else:
            records.append({"key": list(key), **saved})
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run, key, config): key for key in pending}
        for future in as_completed(futures):
            key = futures[future]
            record = future.result()
            store.save(key, record)
            records.append({"key": list(key), **record})
            print(f"saved {key}: {'completed' if record['result'] else 'failed'}", file=sys.stderr, flush=True)
    summary = summarise(records, config)
    store.finish(summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    summary = run(args.output_dir, protocol(), args.jobs)
    json.dump({"predictions": summary.get("predictions")}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
