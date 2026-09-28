"""Honest fixed-continuation fitted Q evaluation, not another optimal-Q fit.

The target is Q^pi(h,a): take a now, follow the development-selected frozen pi
thereafter. All actions share that target. Fitting uses independent inference
patients; bootstraps resample whole trajectories and refit both stages.
Model-based conditional effects still require a suitable regression basis.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import statistics
from dataclasses import asdict, dataclass

from treatmentrx.estimation.linalg import weighted_least_squares
from treatmentrx.estimation.model_registry import FeatureDesign
from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.regimen_study import choose, _validate_weights, validate_cohort
from treatmentrx.simulation.dose_cohort import ARMS, ESTIMAND, feasible_actions


def policy_fingerprint(models, weights):
    _validate_weights(weights, models)
    payload = dict(weights=weights, models={key: dict(spec=asdict(m.spec), design=asdict(m.design), parameters=m.parameters)
                   for key, m in models.items() if key in weights})
    return hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()[:20]


class FrozenPolicy:
    def __init__(self, models, weights):
        self.models, self.weights = copy.deepcopy(models), dict(weights)
        self.fingerprint = policy_fingerprint(self.models, self.weights)
        self._action_cache = {}

    def __call__(self, features, stage):
        if type(stage) is not int or stage not in (0, 1):
            raise ValueError("Unknown stage")
        # A trajectory bootstrap repeats exactly the same next-stage histories.
        # pi is frozen, so recomputing 16 model votes per repeated history adds
        # cost without changing the target or any bootstrap fit.
        key = (stage, tuple(sorted(features.items())))
        try:
            hash(key)
        except TypeError:
            return choose(self.models, self.weights, features, stage)
        if key not in self._action_cache:
            if len(self._action_cache) >= 8192:
                self._action_cache.clear()
            self._action_cache[key] = choose(self.models, self.weights, features, stage)
        return self._action_cache[key]


@dataclass
class PolicyEvaluationModel:
    design: InferenceDesign
    parameters: list[dict[str, list[float]]]
    policy_fingerprint: str
    fitted_patient_ids: frozenset

    @property
    def target(self):
        return dict(estimand=ESTIMAND.fingerprint, continuation_policy=self.policy_fingerprint,
                    value_scope="conditional remaining utility under frozen continuation",
                    contrast_scale="utility per remaining visit", inference_basis=self.design.specification,
                    inference_terms=list(self.design.free_names),
                    clinical_release=False)

    def values(self, features, stage):
        if type(stage) is not int or stage not in (0, 1):
            raise ValueError("Unknown stage")
        basis = self.design.free(features)
        return {a: sum(x*b for x, b in zip(basis, beta)) for a, beta in self.parameters[stage].items()}


def fit_policy_evaluation(cohort, policy, development_ids=(), *, inference_spec="linear", assignment_specs=None):
    if not cohort:
        raise ValueError("Empty inference cohort")
    if policy.fingerprint != policy_fingerprint(policy.models, policy.weights):
        raise ValueError("Frozen continuation policy was mutated")
    if {p.patient_index for p in cohort} & set(development_ids):
        raise ValueError("Policy-selection patients may not enter honest inference")
    # Duplicate trajectories are allowed only as bootstrap sampling weights.
    unique = {p.patient_index: p for p in cohort}
    if any(p != unique[p.patient_index] for p in cohort):
        raise ValueError("Repeated patient ID carries conflicting trajectories")
    validate_cohort(list(unique.values()))
    from treatmentrx.estimation.sequential_value import ALL_SEQUENTIAL_SPECS, fit_sequential_evaluation
    if assignment_specs is not None:
        from treatmentrx.estimation.assignment_calibration import AssignmentSpec
        if (not isinstance(assignment_specs, tuple) or len(assignment_specs) != 2 or
                not all(isinstance(s, AssignmentSpec) for s in assignment_specs)):
            raise ValueError("Two frozen assignment specifications required")
        if inference_spec not in ALL_SEQUENTIAL_SPECS:
            raise ValueError("Calibrated assignment requires sequential inference")
    if inference_spec in ALL_SEQUENTIAL_SPECS:
        return fit_sequential_evaluation(cohort, policy, inference_spec, assignment_specs=assignment_specs)
    design = InferenceDesign.fit(cohort, inference_spec)
    params = [{}, {}]
    model = PolicyEvaluationModel(design, params, policy.fingerprint, frozenset(unique))
    width = len(design.free_names)
    for stage in (1, 0):
        for action in ARMS:
            rows, targets = [], []
            for patient in cohort:
                s = patient.stages[stage]
                if s.arm != action:
                    continue
                target = s.outcome
                if stage == 0:
                    following = patient.stages[1].features
                    # No max here: every action has the SAME frozen continuation.
                    target += model.values(following, 1)[policy(following, 1)]
                rows.append(design.free(s.features))
                targets.append(target)
            distinct = {p.patient_index for p in cohort if p.stages[stage].arm == action}
            if len(distinct) <= width:
                raise ValueError("Insufficient independent patients for an action/stage regression")
            params[stage][action] = weighted_least_squares(rows, targets, [1.]*len(rows), ridge=1e-8)
            if not all(math.isfinite(x) for x in params[stage][action]):
                raise ValueError("Nonfinite fixed-policy fit")
    return model


def contrast_family(probes):
    family = []
    for name, features, stage in probes:
        menu = feasible_actions(features, stage)
        for index, action in enumerate(menu):
            for comparator in menu[index+1:]:
                family.append((name, stage, action, comparator))
    return tuple(family)


def contrast_vector(model, probes, family):
    values = {(name, stage): model.values(features, stage) for name, features, stage in probes}
    return [(values[name, stage][a] - values[name, stage][b])/(2-stage) for name, stage, a, b in family]


def simultaneous_intervals(cohort, policy, probes, *, replicates=99, alpha=.05, seed=1, development_ids=(), inference_spec="linear", assignment_specs=None):
    if type(replicates) is not int or replicates < 19 or not 0 < alpha < 1:
        raise ValueError("At least 19 resamples and an alpha in (0,1) are required")
    family = contrast_family(probes)
    if not family or len({(name, stage) for name, _, stage in probes}) != len(probes):
        raise ValueError("A unique nonempty probe family is required")
    options = dict(assignment_specs=assignment_specs) if assignment_specs is not None else {}
    model = fit_policy_evaluation(cohort, policy, development_ids, inference_spec=inference_spec, **options)
    point = contrast_vector(model, probes, family)
    rng = random.Random(seed)
    draws, failures = [], []
    for draw in range(replicates):
        sample = [rng.choice(cohort) for _ in cohort]
        try:
            fitted = fit_policy_evaluation(sample, policy, development_ids, inference_spec=inference_spec, **options)
            draws.append(contrast_vector(fitted, probes, family))
        except ValueError as error:
            failures.append(dict(replicate=draw, reason=str(error)))
    result = dict(target=model.target, family=[list(item) for item in family], point=point,
                  requested=replicates, completed=len(draws), failures=failures, alpha=alpha,
                  scope="simultaneous over prespecified finite probes, not all possible patients",
                  clinical_release=False, methods={})
    if failures:
        result["status"] = "unavailable_resample_support"
        return model, result
    se = [statistics.stdev(row[j] for row in draws) for j in range(len(point))]
    if any(not math.isfinite(s) or s <= 1e-12 for s in se):
        result["status"] = "unavailable_degenerate_variance"
        return model, result
    maxima = sorted(max(abs(row[j]-point[j])/se[j] for j in range(len(point))) for row in draws)
    quantile_index = min(len(maxima)-1, math.ceil((replicates+1)*(1-alpha))-1)
    criticals = dict(split_bootstrap_max=maxima[quantile_index],
                     split_bootstrap_bonferroni=statistics.NormalDist().inv_cdf(1-alpha/(2*len(point))))
    for method, critical in criticals.items():
        result["methods"][method] = dict(critical=critical, standard_errors=se,
            intervals=[[v-critical*s, v+critical*s] for v, s in zip(point, se)],
            validated=False, caveat="Honest splitting addresses selection reuse, not outcome-model misspecification")
    result["status"] = "experimental_intervals"
    return model, result


def minimum_benefit_rule(values, menu, intervals, support, delta=.02):
    """All feasible comparators, strict lower > delta; never remove weak support."""
    if not menu or not math.isfinite(delta) or delta < 0 or any(
            a not in values or not math.isfinite(values[a]) for a in menu):
        raise ValueError("Invalid action menu or margin")
    leader = max(menu, key=lambda a: values[a])
    comparisons = [b for b in menu if b != leader]
    lower = []
    for comparator in comparisons:
        if (leader, comparator) in intervals:
            interval = intervals[leader, comparator]
            reverse = False
        elif (comparator, leader) in intervals:
            interval = intervals[comparator, leader]
            reverse = True
        else:
            return dict(status="review", candidate=leader, required_comparators=comparisons, minimum_lower=None)
        if not isinstance(interval, (tuple, list)) or len(interval) != 2 or any(
                not isinstance(v, (int, float)) or not math.isfinite(v) for v in interval) or interval[0] > interval[1]:
            return dict(status="review", candidate=leader, required_comparators=comparisons, minimum_lower=None)
        bound = -interval[1] if reverse else interval[0]
        lower.append(bound)
    minimum = min(lower) if lower else None
    passed = bool(comparisons) and all(support.get(a, False) for a in menu) and minimum > delta
    return dict(status="research_recommend" if passed else "review", candidate=leader,
                required_comparators=comparisons, minimum_lower=minimum,
                clinical_authorization=False)
