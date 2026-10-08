"""Priority-ordered research screens; never authorize clinical deployment.

The precision screen refits selection inside every patient bootstrap. The real
model bridge and three-stage continuation screen are point-estimation diagnostics,
not interval validation. Each component freezes sources/protocol before execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, replace
import json
import math
from pathlib import Path
from statistics import mean, NormalDist

from treatmentrx.estimation.exact_policy import select, PROFILES, TARGET
from treatmentrx.feedback.exact_policy_study import Config, evaluate, summarize, source_hashes
from treatmentrx.simulation.exact_two_stage import World, cohort, enumerated_values, bellman_values

PRECISION_METHODS = ("g_computation", "sequential_ipw", "selected", "selected_one_se")
PRECISION_WORLDS = (
    World("supported_clamped"),
    World("switching_boundary", switching=True),
    World("death_and_MAR_loss", death=True, loss=True),
    World("below_floor_beneficial", baseline_b_per1000=45),
    World("above_floor_beneficial", baseline_b_per1000=55),
    World("rare_beneficial", baseline_b_per1000=20),
    World("later_stage_rare", terminal_b_per1000=20),
    World("informative_loss_sensitivity", state_dependent_loss=True),
)
BRIDGE_WORLDS = (World("stochastic"), World("switching", switching=True),
                 World("absorbing_death", death=True), World("unsupported_loss", loss=True))


def precision_selector(training, selection):
    original, original_info = select(training, selection)
    precision = original_info["selection_precision"]
    winner = precision["empirical_winner"] if precision["paired_improvement_over_reference"] > precision["paired_improvement_se"] else "g_computation"
    revised_info = {**original_info, "selected": winner,
                    "selection_precision": {**precision, "rule": "one_se", "selected": winner}}
    return {**original, "selected_one_se": original[winner]}, {
        "minimum_risk": original_info, "one_se": revised_info}


def precision_plan(coverage=.95, half_width=.01, risk_upper=.01, confidence=.95,
                   cells=8, minimum_count=15, joint_count_probability=.95):
    """Simulation precision and illustrative cell counts, not recruitment advice."""
    if not all(math.isfinite(x) for x in (coverage, half_width, risk_upper, confidence, joint_count_probability)):
        raise ValueError("Finite planning inputs required")
    if not (0 < coverage < 1 and 0 < half_width < .5 and 0 < risk_upper < 1 and
            0 < confidence < 1 and 0 < joint_count_probability < 1):
        raise ValueError("Invalid planning probabilities")
    if type(cells) is not int or cells < 1 or type(minimum_count) is not int or minimum_count < 1:
        raise ValueError("Positive integer cell count and minimum required")
    z = NormalDist().inv_cdf((1+confidence)/2)
    n = math.ceil(z*z*coverage*(1-coverage)/half_width**2)
    worst = math.ceil(z*z*.25/half_width**2)
    zero = math.ceil(math.log(1-confidence)/math.log(1-risk_upper))
    # Exact binomial lower-tail recurrence. A union bound covers all planned
    # cells; dependence between different cell counts is allowed.
    def fail(n, p):
        term = (1-p)**n
        total = term
        for k in range(1, minimum_count):
            term *= (n-k+1)*p/(k*(1-p))
            total += term
        return total
    allocations = []
    for label, p in (("common_terminal", .5*.8*.7*.5*.5),
                     ("rare_terminal", .5*.8*.7*.5*.02),
                     ("rare_baseline", .5*.02)):
        upper = minimum_count
        tolerance = (1-joint_count_probability)/cells
        while fail(upper, p) > tolerance:
            upper *= 2
        lower = 0
        while upper-lower > 1:
            mid = (lower+upper)//2
            if fail(mid, p) <= tolerance:
                upper = mid
            else:
                lower = mid
        allocations.append({"illustrative_cell": label, "per_patient_cell_probability": p,
                            "patients_for_count_requirement": upper,
                            "per_cell_failure_probability": fail(upper, p)})
    return {"coverage_assumption": coverage, "coverage_half_width": half_width,
        "confidence": confidence, "outer_datasets_normal_approximation": n,
        "outer_datasets_worst_case_normal_approximation": worst,
        "zero_event_one_sided_upper_target": risk_upper, "zero_event_required_datasets": zero,
        "count_design": {"cells": cells, "minimum_per_cell": minimum_count,
                         "joint_count_probability": joint_count_probability, "allocations": allocations},
        "limits": ["Counts do not cure a true probability below the support floor",
                   "Normal coverage planning is approximate; verify operating characteristics",
                   "Cell probabilities are fictional products, not clinical population estimates",
                   "No clinical sample size or confirmation approval is implied"],
        "confirmation_status": "not_executed_pending_frozen_method_and_reviewed_acceptance_criteria"}


def bridge_record(world, n, seed):
    from treatmentrx.estimation.reference_bridge import fit_bridge_models, bridge_values
    truth = enumerated_values(world)
    if truth != bellman_values(world):
        raise AssertionError("Reference disagreement")
    record = {"world": world.name, "seed": seed, "stage_indices": [0, 1], "methods": []}
    try:
        fitted = fit_bridge_models(cohort(world, n, seed, "bridge"))
    except (ValueError, ArithmeticError) as exc:
        record.update(status="fit_failed", error=str(exc))
        return record
    for name, model in fitted.items():
        values = bridge_values(model)
        profiles = [p for p in PROFILES if (*p, 0) in values]
        differences = [{"profile": list(p), "estimate": values[(*p, 1)]-values[(*p, 0)],
                        "truth": float(truth[(*p, 1)]-truth[(*p, 0)])} for p in profiles]
        record["methods"].append({"method": name, "profiles": differences,
            "action_value_errors": [{"key": list(k), "error": v-float(truth[k])} for k, v in values.items()],
            "target": "remaining_total_under_fixed_state_policy" if name != "dwols_terminal" else "terminal_immediate_only",
            "baseline_excluded": name == "dwols_terminal",
            "fixed_baseline_A_value": mean(values[(0, h, -1, 0)] for h in (0, 1)) if name != "dwols_terminal" else None,
            "fixed_baseline_A_truth": mean(float(truth[(0, h, -1, 0)]) for h in (0, 1)),
            "interval_validation": False})
    record["status"] = "fit_completed"
    return record


def summarize_bridge(records):
    result = []
    for w in BRIDGE_WORLDS:
        planned = [r for r in records if r["world"] == w.name]
        for name in ("saturated", "omit_effect_modifiers", "dwols_terminal"):
            rows = [m for r in planned for m in r["methods"] if m["method"] == name]
            stages = []
            for stage in (0, 1):
                errors = [p["estimate"]-p["truth"] for r in rows for p in r["profiles"] if p["profile"][0] == stage]
                stages.append({"stage": stage, "profile_evaluations": len(errors),
                    "bias": mean(errors) if errors else None,
                    "rmse": math.sqrt(mean(e*e for e in errors)) if errors else None})
            result.append({"world": w.name, "method": name, "planned": len(planned),
                "completed": len(rows), "failure_reasons": dict(Counter(r["error"] for r in planned if r["status"] != "fit_completed")),
                "stages": stages})
    return result


def continuation_screen(config, append):
    from treatmentrx.estimation.benefit_assignment import AssignmentSpec, fit_assignment
    from treatmentrx.estimation.benefit_continuation import fit_augmented_candidates, select_candidates
    from treatmentrx.estimation.patient_benefit import learn_policy
    from treatmentrx.feedback.patient_benefit_reference import evaluate_reference
    from treatmentrx.feedback.patient_benefit_study import PROBES
    from treatmentrx.patient_benefit import BenefitTarget
    from treatmentrx.simulation.patient_benefit import cohort as clinical_cohort
    policy = learn_policy(clinical_cohort(1500, config.seed, .25, "randomized"))
    target = BenefitTarget(policy.fingerprint)
    refs = {(i, s): evaluate_reference(state, s, policy, target, 2048,
                config.seed+900000+i*10+s, .25) for i, (_, state) in enumerate(PROBES) for s in range(3)}
    output = []
    for ai, mechanism in enumerate(("randomized", "observational")):
        for rep in range(config.replications):
            seed = config.seed+1000+ai*100000+rep*10
            training = clinical_cohort(config.training_n, seed, .25, mechanism)
            selection = clinical_cohort(config.selection_n, seed+1, .25, mechanism)
            for boundary in (False, True):
                row = {"assignment": mechanism, "seed": seed, "boundary_aware": boundary,
                       "interval_available": False, "interval_reason": "point_estimation_screen_no_bootstrap",
                       "policy_fingerprint": policy.fingerprint, "selection_rule": "one_se"}
                try:
                    assignment = fit_assignment(training, AssignmentSpec("lean", 16.))
                    models = fit_augmented_candidates(training, policy, boundary_aware=boundary)
                    model, info = select_candidates(models, selection, policy, assignment, True, "one_se")
                    cells = []
                    for i, (label, state) in enumerate(PROBES):
                        for stage in range(3):
                            values = model.values(state, stage)
                            for pair in refs[(i, stage)]["pairs"]:
                                estimate = values[pair["arm"]]-values[pair["comparator"]]
                                cells.append({"profile": label, "stage": stage, "arm": pair["arm"],
                                    "comparator": pair["comparator"], "estimate": estimate,
                                    "reference": pair["patient_benefit"]["mean"],
                                    "reference_mc_se": pair["patient_benefit"]["mc_se"]})
                    row.update(status="fit_completed", selection=info, contrasts=cells,
                               bridge_terms=model.diagnostics["bridge_terms"])
                except (ValueError, ArithmeticError) as exc:
                    row.update(status="fit_failed", error=str(exc), contrasts=[])
                append(row)
                output.append(row)
    return output


def run(component, output, config):
    if component not in ("precision", "bridge", "continuation", "plan"):
        raise ValueError("Unknown study component")
    output = Path(output)
    protocol_file, progress = output.with_suffix(".protocol.json"), output.with_suffix(".progress.jsonl")
    if any(p.exists() for p in (output, protocol_file, progress)):
        raise ValueError("Never overwrite evidence; choose fresh seeds and a new output")
    output.parent.mkdir(parents=True, exist_ok=True)
    protocol = {"version": 1, "component": component, "config": asdict(config),
        "source_sha256": source_hashes(), "target": asdict(TARGET),
        "target_scope": "exact laboratory only; three-stage continuation has its own frozen BenefitTarget",
        "purpose": "locked_independent_research_screen_not_powered_confirmation",
        "precision_worlds": [asdict(w) for w in PRECISION_WORLDS],
        "bridge_worlds": [asdict(w) for w in BRIDGE_WORLDS],
        "seed_roles": "precision/bridge: seed+world_index*100000+rep*10; selection+1; bootstrap+2",
        "selection": "paired_one_se_prespecified_reference; refitted_in_each_precision_bootstrap",
        "continuation_config": {"policy_n": 1500, "loss": .25, "reference_draws": 2048,
            "assignment_basis": "lean", "assignment_ridge": 16., "selection_rule": "one_se",
            "conditioning": "one_independently_learned_frozen_policy", "policy_seed": config.seed,
            "training_seeds": "seed+1000+assignment_index*100000+rep*10", "selection_offset": 1,
            "reference_seeds": "seed+900000+profile_index*10+stage", "no_bootstrap": True},
        "precision_interval": "normal_bootstrap_Bonferroni_6_contrasts; any_failed_draw_blocks_intervals",
        "confirmation_plan": precision_plan(), "clinical_release": False, "recommended_action": None}
    with protocol_file.open("x") as stream:
        json.dump(protocol, stream, indent=2)
    results = []
    def append(row):
        with progress.open("a") as stream:
            stream.write(json.dumps(row, allow_nan=False)+"\n")
        print(f"{component}: {row.get('world', row.get('assignment'))} seed={row.get('seed')} {row.get('status', 'completed')}", flush=True)
    if component in ("precision", "bridge"):
        worlds = PRECISION_WORLDS if component == "precision" else BRIDGE_WORLDS
        for wi, world in enumerate(worlds):
            for rep in range(config.replications):
                seed = config.seed+wi*100000+rep*10
                row = (evaluate(world, config, seed, precision_selector, PRECISION_METHODS) if component == "precision"
                       else bridge_record(world, config.training_n, seed))
                results.append(row)
                append(row)
        summary = summarize(results, worlds, PRECISION_METHODS) if component == "precision" else summarize_bridge(results)
    elif component == "continuation":
        results = continuation_screen(config, append)
        summary = []
        for mechanism in ("randomized", "observational"):
            for boundary in (False, True):
                rows = [r for r in results if r["assignment"] == mechanism and r["boundary_aware"] == boundary]
                cells = [c for r in rows for c in r["contrasts"]]
                stages = []
                for stage in range(3):
                    xs = [c for c in cells if c["stage"] == stage]
                    stages.append({"stage": stage, "profile_pair_evaluations": len(xs),
                        "rmse_against_MC_reference": math.sqrt(mean((c["estimate"]-c["reference"])**2 for c in xs)) if xs else None,
                        "maximum_reference_mc_se": max(c["reference_mc_se"] for c in xs) if xs else None})
                summary.append({"assignment": mechanism, "boundary_aware": boundary, "planned": len(rows),
                    "completed": sum(r["status"] == "fit_completed" for r in rows), "stages": stages,
                    "failure_reasons": dict(Counter(r["error"] for r in rows if r["status"] != "fit_completed"))})
    else:
        summary = precision_plan()
    if source_hashes() != protocol["source_sha256"]:
        raise RuntimeError("Source changed during execution; progress preserved, no final result")
    report = {"protocol": protocol, "results": results, "summary": summary,
              "clinical_release": False, "recommended_action": None}
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component", choices=("precision", "bridge", "continuation", "plan"))
    parser.add_argument("--output", required=True)
    defaults = Config(training_n=1200, selection_n=400, replications=30, bootstrap_draws=59, seed=307610071)
    for key, value in asdict(defaults).items():
        parser.add_argument("--"+key.replace("_", "-"), type=type(value), default=value)
    arguments = vars(parser.parse_args())
    output, component = arguments.pop("output"), arguments.pop("component")
    run(component, output, Config(**arguments))


if __name__ == "__main__":
    main()
