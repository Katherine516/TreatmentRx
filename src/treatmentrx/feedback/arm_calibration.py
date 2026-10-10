"""Arm-aware target calibration and a diagnostic gate, judged on contrast coverage.

`TRANSPORT_CALIBRATION_RESULTS_20261010.md` showed that a source differing on
two arms ruins between-arm contrast coverage while pooled probability error
looks fine. This study tests two responses to that, on the quantity that
matters, stage-1 retained-benefit contrasts:

* **repair:** `aux_cal_arm`, the slope calibration plus one shrunken correction
  per non-reference arm, estimated on the target (arm penalty 2);
* **gate:** use the slope-calibrated source only if
  `stage_retention.arm_transport_test` passes at alpha 0.05, otherwise the
  target-only model. The gate is re-run inside every bootstrap draw, so its
  selection is part of the estimator whose intervals are scored, not a step
  taken outside it.

Worlds share the baseline target, so the frozen policy, panel and references
are those of `stage_inference.py`, via `transport_calibration`. The interval rule
is B=40 with t(39). Research only; nothing is promoted.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import copy
import json
import math
import random
import sys

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.integrated_continuation import shared_raw_q
from treatmentrx.estimation.stage_retention import TargetCalibratedRetentionModel, arm_transport_test
from treatmentrx.feedback import integrated_continuation_study as continuation
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import transport_calibration as tc
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.terminal_inference import _mean_se, _quantile, _sd
from treatmentrx.feedback.transport_diagnostic import PROTECTED_BLOCKS as _EARLIER, BLOCKS as _DIAGNOSTIC
from treatmentrx.simulation import retention_worlds

VERSION = "arm-calibration-v1"
WORLDS = ("baseline", "auxiliary_response_slope", "auxiliary_burden_small",
          "auxiliary_burden_moderate", "auxiliary_burden_shift")
BLOCKS = {w: 204890091+20000*i for i, w in enumerate(WORLDS)}
PROTECTED_BLOCKS = _EARLIER+tuple(_DIAGNOSTIC.values())
INTEGRATED = ("target_only", "aux_cal_slope", "aux_cal_arm")
CANDIDATES = INTEGRATED+("gated",)


def protocol(datasets=40, bootstrap_replicates=40, cohort_size=800, source_size=3200, arm_penalty=2.,
             gate_alpha=.05, integration_nodes=64, blocks=None, worlds=WORLDS):
    blocks = dict(BLOCKS if blocks is None else blocks)
    for key, value in (("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("cohort_size", cohort_size), ("source_size", source_size),
                       ("integration_nodes", integration_nodes)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if (not worlds or any(w not in WORLDS or w not in blocks for w in worlds) or 10*datasets > 19990
            or not 0 < gate_alpha < 1 or not math.isfinite(arm_penalty) or arm_penalty <= 0):
        raise ValueError("Declared worlds, a valid gate level and a positive arm penalty required")
    chosen = [blocks[w] for w in worlds]
    if any(abs(a-b) < 20000 for i, a in enumerate(chosen) for b in chosen[i+1:]):
        raise ValueError("World blocks must not overlap one another")
    for block in chosen:
        if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
            raise ValueError("Arm-calibration block overlaps consumed or reserved data")
    base = tc.protocol(datasets=datasets, bootstrap_replicates=bootstrap_replicates, cohort_size=cohort_size,
                       source_size=source_size, integration_nodes=integration_nodes)
    return {**{k: base[k] for k in ("reference_protocol", "integration_nodes", "retention_probability_floor",
                                   "observation_window_id", "retention_stage_response_penalty",
                                   "calibration_slope_penalty", "alpha_per_pair", "normal_critical",
                                   "t_critical", "source_seed_offset", "stage")},
            "version": VERSION, "scope": "arm_aware_calibration_and_gate_contrast_coverage_no_selection",
            "clinical_release": False, "confirmatory": False, "worlds": list(worlds),
            "blocks": {w: blocks[w] for w in worlds}, "datasets": datasets,
            "bootstrap_replicates": bootstrap_replicates, "cohort_size": cohort_size, "source_size": source_size,
            "candidates": list(CANDIDATES), "arm_penalty": arm_penalty, "gate_alpha": gate_alpha,
            "gate_test": "arm_transport_test(slope calibration, 5 df, source uncertainty carried)",
            "gate_in_every_bootstrap_draw": True,
            "resampling": "target_and_source_patients_resampled_independently",
            "true_burden_shift": {w: retention_worlds.SOURCE_BURDEN_SHIFTS.get(w, 0.) for w in worlds},
            "predictions": {
                "A1_arm_family_coverage_at_least_every_world": .92,
                "A2_arm_value_rmse_at_most_target_only_every_world": True,
                "A3_arm_over_slope_value_rmse_at_most_in_baseline_and_slope": 1.10,
                "A4_gated_coverage_at_least_at_burden_1_0": .92,
                "A5_gated_coverage_below_in_at_least_one_small_or_moderate_world": .92,
                "A6_target_only_coverage_at_least_every_world": .94}}


def fit(cohort, source, policy, config):
    """The transport study's candidates, plus arm-aware calibration and the gate decision."""
    models, failures = tc.fit(cohort, source, policy, dict(config, methods=list(tc.METHODS)))
    out = {}
    if "integrated_retained_full" in models:
        out["target_only"] = models["integrated_retained_full"]
    slope = models.get("integrated_retained_aux_calibrated_slope")
    if slope is not None:
        out["aux_cal_slope"] = slope
        try:
            retention = TargetCalibratedRetentionModel(slope.retention.source, cohort, config["observation_window_id"],
                                                       probability_floor=config["retention_probability_floor"],
                                                       terms="arm", slope_penalty=config["calibration_slope_penalty"],
                                                       arm_penalty=config["arm_penalty"])
            model = copy(slope)
            model._cache, model.retention = {}, retention
            out["aux_cal_arm"] = model
        except (ValueError, ArithmeticError):
            pass
    gate = None
    if slope is not None:
        try:
            gate = arm_transport_test(slope.retention, cohort)
        except (ValueError, ArithmeticError):
            gate = None
    # A gate that cannot be computed falls back to the target-only model: an
    # unverifiable source is not used.
    passed = gate is not None and gate["p_value"] >= config["gate_alpha"]
    gate_record = {"computed": gate is not None, "passed": passed,
                   "p_value": None if gate is None else gate["p_value"],
                   "statistic": None if gate is None else gate["statistic"],
                   "chosen": "aux_cal_slope" if passed else "target_only"}
    return out, gate_record, failures


def points(models, gate, profiles):
    """Contrasts for each integrated candidate from one shared pass; gated copies its choice."""
    present = [c for c in INTEGRATED if c in models]
    out = {c: None for c in CANDIDATES}
    if present:
        try:
            ordered = [models[c] for c in present]
            values = {c: [] for c in present}
            for _, stage, features in profiles:
                q = {arm: shared_raw_q(ordered, features, arm, stage) for arm in TREATMENT_ARMS}
                for i, c in enumerate(present):
                    values[c] += [(q[a][i]-q[b][i])/(3-stage) for a, b in continuation.PAIRS]
            if any(not math.isfinite(v) for vs in values.values() for v in vs):
                raise ValueError("Candidate returned non-finite contrasts")
            out.update(values)
        except (ValueError, ArithmeticError):
            for c in present:
                try:
                    out[c] = continuation._predictions(models[c], profiles)
                except (ValueError, ArithmeticError):
                    out[c] = None
    out["gated"] = out[gate["chosen"]]
    return out


def dataset_worker(world, index, config):
    seed = config["blocks"][world]+10*index
    reference = tc._reference_config(config)
    policy, profiles = si._policy(reference), tc.panel(config)
    cohort = retention_worlds.cohort(config["cohort_size"], seed+1, world)
    source = retention_worlds.cohort(config["source_size"], seed+config["source_seed_offset"], world, auxiliary=True)
    models, gate, failures = fit(cohort, source, policy, config)
    point = points(models, gate, profiles)
    rng = random.Random(qr.substream_seed(seed, "arm-calibration-target-bootstrap"))
    source_rng = random.Random(qr.substream_seed(seed, "arm-calibration-source-bootstrap"))
    draws, gates = {c: [] for c in CANDIDATES}, []
    for _ in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        source_sample = [source[source_rng.randrange(len(source))] for _ in source]
        try:
            fitted, draw_gate, _ = fit(sample, source_sample, policy, config)
            values = points(fitted, draw_gate, profiles)
        except (ValueError, ArithmeticError):
            draw_gate, values = None, {c: None for c in CANDIDATES}
        gates.append(None if draw_gate is None else draw_gate["passed"])
        for c in CANDIDATES:
            draws[c].append(values[c])
    sds = {c: ([_sd([d[k] for d in draws[c]]) for k in range(len(point[c]))]
               if point[c] is not None and all(d is not None for d in draws[c]) else None) for c in CANDIDATES}
    arm_fit = models.get("aux_cal_arm")
    return {"world": world, "index": index, "seed": seed, "target_seed": seed+1,
            "source_seed": seed+config["source_seed_offset"], "point": point, "bootstrap_sd": sds,
            "bootstrap_failures": {c: sum(d is None for d in draws[c]) for c in CANDIDATES},
            "gate": gate, "bootstrap_gate_pass_share": (sum(g for g in gates if g is not None)/len(gates)),
            "upstream_fit_failures": failures,
            "arm_corrections": None if arm_fit is None else arm_fit.retention.diagnostics["arm_corrections"]}


def keys(config):
    patients = sorted({p for p, _, _ in tc.panel(config)})
    return ([("reference", "-", p) for p in patients]
            + [("dataset", w, i) for w in config["worlds"] for i in range(config["datasets"])])


def _run(key, config):
    kind, world, index = key
    try:
        result = tc.reference_worker(index, config) if kind == "reference" else dataset_worker(world, index, config)
        return {"result": result, "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def summarise_world(world, records, config, truth):
    results = {r["result"]["index"]: r["result"] for r in records
               if r["kind"] == "dataset" and r["world"] == world and r["result"]}
    pairs, profiles = len(continuation.PAIRS), len(truth)//len(continuation.PAIRS)
    out = {}
    for c in CANDIDATES:
        errors, widths, coverage, signed = [], [], [], []
        for index in range(config["datasets"]):
            result = results.get(index)
            point = None if result is None else result["point"][c]
            sds = None if result is None else result["bootstrap_sd"][c]
            hits = 0
            if point is not None:
                e = [p-t for p, t in zip(point, truth)]
                errors += e
                signed.append(sum(e)/len(e))
                if sds is not None:
                    widths += [config["t_critical"]*s for s in sds]
                    hits = sum(all(abs(e[k]) <= config["t_critical"]*sds[k] for k in range(g*pairs, (g+1)*pairs))
                               for g in range(profiles))
            coverage.append(hits/profiles)
        mean, mcse = _mean_se(coverage)
        out[c] = {"datasets_with_point": sum(1 for r in results.values() if r["point"][c] is not None),
                  "intervals_available": sum(1 for r in results.values() if r["bootstrap_sd"][c] is not None),
                  "value_rmse": math.sqrt(sum(v*v for v in errors)/len(errors)) if errors else None,
                  "mean_signed_error": sum(errors)/len(errors) if errors else None,
                  "dataset_signed_error_mcse": _mean_se(signed)[1] if len(signed) > 1 else None,
                  "family_coverage_t": {"mean": mean, "dataset_mcse": mcse},
                  "median_halfwidth_t": _quantile(widths, .5) if widths else None}
    gates = [r["gate"] for r in results.values()]
    passed = [i for i, r in results.items() if r["gate"]["passed"]]
    by_gate = {}
    for label, chosen in (("passed", passed), ("failed", [i for i in results if i not in passed])):
        rates = []
        for i in chosen:
            r = results[i]
            if r["point"]["aux_cal_slope"] is None or r["bootstrap_sd"]["aux_cal_slope"] is None:
                rates.append(0.)
                continue
            e = [p-t for p, t in zip(r["point"]["aux_cal_slope"], truth)]
            s = r["bootstrap_sd"]["aux_cal_slope"]
            rates.append(sum(all(abs(e[k]) <= config["t_critical"]*s[k] for k in range(g*pairs, (g+1)*pairs))
                             for g in range(profiles))/profiles)
        by_gate[label] = {"datasets": len(chosen), "aux_cal_slope_coverage": sum(rates)/len(rates) if rates else None}
    shift = config["true_burden_shift"][world]
    corrections = [r["arm_corrections"] for r in results.values() if r["arm_corrections"]]
    return {"datasets_requested": config["datasets"], "datasets_completed": len(results), "candidates": out,
            "gate": {"computed": sum(g["computed"] for g in gates), "pass_rate": len(passed)/config["datasets"],
                     "mean_bootstrap_pass_share": (sum(r["bootstrap_gate_pass_share"] for r in results.values())
                                                   / len(results)) if results else None,
                     "slope_candidate_coverage_by_gate": by_gate},
            "arm_correction_mean": ({a: sum(c[a] for c in corrections)/len(corrections) for a in corrections[0]}
                                    if corrections else None), "true_burden_shift": shift}


def _holds(test, *values):
    return None if any(v is None for v in values) else bool(test(*values))


def predictions(worlds, config):
    p = config["predictions"]

    def cov(world, c):
        return worlds[world]["candidates"][c]["family_coverage_t"]["mean"] if world in worlds else None

    def rmse(world, c):
        return worlds[world]["candidates"][c]["value_rmse"] if world in worlds else None
    out = {"A1": _holds(lambda *v: all(x >= p["A1_arm_family_coverage_at_least_every_world"] for x in v),
                        *[cov(w, "aux_cal_arm") for w in worlds]),
           "A2": _holds(lambda *v: all(a <= b for a, b in zip(v[::2], v[1::2])),
                        *[x for w in worlds for x in (rmse(w, "aux_cal_arm"), rmse(w, "target_only"))]),
           "A3": _holds(lambda a, b, c, d: a/b <= p["A3_arm_over_slope_value_rmse_at_most_in_baseline_and_slope"]
                        and c/d <= p["A3_arm_over_slope_value_rmse_at_most_in_baseline_and_slope"],
                        rmse("baseline", "aux_cal_arm"), rmse("baseline", "aux_cal_slope"),
                        rmse("auxiliary_response_slope", "aux_cal_arm"), rmse("auxiliary_response_slope", "aux_cal_slope")),
           "A4": _holds(lambda v: v >= p["A4_gated_coverage_at_least_at_burden_1_0"], cov("auxiliary_burden_shift", "gated")),
           "A5": _holds(lambda a, b: min(a, b) < p["A5_gated_coverage_below_in_at_least_one_small_or_moderate_world"],
                        cov("auxiliary_burden_small", "gated"), cov("auxiliary_burden_moderate", "gated")),
           "A6": _holds(lambda *v: all(x >= p["A6_target_only_coverage_at_least_every_world"] for x in v),
                        *[cov(w, "target_only") for w in worlds])}
    return out


def summarise(records, config):
    references = {r["result"]["patient"]: r["result"]["references"] for r in records
                  if r["kind"] == "reference" and r["result"]}
    patients = sorted({p for p, _, _ in tc.panel(config)})
    out = {"protocol": config, "clinical_release": False, "confirmatory": False, "selected_model": None,
           "worker_failures": [r["failure"] for r in records if r["failure"]]}
    if set(references) != set(patients):
        out["error"] = "reference workers incomplete; no value error can be scored"
        return out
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
