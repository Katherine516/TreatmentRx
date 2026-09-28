"""Dose-aware, research-only policy selection with auditable data partitions.

This profile deliberately cannot authorize patient treatment. Selection-aware
resampling below is a stability diagnostic, NOT validated post-selection causal
coverage. Real-data transport, censoring and clinical dose protocols remain gates.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import random
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path

from treatmentrx.estimation.linalg import weighted_least_squares
from treatmentrx.estimation.model_registry import FeatureDesign, MANDATORY, ModelSpec, candidate_registry
from treatmentrx.estimation.propensity import PropensityModel
from treatmentrx.estimation.q_learning import QLearningModel
from treatmentrx.simulation.dose_cohort import (
    ARMS, A_LOW, CATALOG, ESTIMAND, N_STAGES, feasible_actions, synthetic_cohort,
)

SCHEMA_VERSION = "dose-study-v1"
SUPPORT_FLOOR = .05
MIN_LOCAL_COUNT = 5
MIN_SEQUENTIAL_ESS = 10.0  # synthetic screening threshold, not a power calculation
MINIMUM_BENEFIT = .02  # synthetic utility units, not an established clinical MCID


def validate_cohort(cohort):
    if not cohort or len({p.patient_index for p in cohort}) != len(cohort):
        raise ValueError("Cohort must contain unique patients")
    for patient in cohort:
        if patient.censored or len(patient.stages) != N_STAGES:
            raise ValueError("This protocol requires complete two-stage follow-up")
        for j, stage in enumerate(patient.stages):
            FeatureDesign.validate(stage.features)
            if (stage.stage != j + 1 or stage.day != 90 * j or stage.interval_days != 90
                    or stage.arm not in feasible_actions(stage.features, j)
                    or not math.isfinite(stage.outcome)):
                raise ValueError("Invalid decision time, exposure, safety or outcome")


def partitions(cohort, seed):
    validate_cohort(cohort)
    if len(cohort) < 90:
        raise ValueError("At least 90 synthetic patients required for three partitions")
    rows = sorted(cohort, key=lambda p: p.patient_index)
    random.Random(seed).shuffle(rows)
    n = len(rows)
    # Development folds do all feature/model/policy selection. Calibration and
    # final test are never passed to fit_library or select_policy.
    return rows[:int(.6*n)], rows[int(.6*n):int(.8*n)], rows[int(.8*n):]


def folds(cohort, k=3):
    ids = sorted({p.patient_index for p in cohort})
    if len(ids) < k:
        raise ValueError("Insufficient patients for grouped folds")
    # Replicate copies of a bootstrapped patient ALWAYS remain in the same fold.
    allocation = {patient: index % k for index, patient in enumerate(ids)}
    return [([p for p in cohort if allocation[p.patient_index] != j],
             [p for p in cohort if allocation[p.patient_index] == j]) for j in range(k)]


@dataclass
class FittedCandidate:
    spec: ModelSpec
    design: FeatureDesign
    # stage -> action -> [nuisance coefficients, blip coefficients]
    parameters: list[dict[str, list[list[float]]]]

    @property
    def model_id(self):
        return self.spec.model_id

    def values(self, features, stage):
        if type(stage) is not int or not 0 <= stage < N_STAGES:
            raise ValueError("Unknown stage; stage extrapolation is prohibited")
        f, h = self.design.free(features), self.design.blip(features)
        return {arm: sum(x*b for x, b in zip(f, beta)) + sum(x*p for x, p in zip(h, psi))
                for arm, (beta, psi) in self.parameters[stage].items()}

    def recommend(self, features, stage):
        values = self.values(features, stage)
        return max(feasible_actions(features, stage), key=lambda a: values[a])


def fit_propensities(cohort):
    from dataclasses import replace
    design = FeatureDesign.fit(cohort, "history")
    models = []
    for j in range(N_STAGES):
        rows = [replace(p, stages=(p.stages[j],)) for p in cohort]
        model = PropensityModel(rows, arms=ARMS, basis_fn=design.free, feasible_fn=feasible_actions)
        models.append(model)
    return models


def raw_probabilities(model, features, stage):
    # Structural safety exclusions are not positivity violations for a policy
    # restricted to this same menu. Do not use propensity()'s clipped values.
    raw = model.probabilities(features)
    menu = feasible_actions(features, stage)
    total = sum(raw[a] for a in menu)
    if total <= 0:
        raise ValueError("Degenerate behavior policy")
    return {a: raw[a] / total if a in menu else 0.0 for a in ARMS}


def fit_candidate(cohort, spec, propensity_models):
    design = FeatureDesign.fit(cohort, spec.feature_set)
    if spec.algorithm != "dwols_stage":
        model = QLearningModel(cohort, share_blip=spec.algorithm != "q_stage",
                               pooling_ridge=1.0 if spec.algorithm == "q_pooled" else None,
                               blip_ridge=spec.ridge, arms=ARMS, reference_arm=A_LOW,
                               feature_design=design, feasible_actions=feasible_actions,
                               use_ipcw=False, compute_covariance=False)
        parameters = []
        for j in range(N_STAGES):
            beta = model._beta[j*model._n_free:(j+1)*model._n_free]
            parameters.append({a: [list(beta), list(model.blip_parameters(a, j).values())] for a in ARMS})
        return FittedCandidate(spec, design, parameters)
    # Multi-action dynamic WOLS: generalized overlap weights h(X)/p(A|X),
    # h=1/sum(1/p). Sequential pseudo-outcomes, not pooled immediate rewards.
    # Penalization means no exact finite-sample double-robustness claim is made.
    params = [{} for _ in range(N_STAGES)]
    fitted = FittedCandidate(spec, design, params)
    nf, nh = len(design.free_names), len(design.blip_names)
    for j in reversed(range(N_STAGES)):
        rows, targets, weights = [], [], []
        for patient in cohort:
            s = patient.stages[j]
            f, h = design.free(s.features), design.blip(s.features)
            rows.append(f + [value if s.arm == a else 0.0 for a in ARMS[1:] for value in h])
            future = 0.0
            if j + 1 < N_STAGES:
                x = patient.stages[j + 1].features
                future = max(fitted.values(x, j + 1)[a] for a in feasible_actions(x, j + 1))
            targets.append(s.outcome + future)
            p = raw_probabilities(propensity_models[j], s.features, j)
            overlap = 1 / sum(1 / max(p[a], 1e-12) for a in feasible_actions(s.features, j))
            weights.append(overlap / max(p[s.arm], 1e-12))
        coefficients = weighted_least_squares(rows, targets, weights, ridge=spec.ridge)
        params[j] = {A_LOW: [coefficients[:nf], [0.0]*nh]}
        for i, arm in enumerate(ARMS[1:]):
            params[j][arm] = [coefficients[:nf], coefficients[nf+i*nh:nf+(i+1)*nh]]
    return fitted


def fit_library(cohort, specs):
    propensity = fit_propensities(cohort)
    return {s.model_id: fit_candidate(cohort, s, propensity) for s in specs}, propensity


def policy_options(specs):
    singles = {s.model_id: {s.model_id: 1.0} for s in specs}
    # Model voting is a policy in its own right. It is evaluated, not treated as
    # a posterior over coefficients or as an average of incompatible Q targets.
    singles["balanced_vote"] = {s.model_id: 1 / len(specs) for s in specs}
    for action in ARMS:
        singles["fixed:" + action] = {"fixed:" + action: 1.0}
    return singles


def choose(models, weights, features, stage):
    if type(stage) is not int or stage not in range(N_STAGES):
        raise ValueError("Stage must be an integer in the study horizon")
    _validate_weights(weights, models)
    menu = feasible_actions(features, stage)
    votes = {a: 0.0 for a in menu}
    for model_id, weight in weights.items():
        if model_id.startswith("fixed:"):
            action = model_id.removeprefix("fixed:")
            action = action if action in menu else A_LOW
        else:
            action = models[model_id].recommend(features, stage)
        votes[action] += weight
    return max(menu, key=lambda a: votes[a])


def nuisance_model(models):
    """Prespecified ordering, independent of dictionary/serialization order."""
    algorithms = ("q_shared", "q_pooled", "q_stage", "dwols_stage")
    features = ("clinical", "demographic", "history", "nonlinear")
    if not models:
        raise ValueError("No outcome nuisance model available")
    return min(models.values(), key=lambda m: (algorithms.index(m.spec.algorithm),
               features.index(m.spec.feature_set), m.model_id))


def effective_size(weights):
    denominator = sum(w*w for w in weights)
    return sum(weights)**2 / denominator if denominator else 0.0


def benchmark_fallbacks(weights, features, stage):
    menu = feasible_actions(features, stage)
    return [dict(policy=key, requested_action=key.removeprefix("fixed:"),
                 actual_action=A_LOW, reason="prespecified synthetic benchmark low-dose fallback")
            for key, weight in weights.items() if weight > 0 and key.startswith("fixed:")
            and key.removeprefix("fixed:") not in menu]


def evaluate_policy(cohort, models, propensity, weights, outcome_model=None):
    """Sequential DR recursion, one score per patient, estimated raw propensities.

    The Q nuisance need not equal the evaluated policy's Q for DR identification
    with correct propensities. We use one named outcome model (not coefficient
    averaging). Poor overlap is reported and never silently clipped away.
    """
    if not cohort:
        raise ValueError("Policy evaluation requires held-out patients")
    nuisance = outcome_model if outcome_model is not None else nuisance_model(models)
    if outcome_model is not None:
        from treatmentrx.estimation.policy_evaluation import policy_fingerprint
        if outcome_model.policy_fingerprint != policy_fingerprint(models, weights):
            raise ValueError("Outcome model targets a different continuation policy")
        if {p.patient_index for p in cohort} & outcome_model.fitted_patient_ids:
            raise ValueError("Outcome-model fitting patients may not enter held-out policy evaluation")
    scores, path_weights = [], []
    low_support = fallback_count = 0
    for patient in cohort:
        dr, path = 0.0, 1.0
        for j in reversed(range(N_STAGES)):
            s = patient.stages[j]
            action = choose(models, weights, s.features, j)
            fallback_count += bool(benchmark_fallbacks(weights, s.features, j))
            p = raw_probabilities(propensity[j], s.features, j)
            low_support += p[action] < SUPPORT_FLOOR
            if action == s.arm and p[s.arm] <= 1e-12:
                raise ValueError("Observed action has zero fitted probability")
            ratio = 1.0 / p[s.arm] if action == s.arm else 0.0
            q = nuisance.values(s.features, j)
            dr = q[action] + ratio * (s.outcome + dr - q[s.arm])
            path *= ratio
        scores.append(dr)
        path_weights.append(path)
    mean = statistics.mean(scores)
    se = statistics.stdev(scores) / math.sqrt(len(scores)) if len(scores) > 1 else None
    ess = effective_size(path_weights)
    return dict(value=mean, standard_error=se, n=len(scores),
                sequential_ess=ess, sequential_support_passed=ess >= MIN_SEQUENTIAL_ESS,
                matching_trajectories=sum(w > 0 for w in path_weights),
                benchmark_fallback_decisions=fallback_count,
                nuisance_model_id=nuisance.model_id if outcome_model is None else "fixed-policy-fqe:" + outcome_model.policy_fingerprint,
                nuisance_target="working greedy-Q nuisance" if outcome_model is None else outcome_model.target,
                propensity_converged=all(p.fit.converged for p in propensity),
                low_support_decisions=low_support, scores=scores, path_weights=path_weights)


def select_policy(cohort, specs, k=3):
    options = policy_options(specs)
    scores = {name: [] for name in options}
    diagnostics = {name: 0 for name in options}
    path_weights = {name: [] for name in options}
    failures = {name: [] for name in options}
    prop_converged = True
    for train, validation in folds(cohort, k):
        models, propensity = fit_library(train, specs)
        for name, weights in options.items():
            try:
                result = evaluate_policy(validation, models, propensity, weights)
            except ValueError as error:
                failures[name].append(str(error))
                continue
            scores[name].extend(result["scores"])
            diagnostics[name] += result["low_support_decisions"]
            path_weights[name].extend(result["path_weights"])
            prop_converged = prop_converged and result["propensity_converged"]
    table = {}
    for name, values in scores.items():
        mean = statistics.mean(values) if values and not failures[name] else None
        se = statistics.stdev(values) / math.sqrt(len(values)) if len(values) > 1 and not failures[name] else None
        # Conservative selection objective, NOT a post-selection confidence bound.
        table[name] = dict(value=mean, standard_error=se, selection_score=mean-se if se is not None else None,
                           evaluation_failures=failures[name],
                           low_support_decisions=diagnostics[name],
                           sequential_ess=effective_size(path_weights[name]),
                           matching_trajectories=sum(w > 0 for w in path_weights[name]),
                           propensity_converged=prop_converged)
    eligible = [name for name in table if not table[name]["evaluation_failures"]
                and table[name]["selection_score"] is not None and table[name]["low_support_decisions"] == 0
                and table[name]["sequential_ess"] >= MIN_SEQUENTIAL_ESS and prop_converged]
    # If every policy has a support violation, retain the prespecified reference
    # benchmark for reporting only. It must not acquire a treatment authorization.
    winner = max(eligible, key=lambda name: table[name]["selection_score"]) if eligible else "fixed:" + A_LOW
    table[winner]["selection_support_passed"] = bool(eligible)
    return winner, options[winner], table


def nested_evaluation(development, specs, k=3):
    scores, selections = [], []
    for train, heldout in folds(development, k):
        winner, weights, _ = select_policy(train, specs, k)
        models, propensity = fit_library(train, specs)
        result = evaluate_policy(heldout, models, propensity, weights)
        scores.extend(result["scores"])
        selections.append(winner)
    return dict(value=statistics.mean(scores), n=len(scores), outer_winners=selections,
                standard_error=statistics.stdev(scores)/math.sqrt(len(scores)),
                interpretation="Diagnostic nested estimate; folds share training data, SE is descriptive")


@dataclass
class StudyBundle:
    models: dict[str, FittedCandidate]
    weights: dict[str, float]
    propensity: list
    development: list
    manifest: dict
    bootstrap_policies: list

    def decide(self, features, stage=0, minimum_benefit=MINIMUM_BENEFIT):
        if type(stage) is not int or stage not in range(N_STAGES) or not math.isfinite(minimum_benefit) or minimum_benefit < 0:
            raise ValueError("Invalid stage or minimum-benefit threshold")
        FeatureDesign.validate(features)
        menu = feasible_actions(features, stage)
        raw = raw_probabilities(self.propensity[stage], features, stage)
        design = nuisance_model(self.models).design
        query = design.free(features)[1:]
        neighborhood = []
        for p in self.development:
            s = p.stages[stage]
            row = design.free(s.features)[1:]
            distance = math.sqrt(sum((a-b)**2 for a, b in zip(query, row))/len(query))
            if distance <= 1.0:
                neighborhood.append(s)
        support = {a: dict(raw_propensity=raw[a], local_count=sum(s.arm == a for s in neighborhood),
                           feasible=a in menu) for a in ARMS}
        for a in ARMS:
            local_weights = [1 / max(raw_probabilities(self.propensity[stage], s.features, stage)[a], 1e-12)
                             for s in neighborhood if s.arm == a]
            denom = sum(w*w for w in local_weights)
            support[a]["local_effective_count"] = sum(local_weights)**2 / denom if denom else 0.0
        supported = [a for a in menu if raw[a] >= SUPPORT_FLOOR
                     and support[a]["local_count"] >= MIN_LOCAL_COUNT
                     and support[a]["local_effective_count"] >= MIN_LOCAL_COUNT]
        outside = [name for name in MANDATORY if not
                   min(p.stages[stage].features[name] for p in self.development) <= features[name] <=
                   max(p.stages[stage].features[name] for p in self.development)]
        selected = choose(self.models, self.weights, features, stage)
        proposals = {key: {"action": model.recommend(features, stage),
                          "values_to_go": model.values(features, stage),
                          "continuation_target": key + ":own-safe-greedy-policy"}
                     for key, model in self.models.items()}
        resample_counts = {a: 0 for a in ARMS}
        for models, weights in self.bootstrap_policies:
            resample_counts[choose(models, weights, features, stage)] += 1
        reasons = ["Synthetic study only: no real-data validation",
                   "Post-selection simultaneous effect intervals have not been coverage-validated"]
        if outside:
            reasons.append("Covariates outside training range: " + ", ".join(outside))
        if set(supported) != set(menu):
            reasons.append("At least one feasible dose lacks local count or raw propensity support")
        if not self.manifest["oof_policy_ranking"][self.manifest["winner"]].get("selection_support_passed", False):
            reasons.append("Development selection failed support checks; candidate is a reporting benchmark only")
        if self.manifest["locked_final_test"]["sequential_ess"] < MIN_SEQUENTIAL_ESS:
            reasons.append("Locked-test sequential effective sample size is below the prespecified screening threshold")
        if not all(p.fit.converged for p in self.propensity):
            reasons.append("At least one propensity fit did not converge")
        # The minimum-benefit rule cannot be passed using votes, model spread,
        # outcome RMSE or bootstrap selection frequency as effect intervals.
        return dict(status="review", research_only=True, recommended_action=None,
                    research_candidate=selected, feasible_actions=list(menu),
                    supported_actions=supported, support=support, reasons=reasons,
                    minimum_benefit_rule=dict(delta=minimum_benefit, strict_greater_than=True,
                         required_comparators=[a for a in menu if a != selected],
                         simultaneous_lower_bounds=None, passed=False),
                    model_proposals=proposals, frozen_weights=dict(self.weights),
                    bootstrap_selection_counts=resample_counts,
                    bootstrap_replicates=len(self.bootstrap_policies),
                    benchmark_fallbacks=benchmark_fallbacks(self.weights, features, stage),
                    uncertainty_note="Selection stability is not a causal confidence interval",
                    safety_note="Dose constraints applied in Bellman targets and final menu; benchmark fallbacks are explicit, never clinical recommendations",
                    estimand_fingerprint=ESTIMAND.fingerprint)


def train_study(n=360, seed=42, bootstrap=20, nested=True, specs=None):
    if bootstrap < 0:
        raise ValueError("Bootstrap replicate count cannot be negative")
    specs = tuple(candidate_registry() if specs is None else specs)
    if not specs:
        raise ValueError("Empty candidate registry")
    if len({s.model_id for s in specs}) != len(specs):
        raise ValueError("Duplicate model IDs")
    cohort = synthetic_cohort(n, seed)
    development, calibration, final_test = partitions(cohort, seed + 1)
    winner, weights, ranking = select_policy(development, specs)
    nested_result = nested_evaluation(development, specs) if nested else {"status": "not_run"}
    models, propensity = fit_library(development, specs)
    # No calibration tuning: utility is continuous, so Brier/ECE for binary
    # response would be the wrong endpoint. Report observed-action residuals.
    residuals = []
    nuisance = nuisance_model(models)
    for p in calibration:
        s = p.stages[-1]
        residuals.append(s.outcome - nuisance.values(s.features, N_STAGES-1)[s.arm])
    calibration_result = dict(n=len(residuals), terminal_observed_action_rmse=math.sqrt(
        statistics.mean(r*r for r in residuals)), terminal_bias=statistics.mean(residuals),
        effect_interval_calibrated=False, scope="terminal outcome diagnostic, not counterfactual coverage")
    calibration_result["nuisance_model_id"] = nuisance.model_id
    calibration_result["per_model"] = {}
    for key, model in models.items():
        errors = [p.stages[-1].outcome - model.values(p.stages[-1].features, N_STAGES-1)[p.stages[-1].arm]
                  for p in calibration]
        calibration_result["per_model"][key] = dict(terminal_rmse=math.sqrt(statistics.mean(e*e for e in errors)),
                                                  terminal_bias=statistics.mean(errors))
    draws, failures = [], []
    rng = random.Random(seed + 97)
    # Full development-procedure resampling, including preprocessing and OOF
    # model/weight selection. Keep duplicate patients grouped in validation.
    for b in range(bootstrap):
        sample = [rng.choice(development) for _ in development]
        try:
            _, bw, _ = select_policy(sample, specs)
            bm, _ = fit_library(sample, specs)
            draws.append((bm, bw))
        except ValueError as exc:
            failures.append(dict(replicate=b, error=str(exc)))
    # Single locked evaluation AFTER all development decisions are frozen.
    test = evaluate_policy(final_test, models, propensity, weights)
    test.pop("scores")
    test.pop("path_weights")
    test["evaluation_target"] = "frozen research candidate policy, NOT the all-review clinical release policy"
    manifests = {name: [p.patient_index for p in part] for name, part in
                 (("development", development), ("calibration", calibration), ("final_test", final_test))}
    manifest = dict(schema=SCHEMA_VERSION, seed=seed, synthetic=True,
                    estimand=ESTIMAND.as_dict(), catalog=[asdict(a) | {"action_id": a.action_id} for a in CATALOG],
                    registry=[asdict(s) | {"model_id": s.model_id} for s in specs],
                    partitions=manifests, development_cv_folds=3, winner=winner,
                    oof_policy_ranking=ranking, nested_selection_evaluation=nested_result,
                    calibration=calibration_result, locked_final_test=test,
                    final_test_used_for_selection=False, bootstrap_requested=bootstrap,
                    bootstrap_failures=failures, policy_ensemble="OOF-evaluated weighted votes, never coefficient averaging",
                    propensity_converged=[p.fit.converged for p in propensity],
                    clinical_release=False, minimum_benefit=MINIMUM_BENEFIT,
                    minimum_sequential_ess=MIN_SEQUENTIAL_ESS,
                    limitations=["Fictional actions and synthetic utility only", "No censoring, rescue or death model in this profile",
                       "Selection bootstrap is descriptive; no validated nonregular simultaneous inference",
                       "Fixed global policy weights; patient-specific gating not implemented",
                       "No independent clinical cohort or prospective validation",
                       "Local support checks cannot establish exchangeability or rule out unmeasured confounding"])
    manifest["study_id"] = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()[:16]
    return StudyBundle(models, weights, propensity, development, manifest, draws)


def example_patient():
    return dict(activity=.82, age=54.0, sex=1.0, prior_response=.35, renal=.72, toxicity=.18)


def _encode_models(models):
    return {key: dict(spec=asdict(m.spec), design=asdict(m.design), parameters=m.parameters)
            for key, m in models.items()}


def _decode_models(payload):
    result = {}
    for key, data in payload.items():
        spec, design = ModelSpec(**data["spec"]), FeatureDesign(**data["design"])
        params = data["parameters"]
        if (key != spec.model_id or design.feature_set != spec.feature_set
                or set(design.means) != set(MANDATORY) or set(design.scales) != set(MANDATORY)
                or any(not math.isfinite(v) for v in design.means.values())
                or any(not math.isfinite(v) or v <= 0 for v in design.scales.values())
                or len(params) != N_STAGES):
            raise ValueError("Invalid model identity or preprocessing")
        for stage in params:
            if set(stage) != set(ARMS):
                raise ValueError("Artifact action menu mismatch")
            for beta, psi in stage.values():
                if (len(beta) != len(design.free_names) or len(psi) != len(design.blip_names)
                        or any(not math.isfinite(v) for v in beta + psi)):
                    raise ValueError("Invalid model parameter dimensions or values")
        result[key] = FittedCandidate(spec, design, params)
    if not result:
        raise ValueError("Empty fitted library")
    return result


def _validate_weights(weights, models):
    options = set(models) | {"fixed:" + a for a in ARMS}
    if (not weights or set(weights) - options or any(not math.isfinite(w) or w < 0 for w in weights.values())
            or not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-9)):
        raise ValueError("Invalid frozen policy weights")


def save_bundle(bundle, path):
    """Portable JSON, no pickle/code execution. Contains synthetic rows only."""
    data = dict(schema=SCHEMA_VERSION, manifest=bundle.manifest, weights=bundle.weights,
                models=_encode_models(bundle.models), development=[asdict(p) for p in bundle.development],
                propensity=[dict(design=asdict(p.basis_fn.__self__), fit=asdict(p.fit)) for p in bundle.propensity],
                bootstrap=[dict(models=_encode_models(models), weights=weights)
                           for models, weights in bundle.bootstrap_policies])
    checksum = hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()
    Path(path).write_text(json.dumps(dict(sha256=checksum, data=data), indent=2, allow_nan=False), encoding="utf-8")


def load_bundle(path):
    """Integrity is reproducibility, not clinical approval or a security signature."""
    from treatmentrx.estimation.propensity import PropensityFit
    from treatmentrx.simulation.ra_cohort import CohortStage, CohortTrajectory
    envelope = json.loads(Path(path).read_text(encoding="utf-8"))
    data = envelope["data"]
    checksum = hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()
    if checksum != envelope["sha256"] or data["schema"] != SCHEMA_VERSION:
        raise ValueError("Artifact integrity/schema mismatch")
    manifest = data["manifest"]
    expected_catalog = json.loads(json.dumps([asdict(a) | {"action_id": a.action_id} for a in CATALOG]))
    if (manifest["estimand"] != ESTIMAND.as_dict() or manifest["synthetic"] is not True
            or manifest["clinical_release"] is not False or manifest["catalog"] != expected_catalog):
        raise ValueError("Artifact is not this synthetic study protocol")
    models = _decode_models(data["models"])
    registry = manifest["registry"]
    expected_registry = {key: asdict(model.spec) | {"model_id": key} for key, model in models.items()}
    if (len(registry) != len(models) or {row["model_id"]: row for row in registry} != expected_registry
            or manifest["winner"] not in policy_options(tuple(m.spec for m in models.values()))
            or data["weights"] != policy_options(tuple(m.spec for m in models.values()))[manifest["winner"]]):
        raise ValueError("Artifact registry or frozen policy disagrees with its manifest")
    _validate_weights(data["weights"], models)
    development = [CohortTrajectory(p["patient_index"], tuple(CohortStage(**s) for s in p["stages"]),
                                     p["censored"], p["censoring_reason"]) for p in data["development"]]
    validate_cohort(development)
    parts = manifest["partitions"]
    groups = [set(parts[name]) for name in ("development", "calibration", "final_test")]
    if (any(not group for group in groups)
            or any(len(groups[i]) != len(parts[name]) for i, name in enumerate(("development", "calibration", "final_test")))
            or any(groups[i] & groups[j] for i in range(3) for j in range(i))
            or groups[0] != {p.patient_index for p in development}):
        raise ValueError("Artifact has overlapping or mismatched patient partitions")
    props = []
    for record in data["propensity"]:
        design = FeatureDesign(**record["design"])
        model = object.__new__(PropensityModel)
        model.arms, model.reference = ARMS, A_LOW
        model.basis_fn, model.feasible_fn = design.free, feasible_actions
        model.fit = PropensityFit(**record["fit"])
        if (model.fit.reference != A_LOW or set(model.fit.coefficients) != set(ARMS[1:])
                or any(len(beta) != len(design.free_names) or any(not math.isfinite(v) for v in beta)
                       for beta in model.fit.coefficients.values())):
            raise ValueError("Invalid propensity artifact")
        props.append(model)
    if len(props) != N_STAGES:
        raise ValueError("Missing stage propensity model")
    draws = []
    for draw in data["bootstrap"]:
        fitted = _decode_models(draw["models"])
        if set(fitted) != set(models):
            raise ValueError("Bootstrap library differs from the frozen registry")
        _validate_weights(draw["weights"], fitted)
        draws.append((fitted, draw["weights"]))
    return StudyBundle(models, data["weights"], props, development, manifest, draws)


def write_report(bundle, output):
    """Render actual fitted outputs, never hand-scripted model votes."""
    path = Path(output)
    if path.suffix.lower() != ".html":
        raise ValueError("Case report output must have an .html extension")
    decision = bundle.decide(example_patient())
    labels = {a.action_id: a.label for a in CATALOG}
    rows = "".join("<tr><td>" + html.escape(key) + "</td><td>" + html.escape(labels[p["action"]]) +
                   "</td><td>" + html.escape(json.dumps(p["values_to_go"])) + "</td></tr>"
                   for key, p in decision["model_proposals"].items())
    body = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>TreatmentRx dose-aware case study</title>
<style>body{{max-width:1100px;margin:40px auto;padding:0 24px;font:16px/1.6 system-ui;color:#183044}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{padding:10px;border:1px solid #ccd7df;text-align:left;overflow-wrap:anywhere}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f8;padding:16px}}.notice{{border-left:5px solid #aa6200;padding:16px;background:#fff4dd}}
</style><h1>Dose-aware treatment-policy case study</h1>
<p class="notice">Synthetic research only. Fictional drugs and doses are not prescribing instructions.
The result is REVIEW, not a treatment recommendation. No independent clinical validation exists.</p>
<h2>1. Target and exposure</h2><p>Two 90-day stages; maximize cumulative response-minus-toxicity utility.
Fictional A at 5 mg and 10 mg are different actions from ingestion through model fitting and safety checks.</p>
<h2>2. Patient at the decision point</h2><pre>{html.escape(json.dumps(example_patient(), indent=2))}</pre>
<p>All values precede this decision. Mandatory adjustment covariates remain in every model; only the effect-modifier basis varies.</p>
<h2>3. Independent model proposals</h2><p>Raw values-to-go are not probabilities and have model-specific future policies.
They are not averaged across incompatible targets. The agent selects an OOF-evaluated policy, including a balanced-vote alternative.</p>
<table><tr><th>Unique model</th><th>Proposed regimen</th><th>Raw values by action ID</th></tr>{rows}</table>
<h2>4. Selected policy, dose support and uncertainty</h2><p>Research candidate: <strong>{html.escape(labels[decision['research_candidate']])}</strong>.</p>
<pre>{html.escape(json.dumps({k:v for k,v in decision.items() if k != 'model_proposals'}, indent=2))}</pre>
<h2>5. Evaluation and reproducibility</h2><p>Patient-disjoint development CV, separate terminal-outcome diagnostics,
and a locked final test. Final-test outcomes never choose the model. Bootstrap resamples re-run model selection;
selection frequencies do not establish coverage of treatment-effect intervals.</p>
<pre>{html.escape(json.dumps(bundle.manifest, indent=2))}</pre>
<h2>6. Clinical release requirements</h2><p>A real dose-resolved longitudinal cohort, clinician-approved action catalog,
adequate overlap, external validation, selection-aware simultaneous interval coverage studies (including near ties),
and prospective shadow evaluation remain necessary. The strict lower-bound &gt; minimum-benefit rule stays fail-closed.</p>
</html>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(dict(manifest=bundle.manifest, decision=decision), indent=2), encoding="utf-8")
    save_bundle(bundle, path.with_suffix(".model.json"))
    return path
