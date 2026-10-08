"""Cross-fitted augmentation of missing continuation for one frozen policy.

The augmentation targets missing next-state value, conditional on current
observed outcome/events. It does not make recursively fitted policy values
globally doubly robust or confer validated post-selection intervals.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
import random
from statistics import mean, stdev

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.benefit_assignment import fit_assignment, fold_number
from treatmentrx.estimation.linalg import weighted_least_squares
from treatmentrx.estimation.patient_benefit import (
    ACTION_SUPPORT_FLOOR, OBSERVATION_FLOOR, SPECS, BenefitModel,
    ObservationModel, _fit_actions, dot, fit_evaluator,
)
from treatmentrx.patient_benefit import BenefitTarget, design, feasible_actions, validate_cohort
from treatmentrx.estimation.selection_precision import select_by_paired_risk


def bridge_design(visit, policy=None):
    # These are observed before next-visit loss, not treatment-decision inputs.
    indicators = [float(visit.action == a) for a in TREATMENT_ARMS[1:]]
    toxic = float("serious_toxicity" in visit.events)
    values = (design(visit.state, "nonlinear") + indicators +
            [visit.utility, toxic, float("progression" in visit.events), visit.utility*(visit.state.features["das28"]-5)/2] +
            [toxic*x for x in indicators])
    if policy is not None:
        # Current-state proxy for NEXT-stage switching surfaces. No next_state
        # is read, including for records whose next visit was lost. The frozen
        # policy is learned on a disjoint cohort. This is not a true future margin.
        stage = min(visit.stage+1, 2)
        basis = design(visit.state, policy.specification)
        scores = {a: dot(basis, policy.parameters[stage][TREATMENT_ARMS.index(a)])
                  for a in feasible_actions(visit.state)}
        if not scores:
            raise ValueError("No feasible action for the boundary proxy")
        anchor = scores[next(a for a in TREATMENT_ARMS if a in scores)]
        differences = [scores.get(a, anchor)-anchor for a in TREATMENT_ARMS[1:]]
        ordered = sorted(scores.values(), reverse=True)
        values += differences + [max(0., x) for x in differences] + [
            ordered[0]-ordered[1] if len(ordered) > 1 else 0., max(scores.values())]
    return values


def augmentation(reward, predicted_future, observed_future, probability, terminal=False):
    if terminal:
        return reward
    return reward + predicted_future + (0. if observed_future is None else (observed_future-predicted_future)/max(OBSERVATION_FLOOR, probability))


def fit_bridge(visits, next_parameters, policy, stage, specification, boundary_aware=False):
    observed = [v for v in visits if v.followup == "next_observed"]
    if len(observed) <= (44 if boundary_aware else 32):
        raise ValueError("Insufficient observed transitions for the continuation bridge")
    targets = [dot(design(v.next_state, specification), next_parameters[TREATMENT_ARMS.index(policy.choose(v.next_state, stage+1))]) for v in observed]
    return tuple(weighted_least_squares([bridge_design(v, policy if boundary_aware else None) for v in observed], targets, [1.]*len(observed), ridge=4.))


def visit_target(visit, parameters, bridge, observation, policy, specification, boundary_aware=False):
    if visit.followup in ("clinical_terminal", "horizon_end"):
        return visit.utility
    predicted = dot(bridge_design(visit, policy if boundary_aware else None), bridge)
    future = None
    if visit.followup == "next_observed":
        future = dot(design(visit.next_state, specification), parameters[visit.stage+1][TREATMENT_ARMS.index(policy.choose(visit.next_state, visit.stage+1))])
    return augmentation(visit.utility, predicted, future, observation.probability(visit))


@dataclass(frozen=True)
class AugmentedModel:
    base: BenefitModel
    bridges: tuple
    diagnostics: dict

    @property
    def target(self):
        return self.base.target

    @property
    def specification(self):
        return self.base.specification

    @property
    def observation(self):
        return self.base.observation

    @property
    def policy(self):
        return self.base.policy

    def values(self, state, stage, target=None):
        return self.base.values(state, stage, target)

    def pseudo_outcome(self, visit):
        return visit_target(visit, self.base.parameters, self.bridges[visit.stage], self.observation, self.policy, self.specification,
                            self.diagnostics.get("boundary_aware", False))


def _nuisance(data, policy, boundary_aware=False):
    observation = ObservationModel(data)
    parameters, bridges = [None]*3, [None]*3
    for stage in reversed(range(3)):
        visits = [v for p in data for v in p.visits if v.stage == stage]
        if stage < 2:
            bridges[stage] = fit_bridge(visits, parameters[stage+1], policy, stage, "nonlinear", boundary_aware)
        targets = [visit_target(v, parameters, bridges[stage], observation, policy, "nonlinear", boundary_aware) for v in visits]
        parameters[stage] = _fit_actions(visits, targets, "nonlinear")
    return parameters, bridges, observation


def fit_augmented_candidates(training, policy, origin_ids=None, boundary_aware=False):
    validate_cohort(training)
    if set(policy.development_ids) & {p.patient_id for p in training}:
        raise ValueError("Policy development overlaps continuation training")
    origins = origin_ids if origin_ids is not None else {p.patient_id: p.patient_id for p in training}
    if set(origins) != {p.patient_id for p in training} or any(not isinstance(x, str) or not x for x in origins.values()):
        raise ValueError("Complete original patient grouping required")
    if set(origins.values()) & set(policy.development_ids):
        raise ValueError("Original patient groups overlap policy development")
    targets, audits = {}, []
    for fold in range(2):
        train = [p for p in training if fold_number(origins[p.patient_id], 2) != fold]
        heldout = [p for p in training if fold_number(origins[p.patient_id], 2) == fold]
        validate_cohort(train)
        validate_cohort(heldout)
        fitted, bridges, observation = _nuisance(train, policy, boundary_aware)
        train_groups, heldout_groups = ({origins[p.patient_id] for p in train}, {origins[p.patient_id] for p in heldout})
        if train_groups & heldout_groups:
            raise ValueError("Patient grouping leaked across nuisance folds")
        audits.append({"fold": fold, "training_patients": len(train), "heldout_patients": len(heldout),
                       "training_groups": sorted(train_groups), "heldout_groups": sorted(heldout_groups),
                       "observation": observation.diagnostics})
        for patient in heldout:
            for visit in patient.visits:
                targets[(patient.patient_id, visit.stage)] = visit_target(visit, fitted, bridges[visit.stage], observation, policy, "nonlinear", boundary_aware)
    observation = ObservationModel(training)
    models = {}
    for specification in SPECS:
        parameters = []
        for stage in range(3):
            rows = [(p.patient_id, v) for p in training for v in p.visits if v.stage == stage]
            parameters.append(_fit_actions([v for _, v in rows], [targets[(i, stage)] for i, _ in rows], specification))
        bridges = tuple(fit_bridge([v for p in training for v in p.visits if v.stage == stage],
                                  parameters[stage+1], policy, stage, specification, boundary_aware) if stage < 2 else None for stage in range(3))
        base = BenefitModel(BenefitTarget(policy.fingerprint), policy, specification, tuple(parameters),
                            tuple(sorted(p.patient_id for p in training)), observation, ())
        models[specification] = AugmentedModel(base, bridges, {"folds": audits,
            "method": "cross_fitted_missing_continuation_augmentation", "bridge_terms": 44 if boundary_aware else 32, "bridge_ridge": 4.,
            "boundary_aware": boundary_aware, "boundary_scope": "current_state_next_policy_margin_proxy_not_unobserved_next_state",
            "bootstrap_grouping": "original_patient_identity", "global_double_robustness_claim": False})
    return models


def assert_partitions(training, validation, policy, assignment):
    validate_cohort(training)
    validate_cohort(validation)
    groups = [{p.patient_id for p in training}, {p.patient_id for p in validation},
              set(policy.development_ids), set(assignment.development_ids)]
    if any(a & b for i, a in enumerate(groups) for b in groups[i+1:]):
        raise ValueError("Policy, assignment development, training and selection partitions must be disjoint")


def select_candidates(models, validation, policy, assignment_model, augmented=False,
                      selection_rule="minimum_risk"):
    nuisance = models["nonlinear"]
    for model in models.values():
        BenefitTarget(policy.fingerprint).assert_compatible(model.target)
    scores = {name: [] for name in SPECS}
    support_failures, minimum = 0, 1.
    for patient in validation:
        visit = patient.visits[0]
        ps = assignment_model.probabilities(visit.state)
        menu = feasible_actions(visit.state)
        minimum = min(minimum, *(ps[a] for a in menu))
        if min(ps[a] for a in menu) < ACTION_SUPPORT_FLOOR:
            support_failures += 1
            continue
        q = nuisance.values(visit.state, 0)
        if augmented:
            pseudo_outcome = nuisance.pseudo_outcome(visit)
        else:
            future = (nuisance.values(visit.next_state, 1)[policy.choose(visit.next_state, 1)] /
                      max(OBSERVATION_FLOOR, nuisance.observation.probability(visit))) if visit.followup == "next_observed" else 0.
            pseudo_outcome = visit.utility+future
        pseudo = {a: q[a]+(pseudo_outcome-q[a])/ps[a] if a == visit.action else q[a] for a in menu}
        pairs = [(a, b) for i, a in enumerate(menu) for b in menu[i+1:]]
        for name, model in models.items():
            prediction = model.values(visit.state, 0)
            scores[name].append(mean(((prediction[a]-prediction[b])-(pseudo[a]-pseudo[b]))**2 for a, b in pairs))
    if support_failures:
        raise ValueError(f"Selection target unsupported for {support_failures}/{len(validation)} patients; no post hoc trimming")
    risks = {name: mean(values) for name, values in scores.items()}
    differences = [x-y for x, y in zip(scores["nonlinear"], scores["linear"])]
    selected, precision = select_by_paired_risk(scores, "linear", selection_rule)
    return models[selected], {"selected": selected, "contrast_risk": risks,
        "nonlinear_minus_linear_risk": mean(differences),
        "paired_risk_difference_se": stdev(differences)/len(differences)**.5 if len(differences) > 1 else None,
        "min_raw_assignment_probability": minimum, "support_failures": 0,
        "selection_patients": len(validation), "target_fingerprint": nuisance.target.fingerprint,
        "selection_precision": precision}


def fit_variants(training, validation, policy, assignment, origin_ids=None):
    """Three paired ablations, with failures kept separate by method."""
    from treatmentrx.estimation.benefit_assignment import AssignmentSpec
    assert_partitions(training, validation, policy, assignment)
    if origin_ids is not None and set(origin_ids.values()) & (set(assignment.development_ids) | set(policy.development_ids) | {p.patient_id for p in validation}):
        raise ValueError("Original training identities overlap a reserved partition")
    results = {}
    try:
        old_models = {s: fit_evaluator(training, policy, s) for s in SPECS}
    except (ValueError, ArithmeticError) as exc:
        old_models = None
        for name in ("baseline", "stable_assignment"):
            results[name] = {"status": "fit_failed", "error": str(exc)}
    assignment_models = {}
    for name, spec in (("baseline", AssignmentSpec()), ("stable", assignment.specification)):
        try:
            assignment_models[name] = fit_assignment(training, spec)
        except (ValueError, ArithmeticError) as exc:
            assignment_models[name] = exc
    for name in ("baseline", "stable_assignment", "augmented_continuation"):
        if name in results:
            continue
        try:
            fitted_assignment = assignment_models["baseline" if name == "baseline" else "stable"]
            if isinstance(fitted_assignment, Exception):
                raise fitted_assignment
            models = fit_augmented_candidates(training, policy, origin_ids) if name == "augmented_continuation" else old_models
            selected, info = select_candidates(models, validation, policy, fitted_assignment, name == "augmented_continuation")
            results[name] = {"status": "fit_completed", "selected": selected, "models": models, "selection": info}
        except (ValueError, ArithmeticError) as exc:
            results[name] = {"status": "fit_failed", "error": str(exc)}
    return results


def bootstrap_variants(training, validation, policy, assignment, replications, seed):
    assert_partitions(training, validation, policy, assignment)
    if type(replications) is not int or replications < 2 or type(seed) is not int or seed < 0:
        raise ValueError("At least two draws and a nonnegative integer seed required")
    rng = random.Random(seed)
    fits = {name: [] for name in ("baseline", "stable_assignment", "augmented_continuation")}
    failures, choices = {name: [] for name in fits}, {name: [] for name in fits}
    for b in range(replications):
        origins = {}
        def sample(data, role):
            output = []
            for i in range(len(data)):
                original = rng.choice(data)
                identity = f"benefit-stability-{role}-{b}-{i}"
                if role == "train":
                    origins[identity] = original.patient_id
                output.append(replace(original, patient_id=identity))
            return output
        train, valid = sample(training, "train"), sample(validation, "selection")
        results = fit_variants(train, valid, policy, assignment, origins)
        for name, result in results.items():
            if result["status"] == "fit_completed":
                fits[name].append(result["selected"])
                choices[name].append(result["selection"]["selected"])
            else:
                failures[name].append({"replicate": b, "error": result["error"]})
    summaries = {name: {"requested": replications, "completed": len(fits[name]), "failures": failures[name],
        "selections": dict(Counter(choices[name])), "valid_for_interval_diagnostic": not failures[name],
        "conditional_on_frozen_policy_and_assignment_specification": True} for name in fits}
    return fits, summaries
