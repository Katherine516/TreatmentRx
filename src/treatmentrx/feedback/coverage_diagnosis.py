"""Why do the served RA intervals undercover? One cause at a time.

`pipeline_validation` measures that, on fresh fits, every arm-pair interval
holds the integrated complete-follow-up reference for only about 46% of
stage-1 patients and 86% of final-stage patients, against a nominal 95% for
the 15-pair family (`docs/OPEN_CLINICAL_DECISIONS.md` section 5). This module
changes one suspected cause per variant, refits the whole six-layer workflow in
isolated subprocesses, and scores the same intervals against the same three
references. It is a development diagnostic, not a release gate, and it never
changes a serving default.

**Predictions, written before the first run (2026-10-08).** Each names what
would refute it. They are recorded here so that the results cannot quietly
rewrite them; `docs/COVERAGE_DIAGNOSIS.md` reports each against its outcome.

P1  `bootstrap`: the stage-1 sandwich treats the pseudo-outcomes as fixed, so it
    is too narrow. Attaching the existing m-out-of-n bootstrap to Q-Pooled
    widens stage-1 intervals by a median factor of 1.1 to 1.5 and raises
    stage-1 all-pairs coverage against complete follow-up from about 46%, but
    not above 80%, because part of the miss is bias that width cannot repair.
    Refuted if the width ratio is below 1.05 or stage-1 coverage reaches 90%.
    The bootstrap also replaces Q-Pooled's final-stage interval, because a
    pooled blip is never treated as sandwich-exact (`_sandwich_is_exact`); the
    final-stage family averages it with dWOLS's sandwich, so its all-pairs
    coverage moves by under 5 points. (A first draft said the final stage
    would be untouched; reading `_sandwich_is_exact` before any run corrected
    it. No result had been seen.)

P2  `pooling_ridge_*`: partial pooling pulls stage-1 parameters toward the
    shared blip. Less pooling (ridge 0.1) moves the standardised stage-1 bias
    toward zero and raises coverage; more pooling (10, 100) does the opposite.
    The effect is modest, under 15 points of stage-1 all-pairs coverage
    between ridge 0.1 and the deployed 1.0, because the original sweep found
    the plateau flat over [0.5, 2]. Refuted if coverage does not move
    monotonically in the ridge.

P3  `true_censoring` and `no_dropout_training`: the linear-probability
    censoring model misweights response-driven dropout. Replacing its
    probabilities with the generator's raises stage-1 coverage against
    complete follow-up by at least 10 points, and training on a cohort with no
    dropout at all raises it at least as much. Refuted if `no_dropout_training`
    leaves stage-1 coverage within 5 points of baseline, which would mean
    dropout handling is not the cause.

P4  final stage (analysed within `baseline`): a linear model cannot represent
    the clamp at 0 and 1, so final-stage misses concentrate where the outcome
    is likely to be clamped. Single-pair coverage is at least 99% where both
    arms' clamp probability is under 1%, and below 95% where either exceeds
    10%. Refuted if coverage in the high-clamp bin is not lower.

P0  No single variant brings stage-1 all-pairs coverage to 95%.

**Seeds.** A fresh block (`DEFAULT_BASE_SEED`) that no earlier report
inspected, so explanations are not fitted to draws already examined. Every
variant uses the same training and assessment seeds, so the comparisons are
paired: the same fits, patients and references, differing only in the
variant's one change.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.pipeline_validation import LEGACY_REFERENCE, REFERENCE_NAMES

DEFAULT_BASE_SEED = 202810081
DEFAULT_BOOTSTRAP_REPLICATES = 1000
POOLING_RIDGES = (0.1, 10.0, 100.0)
VARIANTS = (
    ("baseline", "bootstrap", "true_censoring", "no_dropout_training")
    + tuple(f"pooling_ridge_{ridge:g}" for ridge in POOLING_RIDGES)
)
CLAMP_BINS = ((0.0, 0.01, "under_1pct"), (0.01, 0.10, "1_to_10pct"), (0.10, 1.01, "over_10pct"))


def _apply_variant(variant: str, bootstrap_replicates: int) -> None:
    """Make exactly one change, inside a fresh worker process."""
    from treatmentrx.estimation import training

    if variant == "baseline":
        return
    if variant == "bootstrap":
        original = training._fit_all

        def fit_with_bootstrap():
            fit = original()
            # The existing m-out-of-n bootstrap; Q-Pooled prefers it automatically
            # wherever its sandwich is not exact, which is every non-terminal stage.
            fit.pooled.fit_bootstrap(fit.train, replicates=bootstrap_replicates, seed=17)
            return fit

        training._fit_all = fit_with_bootstrap
        return
    if variant.startswith("pooling_ridge_"):
        training.DEFAULT_POOLING_RIDGE = float(variant[len("pooling_ridge_"):])
        return
    if variant == "true_censoring":
        from treatmentrx.estimation import censoring
        from treatmentrx.simulation import ra_cohort as rc

        def true_continuation(self, features, outcome, arm=rc.REFERENCE_ARM):
            # The generator's own retention probability; stabilisation, floor and
            # ceiling stay as fitted, so only the probability model changes.
            return rc.clamp(1.0 - rc.dropout_probability(features, outcome, arm),
                            censoring.PROBABILITY_FLOOR, 1.0)

        censoring.CensoringModel.continuation_probability = true_continuation
        return
    if variant == "no_dropout_training":
        from treatmentrx.simulation import ra_cohort as rc

        def without_dropout(n, seed, **kwargs):
            kwargs["dropout"] = False
            return rc.generate_ra_cohort(n, seed, **kwargs)

        training.generate_ra_cohort = without_dropout
        return
    raise ValueError(f"unknown variant {variant!r}")


def _worker(variant, seed, cohort_size, patients, reference_draws, bootstrap_replicates):
    from treatmentrx.feedback import pipeline_validation as pv

    _apply_variant(variant, bootstrap_replicates)
    result = pv._worker(seed, cohort_size, patients, seed + 1, reference_draws)
    result["variant"] = variant
    return result


def _run_one(task):
    variant, seed, cohort_size, patients, reference_draws, bootstrap_replicates = task
    command = [
        sys.executable, "-m", "treatmentrx.feedback.coverage_diagnosis", "--worker",
        "--variant", variant, "--base-seed", str(seed), "--cohort-size", str(cohort_size),
        "--patients", str(patients), "--reference-draws", str(reference_draws),
        "--bootstrap-replicates", str(bootstrap_replicates),
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=3600, check=True)
        return variant, seed, json.loads(completed.stdout), None
    except (subprocess.SubprocessError, ValueError) as exc:
        return variant, seed, None, {"training_seed": seed, "type": type(exc).__name__,
                                     "error": str(exc), "stderr": getattr(exc, "stderr", None)}


def clamp_probability(features: dict[str, float], arm: str) -> float:
    """P(the generator clamps this arm's outcome at 0 or 1) for these features."""
    mean = qr.latent_mean(features, arm)
    sd = qr.rc._OUTCOME_NOISE_SD
    return qr._cdf((0.0 - mean) / sd) + (1.0 - qr._cdf((1.0 - mean) / sd))


def _mean(values):
    return sum(values) / len(values) if values else None


def _sd(values):
    if len(values) < 2:
        return None
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def _fit_level(results, key_of_row):
    """Mean and Monte Carlo SE over fits of a per-patient boolean; fit is the unit."""
    rates = []
    for result in results:
        rows = result["rows"]
        requested = result.get("assessment_requested", len(rows))
        if requested:
            rates.append(sum(bool(key_of_row(row)) for row in rows) / requested)
    mean = _mean(rates)
    sd = _sd(rates)
    return {"mean": mean, "monte_carlo_se": sd / math.sqrt(len(rates)) if sd is not None else None,
            "fits": len(rates)}


def summarise_variant(results: list[dict], alpha: float) -> dict:
    """Coverage, bias and width for one variant, split by stage.

    `z` is (interval centre - reference) / reported standard error. If it is
    centred near zero with spread above one, the interval is too narrow; if it
    is shifted, the centre is biased and widening cannot repair it.
    """
    from treatmentrx.estimation.inference import normal_critical_value

    critical = normal_critical_value(alpha)
    rows = [row for result in results for row in result["rows"]]
    out = {
        "fits": len(results),
        "patients": len(rows),
        "assessment_requested_in_completed_fits": sum(r.get("assessment_requested", len(r["rows"])) for r in results),
        "patient_failures": sum(len(r.get("failures", [])) for r in results),
        "bootstrap_accounting_by_fit": [{"training_seed": r["training_seed"],
                                         "accounting": r.get("bootstrap_accounting")} for r in results],
        "status_counts": dict(sorted(
            {status: sum(1 for r in rows if r["status"] == status)
             for status in {r["status"] for r in rows}}.items())),
        "false_recommendations_legacy_reference": sum(bool(r["false_recommendation"]) for r in rows),
        "all_pairs_covered_by_reference": {
            name: _fit_level(results, lambda row, n=name: row["all_pairs_covered_by_reference"][n])
            for name in REFERENCE_NAMES
        },
        "by_stage": {},
    }
    for stage in sorted({row["stage_index"] for row in rows}):
        stage_rows = [row for row in rows if row["stage_index"] == stage]
        pairs = [p for row in stage_rows for p in row["pairs"] if p["standard_error"]]
        cell = {"patients": len(stage_rows), "pairs_with_interval": len(pairs)}
        for name in REFERENCE_NAMES:
            cell[f"all_pairs_{name}"] = round(
                sum(bool(r["all_pairs_covered_by_reference"][name]) for r in stage_rows) / len(stage_rows), 4)
            cell[f"single_pair_{name}"] = round(
                sum(bool(p["covered_by_reference"][name]) for p in pairs) / len(pairs), 4) if pairs else None
        z = [(p["difference"] - p["references"][qr.COMPLETE_FOLLOWUP]) / p["standard_error"] for p in pairs]
        cell["z_vs_complete_followup"] = {"mean": _round(_mean(z)), "sd": _round(_sd(z))}
        cell["median_standard_error"] = _round(_median([p["standard_error"] for p in pairs]))
        # A normal interval from the reported SE, which separates width from a
        # percentile bootstrap's tail estimate. Identical to the served interval
        # whenever the served one is itself normal.
        cell["single_pair_normal_from_reported_se_complete_followup"] = round(
            sum(abs(p["difference"] - p["references"][qr.COMPLETE_FOLLOWUP]) <= critical * p["standard_error"]
                for p in pairs) / len(pairs), 4) if pairs else None
        cell["share_of_intervals_conservative"] = round(
            sum(bool(p["conservative"]) for p in pairs) / len(pairs), 4) if pairs else None
        out["by_stage"][str(stage)] = cell
    return out


def clamp_analysis(results: list[dict], final_stage: int) -> dict:
    """P4: final-stage single-pair coverage binned by clamp probability."""
    bins = {label: {"pairs": 0, "covered": 0, "z": []} for _, _, label in CLAMP_BINS}
    for result in results:
        for row in result["rows"]:
            if row["stage_index"] != final_stage:
                continue
            for pair in row["pairs"]:
                if not pair["standard_error"]:
                    continue
                mass = max(clamp_probability(row["features"], pair["arm"]),
                           clamp_probability(row["features"], pair["comparator"]))
                label = next(lab for low, high, lab in CLAMP_BINS if low <= mass < high)
                cell = bins[label]
                cell["pairs"] += 1
                cell["covered"] += bool(pair["covered_by_reference"][qr.COMPLETE_FOLLOWUP])
                cell["z"].append((pair["difference"] - pair["references"][qr.COMPLETE_FOLLOWUP])
                                 / pair["standard_error"])
    return {
        label: {"pairs": cell["pairs"],
                "single_pair_coverage": round(cell["covered"] / cell["pairs"], 4) if cell["pairs"] else None,
                "z_mean": _round(_mean(cell["z"])), "z_sd": _round(_sd(cell["z"]))}
        for label, cell in bins.items()
    }


def standard_error_ratio(results_by_variant: dict, numerator: str, denominator: str = "baseline") -> dict:
    """Paired ratio of reported SEs for the same fit, patient and pair, by stage."""
    index = {}
    for result in results_by_variant.get(denominator, []):
        for row in result["rows"]:
            for pair in row["pairs"]:
                index[(result["training_seed"], row["patient_index"], pair["arm"], pair["comparator"])] = (
                    row["stage_index"], pair["standard_error"])
    ratios = defaultdict(list)
    for result in results_by_variant.get(numerator, []):
        for row in result["rows"]:
            for pair in row["pairs"]:
                key = (result["training_seed"], row["patient_index"], pair["arm"], pair["comparator"])
                if key in index and index[key][1] and pair["standard_error"]:
                    ratios[str(index[key][0])].append(pair["standard_error"] / index[key][1])
    return {stage: {"pairs": len(values), "median": _round(_median(values)),
                    "lower_quartile": _round(_quantile(values, 0.25)),
                    "upper_quartile": _round(_quantile(values, 0.75))}
            for stage, values in sorted(ratios.items())}


def _median(values):
    return _quantile(values, 0.5)


def _quantile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    position = q * (len(ordered) - 1)
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _round(value, places=4):
    return round(value, places) if value is not None else None


def run(variants=VARIANTS, replications=20, cohort_size=400, patients=40,
        base_seed=DEFAULT_BASE_SEED, reference_draws=qr.DEFAULT_DRAWS,
        bootstrap_replicates=DEFAULT_BOOTSTRAP_REPLICATES, jobs=8, output_dir=None):
    for name, value in (("replications", replications), ("cohort_size", cohort_size),
                        ("patients", patients), ("jobs", jobs), ("bootstrap_replicates", bootstrap_replicates)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        raise ValueError(f"unknown variants {unknown}; choose from {VARIANTS}")
    if not variants or len(set(variants)) != len(variants):
        raise ValueError("A nonempty unique variant list is required")
    tasks = [(variant, base_seed + 2 * repetition, cohort_size, patients, reference_draws, bootstrap_replicates)
             for variant in variants for repetition in range(replications)]
    protocol = {"variants": list(variants), "replications": replications, "cohort_size": cohort_size,
                "patients": patients, "base_seed": base_seed, "reference_draws": reference_draws,
                "bootstrap_replicates": bootstrap_replicates, "headline_reference": LEGACY_REFERENCE}
    from treatmentrx.feedback.study_artifacts import StudyStore
    store = StudyStore(output_dir, protocol) if output_dir else None
    results, failures = defaultdict(list), defaultdict(list)
    pending, completed_records = [], []
    for task in tasks:
        previous = store.read(task[:2]) if store else None
        if previous is not None:
            completed_records.append((task[0], task[1], previous["result"], previous["failure"]))
        else:
            pending.append(task)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_run_one, task) for task in pending]
        for future in as_completed(futures):
            variant, seed, result, failure = future.result()
            if store:
                store.save((variant, seed), {"result": result, "failure": failure})
            completed_records.append((variant, seed, result, failure))
        for variant, seed, result, failure in sorted(completed_records, key=lambda r: (r[0], r[1])):
            (results[variant].append(result) if result is not None else failures[variant].append(failure))
    from treatmentrx.estimation.inference import simultaneous_alpha
    from treatmentrx.simulation.ra_cohort import DEFAULT_STAGES, TREATMENT_ARMS

    alpha = simultaneous_alpha(len(TREATMENT_ARMS))
    report = {
        "scope": "development_diagnostic_not_confirmation",
        "clinical_release": False,
        "protocol": protocol,
        "variants": {},
        "fit_failures": {v: failures[v] for v in variants if failures[v]},
    }
    for variant in variants:
        report["variants"][variant] = summarise_variant(results[variant], alpha)
        entry = report["variants"][variant]
        entry["fits_requested"] = replications
        entry["assessment_requested"] = replications * patients
        entry["operational_all_pairs_coverage"] = {
            name: sum(bool(row["all_pairs_covered_by_reference"][name]) for r in results[variant]
                      for row in r["rows"]) / (replications * patients) for name in REFERENCE_NAMES}
    if "baseline" in results:
        report["final_stage_clamp_analysis"] = clamp_analysis(results["baseline"], DEFAULT_STAGES - 1)
    report["standard_error_ratio_vs_baseline"] = {
        variant: standard_error_ratio(results, variant) for variant in variants if variant != "baseline"
    } if "baseline" in results else {}
    if store:
        store.finish(report)
    else:
        report["raw_replicates_by_variant"] = dict(results)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--variants", default=",".join(VARIANTS))
    parser.add_argument("--replications", type=int, default=20)
    parser.add_argument("--cohort-size", type=int, default=400)
    parser.add_argument("--patients", type=int, default=40)
    parser.add_argument("--base-seed", type=int, default=DEFAULT_BASE_SEED)
    parser.add_argument("--reference-draws", type=int, default=qr.DEFAULT_DRAWS)
    parser.add_argument("--bootstrap-replicates", type=int, default=DEFAULT_BOOTSTRAP_REPLICATES)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--output-dir", help="Durable raw worker records and a resumable protocol manifest")
    parser.add_argument("--variant", help=argparse.SUPPRESS)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        report = _worker(args.variant, args.base_seed, args.cohort_size, args.patients,
                         args.reference_draws, args.bootstrap_replicates)
    else:
        report = run(tuple(v for v in args.variants.split(",") if v), args.replications, args.cohort_size,
                     args.patients, args.base_seed, args.reference_draws, args.bootstrap_replicates, args.jobs, args.output_dir)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
