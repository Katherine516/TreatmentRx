"""Terminal-stage interval diagnosis: why do correctly specified contrasts undercover?

At the last decision the integrated model's contrast is one weighted bounded
(censored-normal) regression, and on this generator that regression is
correctly specified: the latent mean is linear in `treatment_free_basis` plus
each arm's `blip_basis` block, and the outcome is a clamped normal. Its 15-pair
family coverage has nevertheless sat at 83-93% across the prior development
screens, with B=40 or 80 bootstrap draws and 8-20 datasets. Nothing upstream
can be qualified while the simplest stage fails, so this study asks only why.

It separates four candidate causes on the same datasets:

* estimator bias or non-normal tails -> intervals built from the *oracle* SD
  (the spread over 1,000 independent point fits) still undercover;
* bootstrap SE miscalibration -> B=400 SEs differ from the oracle SD;
* bootstrap Monte Carlo noise -> B=40/80 cover less than B=400 on the same
  draws (prefixes), and a t(B-1) critical value recovers the gap;
* estimated observation weights -> the fixed-weight sandwich differs from
  the bootstrap, which refits them.

References are exact (`qualified_reference.terminal_value`); there is no
continuation, retention multiplier or frozen policy at this stage, so none is
fitted. Research only: nothing here reaches serving, and no interval rule is
selected from these outcomes.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations
import json
import math
import random
import sys

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.bounded_continuation import (action_row, bounded_mean_gradient,
                                                         bounded_sandwich_covariance)
from treatmentrx.estimation.censoring import CensoringModel
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha, student_t_critical_value
from treatmentrx.estimation.integrated_continuation import reward_regression
from treatmentrx.estimation import linalg
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.simulation import ra_cohort as rc, retention_worlds

VERSION = "terminal-inference-v1"
TERMINAL_STAGE = 2
PAIRS = tuple(combinations(sorted(TREATMENT_ARMS), 2))
# One fresh 20,000-seed block per cohort size. Bootstrap datasets use offsets
# below 5,000, oracle point fits 5,000-19,989, the shared panel 19,990.
BLOCKS = {800: 204310091, 400: 204410091}
PANEL_SEED = BLOCKS[800]+19990
ORACLE_OFFSET = 5000
ORACLE_CHUNK = 50
# Every block a previous study consumed or reserved, including the untouched
# confirmation block 203010081. Each reserves 20,000 seeds.
PROTECTED_BLOCKS = (202710071, 202810081, 202910081, 202920081, 202930081, 202940081,
                    202950081, 202960081, 203010081, 203110081, 203210081, 203310081,
                    *(203410081+100000*i for i in range(6)), 204010091, 204110091, 204210091)
INTERVALS = ("bootstrap_40_normal", "bootstrap_80_normal", "bootstrap_400_normal",
             "bootstrap_40_t", "bootstrap_80_t", "sandwich_normal", "oracle_sd_normal")


def protocol(sizes=(800, 400), datasets=200, bootstrap_replicates=400, oracle_datasets=1000,
             panel_patients=60, prefixes=(40, 80, 400), solver="newton", blocks=None):
    blocks = dict(BLOCKS if blocks is None else blocks)
    for key, value in (("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("oracle_datasets", oracle_datasets), ("panel_patients", panel_patients)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if (not sizes or any(type(n) is not int or n < 100 or n not in blocks for n in sizes)
            or list(prefixes) != sorted(set(prefixes)) or prefixes[-1] != bootstrap_replicates
            or prefixes[0] < 2 or solver not in ("newton", "em")):
        raise ValueError("Declared sizes, ascending prefixes ending at B, and a known solver required")
    if 10*datasets > ORACLE_OFFSET or ORACLE_OFFSET+10*oracle_datasets > 19990:
        raise ValueError("Requested datasets exceed the block's reserved seed layout")
    for n in sizes:
        if any(blocks[n] <= old+19999 and blocks[n]+19999 >= old for old in PROTECTED_BLOCKS):
            raise ValueError("Terminal diagnosis block overlaps consumed or reserved data")
    alpha = simultaneous_alpha(len(TREATMENT_ARMS))
    return {"version": VERSION, "scope": "terminal_stage_interval_diagnosis_no_selection",
            "clinical_release": False, "confirmatory": False,
            "world": "retention_worlds_baseline_default_transition",
            "estimator": "integrated_continuation.reward_regression_terminal_stage",
            "observation_weights": "CensoringModel_refitted_per_resample",
            "sizes": list(sizes), "blocks": {str(n): blocks[n] for n in sizes},
            "panel_seed": PANEL_SEED, "panel_patients": panel_patients,
            "datasets": datasets, "bootstrap_replicates": bootstrap_replicates,
            "bootstrap_prefixes": list(prefixes), "oracle_datasets": oracle_datasets,
            "oracle_offset": ORACLE_OFFSET, "oracle_chunk": ORACLE_CHUNK,
            "bounded_solver": solver, "resampling": "simple_patient_bootstrap",
            "family": "15_unordered_pairs_bonferroni", "alpha_per_pair": alpha,
            "normal_critical": normal_critical_value(alpha),
            "t_critical": {str(b): student_t_critical_value(alpha, b-1) for b in prefixes},
            "intervals": list(INTERVALS),
            "bootstrap_failure_rule": "any_failed_draw_in_a_prefix_makes_that_interval_unavailable",
            "predictions": {
                "P1_oracle_family_coverage_at_least": .94,
                "P2_bootstrap_400_se_ratio_median_within": [.95, 1.05],
                "P2_bootstrap_400_minus_oracle_coverage_within": .02,
                "P3_bootstrap_400_minus_40_coverage_at_least": .01,
                "P4_bootstrap_40_t_minus_400_coverage_within": .01,
                "P5_sandwich_se_ratio_median_within": [.90, 1.05],
                "P5_sandwich_minus_oracle_coverage_within": .02}}


def panel(config):
    """Stage-2 states of uncensored assessment patients, shared by every size."""
    cohort = retention_worlds.cohort(config["panel_patients"], config["panel_seed"], "baseline", dropout=False)
    profiles = [dict(t.stages[TERMINAL_STAGE].features) for t in cohort]
    if len(profiles) != config["panel_patients"]:
        raise ValueError("Assessment panel did not reach the terminal stage")
    return profiles


def references(profiles):
    return [qr.terminal_value(f, a)-qr.terminal_value(f, b) for f in profiles for a, b in PAIRS]


def clamp_probability(features):
    """Largest probability, over arms, that the true latent outcome is clamped."""
    sd = rc._OUTCOME_NOISE_SD
    cdf = lambda z: .5*math.erfc(-z/math.sqrt(2))
    return max(cdf(-qr.latent_mean(features, a)/sd)+cdf((qr.latent_mean(features, a)-1)/sd)
               for a in TREATMENT_ARMS)


def terminal_fit(cohort, solver="newton"):
    censoring = CensoringModel(cohort)
    model, support, data = reward_regression(cohort, TERMINAL_STAGE, censoring, TREATMENT_ARMS, 5, solver)
    return model, support, data


def contrasts(model, profiles):
    values = [model.predict(action_row(f, a))-model.predict(action_row(f, b)) for f in profiles for a, b in PAIRS]
    if any(not math.isfinite(v) for v in values):
        raise ValueError("Terminal fit returned non-finite contrasts")
    return values


def sandwich_errors(model, data, profiles):
    covariance = bounded_sandwich_covariance(model, *data)
    errors = []
    for f in profiles:
        gradients = {a: bounded_mean_gradient(model, action_row(f, a)) for a in TREATMENT_ARMS}
        for a, b in PAIRS:
            g = [x-y for x, y in zip(gradients[a], gradients[b])]
            errors.append(math.sqrt(max(linalg.dot(g, [linalg.dot(row, g) for row in covariance]), 0.)))
    return errors


def _sd(values):
    mean = sum(values)/len(values)
    return math.sqrt(sum((v-mean)**2 for v in values)/(len(values)-1))


def bootstrap_worker(size, index, config):
    """Point fit, sandwich and B refits for one independent estimation cohort.

    Raw draws are summarised in-worker (SD per nested prefix, and the full
    mean) because 400 x 900 values per dataset would not be a reviewable
    record; every draw is regenerable from the stored seeds.
    """
    seed = config["blocks"][str(size)]+10*index
    profiles = panel(config)
    cohort = retention_worlds.cohort(size, seed+1, "baseline")
    model, support, data = terminal_fit(cohort, config["bounded_solver"])
    point = contrasts(model, profiles)
    sandwich = sandwich_errors(model, data, profiles)
    rng = random.Random(qr.substream_seed(seed, "terminal-bootstrap"))
    draws, failures = [], []
    for replicate in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            draws.append(contrasts(terminal_fit(sample, config["bounded_solver"])[0], profiles))
        except (ValueError, ArithmeticError) as exc:
            draws.append(None)
            failures.append({"replicate": replicate, "type": type(exc).__name__, "error": str(exc)})
    prefixes = {}
    for b in config["bootstrap_prefixes"]:
        usable = all(d is not None for d in draws[:b])
        prefixes[str(b)] = ([_sd([d[k] for d in draws[:b]]) for k in range(len(point))] if usable else None)
    complete = [d for d in draws if d is not None]
    return {"size": size, "index": index, "seed": seed, "estimation_seed": seed+1,
            "point": point, "sandwich_se": sandwich, "bootstrap_sd": prefixes,
            "bootstrap_mean": [sum(d[k] for d in complete)/len(complete) for k in range(len(point))] if complete else None,
            "bootstrap_failures": failures, "support": support, "rows": len(data[1]),
            "endpoints": sum(y in (0, 1) for y in data[1]), "sd": model.sd,
            "weight_range": [min(data[2]), max(data[2])]}


def oracle_worker(size, chunk, config):
    """Point fits on independent cohorts: the estimator's actual sampling spread."""
    profiles = panel(config)
    fits = []
    start = chunk*config["oracle_chunk"]
    for k in range(start, min(start+config["oracle_chunk"], config["oracle_datasets"])):
        seed = config["blocks"][str(size)]+config["oracle_offset"]+10*k+1
        try:
            fits.append({"dataset": k, "seed": seed,
                         "point": contrasts(terminal_fit(retention_worlds.cohort(size, seed, "baseline"),
                                                         config["bounded_solver"])[0], profiles)})
        except (ValueError, ArithmeticError) as exc:
            fits.append({"dataset": k, "seed": seed, "point": None, "type": type(exc).__name__, "error": str(exc)})
    return {"size": size, "chunk": chunk, "fits": fits}


def _run(key, config):
    kind, size, index = key
    try:
        result = (bootstrap_worker if kind == "bootstrap" else oracle_worker)(size, index, config)
        return {"result": result, "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def keys(config):
    chunks = -(-config["oracle_datasets"]//config["oracle_chunk"])
    return ([("oracle", n, c) for n in config["sizes"] for c in range(chunks)]
            + [("bootstrap", n, i) for n in config["sizes"] for i in range(config["datasets"])])


def _quantile(values, q):
    ordered = sorted(values)
    position = q*(len(ordered)-1)
    low = int(math.floor(position))
    high = min(low+1, len(ordered)-1)
    return ordered[low]+(ordered[high]-ordered[low])*(position-low)


def _mean_se(values):
    mean = sum(values)/len(values)
    return mean, (_sd(values)/math.sqrt(len(values)) if len(values) > 1 else None)


def summarise_size(size, records, config, profiles, truth):
    """Every requested dataset stays in the denominator; failures do not cover."""
    width = len(truth)
    oracle = [f["point"] for r in records if r["kind"] == "oracle" and r["result"]
              for f in r["result"]["fits"] if f["point"] is not None]
    oracle_requested = config["oracle_datasets"]
    if len(oracle) < 2:
        return {"oracle_fits_completed": len(oracle), "oracle_fits_requested": oracle_requested,
                "error": "oracle spread unavailable"}
    oracle_mean = [sum(o[k] for o in oracle)/len(oracle) for k in range(width)]
    oracle_sd = [_sd([o[k] for o in oracle]) for k in range(width)]
    bias = [m-t for m, t in zip(oracle_mean, truth)]
    standardized_bias = [b/s for b, s in zip(bias, oracle_sd)]
    oracle_z = [(o[k]-truth[k])/oracle_sd[k] for o in oracle for k in range(width)]
    results = {r["result"]["index"]: r["result"] for r in records if r["kind"] == "bootstrap" and r["result"]}
    z, t = config["normal_critical"], config["t_critical"]

    def interval(result, method, k):
        if method == "oracle_sd_normal":
            return oracle_sd[k], z
        if method == "sandwich_normal":
            return result["sandwich_se"][k], z
        b, rule = method.split("_")[1:]
        sds = result["bootstrap_sd"][b]
        return (None if sds is None else sds[k]), (z if rule == "normal" else t[b])

    coverage, per_dataset, per_profile, ratios = {}, {}, {}, {}
    for method in INTERVALS:
        rates, profile_hits, pair_misses = [], [0]*len(profiles), 0
        se_sum = [0.]*width
        for index in range(config["datasets"]):
            result = results.get(index)
            hits = 0
            for p in range(len(profiles)):
                covered = result is not None
                for k in range(p*len(PAIRS), (p+1)*len(PAIRS)):
                    if not covered:
                        break
                    se, critical = interval(result, method, k)
                    if se is None:
                        covered = False
                    elif abs(result["point"][k]-truth[k]) > critical*se:
                        covered = False
                        pair_misses += 1
                hits += covered
                profile_hits[p] += covered
            rates.append(hits/len(profiles))
            if result is not None and interval(result, method, 0)[0] is not None:
                for k in range(width):
                    se_sum[k] += interval(result, method, k)[0]
        mean, mcse = _mean_se(rates)
        coverage[method] = {"family_coverage": mean, "dataset_mcse": mcse}
        per_dataset[method] = rates
        per_profile[method] = [h/config["datasets"] for h in profile_hits]
        available = sum(1 for r in results.values() if interval(r, method, 0)[0] is not None)
        if method != "oracle_sd_normal" and available:
            ratio = sorted(se_sum[k]/available/oracle_sd[k] for k in range(width))
            ratios[method] = {"median": _quantile(ratio, .5), "p10": _quantile(ratio, .1),
                              "p90": _quantile(ratio, .9), "intervals_available": available}
    paired = {}
    for a, b in (("bootstrap_400_normal", "bootstrap_40_normal"), ("bootstrap_400_normal", "bootstrap_80_normal"),
                 ("bootstrap_40_t", "bootstrap_400_normal"), ("bootstrap_80_t", "bootstrap_400_normal"),
                 ("bootstrap_400_normal", "oracle_sd_normal"), ("sandwich_normal", "oracle_sd_normal"),
                 ("sandwich_normal", "bootstrap_400_normal")):
        mean, mcse = _mean_se([x-y for x, y in zip(per_dataset[a], per_dataset[b])])
        paired[f"{a}_minus_{b}"] = {"difference": mean, "dataset_mcse": mcse}
    clamp = [clamp_probability(f) for f in profiles]
    profile_rows = [{"profile": p, "clamp_probability": clamp[p],
                     "max_abs_standardized_bias": max(abs(standardized_bias[k]) for k in range(p*len(PAIRS), (p+1)*len(PAIRS))),
                     **{f"coverage_{m}": per_profile[m][p] for m in ("oracle_sd_normal", "bootstrap_400_normal", "bootstrap_40_normal")}}
                    for p in range(len(profiles))]
    bins = {}
    for name, low, high in (("under_1pct", 0, .01), ("1_to_10pct", .01, .1), ("over_10pct", .1, 1.01)):
        rows = [r for r in profile_rows if low <= r["clamp_probability"] < high]
        bins[name] = {"profiles": len(rows), **({f"coverage_{m}": sum(r[f"coverage_{m}"] for r in rows)/len(rows)
                      for m in ("oracle_sd_normal", "bootstrap_400_normal", "bootstrap_40_normal")} if rows else {})}
    errors = [results[i]["point"][k]-truth[k] for i in results for k in range(width)]
    tails = sum(abs(v) > z for v in oracle_z)/len(oracle_z)
    moment2 = sum(v*v for v in oracle_z)/len(oracle_z)
    return {"datasets_requested": config["datasets"], "datasets_completed": len(results),
            "bootstrap_draw_failures": sum(len(r["bootstrap_failures"]) for r in results.values()),
            "oracle_fits_requested": oracle_requested, "oracle_fits_completed": len(oracle),
            "coverage": coverage, "paired_differences": paired, "se_ratio_to_oracle_sd": ratios,
            "contrast_rmse": math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
            "oracle_sd": {"median": _quantile(oracle_sd, .5), "min": min(oracle_sd), "max": max(oracle_sd)},
            "bias": {"mean_abs": sum(abs(b) for b in bias)/width,
                     "max_abs_standardized": max(abs(s) for s in standardized_bias),
                     "share_abs_standardized_over_0_1": sum(abs(s) > .1 for s in standardized_bias)/width,
                     "share_abs_standardized_over_0_25": sum(abs(s) > .25 for s in standardized_bias)/width,
                     "monte_carlo_se_in_sd_units": 1/math.sqrt(len(oracle))},
            "oracle_standardized_error": {
                "values": len(oracle_z), "mean": sum(oracle_z)/len(oracle_z), "second_moment": moment2,
                "excess_kurtosis": sum(v**4 for v in oracle_z)/len(oracle_z)/moment2**2-3,
                "share_beyond_normal_critical": tails, "normal_expectation": config["alpha_per_pair"],
                "quantiles": {str(q): _quantile(oracle_z, q) for q in (.001, .005, .025, .5, .975, .995, .999)},
                "note": "in-sample: oracle SD and these errors share the same fits"},
            "clamp_bins": bins, "profiles": profile_rows,
            "support_minimum": min(min(r["support"].values()) for r in results.values()) if results else None,
            "endpoints_median": _quantile([r["endpoints"] for r in results.values()], .5) if results else None}


def predictions(sizes, config):
    p = config["predictions"]
    out = {}
    for size, s in sizes.items():
        if "coverage" not in s:
            out[size] = {"evaluable": False}
            continue
        c = {m: v["family_coverage"] for m, v in s["coverage"].items()}
        boot, sandwich = s["se_ratio_to_oracle_sd"].get("bootstrap_400_normal"), s["se_ratio_to_oracle_sd"].get("sandwich_normal")
        out[size] = {
            "P1": c["oracle_sd_normal"] >= p["P1_oracle_family_coverage_at_least"],
            "P2": (boot is not None and p["P2_bootstrap_400_se_ratio_median_within"][0] <= boot["median"]
                   <= p["P2_bootstrap_400_se_ratio_median_within"][1]
                   and abs(c["bootstrap_400_normal"]-c["oracle_sd_normal"]) <= p["P2_bootstrap_400_minus_oracle_coverage_within"]),
            "P3": c["bootstrap_400_normal"]-c["bootstrap_40_normal"] >= p["P3_bootstrap_400_minus_40_coverage_at_least"],
            "P4": abs(c["bootstrap_40_t"]-c["bootstrap_400_normal"]) <= p["P4_bootstrap_40_t_minus_400_coverage_within"],
            "P5": (sandwich is not None and p["P5_sandwich_se_ratio_median_within"][0] <= sandwich["median"]
                   <= p["P5_sandwich_se_ratio_median_within"][1]
                   and abs(c["sandwich_normal"]-c["oracle_sd_normal"]) <= p["P5_sandwich_minus_oracle_coverage_within"])}
    return out


def summarise(records, config):
    profiles = panel(config)
    truth = references(profiles)
    sizes = {str(n): summarise_size(n, [r for r in records if r["size"] == n], config, profiles, truth)
             for n in config["sizes"]}
    return {"protocol": config, "clinical_release": False, "confirmatory": False, "selected_interval_rule": None,
            "worker_failures": [r["failure"] for r in records if r["failure"]],
            "sizes": sizes, "predictions": predictions(sizes, config)}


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
            records.append({"kind": key[0], "size": key[1], **saved})
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run, key, config): key for key in pending}
        for future in as_completed(futures):
            key = futures[future]
            record = future.result()
            store.save(key, record)
            records.append({"kind": key[0], "size": key[1], **record})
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
    json.dump({"sizes": {n: {"coverage": s.get("coverage"), "se_ratio_to_oracle_sd": s.get("se_ratio_to_oracle_sd")}
                         for n, s in summary["sizes"].items()}, "predictions": summary["predictions"]},
              sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
