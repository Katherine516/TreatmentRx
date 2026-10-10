"""Auxiliary retention transport when the source differs by more than an offset.

v6 showed that recalibrating an auxiliary retention model's stage intercepts
on the target repairs a source whose dropout differs by a constant log-odds
shift, the one change an intercept can absorb by construction. This study asks
what happens when it cannot:

* `auxiliary_followup` - constant shift (control: intercept calibration should work);
* `auxiliary_response_slope` - the source's dropout tracks response more steeply
  (an added per-stage response slope should repair it; an intercept cannot);
* `auxiliary_burden_shift` - the source differs on the burdensome arms only
  (negative control: no stage-level calibration can repair it).

The target population follows the baseline mechanism in every world, so the
frozen policy, 30-patient panel and retained-benefit references are exactly
those of `stage_inference.py` (recomputed with its seeds). The interval rule is
B=40 with a t(39) critical value, justified for screens by
`STAGE_INFERENCE_RESULTS_20261010.md`. Research only; nothing is promoted.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import copy
import json
import math
import random
import sys

from treatmentrx.estimation.integrated_continuation import shared_raw_q
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha, student_t_critical_value
from treatmentrx.estimation.stage_retention import TargetCalibratedRetentionModel, return_probability
from treatmentrx.feedback import integrated_continuation_study as continuation
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback.continuation_support import arm_support_by_stage
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.terminal_inference import _mean_se, _quantile, _sd
from treatmentrx.simulation import retention_worlds
from treatmentrx.arms import TREATMENT_ARMS

VERSION = "transport-calibration-v1"
WORLDS = ("auxiliary_followup", "auxiliary_response_slope", "auxiliary_burden_shift")
BLOCKS = {"auxiliary_followup": 204710091, "auxiliary_response_slope": 204730091,
          "auxiliary_burden_shift": 204750091}
PROTECTED_BLOCKS = si.PROTECTED_BLOCKS+(204510091, 204610091, 204630091, 204650091, 204670091, 204690091)
# Built by stage_retention_study.batch (exactly the v6 candidates), plus one new one.
BATCH_METHODS = ("integrated_retained_full", "integrated_retained_aux_stage", "integrated_retained_aux_calibrated")
METHODS = BATCH_METHODS+("integrated_retained_aux_calibrated_slope",)
SHORT = {"integrated_retained_full": "target_only", "integrated_retained_aux_stage": "aux_raw",
         "integrated_retained_aux_calibrated": "aux_cal_intercept",
         "integrated_retained_aux_calibrated_slope": "aux_cal_slope"}
STAGE = 1
PROBES = (.3, .5, .7, .9)


def protocol(datasets=40, bootstrap_replicates=40, cohort_size=800, source_size=3200, slope_penalty=.1,
             integration_nodes=64, blocks=None, worlds=WORLDS):
    blocks = dict(BLOCKS if blocks is None else blocks)
    for key, value in (("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("cohort_size", cohort_size), ("source_size", source_size),
                       ("integration_nodes", integration_nodes)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if not worlds or any(w not in WORLDS or w not in blocks for w in worlds):
        raise ValueError("Every world must be a declared source-only shift with its own block")
    if not math.isfinite(slope_penalty) or slope_penalty <= 0 or 10*datasets > 19990:
        raise ValueError("Positive slope penalty and a dataset count inside the block required")
    chosen = [blocks[w] for w in worlds]
    if any(abs(a-b) < 20000 for i, a in enumerate(chosen) for b in chosen[i+1:]):
        raise ValueError("World blocks must not overlap one another")
    for block in chosen:
        if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
            raise ValueError("Transport block overlaps consumed or reserved data")
    reference = si.protocol()
    alpha = simultaneous_alpha(6)
    return {"version": VERSION, "scope": "auxiliary_retention_transport_no_selection", "clinical_release": False,
            "confirmatory": False, "worlds": list(worlds), "blocks": {w: blocks[w] for w in worlds},
            "methods": list(METHODS), "stage": STAGE, "datasets": datasets,
            "bootstrap_replicates": bootstrap_replicates, "cohort_size": cohort_size, "source_size": source_size,
            "source_seed_offset": 3, "resampling": "target_and_source_patients_resampled_independently",
            # The step-1 design this study borrows its target, policy and references from.
            "reference_protocol": {k: reference[k] for k in ("block", "policy_seed", "policy_id", "panel_seed",
                                                             "panel_patients", "reference_draws")},
            "integration_nodes": integration_nodes, "retention_probability_floor": .05,
            "observation_window_id": stage_retention_study.WINDOW_ID, "retention_stage_response_penalty": .1,
            "calibration_slope_penalty": slope_penalty, "probe_responses": list(PROBES), "probe_stages": [0, 1],
            "alpha_per_pair": alpha, "normal_critical": normal_critical_value(alpha),
            "t_critical": student_t_critical_value(alpha, bootstrap_replicates-1),
            "primary_interval": "bootstrap_t", "bootstrap_failure_rule": "any_failed_draw_makes_interval_unavailable",
            "predictions": {
                "T1_followup_cal_intercept_over_raw_stage1_probe_rmse_at_most": .5,
                "T2_slope_cal_slope_over_cal_intercept_stage1_probe_rmse_at_most": .67,
                "T2_slope_cal_slope_value_rmse_below_cal_intercept": True,
                "T3_burden_calibrated_over_target_only_stage1_probe_rmse_at_least": 1.5,
                "T4_slope_cal_slope_over_target_only_median_halfwidth_at_most": .9,
                "T5_target_only_family_coverage_at_least_every_world": .94,
                "T6_burden_target_only_minus_cal_intercept_coverage_at_least": .05}}


def _reference_config(config):
    reference = si.protocol()
    if {k: reference[k] for k in config["reference_protocol"]} != config["reference_protocol"]:
        raise ValueError("Stage-inference reference design differs from the one this protocol recorded")
    return reference


def panel(config):
    return [p for p in si.panel(_reference_config(config)) if p[1] == STAGE]


def probe_panel(config):
    reference = _reference_config(config)
    cohort = retention_worlds.cohort(reference["panel_patients"], reference["panel_seed"], "baseline", dropout=False)
    return [(t.patient_index, j, dict(t.stages[j].features)) for t in cohort for j in (0, 1)]


def fit(cohort, source, policy, config):
    """The three v6 candidates from their own batch code, plus the slope calibration.

    The slope candidate reuses the batch's fitted auxiliary source and shared
    backbone, so only its calibration differs from `aux_calibrated`.
    """
    batch = dict(config, methods=list(BATCH_METHODS))
    models, failures = stage_retention_study.batch(cohort, source, policy, batch)
    base = models.get("integrated_retained_aux_calibrated")
    if base is None:
        failures.setdefault("integrated_retained_aux_calibrated_slope",
                            {"kind": "fit", "error": "calibrated base unavailable"})
        return models, failures
    try:
        retention = TargetCalibratedRetentionModel(models["integrated_retained_aux_stage"].retention, cohort,
                                                   config["observation_window_id"],
                                                   probability_floor=config["retention_probability_floor"],
                                                   terms="response", slope_penalty=config["calibration_slope_penalty"])
        model = copy(base)
        model._cache, model.retention = {}, retention
        model.diagnostics = dict(base.diagnostics, retention_model="integrated_retained_aux_calibrated_slope",
                                 retention_fit=retention.diagnostics)
        models["integrated_retained_aux_calibrated_slope"] = model
    except (ValueError, ArithmeticError) as exc:
        failures["integrated_retained_aux_calibrated_slope"] = {"kind": "fit", "type": type(exc).__name__,
                                                                "error": str(exc)}
    return models, failures


def _separate_points(models, failures, profiles):
    out = {}
    for method in METHODS:
        try:
            out[method] = None if method in failures else continuation._predictions(models[method], profiles)
        except (ValueError, ArithmeticError, KeyError):
            out[method] = None
    return out


def _points(models, failures, profiles):
    """Contrasts for every candidate from one shared integration pass.

    Bit-identical to evaluating each model alone (see `shared_raw_q`). If the
    shared pass fails, each candidate is evaluated alone so that one model's
    failure cannot take down the others.
    """
    present = [m for m in METHODS if m not in failures and m in models]
    if not present:
        return {m: None for m in METHODS}
    try:
        ordered = [models[m] for m in present]
        values = {m: [] for m in present}
        for _, stage, features in profiles:
            q = {arm: shared_raw_q(ordered, features, arm, stage) for arm in TREATMENT_ARMS}
            for i, method in enumerate(present):
                values[method] += [(q[a][i]-q[b][i])/(3-stage) for a, b in continuation.PAIRS]
        if any(not math.isfinite(v) for vs in values.values() for v in vs):
            raise ValueError("Candidate returned non-finite contrasts")
    except (ValueError, ArithmeticError):
        return _separate_points(models, failures, profiles)
    return {m: values.get(m) for m in METHODS}


def probes(models, config):
    """Fitted vs true target P(return) at fixed response design points."""
    out = {}
    for method in METHODS:
        if method not in models:
            out[method] = None
            continue
        rows = []
        for patient, stage, features in probe_panel(config):
            for arm in TREATMENT_ARMS:
                for response in PROBES:
                    truth = 1-retention_worlds.dropout_probability(features, response, arm, stage, "baseline")
                    rows.append([stage, return_probability(models[method].retention, features, response, arm, stage)-truth])
        out[method] = rows
    return out


def reference_worker(patient, config):
    """Exactly `stage_inference.reference_worker` for one panel patient."""
    return si.reference_worker(patient, _reference_config(config))


def dataset_worker(world, index, config):
    seed = config["blocks"][world]+10*index
    reference = _reference_config(config)
    policy, profiles = si._policy(reference), panel(config)
    cohort = retention_worlds.cohort(config["cohort_size"], seed+1, world)
    source = retention_worlds.cohort(config["source_size"], seed+config["source_seed_offset"], world, auxiliary=True)
    models, failures = fit(cohort, source, policy, config)
    point = _points(models, failures, profiles)
    probe_errors = probes(models, config)
    rng = random.Random(qr.substream_seed(seed, "transport-target-bootstrap"))
    source_rng = random.Random(qr.substream_seed(seed, "transport-source-bootstrap"))
    draws = {m: [] for m in METHODS}
    for _ in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        source_sample = [source[source_rng.randrange(len(source))] for _ in source]
        try:
            fitted, fit_failures = fit(sample, source_sample, policy, config)
        except (ValueError, ArithmeticError) as exc:
            fitted, fit_failures = {}, {m: {"error": str(exc)} for m in METHODS}
        values = _points(fitted, fit_failures, profiles)
        for m in METHODS:
            draws[m].append(values[m])
    sds, failed = {}, {}
    for m in METHODS:
        failed[m] = sum(d is None for d in draws[m])
        sds[m] = ([_sd([d[k] for d in draws[m]]) for k in range(len(point[m]))]
                  if point[m] is not None and not failed[m] else None)
    return {"world": world, "index": index, "seed": seed, "target_seed": seed+1,
            "source_seed": seed+config["source_seed_offset"], "point": point, "bootstrap_sd": sds,
            "bootstrap_failures": failed, "fit_failures": failures, "probe_errors": probe_errors,
            "target_support": arm_support_by_stage(cohort), "source_support": arm_support_by_stage(source),
            "calibration": {m: {k: models[m].retention.diagnostics.get(k) for k in
                                ("stage_intercepts", "stage_response_slopes", "stage_support")}
                            for m in ("integrated_retained_aux_calibrated", "integrated_retained_aux_calibrated_slope")
                            if m in models}}


def keys(config):
    patients = sorted({p for p, _, _ in panel(config)})
    return ([("reference", "-", p) for p in patients]
            + [("dataset", w, i) for w in config["worlds"] for i in range(config["datasets"])])


def _run(key, config):
    kind, world, index = key
    try:
        result = reference_worker(index, config) if kind == "reference" else dataset_worker(world, index, config)
        return {"result": result, "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def _rmse(values):
    return math.sqrt(sum(v*v for v in values)/len(values)) if values else None


def _ratio_jackknife(numerator, denominator):
    """RMSE ratio from per-dataset mean squared errors, with a delete-dataset SE."""
    n = len(numerator)
    ratio = math.sqrt(sum(numerator)/sum(denominator))
    if n < 3:
        return ratio, None
    leave = [math.sqrt((sum(numerator)-a)/(sum(denominator)-b)) for a, b in zip(numerator, denominator)]
    mean = sum(leave)/n
    return ratio, math.sqrt((n-1)/n*sum((v-mean)**2 for v in leave))


def summarise_world(world, records, config, truth):
    results = {r["result"]["index"]: r["result"] for r in records
               if r["kind"] == "dataset" and r["world"] == world and r["result"]}
    pairs, profiles = len(continuation.PAIRS), len(truth)//len(continuation.PAIRS)
    out, mse, probe_mse = {}, {}, {}
    for method in METHODS:
        errors, widths, cov_t, cov_z, mse[method], probe_mse[method] = [], [], [], [], [], {0: [], 1: []}
        signed = []
        for index in range(config["datasets"]):
            result = results.get(index)
            point = None if result is None else result["point"][method]
            sds = None if result is None else result["bootstrap_sd"][method]
            hits_t = hits_z = 0
            if point is not None:
                e = [p-t for p, t in zip(point, truth)]
                errors += e
                signed.append(sum(e)/len(e))
                mse[method].append(sum(v*v for v in e)/len(e))
                if sds is not None:
                    widths += [config["t_critical"]*s for s in sds]
                    for g in range(profiles):
                        group = range(g*pairs, (g+1)*pairs)
                        hits_t += all(abs(e[k]) <= config["t_critical"]*sds[k] for k in group)
                        hits_z += all(abs(e[k]) <= config["normal_critical"]*sds[k] for k in group)
            else:
                mse[method].append(None)
            cov_t.append(hits_t/profiles)
            cov_z.append(hits_z/profiles)
            if result is not None and result["probe_errors"][method] is not None:
                for stage in (0, 1):
                    rows = [e for s, e in result["probe_errors"][method] if s == stage]
                    probe_mse[method][stage].append(sum(v*v for v in rows)/len(rows))
        probe_all = {stage: [e for i in results for s, e in (results[i]["probe_errors"][method] or []) if s == stage]
                     for stage in (0, 1)}
        out[SHORT[method]] = {
            "datasets_with_point": sum(v is not None for v in mse[method]),
            "intervals_available": sum(r["bootstrap_sd"][method] is not None for r in results.values()),
            "value_rmse": _rmse(errors), "mean_signed_error": sum(errors)/len(errors) if errors else None,
            "dataset_signed_error_mcse": _mean_se(signed)[1] if len(signed) > 1 else None,
            "family_coverage_t": dict(zip(("mean", "dataset_mcse"), _mean_se(cov_t))),
            "family_coverage_normal": dict(zip(("mean", "dataset_mcse"), _mean_se(cov_z))),
            "median_halfwidth_t": _quantile(widths, .5) if widths else None,
            "probe_rmse": {str(s): _rmse(probe_all[s]) for s in (0, 1)},
            "probe_signed_error": {str(s): (sum(probe_all[s])/len(probe_all[s]) if probe_all[s] else None) for s in (0, 1)}}
    paired = {}
    for a, b in (("aux_cal_intercept", "aux_raw"), ("aux_cal_slope", "aux_cal_intercept"),
                 ("aux_cal_slope", "target_only"), ("aux_cal_intercept", "target_only"), ("aux_raw", "target_only")):
        ma = next(m for m in METHODS if SHORT[m] == a)
        mb = next(m for m in METHODS if SHORT[m] == b)
        keep = [i for i, (x, y) in enumerate(zip(mse[ma], mse[mb])) if x is not None and y is not None]
        value = _ratio_jackknife([mse[ma][i] for i in keep], [mse[mb][i] for i in keep]) if keep else (None, None)
        pa, pb = probe_mse[ma][1], probe_mse[mb][1]
        probe = _ratio_jackknife(pa, pb) if pa and len(pa) == len(pb) else (None, None)
        paired[f"{a}_over_{b}"] = {"value_rmse_ratio": value[0], "value_ratio_jackknife_se": value[1],
                                   "stage1_probe_rmse_ratio": probe[0], "probe_ratio_jackknife_se": probe[1],
                                   "datasets": len(keep)}
    return {"datasets_requested": config["datasets"], "datasets_completed": len(results),
            "candidates": out, "paired": paired,
            "minimum_stage2_target_support": (_quantile([r["target_support"]["2"]["minimum"] for r in results.values()], .5)
                                              if results else None)}


def _holds(test, *values):
    """None when any input is missing: an unevaluable prediction is not a pass or a fail."""
    return None if any(v is None for v in values) else bool(test(*values))


def predictions(worlds, config):
    p, out = config["predictions"], {}
    w = worlds.get("auxiliary_followup")
    if w:
        out["T1"] = _holds(lambda r: r <= p["T1_followup_cal_intercept_over_raw_stage1_probe_rmse_at_most"],
                           w["paired"]["aux_cal_intercept_over_aux_raw"]["stage1_probe_rmse_ratio"])
    w = worlds.get("auxiliary_response_slope")
    if w:
        c = w["candidates"]
        out["T2"] = _holds(lambda r, a, b: r <= p["T2_slope_cal_slope_over_cal_intercept_stage1_probe_rmse_at_most"] and a < b,
                           w["paired"]["aux_cal_slope_over_aux_cal_intercept"]["stage1_probe_rmse_ratio"],
                           c["aux_cal_slope"]["value_rmse"], c["aux_cal_intercept"]["value_rmse"])
        out["T4"] = _holds(lambda a, b: a/b <= p["T4_slope_cal_slope_over_target_only_median_halfwidth_at_most"],
                           c["aux_cal_slope"]["median_halfwidth_t"], c["target_only"]["median_halfwidth_t"])
    w = worlds.get("auxiliary_burden_shift")
    if w:
        c, bound = w["candidates"], p["T3_burden_calibrated_over_target_only_stage1_probe_rmse_at_least"]
        out["T3"] = _holds(lambda a, b, t: a >= bound*t and b >= bound*t, c["aux_cal_intercept"]["probe_rmse"]["1"],
                           c["aux_cal_slope"]["probe_rmse"]["1"], c["target_only"]["probe_rmse"]["1"])
        out["T6"] = _holds(lambda t, a: t-a >= p["T6_burden_target_only_minus_cal_intercept_coverage_at_least"],
                           c["target_only"]["family_coverage_t"]["mean"], c["aux_cal_intercept"]["family_coverage_t"]["mean"])
    out["T5"] = _holds(lambda *v: all(x >= p["T5_target_only_family_coverage_at_least_every_world"] for x in v),
                       *[w["candidates"]["target_only"]["family_coverage_t"]["mean"] for w in worlds.values()])
    return out


def summarise(records, config):
    references = {r["result"]["patient"]: r["result"]["references"] for r in records
                  if r["kind"] == "reference" and r["result"]}
    patients = sorted({p for p, _, _ in panel(config)})
    out = {"protocol": config, "clinical_release": False, "confirmatory": False, "selected_model": None,
           "worker_failures": [r["failure"] for r in records if r["failure"]]}
    if set(references) != set(patients):
        out["error"] = "reference workers incomplete; no value error can be scored"
        return out
    # Each reference worker lists stage 1 then stage 2 for the retained target; keep stage 1.
    pairs = len(continuation.PAIRS)
    truth = [v["value"] for p in patients for v in references[p]["integrated_retained_full"][:pairs]]
    out["worlds"] = {w: summarise_world(w, records, config, truth) for w in config["worlds"]}
    out["predictions"] = predictions(out["worlds"], config)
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
            records.append({"kind": key[0], "world": key[1], **saved})
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run, key, config): key for key in pending}
        for future in as_completed(futures):
            key = futures[future]
            record = future.result()
            store.save(key, record)
            records.append({"kind": key[0], "world": key[1], **record})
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
