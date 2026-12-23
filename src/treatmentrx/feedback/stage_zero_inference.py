"""Stage-0 interval diagnosis: does whole-horizon inference hold at the first decision?

Stages 1 and 2 are qualified for frozen policies at N=800
(`STAGE_INFERENCE_RESULTS_20261010.md`, `POLICY_VARIATION_RESULTS_20261011.md`).
Stage 0 is the first decision, and its contrast integrates two future steps:
two transitions, two frozen-policy choices and, for retained benefit, two
return probabilities. It is also where the default nested quadrature was found
too coarse (`STAGE_ZERO_NUMERICAL_RESULTS_20261008.md`). This study:

* evaluates stage 0 with the joint-path rule (256 antithetic Halton paths),
  the **same rule in the point fit and in every bootstrap draw**, and audits it
  against 4,096 paths on the first ten datasets;
* measures bias and the true sampling spread with independent oracle fits;
* scores B=40 + t(39) intervals, the rule qualified at stages 1 and 2, against
  32,000-draw matched references;
* keeps stage 1 (nested rule, as in step 1) as a control.

Step 1's frozen policy and 30-patient panel are reused, so stage 0 differs from
that study only in the decision being assessed. Research only; nothing is promoted.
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
from treatmentrx.estimation.integrated_continuation import shared_raw_q
from treatmentrx.feedback import integrated_continuation_study as continuation
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback.policy_variation import PROTECTED_BLOCKS as _EARLIER
from treatmentrx.feedback.stage_zero_numerics import CompiledJointPaths
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.terminal_inference import _mean_se, _quantile, _sd
from treatmentrx.simulation import retention_worlds

VERSION = "stage-zero-inference-v1"
BLOCK = 205010091
PROTECTED_BLOCKS = _EARLIER+(204990091,)
METHODS = si.METHODS
TARGETS = si.TARGETS
STAGES = (0, 1)
BOOTSTRAP_OFFSET, ORACLE_OFFSET = 100, 5000
RULES = ("bootstrap_t", "bootstrap_normal", "oracle_sd_normal")


def protocol(datasets=80, bootstrap_replicates=40, oracle_datasets=400, oracle_chunk=10, reference_draws=32000,
             joint_paths=256, audit_paths=4096, audit_datasets=10, integration_nodes=64, block=BLOCK):
    for key, value in (("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("oracle_datasets", oracle_datasets), ("oracle_chunk", oracle_chunk),
                       ("reference_draws", reference_draws), ("integration_nodes", integration_nodes)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if (type(joint_paths) is not int or joint_paths < 16 or joint_paths % 2 or type(audit_paths) is not int
            or audit_paths <= joint_paths or audit_paths % 2 or type(audit_datasets) is not int
            or not 0 <= audit_datasets <= datasets):
        raise ValueError("Even joint-path counts with a finer audit rule and a bounded audit subset required")
    if BOOTSTRAP_OFFSET+10*datasets > ORACLE_OFFSET or ORACLE_OFFSET+10*oracle_datasets > 19999:
        raise ValueError("Requested datasets exceed the block's reserved seed layout")
    if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
        raise ValueError("Stage-zero block overlaps consumed or reserved data")
    step1 = si.protocol()
    alpha = simultaneous_alpha(6)
    return {"version": VERSION, "scope": "stage_zero_interval_diagnosis_fixed_policy_no_selection",
            "clinical_release": False, "confirmatory": False, "world": "retention_worlds_baseline",
            "block": block, "cohort_size": step1["cohort_size"],
            "policy_seed": step1["policy_seed"], "policy_id": step1["policy_id"],
            "panel_seed": step1["panel_seed"], "panel_patients": step1["panel_patients"], "stages": list(STAGES),
            "methods": list(METHODS), "datasets": datasets, "bootstrap_replicates": bootstrap_replicates,
            "oracle_datasets": oracle_datasets, "oracle_chunk": oracle_chunk, "reference_draws": reference_draws,
            "stage0_rule": "shared_joint_path_values", "joint_paths": joint_paths, "audit_paths": audit_paths,
            "audit_datasets": audit_datasets, "stage1_rule": "shared_raw_q_nested",
            "integration_nodes": integration_nodes, "integration_contrast_budget": .001,
            "reference_error_budget": .002, "reference_halfwidth_multiplier": 3.5,
            "retention_probability_floor": .05, "observation_window_id": step1["observation_window_id"],
            "retention_stage_response_penalty": .1, "resampling": "simple_patient_bootstrap",
            "alpha_per_pair": alpha, "normal_critical": normal_critical_value(alpha),
            "t_critical": student_t_critical_value(alpha, bootstrap_replicates-1),
            "predictions": {
                "Z1_complete_stage0_oracle_coverage_at_least": .94,
                "Z2_retained_stage0_oracle_coverage_at_least": .94,
                "Z3_stage0_bootstrap_se_ratio_median_within": [.93, 1.07],
                "Z4_stage0_bootstrap_t_coverage_at_least": .93,
                "Z4_stage0_bootstrap_t_minus_oracle_within": .025,
                "Z5_stage0_audit_max_contrast_change_at_most": .001,
                "Z6_stage1_bootstrap_t_coverage_at_least": .94}}


def _policy(config):
    policy = si.frozen_policy(config["policy_seed"], config["cohort_size"])
    if policy.policy_id != config["policy_id"]:
        raise ValueError("Frozen policy differs from the protocol's recorded identity")
    return policy


def panel(config):
    cohort = retention_worlds.cohort(config["panel_patients"], config["panel_seed"], "baseline", dropout=False)
    return [(t.patient_index, j, dict(t.stages[j].features)) for t in cohort for j in STAGES]


def _fit(cohort, policy, config):
    return si._fit(cohort, policy, config)


def points(models, failures, profiles, config, paths=None):
    """Stage 0 by shared joint paths, stage 1 by the shared nested rule; per-pair contrasts."""
    present = [m for m in METHODS if m not in failures and m in models]
    out = {m: None for m in METHODS}
    if not present:
        return out
    ordered = [models[m] for m in present]
    values = {m: [] for m in present}
    try:
        # Compiled once per fit; bit-identical to `shared_joint_path_values`.
        compiled = CompiledJointPaths(ordered)
        for _, stage, features in profiles:
            if stage == 0:
                q = {a: compiled.values(features, a, 0, paths or config["joint_paths"]) for a in TREATMENT_ARMS}
            else:
                q = {a: shared_raw_q(ordered, features, a, stage) for a in TREATMENT_ARMS}
            for i, m in enumerate(present):
                values[m] += [(q[a][i]-q[b][i])/(3-stage) for a, b in continuation.PAIRS]
        if any(not math.isfinite(v) for vs in values.values() for v in vs):
            raise ValueError("Candidate returned non-finite contrasts")
    except (ValueError, ArithmeticError):
        return out
    out.update(values)
    return out


def reference_worker(patient, config):
    policy = _policy(config)
    out = {}
    for method, target in TARGETS.items():
        rows = []
        for _, stage, features in [p for p in panel(config) if p[0] == patient]:
            seed = qr.substream_seed(config["block"], "stage-zero-reference", patient, stage, target)
            paths = qr.action_paths(features, stage, 3, target, draws=config["reference_draws"], seed=seed,
                                    continuation=policy)
            for a, b in continuation.PAIRS:
                summary = qr._summarise([x-y for x, y in zip(paths[a], paths[b])], 3-stage, "monte_carlo",
                                        policy.policy_id)
                rows.append({"value": summary.value, "monte_carlo_se": summary.monte_carlo_se})
        out[method] = rows
    return {"patient": patient, "references": out}


def bootstrap_worker(index, config):
    seed = config["block"]+BOOTSTRAP_OFFSET+10*index
    policy, profiles = _policy(config), panel(config)
    cohort = retention_worlds.cohort(config["cohort_size"], seed+1, "baseline")
    models, failures = _fit(cohort, policy, config)
    point = points(models, failures, profiles, config)
    audit = None
    if index < config["audit_datasets"]:
        stage0 = [p for p in profiles if p[1] == 0]
        coarse = points(models, failures, stage0, config)
        fine = points(models, failures, stage0, config, config["audit_paths"])
        audit = {m: (max(abs(a-b) for a, b in zip(coarse[m], fine[m]))
                     if coarse[m] is not None and fine[m] is not None else None) for m in METHODS}
    rng = random.Random(qr.substream_seed(seed, "stage-zero-bootstrap"))
    draws = {m: [] for m in METHODS}
    for _ in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            fitted, fit_failures = _fit(sample, policy, config)
            values = points(fitted, fit_failures, profiles, config)
        except (ValueError, ArithmeticError):
            values = {m: None for m in METHODS}
        for m in METHODS:
            draws[m].append(values[m])
    sds = {m: ([_sd([d[k] for d in draws[m]]) for k in range(len(point[m]))]
               if point[m] is not None and all(d is not None for d in draws[m]) else None) for m in METHODS}
    return {"index": index, "seed": seed, "estimation_seed": seed+1, "point": point, "bootstrap_sd": sds,
            "bootstrap_failures": {m: sum(d is None for d in draws[m]) for m in METHODS},
            "fit_failures": failures, "integration_audit_max_change": audit,
            "support": models["integrated_complete"].support if "integrated_complete" in models else None}


def oracle_worker(chunk, config):
    policy, profiles = _policy(config), panel(config)
    fits = []
    start = chunk*config["oracle_chunk"]
    for k in range(start, min(start+config["oracle_chunk"], config["oracle_datasets"])):
        seed = config["block"]+ORACLE_OFFSET+10*k+1
        try:
            models, failures = _fit(retention_worlds.cohort(config["cohort_size"], seed, "baseline"), policy, config)
            fits.append({"dataset": k, "seed": seed, "point": points(models, failures, profiles, config)})
        except (ValueError, ArithmeticError) as exc:
            fits.append({"dataset": k, "seed": seed, "point": {m: None for m in METHODS}, "error": str(exc)})
    return {"chunk": chunk, "fits": fits}


def keys(config):
    patients = sorted({p for p, _, _ in panel(config)})
    chunks = -(-config["oracle_datasets"]//config["oracle_chunk"])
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
    profiles = panel(config)
    pairs = len(continuation.PAIRS)
    groups = [[i*pairs+k for k in range(pairs)] for i, p in enumerate(profiles) if p[1] == stage]
    columns = [c for g in groups for c in g]
    oracle = [f["point"][method] for r in records if r["kind"] == "oracle" and r["result"]
              for f in r["result"]["fits"] if f["point"][method] is not None]
    if len(oracle) < 2:
        return {"oracle_fits_completed": len(oracle), "error": "oracle spread unavailable"}
    o_mean = {k: sum(o[k] for o in oracle)/len(oracle) for k in columns}
    o_sd = {k: _sd([o[k] for o in oracle]) for k in columns}
    bias = {k: (o_mean[k]-truth[k])/o_sd[k] for k in columns}
    results = {r["result"]["index"]: r["result"] for r in records if r["kind"] == "bootstrap" and r["result"]}
    z, t = config["normal_critical"], config["t_critical"]
    coverage, per_dataset, ratio = {}, {}, None
    for rule in RULES:
        rates, se_sum, available = [], {k: 0. for k in columns}, 0
        for index in range(config["datasets"]):
            result = results.get(index)
            point = None if result is None else result["point"][method]
            sds = None if result is None else result["bootstrap_sd"][method]
            if rule == "oracle_sd_normal":
                width, critical = o_sd, z
            else:
                width, critical = (None if sds is None else dict(enumerate(sds))), (t if rule == "bootstrap_t" else z)
            hits = 0
            if point is not None and width is not None:
                hits = sum(all(abs(point[k]-truth[k]) <= critical*width[k] for k in g) for g in groups)
                if rule == "bootstrap_t":
                    available += 1
                    for k in columns:
                        se_sum[k] += width[k]
            rates.append(hits/len(groups))
        mean, mcse = _mean_se(rates)
        coverage[rule], per_dataset[rule] = {"family_coverage": mean, "dataset_mcse": mcse}, rates
        if rule == "bootstrap_t" and available:
            values = sorted(se_sum[k]/available/o_sd[k] for k in columns)
            ratio = {"median": _quantile(values, .5), "p10": _quantile(values, .1), "p90": _quantile(values, .9)}
    paired = {}
    for a, b in (("bootstrap_t", "oracle_sd_normal"), ("bootstrap_t", "bootstrap_normal")):
        mean, mcse = _mean_se([x-y for x, y in zip(per_dataset[a], per_dataset[b])])
        paired[f"{a}_minus_{b}"] = {"difference": mean, "dataset_mcse": mcse}
    oracle_z = [(o[k]-truth[k])/o_sd[k] for o in oracle for k in columns]
    errors = [results[i]["point"][method][k]-truth[k] for i in results if results[i]["point"][method] is not None
              for k in columns]
    max_ref_se = max(reference_se[k] for k in columns)
    return {"datasets_requested": config["datasets"],
            "datasets_with_point": sum(1 for r in results.values() if r["point"][method] is not None),
            "intervals_available": sum(1 for r in results.values() if r["bootstrap_sd"][method] is not None),
            "bootstrap_draw_failures": sum(r["bootstrap_failures"][method] for r in results.values()),
            "oracle_fits_requested": config["oracle_datasets"], "oracle_fits_completed": len(oracle),
            "coverage": coverage, "paired_differences": paired, "se_ratio_to_oracle_sd": ratio,
            "contrast_rmse": math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
            "oracle_sd_median": _quantile(list(o_sd.values()), .5),
            "bias": {"max_abs_standardized": max(abs(v) for v in bias.values()),
                     "median_abs_standardized": _quantile([abs(v) for v in bias.values()], .5),
                     "share_over_0_1": sum(abs(v) > .1 for v in bias.values())/len(bias),
                     "share_over_0_25": sum(abs(v) > .25 for v in bias.values())/len(bias),
                     "monte_carlo_se_in_sd_units": 1/math.sqrt(len(oracle))},
            "oracle_tail_share_beyond_z": sum(abs(v) > z for v in oracle_z)/len(oracle_z),
            "reference": {"max_monte_carlo_se": max_ref_se,
                          "within_budget": config["reference_halfwidth_multiplier"]*max_ref_se <= config["reference_error_budget"]}}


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
        truth = [v["value"] for p in patients for v in references[p][method]]
        reference_se = [v["monte_carlo_se"] for p in patients for v in references[p][method]]
        for stage in STAGES:
            out["cells"][f"{method}/stage{stage}"] = summarise_cell(method, stage, records, config, truth, reference_se)
        changes = [a[method] for a in audits if a.get(method) is not None]
        out.setdefault("integration_audit", {})[method] = {
            "datasets": len(changes), "maximum_absolute_contrast_change": max(changes) if changes else None}
    out["predictions"] = predictions(out, config)
    return out


def predictions(summary, config):
    p, cells = config["predictions"], summary["cells"]

    def get(cell, rule):
        return cells[cell]["coverage"][rule]["family_coverage"] if "coverage" in cells[cell] else None
    out = {}
    for method, key in (("integrated_complete", "Z1"), ("integrated_retained_full", "Z2")):
        threshold = p["Z1_complete_stage0_oracle_coverage_at_least" if key == "Z1" else "Z2_retained_stage0_oracle_coverage_at_least"]
        value = get(f"{method}/stage0", "oracle_sd_normal")
        out[f"{key}_{method}"] = None if value is None else value >= threshold
    for method in METHODS:
        cell = cells[f"{method}/stage0"]
        ratio = (cell.get("se_ratio_to_oracle_sd") or {}).get("median")
        low, high = p["Z3_stage0_bootstrap_se_ratio_median_within"]
        out[f"Z3_{method}"] = None if ratio is None else low <= ratio <= high
        t_cov, o_cov = get(f"{method}/stage0", "bootstrap_t"), get(f"{method}/stage0", "oracle_sd_normal")
        out[f"Z4_{method}"] = (None if t_cov is None or o_cov is None else
                               t_cov >= p["Z4_stage0_bootstrap_t_coverage_at_least"]
                               and abs(t_cov-o_cov) <= p["Z4_stage0_bootstrap_t_minus_oracle_within"])
        change = summary["integration_audit"][method]["maximum_absolute_contrast_change"]
        out[f"Z5_{method}"] = (None if change is None or summary["integration_audit"][method]["datasets"] < config["audit_datasets"]
                               else change <= p["Z5_stage0_audit_max_contrast_change_at_most"])
        control = get(f"{method}/stage1", "bootstrap_t")
        out[f"Z6_{method}"] = None if control is None else control >= p["Z6_stage1_bootstrap_t_coverage_at_least"]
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
    json.dump({"predictions": summary.get("predictions")}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
