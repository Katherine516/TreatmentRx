"""Terminal-stage sizing in per-arm support, not entry N.

`terminal_inference.py` found nominal terminal coverage at N=800 and a shortfall
at N=400 that more bootstrap draws do not remove: the bootstrap SE itself varies
across datasets. Its minimum stage-2 arm support was 45 against 19. Entry N is a
poor sizing unit because dropout and confounded assignment thin some arms much
faster than others, and a real cohort will thin differently from this one. This
study measures coverage across five entry sizes and relates it to the support
quantity a protocol can actually check, `continuation_support.arm_support_by_stage`.

It reuses the terminal study's estimator, exact references and 60-profile panel
(seed 204330081) so the two are directly comparable. The interval rule is the
one now recommended for future studies: B=200 with a t(199) critical value.
Research only; nothing is promoted.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import math
import random
import sys

from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha, student_t_critical_value
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import terminal_inference as ti
from treatmentrx.feedback.continuation_support import arm_support_by_stage
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.simulation import retention_worlds

VERSION = "terminal-support-sizing-v1"
SIZES = (400, 600, 800, 1200, 1600)
BLOCKS = {400: 204610091, 600: 204630091, 800: 204650091, 1200: 204670091, 1600: 204690091}
PROTECTED_BLOCKS = ti.PROTECTED_BLOCKS+(204310091, 204410091, 204510091)
ORACLE_OFFSET = 5000
# Bins on a dataset's smallest stage-2 arm support (distinct patients).
SUPPORT_BINS = ((0, 30), (30, 45), (45, 60), (60, 90), (90, 10**9))
INTERVALS = ("bootstrap_200_t", "bootstrap_200_normal", "oracle_sd_normal")
# A bin with fewer datasets is reported but cannot drive a prediction or the statement.
MIN_BIN_DATASETS = 10


def protocol(sizes=SIZES, datasets=150, bootstrap_replicates=200, oracle_datasets=600, oracle_chunk=50,
             blocks=None, panel_patients=60):
    blocks = dict(BLOCKS if blocks is None else blocks)
    for key, value in (("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("oracle_datasets", oracle_datasets), ("oracle_chunk", oracle_chunk),
                       ("panel_patients", panel_patients)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if not sizes or any(type(n) is not int or n < 100 or n not in blocks for n in sizes):
        raise ValueError("Every size needs a declared seed block")
    if 10*datasets > ORACLE_OFFSET or ORACLE_OFFSET+10*oracle_datasets > 19999:
        raise ValueError("Requested datasets exceed the block's reserved seed layout")
    chosen = [blocks[n] for n in sizes]
    if any(abs(a-b) < 20000 for i, a in enumerate(chosen) for b in chosen[i+1:]):
        raise ValueError("Size blocks must not overlap one another")
    for block in chosen:
        if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
            raise ValueError("Sizing block overlaps consumed or reserved data")
    alpha = simultaneous_alpha(6)
    return {"version": VERSION, "scope": "terminal_support_sizing_no_selection", "clinical_release": False,
            "confirmatory": False, "world": "retention_worlds_baseline_default_transition",
            "estimator": "integrated_continuation.reward_regression_terminal_stage",
            "sizes": list(sizes), "blocks": {str(n): blocks[n] for n in sizes},
            # The terminal study's panel, reused on purpose for comparability.
            "panel_seed": ti.PANEL_SEED, "panel_patients": panel_patients,
            "datasets": datasets, "bootstrap_replicates": bootstrap_replicates,
            "oracle_datasets": oracle_datasets, "oracle_chunk": oracle_chunk, "oracle_offset": ORACLE_OFFSET,
            "bounded_solver": "newton", "resampling": "simple_patient_bootstrap",
            "alpha_per_pair": alpha, "normal_critical": normal_critical_value(alpha),
            "t_critical": student_t_critical_value(alpha, bootstrap_replicates-1),
            "intervals": list(INTERVALS), "support_bins": [list(b) for b in SUPPORT_BINS],
            "minimum_datasets_per_scored_bin": MIN_BIN_DATASETS,
            "bootstrap_failure_rule": "any_failed_draw_makes_the_bootstrap_interval_unavailable",
            "predictions": {
                "S1_t_coverage_at_least_0_94_for_sizes_at_or_above": 800,
                "S1_t_coverage_below_0_94_at_size": 400,
                "S2_lowest_bin_t_coverage_below": .93,
                "S2_bins_from_support_60_t_coverage_at_least": .94,
                "S3_pair_miss_ratio_to_nominal_support_under_30_at_least": 2.0,
                "S3_pair_miss_ratio_to_nominal_support_60_plus_at_most": 1.5}}


def bootstrap_worker(size, index, config):
    seed = config["blocks"][str(size)]+10*index
    profiles = ti.panel(config)
    cohort = retention_worlds.cohort(size, seed+1, "baseline")
    model, _, _ = ti.terminal_fit(cohort, config["bounded_solver"])
    point = ti.contrasts(model, profiles)
    rng = random.Random(qr.substream_seed(seed, "support-sizing-bootstrap"))
    draws, failures = [], []
    for replicate in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            draws.append(ti.contrasts(ti.terminal_fit(sample, config["bounded_solver"])[0], profiles))
        except (ValueError, ArithmeticError) as exc:
            failures.append({"replicate": replicate, "type": type(exc).__name__, "error": str(exc)})
    sd = [ti._sd([d[k] for d in draws]) for k in range(len(point))] if not failures else None
    return {"size": size, "index": index, "seed": seed, "estimation_seed": seed+1, "point": point,
            "bootstrap_sd": sd, "bootstrap_failures": failures,
            "stage2_support": arm_support_by_stage(cohort)["2"]}


def oracle_worker(size, chunk, config):
    profiles = ti.panel(config)
    fits = []
    start = chunk*config["oracle_chunk"]
    for k in range(start, min(start+config["oracle_chunk"], config["oracle_datasets"])):
        seed = config["blocks"][str(size)]+config["oracle_offset"]+10*k+1
        try:
            point = ti.contrasts(ti.terminal_fit(retention_worlds.cohort(size, seed, "baseline"),
                                                 config["bounded_solver"])[0], profiles)
        except (ValueError, ArithmeticError):
            point = None
        fits.append({"dataset": k, "seed": seed, "point": point})
    return {"size": size, "chunk": chunk, "fits": fits}


def keys(config):
    chunks = -(-config["oracle_datasets"]//config["oracle_chunk"])
    return ([("oracle", n, c) for n in config["sizes"] for c in range(chunks)]
            + [("bootstrap", n, i) for n in config["sizes"] for i in range(config["datasets"])])


def _run(key, config):
    kind, size, index = key
    try:
        result = (bootstrap_worker if kind == "bootstrap" else oracle_worker)(size, index, config)
        return {"result": result, "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def _bin(value):
    for low, high in SUPPORT_BINS:
        if low <= value < high:
            return f"{low}-{high-1}" if high < 10**9 else f"{low}+"
    raise ValueError("Support outside every bin")


def summarise(records, config):
    """Coverage by entry size, by dataset support bin, and pair misses by arm support.

    A failed dataset has no measured support, so it is counted in its size's
    denominator but cannot be placed in a support bin; the count is reported.
    """
    profiles = ti.panel(config)
    truth = ti.references(profiles)
    width, pairs, z, t = len(truth), len(ti.PAIRS), config["normal_critical"], config["t_critical"]
    sizes, dataset_rows, pair_rows = {}, [], []
    for n in config["sizes"]:
        oracle = [f["point"] for r in records if r["kind"] == "oracle" and r["size"] == n and r["result"]
                  for f in r["result"]["fits"] if f["point"] is not None]
        oracle_sd = [ti._sd([o[k] for o in oracle]) for k in range(width)] if len(oracle) > 1 else None
        results = {r["result"]["index"]: r["result"] for r in records
                   if r["kind"] == "bootstrap" and r["size"] == n and r["result"]}
        rates = {rule: [] for rule in INTERVALS}
        for index in range(config["datasets"]):
            result = results.get(index)
            row = {"size": n, "index": index, "minimum_support": None}
            if result is not None:
                row["minimum_support"] = result["stage2_support"]["minimum"]
            for rule in INTERVALS:
                if rule == "oracle_sd_normal":
                    se, critical = oracle_sd, z
                else:
                    se, critical = (None if result is None else result["bootstrap_sd"]), (t if rule.endswith("_t") else z)
                hits = 0
                for p in range(len(profiles)):
                    hits += (result is not None and se is not None
                             and all(abs(result["point"][k]-truth[k]) <= critical*se[k]
                                     for k in range(p*pairs, (p+1)*pairs)))
                rates[rule].append(hits/len(profiles))
                row[rule] = hits/len(profiles)
            dataset_rows.append(row)
            if result is not None and result["bootstrap_sd"] is not None:
                support = result["stage2_support"]["by_arm"]
                for k in range(width):
                    a, b = ti.PAIRS[k % pairs]
                    pair_rows.append((min(support[a], support[b]),
                                      abs(result["point"][k]-truth[k]) > t*result["bootstrap_sd"][k]))
        support_values = [r["stage2_support"]["minimum"] for r in results.values()]
        sizes[str(n)] = {
            "datasets_requested": config["datasets"], "datasets_completed": len(results),
            "bootstrap_intervals_available": sum(r["bootstrap_sd"] is not None for r in results.values()),
            "oracle_fits_completed": len(oracle),
            "coverage": {rule: dict(zip(("family_coverage", "dataset_mcse"), ti._mean_se(rates[rule])))
                         for rule in INTERVALS},
            "minimum_stage2_arm_support": ({"median": ti._quantile(support_values, .5), "min": min(support_values),
                                            "max": max(support_values)} if support_values else None),
            "se_ratio_to_oracle_sd_median": (ti._quantile(sorted(
                sum(r["bootstrap_sd"][k] for r in results.values() if r["bootstrap_sd"])
                / max(1, sum(1 for r in results.values() if r["bootstrap_sd"])) / oracle_sd[k]
                for k in range(width)), .5) if oracle_sd and results else None)}
    bins = {}
    for low, high in SUPPORT_BINS:
        label = _bin(low)
        rows = [r for r in dataset_rows if r["minimum_support"] is not None and low <= r["minimum_support"] < high]
        misses = [m for s, m in pair_rows if low <= s < high]
        bins[label] = {"datasets": len(rows),
                       "sizes": sorted({r["size"] for r in rows}),
                       **({f"{rule}_family_coverage": dict(zip(("mean", "dataset_mcse"),
                            ti._mean_se([r[rule] for r in rows]) if len(rows) > 1 else (rows[0][rule], None)))
                           for rule in INTERVALS} if rows else {}),
                       "pairs_by_smaller_arm_support": len(misses),
                       "pair_miss_rate_t": sum(misses)/len(misses) if misses else None,
                       "pair_miss_ratio_to_nominal": (sum(misses)/len(misses)/config["alpha_per_pair"]) if misses else None}
    summary = {"protocol": config, "clinical_release": False, "confirmatory": False,
               "worker_failures": [r["failure"] for r in records if r["failure"]],
               "datasets_without_support_bin": sum(r["minimum_support"] is None for r in dataset_rows),
               "sizes": sizes, "support_bins": bins}
    summary["predictions"] = predictions(summary, config)
    summary["sizing_statement"] = sizing_statement(bins)
    return summary


def predictions(summary, config):
    p = config["predictions"]
    cov = {int(n): s["coverage"]["bootstrap_200_t"]["family_coverage"] for n, s in summary["sizes"].items()}
    scored = {label: b for label, b in summary["support_bins"].items() if b["datasets"] >= MIN_BIN_DATASETS}
    lowest = next(iter(scored.values()), None)
    upper = [b for label, b in scored.items() if int(label.split("-")[0].rstrip("+")) >= 60]
    low_pairs = summary["support_bins"][_bin(0)]["pair_miss_ratio_to_nominal"]
    high_ratios = [b["pair_miss_ratio_to_nominal"] for label, b in summary["support_bins"].items()
                   if int(label.split("-")[0].rstrip("+")) >= 60 and b["pair_miss_ratio_to_nominal"] is not None]
    threshold = p["S1_t_coverage_at_least_0_94_for_sizes_at_or_above"]
    return {
        "S1": (all(c >= .94 for n, c in cov.items() if n >= threshold)
               and cov.get(p["S1_t_coverage_below_0_94_at_size"], 1.) < .94),
        "S2": (lowest is not None and lowest["bootstrap_200_t_family_coverage"]["mean"] < p["S2_lowest_bin_t_coverage_below"]
               and bool(upper) and all(b["bootstrap_200_t_family_coverage"]["mean"] >= p["S2_bins_from_support_60_t_coverage_at_least"]
                                       for b in upper)),
        "S3": (low_pairs is not None and low_pairs >= p["S3_pair_miss_ratio_to_nominal_support_under_30_at_least"]
               and bool(high_ratios) and all(r <= p["S3_pair_miss_ratio_to_nominal_support_60_plus_at_most"] for r in high_ratios)),
        "S2_lowest_scored_bin_label": next(iter(scored), None)}


def sizing_statement(bins):
    """Lowest bin edge from which every populated higher bin reaches 94% with t(199)."""
    labels = [label for label, b in bins.items() if b["datasets"] >= MIN_BIN_DATASETS]
    for i, label in enumerate(labels):
        if all(bins[l]["bootstrap_200_t_family_coverage"]["mean"] >= .94 for l in labels[i:]):
            return {"minimum_stage2_arm_support": int(label.split("-")[0].rstrip("+")),
                    "rule": f"lowest bin edge from which every bin with >= {MIN_BIN_DATASETS} datasets has t(199) family coverage >= 94%",
                    "caveat": "synthetic baseline world, terminal stage only; not a clinical sample-size rule"}
    return {"minimum_stage2_arm_support": None, "rule": "no bin edge met the criterion"}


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
    json.dump({k: summary[k] for k in ("predictions", "sizing_statement", "support_bins")}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
