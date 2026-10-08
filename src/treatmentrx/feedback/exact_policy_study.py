"""Locked, independent finite-world evaluation of a complete research procedure.

This is a reference/estimator laboratory, not validation of the RA service.
All planned fits and resamples stay in the denominator. Conditional coverage
and operational coverage are separate. The continuation and fallback policies
are fixed externally, so their learning uncertainty is explicitly NOT included.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import mean, stdev, NormalDist

from treatmentrx.estimation.exact_policy import METHODS, PROFILES, TARGET, FLOOR, MIN_COUNT, contrasts, select
from treatmentrx.simulation.exact_two_stage import WORLDS, bellman_values, cohort, enumerated_values


@dataclass(frozen=True)
class Config:
    training_n: int = 1000
    selection_n: int = 400
    replications: int = 60
    bootstrap_draws: int = 99
    seed: int = 205610071
    alpha: float = .05
    benefit_margin: float = .02

    def __post_init__(self):
        for name in ("training_n", "selection_n", "replications", "bootstrap_draws"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 2:
                raise ValueError("Study sizes must be integers of at least two")
        if type(self.seed) is not int or self.seed < 0 or self.replications >= 10000:
            raise ValueError("Invalid seed or replication count")
        if not 0 < self.alpha < 1 or not 0 <= self.benefit_margin < 1:
            raise ValueError("Invalid research error level or benefit margin")


def wilson(successes, total):
    if not total:
        return None
    p, z = successes/total, 1.959963984540054
    den = 1+z*z/total
    center = (p+z*z/(2*total))/den
    radius = z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/den
    return [max(0., center-radius), min(1., center+radius)]


def decision(bounds, margin):
    if bounds is None:
        return None, "inference_unavailable"
    low, high = bounds
    if low > margin:
        return 1, "research_benefit_bound"
    if high < -margin:
        return 0, "research_benefit_bound"
    return None, "not_separated_above_margin"


def interval(point, draws, critical):
    """Outward numerical envelope, separate from statistical uncertainty.

    Exact deterministic truths must not fail containment because 0.3 - 0.2
    rounds two ulps below 0.1. Sixteen unit-scale ulps cover the short arithmetic
    chain; this is ~3.6e-15 here, not a fitted SE, clinical margin or tuning knob.
    """
    padding = 16*math.ulp(max(1., abs(point)))
    half = critical*stdev(draws) + padding
    return [point-half, point+half]


def evaluate(world, config, seed, selector=select, methods=METHODS):
    training = cohort(world, config.training_n, seed, "training")
    selection = cohort(world, config.selection_n, seed+1, "selection")
    truth = enumerated_values(world)
    if truth != bellman_values(world):
        raise AssertionError("Independent exact reference calculations disagree")
    true_contrasts = [float(x) for x in contrasts(truth)]
    point, selection_info, point_error = {}, {}, None
    try:
        point, selection_info = selector(training, selection)
    except ValueError as exc:
        point_error = str(exc)
    rng = random.Random(seed+2)
    samples = {name: [] for name in methods}
    value_samples = {name: [] for name in methods}
    bootstrap_failures = []
    for b in range(config.bootstrap_draws):
        def draw(rows, role):
            return [replace(rng.choice(rows), identity=f"{role}-{b}-{i}") for i in range(len(rows))]
        try:
            fitted, _ = selector(draw(training, "training"), draw(selection, "selection"))
        except ValueError as exc:
            bootstrap_failures.append({"replicate": b, "reason": str(exc)})
            continue
        for name in methods:
            samples[name].append(contrasts(fitted[name]))
            value_samples[name].append(mean(fitted[name][(0, h, -1, 0)] for h in (0, 1)))
    complete = not point_error and not bootstrap_failures
    critical = NormalDist().inv_cdf(1-config.alpha/(2*len(PROFILES)))
    records = []
    for name in methods:
        estimated = list(contrasts(point[name])) if point else None
        bands = [interval(value, [x[i] for x in samples[name]], critical)
                 for i, value in enumerate(estimated)] if complete else None
        rows, actions = [], []
        for i, profile in enumerate(PROFILES):
            action, reason = decision(bands[i] if bands else None, config.benefit_margin)
            actions.append(action)
            rows.append({"profile": list(profile), "estimate": estimated[i] if estimated else None,
                         "truth": true_contrasts[i], "interval": bands[i] if bands else None,
                         "research_action": action, "reason": reason,
                         "false_benefit_claim": action is not None and (1 if action else -1)*true_contrasts[i] <= config.benefit_margin,
                         "covered": bool(bands and bands[i][0] <= true_contrasts[i] <= bands[i][1])})
        # Actual fallback for THIS laboratory is fixed A, not hypothetical clinician behavior.
        implemented_actions = [a if a is not None else 0 for a in actions[:2]]
        system_value = mean(float(truth[(0, h, -1, implemented_actions[h])]) for h in (0, 1))
        fallback_value = mean(float(truth[(0, h, -1, 0)]) for h in (0, 1))
        optimal_current = mean(max(float(truth[(0, h, -1, a)]) for a in (0, 1)) for h in (0, 1))
        point_policy_value = mean(point[name][(0, h, -1, 0)] for h in (0, 1)) if point else None
        policy_interval = None
        if complete:
            policy_interval = interval(point_policy_value, value_samples[name], NormalDist().inv_cdf(1-config.alpha/2))
        records.append({"method": name, "point_fit_available": bool(point), "point_failure": point_error,
                        "interval_available": complete, "family_covered": all(r["covered"] for r in rows),
                        "any_false_recommendation": any(r["false_benefit_claim"] for r in rows),
                        "profiles": rows, "selection": selection_info,
                        "bootstrap_requested": config.bootstrap_draws,
                        "bootstrap_completed": len(samples[name]), "bootstrap_failures": bootstrap_failures,
                        "full_system": {"implemented_baseline_actions": implemented_actions,
                                        "fallback": "fixed_A_then_frozen_continuation_not_clinician_care",
                                        "value": system_value, "fallback_value": fallback_value,
                                        "value_gain_vs_fallback": system_value-fallback_value,
                                        "regret_vs_best_current_action_with_same_continuation": optimal_current-system_value},
                        "fixed_baseline_A_policy_value": {"estimate": point_policy_value, "truth": fallback_value,
                                                          "interval": policy_interval}})
    true_min = min(float(min(world.baseline_probability(h), 1-world.baseline_probability(h))) for h in (0, 1))
    return {"world": world.name, "seed": seed, "records": records,
            "true_minimum_baseline_assignment_probability": true_min,
            "population_baseline_support_below_floor": true_min < FLOOR,
            "false_baseline_support_acceptance": bool(point) and true_min < FLOOR,
            "rejected_despite_population_baseline_support": not point and true_min >= FLOOR}


def summarize(results, worlds=WORLDS, methods=METHODS):
    summary = []
    for world in worlds:
        for name in methods:
            rows = [r for fit in results if fit["world"] == world.name for r in fit["records"] if r["method"] == name]
            n = len(rows)
            available = sum(r["interval_available"] for r in rows)
            covered = sum(r["family_covered"] for r in rows)
            false = sum(r["any_false_recommendation"] for r in rows)
            profiles = []
            for i, p in enumerate(PROFILES):
                cells = [r["profiles"][i] for r in rows]
                errors = [c["estimate"]-c["truth"] for c in cells if c["estimate"] is not None]
                recommended = [c for c in cells if c["research_action"] is not None]
                profiles.append({"profile": list(p), "point_fit_denominator": len(errors),
                                 "bias": mean(errors) if errors else None,
                                 "rmse": math.sqrt(mean(e*e for e in errors)) if errors else None,
                                 "research_recommendations": len(recommended),
                                 "errors_among_recommendations": sum(c["false_benefit_claim"] for c in recommended),
                                 "abstention_reasons": dict(Counter(c["reason"] for c in cells if c["research_action"] is None)),
                                 "operational_coverage": sum(c["covered"] for c in cells)/n,
                                 "mean_width_if_available": mean(c["interval"][1]-c["interval"][0] for c in cells if c["interval"]) if available else None})
            policy = [r["fixed_baseline_A_policy_value"] for r in rows]
            summary.append({"world": world.name, "method": name, "planned_datasets": n,
                            "false_baseline_support_acceptances": sum(f["false_baseline_support_acceptance"] for f in results if f["world"] == world.name),
                            "rejections_despite_population_baseline_support": sum(f["rejected_despite_population_baseline_support"] for f in results if f["world"] == world.name),
                            "point_fits": sum(r["point_fit_available"] for r in rows),
                            "intervals_available": available, "families_covered": covered,
                            "operational_family_coverage": covered/n,
                            "operational_family_coverage_wilson": wilson(covered, n),
                            "conditional_family_coverage": covered/available if available else None,
                            "any_false_recommendation_datasets": false,
                            "any_false_recommendation_wilson": wilson(false, n),
                            "bootstrap_requested": sum(r["bootstrap_requested"] for r in rows),
                            "bootstrap_failed": sum(len(r["bootstrap_failures"]) for r in rows),
                            "point_failure_reasons": dict(Counter(r["point_failure"] for r in rows if r["point_failure"])),
                            "fixed_policy_value_operational_coverage": sum(bool(p["interval"] and p["interval"][0] <= p["truth"] <= p["interval"][1]) for p in policy)/n,
                            "mean_full_system_value": mean(r["full_system"]["value"] for r in rows),
                            "mean_gain_vs_fixed_fallback": mean(r["full_system"]["value_gain_vs_fallback"] for r in rows),
                            "mean_full_system_regret": mean(r["full_system"]["regret_vs_best_current_action_with_same_continuation"] for r in rows),
                            "profiles": profiles})
    return summary


def source_hashes():
    root = Path(__file__).resolve().parents[1]
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*.py"))}


def run(output, config=Config()):
    output = Path(output)
    protocol_path, progress_path = output.with_suffix(".protocol.json"), output.with_suffix(".progress.jsonl")
    if any(p.exists() for p in (output, protocol_path, progress_path)):
        raise ValueError("Existing evidence cannot be overwritten; use fresh seeds and a new output")
    output.parent.mkdir(parents=True, exist_ok=True)
    protocol = {"config": asdict(config), "worlds": [asdict(w) for w in WORLDS],
                "source_sha256": source_hashes(), "target": asdict(TARGET), "target_fingerprint": TARGET.fingerprint,
                "methods": METHODS, "support_floor": FLOOR, "minimum_action_count": MIN_COUNT,
                "reference": "rational_path_enumeration_crosschecked_by_Bellman_and_literal_unit_tests",
                "seed_formula": "seed + world_index*100000 + replication*10; selection +1; bootstrap +2",
                "roles": "independent_patient_training_and_selection; untouched_exact_evaluation; patient_bootstrap_refits_both",
                "interval": "normal_patient_bootstrap_Bonferroni_six_contrasts; any_failed_draw_blocks_all_intervals",
                "numerical_envelope": "16*ulp(max(1,abs(point))) outward, separate from bootstrap SE",
                "conditioning": "fixed_externally_declared_continuation_and_fallback; no_policy_learning_uncertainty",
                "selection": "heldout_training_nuisance_augmented_contrast_risk; no_reference_access",
                "purpose": "locked_independent_reference_benchmark_not_clinical_or_full_RA_confirmation",
                "clinical_release": False, "recommended_action": None}
    with protocol_path.open("x") as stream:
        json.dump(protocol, stream, indent=2)
    results = []
    for wi, world in enumerate(WORLDS):
        for rep in range(config.replications):
            record = evaluate(world, config, config.seed+wi*100000+rep*10)
            results.append(record)
            with progress_path.open("a") as stream:
                stream.write(json.dumps(record, allow_nan=False)+"\n")
            print(f"{world.name} {rep+1}/{config.replications}", flush=True)
    if source_hashes() != protocol["source_sha256"]:
        raise RuntimeError("Source changed during the locked study; evidence remains in progress file")
    report = {"protocol": protocol, "results": results, "summary": summarize(results),
              "clinical_release": False, "recommended_action": None}
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    for name, value in asdict(Config()).items():
        parser.add_argument("--"+name.replace("_", "-"), type=type(value), default=value)
    args = vars(parser.parse_args())
    output = args.pop("output")
    run(output, Config(**args))


if __name__ == "__main__":
    main()
