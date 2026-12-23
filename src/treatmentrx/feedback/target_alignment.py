"""Development-only stage and estimand diagnostics for the actual RA workflow.

Fixed profiles identify sampling spread across independent training fits. Fresh
patient bundles exercise all six layers. Neither population is a confirmation
set. Reference targets below are explicitly mean-path approximations, not exact
stochastic optimal values. Nothing in this module is imported by serving code.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import subprocess
import sys

from treatmentrx import TreatmentRxOrchestrator
from treatmentrx.decision.bma import BayesianModelAverager
from treatmentrx.estimation import training
from treatmentrx.estimation.features import model_features, stage_index
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.feedback.coverage import PATIENT_GRID
from treatmentrx.feedback.pipeline_validation import _mean_se
from treatmentrx.simulation.fhir_export import simulated_bundles
from treatmentrx.simulation.ra_cohort import (
    TREATMENT_ARMS, expected_outcome, generate_ra_cohort, oracle_action_value,
    transition, true_blip,
)

VARIANTS = ("q_only", "dwols_only", "equal_weights", "learned_weights")
TARGETS = ("retained_mean_path", "complete_followup_mean_path", "immediate_blip")
ANCHOR_SEED = 202611900
BOUNDARY_GAP = 0.02  # A diagnostic partition, not a clinical benefit threshold.


class DiagnosticWeights(BayesianModelAverager):
    """Instance-local intervention; never replace the serving class or cache."""

    def __init__(self, variant):
        if variant not in VARIANTS:
            raise ValueError("Unknown diagnostic variant")
        self.variant = variant

    def _weights(self, results):
        if self.variant == "learned_weights":
            return super()._weights(results)
        if self.variant == "q_only" and len(results) == 1 and results[0].estimator == training.Q_POOLED:
            return {training.Q_POOLED: 1.0}
        expected = {training.Q_POOLED, training.DWOLS_SHARED}
        if {result.estimator for result in results} != expected or len(results) != 2:
            raise ValueError("Diagnostic requires exactly the two serving members")
        q = {"q_only": 1.0, "dwols_only": 0.0, "equal_weights": 0.5}[self.variant]
        return {training.Q_POOLED: q, training.DWOLS_SHARED: 1.0 - q}


class FrozenContinuationQ(QLearningModel):
    """Conditional diagnostic with a separately fitted continuation surface.

    The independent anchor is held fixed across outer replications. This changes
    the regression target as well as its variability, so differences are not an
    additive causal decomposition or a validated replacement estimator.
    """

    def __init__(self, cohort, anchor):
        if not cohort or max(len(t.stages) for t in cohort) != anchor.n_stages:
            raise ValueError("Anchor and refit must have identical horizons")
        self.anchor = anchor
        super().__init__(cohort, pooling_ridge=DEFAULT_POOLING_RIDGE)
        if self.n_features != anchor.n_features or self.n_stages != anchor.n_stages:
            raise ValueError("Anchor and refit must have identical designs and horizons")

    def _optimal_value_from(self, terms, beta):
        return self.anchor._optimal_value_from(terms, self.anchor._beta)


def complete_followup_value(features, arm, stage, horizon):
    """Mean-path sensitivity reference with no dropout, not exact E[max Q]."""
    reward = expected_outcome(features, arm)
    if stage == horizon - 1:
        return reward
    following = transition(features, arm, reward)
    return reward + max(complete_followup_value(following, candidate, stage + 1, horizon)
                        for candidate in TREATMENT_ARMS)


def reference_values(features, stage, horizon):
    remaining = horizon - stage
    if not 0 <= stage < horizon:
        raise ValueError("Reference stage outside horizon")
    return {
        "retained_mean_path": {a: oracle_action_value(features, a, stage, horizon) / remaining for a in TREATMENT_ARMS},
        "complete_followup_mean_path": {a: complete_followup_value(features, a, stage, horizon) / remaining for a in TREATMENT_ARMS},
        "immediate_blip": {a: true_blip(a, features) for a in TREATMENT_ARMS},
    }


def continuation_gap(model, features, stage):
    """Smallest fitted next-stage top-two gap over current actions, mean path."""
    if stage == model.n_stages - 1:
        return None
    gaps = []
    for arm in TREATMENT_ARMS:
        following = transition(features, arm, expected_outcome(features, arm))
        values = sorted((model.raw_q(following, a, stage + 1) for a in TREATMENT_ARMS), reverse=True)
        gaps.append((values[0] - values[1]) / model.remaining_stages(stage + 1))
    return min(gaps)


def pair_record(test, references):
    if test is None:
        raise ValueError("Missing contrast interval; do not silently drop a pair")
    numbers = (test.difference, test.standard_error, test.lower, test.upper)
    if not all(math.isfinite(v) for v in numbers) or test.standard_error < 0 or test.lower > test.upper:
        raise ValueError("Invalid contrast interval")
    targets = {name: values[test.arm] - values[test.comparator] for name, values in references.items()}
    return {"arm": test.arm, "comparator": test.comparator,
            "estimate": test.difference, "se": test.standard_error,
            "lower": test.lower, "upper": test.upper, "references": targets,
            "covered": {name: test.lower <= truth <= test.upper for name, truth in targets.items()}}


def _worker(seed, cohort_size, patients, anchor_seed=ANCHOR_SEED):
    training.COHORT_SEED, training.COHORT_SIZE = seed, cohort_size
    training.reset()
    fit = training.fitted()
    if fit.pooled.n_stages != 3:
        raise ValueError("This protocol requires the three-stage RA model")
    anchor = QLearningModel(generate_ra_cohort(len(fit.train), seed=anchor_seed), pooling_ridge=DEFAULT_POOLING_RIDGE)
    frozen = FrozenContinuationQ(fit.train, anchor)
    runners = {name: TreatmentRxOrchestrator.legacy_ra() for name in VARIANTS}
    for name, runner in runners.items():
        runner.decision.bma = DiagnosticWeights(name)
    bundles = simulated_bundles(patients, seed=seed + 1)
    rows, failures, probes, exclusions = [], [], [], []
    alpha = simultaneous_alpha(len(TREATMENT_ARMS))
    for index, bundle in enumerate(bundles):
        for variant, runner in runners.items():
            try:
                state = runner.data.build_patient_state(bundle)
                if stage_index(state.stages, fit.pooled.n_stages) < fit.pooled.n_stages-1 and variant in ("dwols_only", "equal_weights"):
                    exclusions.append({"patient_index": index, "variant": variant,
                                       "reason": "immediate dWOLS incompatible with requested sequential serving target"})
                    continue
                card = runner.run(bundle)
                state = runner.data.build_patient_state(bundle)
                estimates = runner.estimation.estimate(state)
                feasible = runner.safety.feasible_arm_names(state, list(estimates[0].q_values))
                decision = runner.decision.decide(state, estimates, feasible_arms=feasible)
                features = model_features(state.stages)
                stage = stage_index(state.stages, fit.pooled.n_stages)
                refs = reference_values(features, stage, fit.pooled.n_stages)
                pairs = [pair_record(runner.decision._pair_contrast(state, a, b, decision.model_weights, alpha), refs)
                         for a, b in combinations(sorted(TREATMENT_ARMS), 2)]
                leader_pairs = [pair_record(test, refs) for test in decision.candidate_contrasts.values()]
                recommended = card.recommended_arm
                alternatives = [a for a in feasible if a != recommended]
                gains = {name: min((values[recommended] - values[a] for a in alternatives), default=None)
                         if recommended else None for name, values in refs.items()}
                gap = continuation_gap(fit.pooled, features, stage)
                rows.append({"patient_index": index, "variant": variant, "stage": stage,
                             "boundary": "terminal" if gap is None else ("near" if gap <= BOUNDARY_GAP else "clear"),
                             "continuation_gap": gap, "weights": decision.model_weights,
                             "status": card.status.value, "recommended_arm": recommended,
                             "minimum_benefit": decision.goal_decision.threshold, "minimum_reference_gains": gains,
                             "false_reference_claim": {name: bool(recommended and (gain is None or gain <= decision.goal_decision.threshold)) for name, gain in gains.items()},
                             "infeasible_recommendation": bool(recommended and recommended not in feasible),
                             "clinical_gate_passed": card.audit_event["validation_gate_passed"],
                             "leader_family_covered": {name: bool(leader_pairs) and all(p["covered"][name] for p in leader_pairs) for name in TARGETS},
                             "pairs": pairs})
            except (ValueError, KeyError, ArithmeticError) as exc:
                failures.append({"patient_index": index, "variant": variant, "type": type(exc).__name__, "error": str(exc)})
    # Fixed histories separate per-profile bias from sampling spread. They do not
    # claim to pass ingestion/safety or represent the served patient distribution.
    learned = runners["learned_weights"]
    weights = learned.decision.bma._weights(learned.estimation.estimate(learned.data.build_patient_state(bundles[0])))
    # Production publishes rounded weights; use exactly that representation.
    weights = {name: round(value, 4) for name, value in weights.items()}
    for label, features in PATIENT_GRID.items():
        for stage in range(fit.pooled.n_stages):
            refs = reference_values(features, stage, fit.pooled.n_stages)
            for variant in (*VARIANTS, "q_frozen_continuation"):
                if stage < fit.pooled.n_stages-1 and variant == "equal_weights":
                    continue  # never manufacture an intermediate mixed-target score
                q_weight = {"q_only": 1.0, "dwols_only": 0.0, "equal_weights": .5,
                            "learned_weights": weights[training.Q_POOLED] / sum(weights.values()),
                            "q_frozen_continuation": 1.0}[variant]
                if stage < fit.pooled.n_stages-1 and variant == "learned_weights":
                    q_weight = 1.0
                for a, b in combinations(sorted(TREATMENT_ARMS), 2):
                    q = (frozen if variant == "q_frozen_continuation" else fit.pooled).contrast(a, b, features, stage, alpha)
                    d_difference = fit.dwols.blip(a, features) - fit.dwols.blip(b, features)
                    d_se = fit.dwols.contrast_standard_error(a, b, features)
                    estimate = q_weight * q.difference + (1 - q_weight) * d_difference
                    se = q_weight * q.standard_error + (1 - q_weight) * d_se
                    margin = normal_critical_value(alpha) * se
                    test = replace(q, difference=estimate, standard_error=se, lower=estimate-margin, upper=estimate+margin)
                    probes.append({"profile": label, "stage": stage, "variant": variant, **pair_record(test, refs)})
    support = {str(stage): dict(Counter(t.stages[stage].arm for t in fit.train if len(t.stages) > stage))
               for stage in range(fit.pooled.n_stages)}
    return {"seed": seed, "assessment_seed": seed + 1, "anchor_seed": anchor_seed,
            "training_patients": len(fit.train), "support": support,
            "rows": rows, "failures": failures, "probes": probes, "target_exclusions": exclusions}


def summarize(replicates, patients):
    service = {}
    for variant in VARIANTS:
        for stage in (None, 1, 2):
            for boundary in (None, "near", "clear", "terminal"):
                selected = [[r for r in fit["rows"] if r["variant"] == variant and
                             (stage is None or r["stage"] == stage) and
                             (boundary is None or r["boundary"] == boundary)] for fit in replicates]
                flat = [r for group in selected for r in group]
                if not flat:
                    continue
                key = f"{variant}/stage={stage}/boundary={boundary}"
                metrics = {}
                for target in TARGETS:
                    rates = [sum(all(p["covered"][target] for p in r["pairs"]) for r in group) /
                             (patients if stage is None and boundary is None else len(group))
                             for group in selected if group or (stage is None and boundary is None)]
                    metrics[target] = {"all_pair_coverage_by_fit": _mean_se(rates),
                                       "leader_family_coverage": sum(r["leader_family_covered"][target] for r in flat) / len(flat),
                                       "false_reference_claims": sum(r["false_reference_claim"][target] for r in flat)}
                service[key] = {"completed": len(flat), "fits_with_rows": sum(bool(g) for g in selected),
                                "recommendations": sum(bool(r["recommended_arm"]) for r in flat),
                                "infeasible_recommendations": sum(r["infeasible_recommendation"] for r in flat),
                                "clinical_gates_passed": sum(r["clinical_gate_passed"] for r in flat),
                                "metrics": metrics}
    groups = defaultdict(list)
    for fit in replicates:
        for probe in fit["probes"]:
            key = (probe["variant"], probe["stage"], probe["profile"], probe["arm"], probe["comparator"])
            groups[key].append(probe)
    fixed = []
    for key, probes in sorted(groups.items()):
        estimates = [p["estimate"] for p in probes]
        mean = sum(estimates) / len(estimates)
        sd = math.sqrt(sum((v-mean)**2 for v in estimates)/(len(estimates)-1)) if len(estimates)>1 else None
        fixed.append({"variant": key[0], "stage": key[1], "profile": key[2], "arm": key[3], "comparator": key[4],
                      "independent_fits": len(probes), "mean_estimate": mean, "empirical_sd": sd,
                      "mean_se": sum(p["se"] for p in probes)/len(probes),
                      "mean_width": sum(p["upper"]-p["lower"] for p in probes)/len(probes),
                      "targets": {t: {"reference": probes[0]["references"][t],
                                      "bias_against_reference": mean-probes[0]["references"][t],
                                      "coverage": _mean_se([float(p["covered"][t]) for p in probes])} for t in TARGETS}})
    return {"serving": service, "fixed_profile_pairs": fixed}


def protocol(replications, patients, cohort_size, base_seed, anchor_seed):
    for name, value in locals().copy().items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    seeds = [base_seed + 2*i for i in range(replications)]
    if anchor_seed in seeds or anchor_seed in [s+1 for s in seeds]:
        raise ValueError("Anchor must be independent of training and assessment seeds")
    return {"version": "target-alignment-v2-semantic-exclusions", "confirmatory": False, "clinical_release": False,
            "replications": replications, "patients": patients, "cohort_size": cohort_size,
            "base_seed": base_seed, "anchor_seed": anchor_seed, "variants": list(VARIANTS),
            "targets": list(TARGETS), "boundary_gap": BOUNDARY_GAP,
            "source_sha256": {str(p.relative_to(Path(__file__).resolve().parents[3])): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sorted(Path(__file__).resolve().parents[2].rglob("*.py"))},
            "limitations": [
                "Intermediate incompatible serving variants and mixed-target probes are excluded, not averaged; saved v1 results remain historical.",
                "Exploratory comparison; no automatic winner selection or threshold changes.",
                "Mean-path reference targets are not exact stochastic optimal treatment values.",
                "Immediate blip is unclipped latent reward, not clipped observed-outcome expectation.",
                "Complete-followup reference changes the dropout estimand, not just the estimator.",
                "Continuation boundary is fitted and evaluated on simulator mean transitions, not a clinical subgroup.",
                "Frozen continuation is conditional on one independent anchor and changes the fitted target.",
                "All-pair intervals retain the production alpha and correlation-bound construction.",
                "Subgroup summaries condition on completed rows; failures are explicit and disqualify reliability claims.",
                "Selection and calibration reuse is reproduced, not repaired by this diagnostic.",
                "No oncology workflows or clinical release gates are enabled."]}


def evaluate(config, workers=2):
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise ValueError("workers must be a positive integer")
    def run(index):
        seed = config["base_seed"] + 2*index
        command = [sys.executable, "-m", "treatmentrx.feedback.target_alignment", "--worker",
                   "--base-seed", str(seed), "--patients", str(config["patients"]),
                   "--cohort-size", str(config["cohort_size"]), "--anchor-seed", str(config["anchor_seed"])]
        try:
            result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=240)
            return json.loads(result.stdout), None
        except (subprocess.SubprocessError, ValueError) as exc:
            return None, {"seed": seed, "type": type(exc).__name__, "error": str(exc), "stderr": getattr(exc, "stderr", None)}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        outcomes = list(pool.map(run, range(config["replications"])))
    results = [r for r, _ in outcomes if r is not None]
    return {"protocol": config, "fits_completed": len(results), "fit_failures": [e for _, e in outcomes if e],
            "patient_variant_failures": sum(len(r["failures"]) for r in results),
            "patient_variant_exclusions": sum(len(r.get("target_exclusions", [])) for r in results),
            "requested_patient_variant_assessments": config["replications"]*config["patients"]*len(VARIANTS),
            "completed_patient_variant_assessments": sum(len(r["rows"]) for r in results),
            "summary": summarize(results, config["patients"]), "replicates": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replications", type=int, default=20)
    parser.add_argument("--patients", type=int, default=20)
    parser.add_argument("--cohort-size", type=int, default=400)
    parser.add_argument("--base-seed", type=int, default=202612000)
    parser.add_argument("--anchor-seed", type=int, default=ANCHOR_SEED)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    config = protocol(args.replications, args.patients, args.cohort_size, args.base_seed, args.anchor_seed)
    if args.worker:
        print(json.dumps(_worker(args.base_seed, args.cohort_size, args.patients, args.anchor_seed), allow_nan=False))
        return
    if args.output:
        if args.output.exists():
            raise FileExistsError("Refusing to overwrite an existing result")
        protocol_path = args.output.with_suffix(".protocol.json")
        with protocol_path.open("x") as stream:
            json.dump(config, stream, indent=2, allow_nan=False)
        print(f"Protocol frozen at {protocol_path}; starting independent refits", file=sys.stderr, flush=True)
    result = evaluate(config)
    if args.output:
        with args.output.open("x") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
        print(json.dumps({"output": str(args.output), "fits_completed": result["fits_completed"],
                          "fit_failures": result["fit_failures"], "patient_variant_failures": result["patient_variant_failures"]}))
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
