"""Observed-data policy evaluation for one frozen patient-benefit target.

No latent trajectories, simulator probabilities, or reference values enter
fitting or selection. Ordinary patient bootstrap below is an experimental
uncertainty diagnostic, not a guarantee of simultaneous coverage.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace
import math
import random
from types import SimpleNamespace

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.linalg import weighted_least_squares
from treatmentrx.estimation.propensity import PropensityModel
from treatmentrx.patient_benefit import (
    BenefitTarget, SAFETY_VERSION, WORLD_VERSION, design, feasible_actions,
    fingerprint, validate_cohort,
)

MIN_ACTION_COUNT = 15
OBSERVATION_FLOOR = .05
ACTION_SUPPORT_FLOOR = .025
SPECS = ("linear", "nonlinear")


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _fit_actions(visits, targets, specification):
    counts = Counter(v.action for v in visits)
    if any(counts[a] < MIN_ACTION_COUNT for a in TREATMENT_ARMS):
        raise ValueError(f"Insufficient stage/action support: {dict(counts)}")
    coefficients = []
    for arm in TREATMENT_ARMS:
        rows = [(design(v.state, specification), y) for v, y in zip(visits, targets) if v.action == arm]
        coefficients.append(tuple(weighted_least_squares([x for x, _ in rows], [y for _, y in rows],
                                                        [1.]*len(rows), ridge=.5)))
    return tuple(coefficients)


@dataclass(frozen=True)
class FrozenPolicy:
    parameters: tuple
    development_ids: tuple[str, ...]
    specification: str = "nonlinear"
    safety_version: str = SAFETY_VERSION
    world_version: str = WORLD_VERSION
    _fingerprint: str = field(init=False, repr=False)

    def __post_init__(self):
        if self.specification not in SPECS or self.safety_version != SAFETY_VERSION or self.world_version != WORLD_VERSION:
            raise ValueError("Unknown policy specification or protocol version")
        width = 14 if self.specification == "linear" else 18
        if (type(self.parameters) is not tuple or len(self.parameters) != 3 or
                any(type(stage) is not tuple or len(stage) != len(TREATMENT_ARMS) or
                    any(type(beta) is not tuple or len(beta) != width or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in beta) for beta in stage)
                    for stage in self.parameters)):
            raise ValueError("Frozen policy requires immutable finite stage/action coefficients")
        if type(self.development_ids) is not tuple or any(not isinstance(x, str) or not x for x in self.development_ids) or len(set(self.development_ids)) != len(self.development_ids):
            raise ValueError("Frozen policy development identifiers must be unique and immutable")
        object.__setattr__(self, "_fingerprint", fingerprint({"parameters": self.parameters, "ids": self.development_ids,
                            "specification": self.specification, "safety": self.safety_version,
                            "world": self.world_version, "scope": "frozen_myopic_continuation_not_optimal_DTR"}))

    @property
    def fingerprint(self):
        return self._fingerprint

    def choose(self, state, stage):
        if type(stage) is not int or not 0 <= stage < 3:
            raise ValueError("Policy stage outside horizon")
        menu = feasible_actions(state)
        if not menu:
            raise ValueError("No feasible continuation action")
        values = {a: dot(design(state, self.specification), self.parameters[stage][TREATMENT_ARMS.index(a)]) for a in menu}
        return max(menu, key=lambda a: (values[a], a))


def learn_policy(cohort):
    """Learn a feasible myopic policy independently; do not claim optimality."""
    validate_cohort(cohort)
    parameters = []
    for stage in range(3):
        visits = [v for p in cohort for v in p.visits if v.stage == stage]
        parameters.append(_fit_actions(visits, [v.utility for v in visits], "nonlinear"))
    return FrozenPolicy(tuple(parameters), tuple(sorted(p.patient_id for p in cohort)))


def observation_design(visit):
    # Current outcomes/events are observed before next-visit loss. They are
    # nuisance predictors, not future covariates for the treatment decision.
    return design(visit.state) + [visit.stage, visit.utility,
                                 float("serious_toxicity" in visit.events),
                                 float("progression" in visit.events)] + [float(visit.action == a) for a in TREATMENT_ARMS[1:]]


def logistic(x):
    return 1/(1+math.exp(-max(-30., min(30., x))))


class ObservationModel:
    def __init__(self, cohort):
        visits = [v for p in cohort for v in p.visits if v.followup in ("next_observed", "lost_followup")]
        if not visits:
            raise ValueError("No at-risk observation transitions")
        y = [float(v.followup == "next_observed") for v in visits]
        self.constant = 1. if all(y) else None
        if not any(y):
            raise ValueError("No observed continuation support")
        self.beta = ()
        self.converged = self.constant is not None
        if self.constant is None:
            x = [observation_design(v) for v in visits]
            beta = [0.]*len(x[0])
            for _ in range(50):
                p = [max(1e-5, min(1-1e-5, logistic(dot(row, beta)))) for row in x]
                weights = [q*(1-q) for q in p]
                z = [dot(row, beta)+(outcome-q)/w for row, outcome, q, w in zip(x, y, p, weights)]
                updated = weighted_least_squares(x, z, weights, ridge=.5)
                delta = max(abs(a-b) for a, b in zip(updated, beta))
                beta = updated
                if delta < 1e-6:
                    self.converged = True
                    break
            if not self.converged:
                raise ValueError("Observation nuisance did not converge")
            self.beta = tuple(beta)
        raw = [self.probability(v) for v in visits]
        self.diagnostics = {"at_risk_transitions": len(visits), "losses": sum(1-int(v) for v in y),
                            "min_raw_probability": min(raw), "floor_count": sum(p<OBSERVATION_FLOOR for p in raw),
                            "converged": self.converged}

    def probability(self, visit):
        return self.constant if self.constant is not None else logistic(dot(observation_design(visit), self.beta))


@dataclass(frozen=True)
class BenefitModel:
    target: BenefitTarget
    policy: FrozenPolicy
    specification: str
    parameters: tuple
    training_ids: tuple[str, ...]
    observation: ObservationModel
    support: tuple

    def values(self, state, stage, target=None):
        self.target.assert_compatible(target or self.target)
        if self.target.policy_fingerprint != self.policy.fingerprint:
            raise ValueError("Frozen policy identity changed")
        if type(stage) is not int or not 0 <= stage < self.target.horizon_stages:
            raise ValueError("Scoring outside stage horizon")
        return {a: dot(design(state, self.specification), self.parameters[stage][i])
                for i, a in enumerate(TREATMENT_ARMS) if a in feasible_actions(state)}


def fit_evaluator(cohort, policy, specification="linear"):
    validate_cohort(cohort)
    if specification not in SPECS:
        raise ValueError("Unknown model specification")
    if set(policy.development_ids) & {p.patient_id for p in cohort}:
        raise ValueError("Continuation development and inference training overlap")
    target = BenefitTarget(policy.fingerprint)
    observation = ObservationModel(cohort)
    parameters = [None]*3
    counts = []
    for stage in reversed(range(3)):
        visits = [v for p in cohort for v in p.visits if v.stage == stage]
        targets = []
        for v in visits:
            future = 0.
            if v.followup == "next_observed":
                action = policy.choose(v.next_state, stage+1)
                future = dot(design(v.next_state, specification), parameters[stage+1][TREATMENT_ARMS.index(action)])
                future /= max(OBSERVATION_FLOOR, observation.probability(v))
            # Every currently observed reward, including toxicity and death,
            # remains. Only the *unobserved continuation contribution* is IPW.
            # A zero IPW contribution on a lost row is not an imputed outcome.
            targets.append(v.utility + future)
        parameters[stage] = _fit_actions(visits, targets, specification)
        counts.append((stage, tuple(sorted(Counter(v.action for v in visits).items()))))
    return BenefitModel(target, policy, specification, tuple(parameters), tuple(sorted(p.patient_id for p in cohort)), observation, tuple(counts))


def aligned_average(models, weights, state, stage):
    if not models or len(models) != len(weights) or any(isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError("Nonnegative finite model weights required")
    for model in models:
        models[0].target.assert_compatible(model.target)
    predictions = [model.values(state, stage) for model in models]
    if any(set(p) != set(predictions[0]) for p in predictions):
        raise ValueError("Action menus do not agree")
    return {a: sum(w*p[a] for w, p in zip(weights, predictions))/sum(weights) for a in predictions[0]}


def select_model(training, validation, policy):
    """Select on independent stage-zero sequential contrast pseudo-targets.

    The common nonlinear outcome nuisance and assignment nuisance use training
    only. This target is not observed-outcome prediction loss or simulator truth.
    Validity still requires nuisance adequacy and support; no DR guarantee for
    this complete recursively fitted/penalized procedure is asserted.
    """
    validate_cohort(training)
    validate_cohort(validation)
    ids = {p.patient_id for p in training}
    if ids & {p.patient_id for p in validation} or set(policy.development_ids) & {p.patient_id for p in validation}:
        raise ValueError("Training, selection and policy development must be disjoint")
    models = {spec: fit_evaluator(training, policy, spec) for spec in SPECS}
    nuisance = models["nonlinear"]
    assignment_rows = [SimpleNamespace(stages=(SimpleNamespace(features=p.visits[0].state, arm=p.visits[0].action),)) for p in training]
    assignment = PropensityModel(assignment_rows, basis_fn=design, feasible_fn=feasible_actions, ridge=.5)
    if not assignment.fit.converged:
        raise ValueError("Selection assignment model did not converge")
    scores = {name: [] for name in SPECS}
    support_failures = 0
    minimum_probability = 1.
    for patient in validation:
        v = patient.visits[0]
        probabilities = assignment.probabilities(v.state)
        menu = feasible_actions(v.state)
        minimum_probability = min(minimum_probability, *(probabilities[a] for a in menu))
        if min(probabilities[a] for a in menu) < ACTION_SUPPORT_FLOOR:
            support_failures += 1
            continue
        q = nuisance.values(v.state, 0)
        future = 0.
        if v.followup == "next_observed":
            future = nuisance.values(v.next_state, 1)[policy.choose(v.next_state, 1)] / max(OBSERVATION_FLOOR, nuisance.observation.probability(v))
        pseudo = {a: q[a] + (v.utility+future-q[a])/probabilities[a] if a == v.action else q[a] for a in menu}
        pairs = [(a, b) for i, a in enumerate(menu) for b in menu[i+1:]]
        for name, model in models.items():
            prediction = model.values(v.state, 0)
            scores[name].append(sum(((prediction[a]-prediction[b])-(pseudo[a]-pseudo[b]))**2 for a, b in pairs)/len(pairs))
    if support_failures:
        raise ValueError(f"Selection target unsupported for {support_failures}/{len(validation)} patients; no post hoc trimming")
    risks = {name: sum(values)/len(values) for name, values in scores.items()}
    selected = min(SPECS, key=lambda name: (risks[name], SPECS.index(name)))
    return models[selected], models, {"selected": selected, "contrast_risk": risks,
                                      "selection_patients": len(validation), "support_failures": support_failures,
                                      "min_raw_assignment_probability": minimum_probability,
                                      "assignment_iterations": assignment.fit.iterations,
                                      "target_fingerprint": nuisance.target.fingerprint}


def patient_bootstrap(training, validation, policy, replications, seed):
    if type(replications) is not int or replications < 2:
        raise ValueError("At least two bootstrap draws required")
    if type(seed) is not int or seed < 0:
        raise ValueError("Nonnegative integer bootstrap seed required")
    validate_cohort(training)
    validate_cohort(validation)
    train_ids, validation_ids, anchor_ids = ({p.patient_id for p in training},
                                           {p.patient_id for p in validation}, set(policy.development_ids))
    if train_ids & validation_ids or anchor_ids & (train_ids | validation_ids):
        raise ValueError("Partitions overlap before resampling")
    rng = random.Random(seed)
    fits, failures, selections = [], [], []
    for b in range(replications):
        def sample(cohort, role):
            return [replace(rng.choice(cohort), patient_id=f"bootstrap-{role}-{b}-{i}") for i in range(len(cohort))]
        try:
            fit, _, info = select_model(sample(training, "train"), sample(validation, "select"), policy)
            fits.append(fit)
            selections.append(info["selected"])
        except (ValueError, ArithmeticError) as exc:
            failures.append({"replicate": b, "error": str(exc)})
    return fits, {"requested": replications, "completed": len(fits), "failures": failures,
                  "selections": dict(Counter(selections)), "conditional_on_frozen_policy": True,
                  "valid_for_interval_diagnostic": not failures and len(fits) == replications}
