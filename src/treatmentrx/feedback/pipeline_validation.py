"""Isolated refit evaluation of the actual RA orchestrator, not a proxy rule.

Each subprocess owns fresh training/selection/calibration caches. Assessment
patients are independently generated and never used for weights or thresholds.
This is a synthetic diagnostic, not a clinical validation or deployment gate.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import combinations
import json
import math
import subprocess
import sys


def _worker(seed: int, cohort_size: int, patients: int, assessment_seed: int):
    from treatmentrx import TreatmentRxOrchestrator
    from treatmentrx.estimation import training
    from treatmentrx.estimation.features import model_features, stage_index
    from treatmentrx.feedback.coverage import reported_scale_contrast
    from treatmentrx.simulation.fhir_export import simulated_bundles
    from treatmentrx.simulation.ra_cohort import oracle_action_value

    training.COHORT_SEED = seed
    training.COHORT_SIZE = cohort_size
    training.reset()
    runner = TreatmentRxOrchestrator()
    fit = training.fitted()
    rows, failures = [], []
    for index, bundle in enumerate(simulated_bundles(patients, seed=assessment_seed)):
        try:
            # Run all six layers, including safety, explanation and feedback.
            card = runner.run(bundle)
            state = runner.data.build_patient_state(bundle)
            estimates = runner.estimation.estimate(state)
            feasible = runner.safety.feasible_arm_names(state, list(estimates[0].q_values))
            decision = runner.decision.decide(state, estimates, feasible_arms=feasible)
            features = model_features(state.stages)
            stage = stage_index(state.stages, fit.pooled.n_stages)
            pairs = []
            for arm, comparator in combinations(sorted(decision.q_values), 2):
                interval = runner.decision._pair_contrast(
                    state, arm, comparator, decision.model_weights,
                    alpha=runner.decision._simultaneous_alpha(len(decision.q_values)),
                )
                truth = reported_scale_contrast(features, arm, comparator, stage, fit.pooled.n_stages)
                pairs.append({"arm": arm, "comparator": comparator, "truth": truth,
                              "lower": interval.lower if interval else None,
                              "upper": interval.upper if interval else None,
                              "covered": interval is not None and interval.lower <= truth <= interval.upper})
            leader_covered = all(
                test.lower <= reported_scale_contrast(features, test.arm, test.comparator, stage, fit.pooled.n_stages) <= test.upper
                for test in decision.candidate_contrasts.values()
            ) and bool(decision.candidate_contrasts)
            recommended = card.recommended_arm
            alternatives = [arm for arm in feasible if arm != recommended]
            minimum_true_gain = min(
                (reported_scale_contrast(features, recommended, arm, stage, fit.pooled.n_stages)
                 for arm in alternatives), default=None,
            ) if recommended else None
            true_values = {arm: oracle_action_value(features, arm, stage) for arm in feasible}
            best = max(true_values.values()) if true_values else None
            rows.append({
                "patient_index": index, "stage_index": stage, "status": card.status.value,
                "recommended_arm": recommended, "weights": decision.model_weights,
                "minimum_benefit": decision.goal_decision.threshold,
                "minimum_true_gain": minimum_true_gain,
                "false_recommendation": bool(recommended and (minimum_true_gain is None or minimum_true_gain <= decision.goal_decision.threshold)),
                "infeasible_recommendation": bool(recommended and recommended not in feasible),
                "recommendation_regret": best - true_values[recommended] if recommended in true_values else None,
                "all_pairs_covered": all(pair["covered"] for pair in pairs),
                "all_pairs_estimable": all(pair["lower"] is not None for pair in pairs),
                "selected_leader_family_covered": leader_covered,
                "pairs": pairs,
                "validation_gate_passed": card.audit_event["validation_gate_passed"],
            })
        except (ValueError, KeyError, ArithmeticError) as exc:
            failures.append({"patient_index": index, "type": type(exc).__name__, "error": str(exc)})
    return {"training_seed": seed, "assessment_seed": assessment_seed,
            "training_patients": len(fit.train), "selection_calibration_patients": len(fit.holdout),
            "assessment_requested": patients, "rows": rows, "failures": failures}


def _mean_se(values):
    if not values:
        return {"mean": None, "monte_carlo_se": None}
    mean = sum(values) / len(values)
    se = (math.sqrt(sum((value - mean) ** 2 for value in values) / (len(values) * (len(values) - 1)))
          if len(values) > 1 else None)
    return {"mean": mean, "monte_carlo_se": se}


def evaluate_serving_pipeline(replications=20, cohort_size=400, patients=40, base_seed=202610030):
    """Run fresh fits in child processes so the serving process is unchanged."""
    for name, value in (("replications", replications), ("cohort_size", cohort_size), ("patients", patients), ("base_seed", base_seed)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    results, failed_fits = [], []
    for repetition in range(replications):
        seed = base_seed + 2 * repetition
        command = [sys.executable, "-m", "treatmentrx.feedback.pipeline_validation", "--worker", "--base-seed", str(seed),
                   "--cohort-size", str(cohort_size), "--patients", str(patients)]
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=180, check=True)
            results.append(json.loads(completed.stdout))
        except (subprocess.SubprocessError, ValueError) as exc:
            failed_fits.append({"training_seed": seed, "type": type(exc).__name__,
                                "error": str(exc), "stderr": getattr(exc, "stderr", None)})
    rows = [row for result in results for row in result["rows"]]
    metrics = {}
    for key in ("all_pairs_covered", "selected_leader_family_covered", "false_recommendation"):
        # Conditional on completed fits; failed patients remain in each requested
        # denominator. Fit failures are separately counted, never silently lost.
        metrics[key] = _mean_se([sum(bool(row[key]) for row in result["rows"]) / patients for result in results])
    recommendations = [row for row in rows if row["recommended_arm"]]
    return {
        "scope": "synthetic_full_six_layer_pipeline_refit_assessment",
        "confirmatory": False, "clinical_release": False,
        "replications_requested": replications, "replications_completed": len(results),
        "assessment_requested": replications * patients, "assessment_completed": len(rows),
        "fit_failures": failed_fits, "patient_failures": sum(len(r["failures"]) for r in results),
        "mc_unit": "independent_training_and_assessment_dataset_pair",
        "coverage_family": "all_unordered_treatment_pairs_per_assessment_patient",
        "metrics_conditional_on_completed_fits": metrics,
        "status_counts": dict(Counter(row["status"] for row in rows)),
        "recommendations": len(recommendations),
        "false_recommendations": sum(row["false_recommendation"] for row in rows),
        "false_recommendation_rate_among_recommended": (
            sum(row["false_recommendation"] for row in recommendations) / len(recommendations)
            if recommendations else None),
        "infeasible_recommendations": sum(row["infeasible_recommendation"] for row in rows),
        "replicates": results,
        "limitations": [
            "Fresh simulated assessment, not external or prospective clinical validation.",
            "Legacy reference uses mean transitions and retention-weighted continuation, not exact stochastic optimal truth; reference-target sensitivity is evaluated separately in target_alignment.",
            "Truth is the prespecified simulator sequential target, not an assumed common ensemble estimand.",
            "RA selection/calibration partition reuse is reproduced, not fixed or mislabeled an independent final test.",
            "Full pair coverage uses the actual fitted weights and Bonferroni intervals; failed patients are not coverage successes.",
            "False recommendation rates are observed on completed assessments; failures preclude a reliability claim.",
            "No full-system treatment value is imputed for abstention without actual clinician actions.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replications", type=int, default=20)
    parser.add_argument("--cohort-size", type=int, default=400)
    parser.add_argument("--patients", type=int, default=40)
    parser.add_argument("--base-seed", type=int, default=202610030)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    report = (_worker(args.base_seed, args.cohort_size, args.patients, args.base_seed + 1)
              if args.worker else evaluate_serving_pipeline(args.replications, args.cohort_size, args.patients, args.base_seed))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
