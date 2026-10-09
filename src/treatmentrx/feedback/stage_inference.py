"""Stage-1 interval diagnosis with bootstrap Monte Carlo noise removed.

`terminal_inference.py` found that at N=800 the terminal stage undercovers only
because B=40 bootstrap SEs are noisy, and that t(B-1) critical values restore
nominal coverage. Every v5/v6 stage-1 figure used the same B=40 rule, so part of
their shortfall is that noise. This study removes it before asking what is left:
B=200 with t(199), against an oracle SD from independent point fits, on the
v6 complete-follow-up anchor and pooled retained-benefit candidates.

Design choices that differ from the development screens, deliberately:

* **One frozen policy and one profile panel**, shared by every dataset, so each
  stage-1 contrast has a single matched reference and a single sampling
  distribution. The screens re-learned the policy per dataset; this study
  says nothing about variation between learned policies.
* **32 antithetic integration pairs** (the v1-v5 setting, audited within the
  0.001 contrast budget there) instead of v6's 128, for cost. The first ten
  datasets are re-audited at 128 pairs.
* **Simple patient bootstrap.** v6's stratified resampling served only its
  calibration candidates, which are not assessed here.

Research only: no interval rule is selected and nothing reaches serving.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import math
import random
import sys

from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha, student_t_critical_value
from treatmentrx.estimation.integrated_continuation import normal_nodes
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.feedback import integrated_continuation_study as continuation
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.terminal_inference import PROTECTED_BLOCKS as _EARLIER, _mean_se, _quantile, _sd
from treatmentrx.simulation import retention_worlds

VERSION = "stage-inference-v1"
PAIRS = continuation.PAIRS
METHODS = ("integrated_complete", "integrated_retained_full")
TARGETS = {"integrated_complete": qr.COMPLETE_FOLLOWUP, "integrated_retained_full": qr.RETAINED}
STAGES = (1, 2)
BLOCK = 204510091
# Seed layout inside the block: policy +0, panel +1, bootstrap datasets
# +100+10i (estimation cohort +1), oracle datasets +5000+10k+1.
BOOTSTRAP_OFFSET, ORACLE_OFFSET = 100, 5000
PROTECTED_BLOCKS = _EARLIER+(204310091, 204410091)
INTERVALS = ("bootstrap_40_normal", "bootstrap_200_normal", "bootstrap_40_t", "bootstrap_200_t", "oracle_sd_normal")


def frozen_policy(seed, size):
    model = QLearningModel(retention_worlds.cohort(size, seed, "baseline"), pooling_ridge=DEFAULT_POOLING_RIDGE,
                           compute_covariance=False)
    if model.n_stages != 3:
        raise ValueError("Policy training did not observe the prespecified three-stage horizon")
    return qr.freeze_q_policy(model)


def protocol(cohort_size=800, datasets=100, bootstrap_replicates=200, oracle_datasets=500, panel_patients=30,
             prefixes=(40, 200), reference_draws=32000, integration_nodes=64, audit_nodes=256,
             audit_datasets=10, oracle_chunk=10, block=BLOCK):
    for key, value in (("cohort_size", cohort_size), ("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("oracle_datasets", oracle_datasets), ("panel_patients", panel_patients),
                       ("reference_draws", reference_draws), ("integration_nodes", integration_nodes),
                       ("audit_nodes", audit_nodes), ("oracle_chunk", oracle_chunk)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if (list(prefixes) != sorted(set(prefixes)) or prefixes[0] < 2 or prefixes[-1] != bootstrap_replicates
            or type(audit_datasets) is not int or not 0 <= audit_datasets <= datasets):
        raise ValueError("Ascending prefixes ending at B and a bounded audit subset required")
    if BOOTSTRAP_OFFSET+10*datasets > ORACLE_OFFSET or ORACLE_OFFSET+10*oracle_datasets > 19999:
        raise ValueError("Requested datasets exceed the block's reserved seed layout")
    if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
        raise ValueError("Stage-inference block overlaps consumed or reserved data")
    alpha = simultaneous_alpha(6)
    return {"version": VERSION, "scope": "stage_one_interval_diagnosis_fixed_policy_no_selection",
            "clinical_release": False, "confirmatory": False, "world": "retention_worlds_baseline",
            "cohort_size": cohort_size, "block": block, "policy_seed": block, "panel_seed": block+1,
            "policy_id": frozen_policy(block, cohort_size).policy_id,
            "panel_patients": panel_patients, "stages": list(STAGES), "methods": list(METHODS),
            "datasets": datasets, "bootstrap_replicates": bootstrap_replicates, "bootstrap_prefixes": list(prefixes),
            "oracle_datasets": oracle_datasets, "oracle_chunk": oracle_chunk,
            "reference_draws": reference_draws, "reference_error_budget": .002, "reference_halfwidth_multiplier": 3.5,
            "integration_nodes": integration_nodes, "integration_audit_nodes": audit_nodes,
            "integration_audit_datasets": audit_datasets, "integration_contrast_budget": .001,
            # Read by stage_retention_study.batch; identical to the v6 values.
            "retention_probability_floor": .05, "observation_window_id": stage_retention_study.WINDOW_ID,
            "retention_stage_response_penalty": .1,
            "resampling": "simple_patient_bootstrap", "alpha_per_pair": alpha,
            "normal_critical": normal_critical_value(alpha),
            "t_critical": {str(b): student_t_critical_value(alpha, b-1) for b in prefixes},
            "intervals": list(INTERVALS),
            "bootstrap_failure_rule": "any_failed_draw_in_a_prefix_makes_that_methods_interval_unavailable",
            "predictions": {
                "P1_complete_stage1_oracle_coverage_at_least": .94,
                "P2_retained_stage1_oracle_coverage_at_least": .94,
                "P3_stage1_bootstrap_200_se_ratio_median_within": [.95, 1.05],
                "P4_stage1_bootstrap_200_t_minus_oracle_within": .02,
                "P5_stage1_bootstrap_200_t_minus_40_normal_at_least": .01,
                "P6_stage2_bootstrap_200_t_coverage_at_least": .94}}


def panel(config):
    cohort = retention_worlds.cohort(config["panel_patients"], config["panel_seed"], "baseline", dropout=False)
    return [(t.patient_index, j, dict(t.stages[j].features)) for t in cohort for j in STAGES]


def _policy(config):
    policy = frozen_policy(config["policy_seed"], config["cohort_size"])
    if policy.policy_id != config["policy_id"]:
        raise ValueError("Frozen policy differs from the protocol's recorded identity")
    return policy


def _fit(cohort, policy, config, nodes=None):
    batch = dict(config, methods=list(METHODS), integration_nodes=nodes or config["integration_nodes"])
    models, failures = stage_retention_study.batch(cohort, [], policy, batch)
    return models, failures


def reference_worker(patient, config):
    """Matched-policy contrasts for one panel patient at stage 1; stage 2 is exact."""
    policy = _policy(config)
    profiles = [p for p in panel(config) if p[0] == patient]
    out = {}
    for method, target in TARGETS.items():
        values = []
        for _, stage, features in profiles:
            seed = qr.substream_seed(config["block"], "stage-inference-reference", patient, stage, target)
            paths = qr.action_paths(features, stage, 3, target, draws=config["reference_draws"], seed=seed,
                                    continuation=policy)
            for a, b in PAIRS:
                summary = qr._summarise([x-y for x, y in zip(paths[a], paths[b])], 3-stage,
                                        "exact" if stage == 2 else "monte_carlo", policy.policy_id)
                values.append({"value": summary.value, "monte_carlo_se": summary.monte_carlo_se})
        out[method] = values
    return {"patient": patient, "references": out}


def _points(models, failures, profiles):
    points = {}
    for method in METHODS:
        if method in failures or method not in models:
            points[method] = None
            continue
        try:
            points[method] = continuation._predictions(models[method], profiles)
        except (ValueError, ArithmeticError):
            points[method] = None
    return points


def bootstrap_worker(index, config):
    seed = config["block"]+BOOTSTRAP_OFFSET+10*index
    policy, profiles = _policy(config), panel(config)
    cohort = retention_worlds.cohort(config["cohort_size"], seed+1, "baseline")
    models, failures = _fit(cohort, policy, config)
    point = _points(models, failures, profiles)
    audit = None
    if index < config["integration_audit_datasets"]:
        refined, refined_failures = _fit(cohort, policy, config, config["integration_audit_nodes"])
        refined_points = _points(refined, refined_failures, profiles)
        audit = {m: (max(abs(a-b) for a, b in zip(point[m], refined_points[m]))
                     if point[m] is not None and refined_points[m] is not None else None) for m in METHODS}
    rng = random.Random(qr.substream_seed(seed, "stage-inference-bootstrap"))
    draws, draw_failures = {m: [] for m in METHODS}, {m: [] for m in METHODS}
    for replicate in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            fitted, fit_failures = _fit(sample, policy, config)
        except (ValueError, ArithmeticError) as exc:
            fitted, fit_failures = {}, {m: {"error": str(exc)} for m in METHODS}
        values = _points(fitted, fit_failures, profiles)
        for m in METHODS:
            draws[m].append(values[m])
            if values[m] is None:
                draw_failures[m].append({"replicate": replicate,
                                         "error": (fit_failures.get(m) or {}).get("error", "prediction failed")})
    sds, means = {}, {}
    for m in METHODS:
        sds[m] = {str(b): ([_sd([d[k] for d in draws[m][:b]]) for k in range(len(point[m]))]
                           if point[m] is not None and all(d is not None for d in draws[m][:b]) else None)
                  for b in config["bootstrap_prefixes"]}
        complete = [d for d in draws[m] if d is not None]
        means[m] = ([sum(d[k] for d in complete)/len(complete) for k in range(len(point[m]))]
                    if complete and point[m] is not None else None)
    return {"index": index, "seed": seed, "estimation_seed": seed+1, "point": point, "bootstrap_sd": sds,
            "bootstrap_mean": means, "bootstrap_failures": draw_failures, "fit_failures": failures,
            "integration_audit_max_change": audit,
            "support": models["integrated_complete"].support if "integrated_complete" in models else None}


def oracle_worker(chunk, config):
    policy, profiles = _policy(config), panel(config)
    fits = []
    start = chunk*config["oracle_chunk"]
    for k in range(start, min(start+config["oracle_chunk"], config["oracle_datasets"])):
        seed = config["block"]+ORACLE_OFFSET+10*k+1
        try:
            models, failures = _fit(retention_worlds.cohort(config["cohort_size"], seed, "baseline"), policy, config)
            fits.append({"dataset": k, "seed": seed, "point": _points(models, failures, profiles),
                         "failures": failures})
        except (ValueError, ArithmeticError) as exc:
            fits.append({"dataset": k, "seed": seed, "point": {m: None for m in METHODS},
                         "failures": {"all": str(exc)}})
    return {"chunk": chunk, "fits": fits}


def keys(config):
    chunks = -(-config["oracle_datasets"]//config["oracle_chunk"])
    patients = sorted({p for p, _, _ in panel(config)})
    return ([("reference", p) for p in patients] + [("oracle", c) for c in range(chunks)]
            + [("bootstrap", i) for i in range(config["datasets"])])


def _run(key, config):
    kind, index = key
    try:
        worker = {"reference": reference_worker, "oracle": oracle_worker, "bootstrap": bootstrap_worker}[kind]
        return {"result": worker(index, config), "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def summarise_cell(method, stage, records, config, truth, reference_se):
    """Family coverage for one (candidate, stage); failures stay in the denominator."""
    profiles = panel(config)
    columns = [i*len(PAIRS)+k for i, p in enumerate(profiles) if p[1] == stage for k in range(len(PAIRS))]
    groups = [columns[g:g+len(PAIRS)] for g in range(0, len(columns), len(PAIRS))]
    oracle = [f["point"][method] for r in records if r["kind"] == "oracle" and r["result"]
              for f in r["result"]["fits"] if f["point"][method] is not None]
    if len(oracle) < 2:
        return {"oracle_fits_completed": len(oracle), "error": "oracle spread unavailable"}
    o_mean = {k: sum(o[k] for o in oracle)/len(oracle) for k in columns}
    o_sd = {k: _sd([o[k] for o in oracle]) for k in columns}
    bias = {k: (o_mean[k]-truth[k])/o_sd[k] for k in columns}
    results = {r["result"]["index"]: r["result"] for r in records if r["kind"] == "bootstrap" and r["result"]}
    z, t = config["normal_critical"], config["t_critical"]

    def se(result, rule, k):
        if rule == "oracle_sd_normal":
            return o_sd[k], z
        b, kind = rule.split("_")[1:]
        sds = result["bootstrap_sd"][method][b]
        return (None if sds is None else sds[k]), (z if kind == "normal" else t[b])

    coverage, per_dataset, ratios, per_profile = {}, {}, {}, {}
    for rule in INTERVALS:
        rates, hits_by_profile = [], [0]*len(groups)
        se_sum, available = {k: 0. for k in columns}, 0
        for index in range(config["datasets"]):
            result = results.get(index)
            point = None if result is None else result["point"][method]
            hits = 0
            for g, group in enumerate(groups):
                covered = point is not None
                for k in group:
                    if not covered:
                        break
                    width, critical = se(result, rule, k)
                    covered = width is not None and abs(point[k]-truth[k]) <= critical*width
                hits += covered
                hits_by_profile[g] += covered
            rates.append(hits/len(groups))
            if point is not None and se(result, rule, columns[0])[0] is not None:
                available += 1
                for k in columns:
                    se_sum[k] += se(result, rule, k)[0]
        mean, mcse = _mean_se(rates)
        coverage[rule] = {"family_coverage": mean, "dataset_mcse": mcse}
        per_dataset[rule] = rates
        per_profile[rule] = [h/config["datasets"] for h in hits_by_profile]
        if rule != "oracle_sd_normal" and available:
            values = sorted(se_sum[k]/available/o_sd[k] for k in columns)
            ratios[rule] = {"median": _quantile(values, .5), "p10": _quantile(values, .1),
                            "p90": _quantile(values, .9), "intervals_available": available}
    paired = {}
    for a, b in (("bootstrap_200_t", "bootstrap_40_normal"), ("bootstrap_200_normal", "bootstrap_40_normal"),
                 ("bootstrap_200_t", "oracle_sd_normal"), ("bootstrap_200_normal", "oracle_sd_normal"),
                 ("bootstrap_40_t", "bootstrap_200_t")):
        mean, mcse = _mean_se([x-y for x, y in zip(per_dataset[a], per_dataset[b])])
        paired[f"{a}_minus_{b}"] = {"difference": mean, "dataset_mcse": mcse}
    oracle_z = [(o[k]-truth[k])/o_sd[k] for o in oracle for k in columns]
    errors = [results[i]["point"][method][k]-truth[k] for i in results if results[i]["point"][method] is not None
              for k in columns]
    profile_rows = []
    for g, group in enumerate(groups):
        features = profiles[columns[g*len(PAIRS)]//len(PAIRS)][2]
        profile_rows.append({"patient": profiles[group[0]//len(PAIRS)][0], "alt": features["alt"],
                             "das28": features["das28"],
                             "max_abs_standardized_bias": max(abs(bias[k]) for k in group),
                             "median_oracle_sd": _quantile([o_sd[k] for k in group], .5),
                             **{f"coverage_{r}": per_profile[r][g] for r in ("oracle_sd_normal", "bootstrap_200_t")}})
    budget = config["reference_halfwidth_multiplier"]*max(reference_se[k] for k in columns)
    return {"datasets_requested": config["datasets"], "datasets_with_point": sum(
                1 for r in results.values() if r["point"][method] is not None),
            "bootstrap_draw_failures": sum(len(r["bootstrap_failures"][method]) for r in results.values()),
            "oracle_fits_requested": config["oracle_datasets"], "oracle_fits_completed": len(oracle),
            "coverage": coverage, "paired_differences": paired, "se_ratio_to_oracle_sd": ratios,
            "contrast_rmse": math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
            "oracle_sd_median": _quantile(list(o_sd.values()), .5),
            "bias": {"max_abs_standardized": max(abs(v) for v in bias.values()),
                     "median_abs_standardized": _quantile([abs(v) for v in bias.values()], .5),
                     "share_abs_standardized_over_0_1": sum(abs(v) > .1 for v in bias.values())/len(bias),
                     "share_abs_standardized_over_0_25": sum(abs(v) > .25 for v in bias.values())/len(bias),
                     "share_abs_standardized_over_0_5": sum(abs(v) > .5 for v in bias.values())/len(bias),
                     "monte_carlo_se_in_sd_units": 1/math.sqrt(len(oracle))},
            "oracle_standardized_error": {
                "share_beyond_normal_critical": sum(abs(v) > z for v in oracle_z)/len(oracle_z),
                "normal_expectation": config["alpha_per_pair"],
                "quantiles": {str(q): _quantile(oracle_z, q) for q in (.005, .025, .5, .975, .995)},
                "note": "in-sample: oracle SD and errors share fits; includes reference Monte Carlo error"},
            "reference": {"max_monte_carlo_se": max(reference_se[k] for k in columns),
                          "halfwidth_3_5_se_within_budget": budget <= config["reference_error_budget"]},
            "profiles": profile_rows}


def summarise(records, config):
    references = {r["result"]["patient"]: r["result"]["references"] for r in records
                  if r["kind"] == "reference" and r["result"]}
    patients = sorted({p for p, _, _ in panel(config)})
    if [p for p, _, _ in panel(config)] != [p for p in patients for _ in STAGES]:
        raise ValueError("Panel is not patient-major in ascending order; references would misalign")
    out = {"protocol": config, "clinical_release": False, "confirmatory": False, "selected_interval_rule": None,
           "worker_failures": [r["failure"] for r in records if r["failure"]], "cells": {}}
    if set(references) != set(patients):
        out["error"] = "reference workers incomplete; no coverage can be scored"
        return out
    audits = [r["result"]["integration_audit_max_change"] for r in records
              if r["kind"] == "bootstrap" and r["result"] and r["result"]["integration_audit_max_change"]]
    for method in METHODS:
        # Panel order is patient-major with stages inside, matching each reference worker's layout.
        truth = [v["value"] for p in patients for v in references[p][method]]
        reference_se = [v["monte_carlo_se"] for p in patients for v in references[p][method]]
        for stage in STAGES:
            out["cells"][f"{method}/stage{stage}"] = summarise_cell(method, stage, records, config, truth, reference_se)
        changes = [a[method] for a in audits if a.get(method) is not None]
        out.setdefault("integration_audit", {})[method] = {
            "datasets": len(changes), "maximum_absolute_contrast_change": max(changes) if changes else None,
            "within_budget": bool(changes) and max(changes) <= config["integration_contrast_budget"]}
    out["predictions"] = predictions(out["cells"], config)
    return out


def predictions(cells, config):
    p = config["predictions"]

    def cov(cell, rule):
        return cells[cell]["coverage"][rule]["family_coverage"] if "coverage" in cells[cell] else None
    result = {}
    for method, key in (("integrated_complete", "P1_complete_stage1_oracle_coverage_at_least"),
                        ("integrated_retained_full", "P2_retained_stage1_oracle_coverage_at_least")):
        cell = f"{method}/stage1"
        if "coverage" not in cells[cell]:
            result[method] = {"evaluable": False}
            continue
        ratio = cells[cell]["se_ratio_to_oracle_sd"].get("bootstrap_200_t", {}).get("median")
        result[method] = {
            "P1_or_P2_oracle": cov(cell, "oracle_sd_normal") >= p[key],
            "P3_se_ratio": ratio is not None and p["P3_stage1_bootstrap_200_se_ratio_median_within"][0] <= ratio
                           <= p["P3_stage1_bootstrap_200_se_ratio_median_within"][1],
            "P4_t200_vs_oracle": abs(cov(cell, "bootstrap_200_t")-cov(cell, "oracle_sd_normal"))
                                 <= p["P4_stage1_bootstrap_200_t_minus_oracle_within"],
            "P5_noise_share": cov(cell, "bootstrap_200_t")-cov(cell, "bootstrap_40_normal")
                              >= p["P5_stage1_bootstrap_200_t_minus_40_normal_at_least"],
            "P6_terminal_control": ("coverage" in cells[f"{method}/stage2"]
                                    and cov(f"{method}/stage2", "bootstrap_200_t") >= p["P6_stage2_bootstrap_200_t_coverage_at_least"])}
    return result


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
            records.append({"kind": key[0], **saved})
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run, key, config): key for key in pending}
        for future in as_completed(futures):
            key = futures[future]
            record = future.result()
            store.save(key, record)
            records.append({"kind": key[0], **record})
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
    json.dump({"predictions": summary.get("predictions"),
               "coverage": {c: v.get("coverage") for c, v in summary["cells"].items()}}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
