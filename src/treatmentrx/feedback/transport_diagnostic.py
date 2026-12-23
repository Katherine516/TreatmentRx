"""Size and power of an arm-level transport diagnostic for auxiliary retention.

`TRANSPORT_CALIBRATION_RESULTS_20261010.md` found that a source differing on
two arms ruins contrast coverage (31-34%) while pooled probability error looks
better than the target-only model's. A transport gate therefore has to look
within arms. This study measures one such gate,
`stage_retention.arm_transport_test`, a score test of per-arm target
corrections against the calibrated source:

* size in a no-shift world, and after the matching calibration in the
  constant and slope worlds, where the gate should pass;
* power against the burden-arm shift at 0.25, 0.5 and 1.0 log odds.

Point fits only: a diagnostic needs no bootstrap. Each dataset also records an
arm-aware calibration's estimated corrections against the known truth.
Research only; nothing is promoted and no gate is adopted here.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import math
import sys

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel
from treatmentrx.estimation.stage_retention import CORRECTED_ARMS, TargetCalibratedRetentionModel, arm_transport_test
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.terminal_inference import _quantile
from treatmentrx.feedback.transport_calibration import PROTECTED_BLOCKS as _EARLIER
from treatmentrx.simulation import ra_cohort as rc, retention_worlds

VERSION = "transport-diagnostic-v1"
WORLDS = ("baseline", "auxiliary_followup", "auxiliary_response_slope",
          "auxiliary_burden_small", "auxiliary_burden_moderate", "auxiliary_burden_shift")
BLOCKS = {w: 204770091+20000*i for i, w in enumerate(WORLDS)}
PROTECTED_BLOCKS = _EARLIER+(204710091, 204730091, 204750091)
TESTS = ("slope_cal_arm", "slope_cal_arm_by_stage", "intercept_cal_arm")
ALPHA = .05


def protocol(datasets=200, chunk=10, cohort_size=800, source_size=3200, arm_penalty=2., blocks=None, worlds=WORLDS):
    blocks = dict(BLOCKS if blocks is None else blocks)
    for key, value in (("datasets", datasets), ("chunk", chunk), ("cohort_size", cohort_size),
                       ("source_size", source_size)):
        if type(value) is not int or value < 1:
            raise ValueError(f"{key} must be a positive integer")
    if not worlds or any(w not in WORLDS or w not in blocks for w in worlds) or 10*datasets > 19990:
        raise ValueError("Declared worlds, their blocks and a dataset count inside the block required")
    chosen = [blocks[w] for w in worlds]
    if any(abs(a-b) < 20000 for i, a in enumerate(chosen) for b in chosen[i+1:]):
        raise ValueError("World blocks must not overlap one another")
    for block in chosen:
        if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
            raise ValueError("Diagnostic block overlaps consumed or reserved data")
    return {"version": VERSION, "scope": "arm_transport_gate_size_and_power_no_selection",
            "clinical_release": False, "confirmatory": False, "worlds": list(worlds),
            "blocks": {w: blocks[w] for w in worlds}, "datasets": datasets, "chunk": chunk,
            "cohort_size": cohort_size, "source_size": source_size, "source_seed_offset": 3,
            "source_model": "PrecisionRetentionModel_stage_intercept_as_v6_aux",
            "observation_window_id": stage_retention_study.WINDOW_ID, "retention_probability_floor": .05,
            "slope_penalty": .1, "arm_penalty": arm_penalty, "alpha": ALPHA,
            "primary_test": "slope_cal_arm", "tests": list(TESTS),
            "true_burden_shift": {w: retention_worlds.SOURCE_BURDEN_SHIFTS.get(w, 0.) for w in worlds},
            "predictions": {
                "D1_baseline_primary_rejection_at_most": .075,
                "D2_followup_primary_rejection_at_most": .075,
                "D3_slope_primary_rejection_at_most": .075,
                "D4_burden_1_0_primary_power_at_least": .95,
                "D5_burden_0_5_primary_power_at_least": .50,
                "D6_burden_0_25_primary_power_below": .50,
                "D7_burden_1_0_arm_correction_mean_error_within": .15}}


def dataset(world, index, config):
    seed = config["blocks"][world]+10*index
    window, floor = config["observation_window_id"], config["retention_probability_floor"]
    source = PrecisionRetentionModel(
        retention_worlds.cohort(config["source_size"], seed+config["source_seed_offset"], world, auxiliary=True),
        stage_terms="intercept", window_id=window, probability_floor=floor)
    target = retention_worlds.cohort(config["cohort_size"], seed+1, world)
    intercept = TargetCalibratedRetentionModel(source, target, window, probability_floor=floor)
    slope = TargetCalibratedRetentionModel(source, target, window, probability_floor=floor, terms="response",
                                           slope_penalty=config["slope_penalty"])
    arm = TargetCalibratedRetentionModel(source, target, window, probability_floor=floor, terms="arm",
                                         slope_penalty=config["slope_penalty"], arm_penalty=config["arm_penalty"])
    tests = {"slope_cal_arm": arm_transport_test(slope, target),
             "slope_cal_arm_by_stage": arm_transport_test(slope, target, by_stage=True),
             "intercept_cal_arm": arm_transport_test(intercept, target)}
    return {"world": world, "index": index, "seed": seed, "target_seed": seed+1,
            "source_seed": seed+config["source_seed_offset"],
            "tests": {k: {"statistic": v["statistic"], "p_value": v["p_value"], "df": v["degrees_of_freedom"],
                          "standardized": {a: c["standardized"] for a, c in v["arms"].items()}}
                      for k, v in tests.items()},
            "arm_corrections": arm.diagnostics["arm_corrections"],
            "target_risk_rows_by_arm": {a: c["rows"] for a, c in tests["slope_cal_arm"]["arms"].items()}}


def worker(world, chunk, config):
    out = []
    for index in range(chunk*config["chunk"], min((chunk+1)*config["chunk"], config["datasets"])):
        try:
            out.append({"result": dataset(world, index, config), "failure": None})
        except (ValueError, ArithmeticError) as exc:
            out.append({"result": None, "failure": {"world": world, "index": index,
                                                    "type": type(exc).__name__, "error": str(exc)}})
    return out


def keys(config):
    chunks = -(-config["datasets"]//config["chunk"])
    return [(w, c) for w in config["worlds"] for c in range(chunks)]


def _run(key, config):
    try:
        return {"result": worker(*key, config), "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def summarise(records, config):
    """Rejection rates count failed datasets as non-rejections and report them.

    A failure that silently became a "pass" would make the gate look safer
    than it is, so failures are listed per world and never folded into power.
    """
    out = {"protocol": config, "clinical_release": False, "confirmatory": False, "adopted_gate": None,
           "worker_failures": [r["failure"] for r in records if r["failure"]], "worlds": {}}
    for world in config["worlds"]:
        rows = [d for r in records if r["result"] and r["key"][0] == world for d in r["result"]]
        done = [d["result"] for d in rows if d["result"]]
        n = config["datasets"]
        cell = {"datasets_requested": n, "datasets_completed": len(done),
                "dataset_failures": [d["failure"] for d in rows if d["failure"]], "tests": {}}
        for test in TESTS:
            rejections = sum(d["tests"][test]["p_value"] < config["alpha"] for d in done)
            rate = rejections/n
            p_values = sorted(d["tests"][test]["p_value"] for d in done)
            cell["tests"][test] = {"rejections": rejections, "rejection_rate": rate,
                                   "binomial_mcse": math.sqrt(rate*(1-rate)/n),
                                   "p_value_deciles": [_quantile(p_values, q/10) for q in range(1, 10)] if p_values else None}
        if done:
            cell["mean_standardized_residual_primary"] = {
                a: sum(d["tests"]["slope_cal_arm"]["standardized"][a] for d in done)/len(done) for a in TREATMENT_ARMS}
            truth = config["true_burden_shift"][world]
            cell["arm_corrections"] = {}
            for a in CORRECTED_ARMS:
                values = [d["arm_corrections"][a] for d in done]
                target = truth if a in rc.HIGH_BURDEN_ARMS else 0.
                mean = sum(values)/len(values)
                cell["arm_corrections"][a] = {"truth": target, "mean": mean, "mean_error": mean-target,
                                              "sd": math.sqrt(sum((v-mean)**2 for v in values)/(len(values)-1))
                                              if len(values) > 1 else None}
        out["worlds"][world] = cell
    out["predictions"] = predictions(out["worlds"], config)
    return out


def predictions(worlds, config):
    p = config["predictions"]

    def rate(world):
        return worlds[world]["tests"]["slope_cal_arm"]["rejection_rate"] if world in worlds else None
    out = {}
    for key, world, test in (("D1", "baseline", lambda r: r <= p["D1_baseline_primary_rejection_at_most"]),
                             ("D2", "auxiliary_followup", lambda r: r <= p["D2_followup_primary_rejection_at_most"]),
                             ("D3", "auxiliary_response_slope", lambda r: r <= p["D3_slope_primary_rejection_at_most"]),
                             ("D4", "auxiliary_burden_shift", lambda r: r >= p["D4_burden_1_0_primary_power_at_least"]),
                             ("D5", "auxiliary_burden_moderate", lambda r: r >= p["D5_burden_0_5_primary_power_at_least"]),
                             ("D6", "auxiliary_burden_small", lambda r: r < p["D6_burden_0_25_primary_power_below"])):
        value = rate(world)
        out[key] = None if value is None else bool(test(value))
    corrections = worlds.get("auxiliary_burden_shift", {}).get("arm_corrections")
    out["D7"] = (None if not corrections else
                 all(abs(corrections[a]["mean_error"]) <= p["D7_burden_1_0_arm_correction_mean_error_within"]
                     for a in rc.HIGH_BURDEN_ARMS))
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
            records.append({"key": key, **saved})
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run, key, config): key for key in pending}
        for future in as_completed(futures):
            key = futures[future]
            record = future.result()
            store.save(key, record)
            records.append({"key": key, **record})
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
    json.dump({"predictions": summary["predictions"]}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
