"""Layer 2: a sequential learner library and its cross-validated weighted combination.

Four learners, each a backward Q-learning recursion over the four decisions on
observed records only:

    markov    ridge on the current state (disease, function)
    history   markov plus the last change: function fell or rose, relapse,
              last action, share of decisions intensified so far
    persona   history plus the visible persona as indicators
    tabular   cell means by (disease, function, function fell, action),
              shrunk towards a markov fit with a prior weight of 10 records

Each parametric stage is `Q(h, a) = phi(h).b0 + [a = intensified] phi(h).b1`,
with every coefficient except the intercept and the treatment main effect
penalized; the penalty is chosen per stage by 5-fold squared error
(`patient_agents.learners.choose_penalty`). Each learner's pseudo-outcome at a
stage is its own maximum over the next stage's feasible actions.

The combination is the professor's object: Q_w = sum_j w_j Q_j, with w on the
simplex grid of step 1/4, chosen by cross-validated doubly robust value of the
greedy policy, using the logged propensities and a fixed nuisance model (the
history learner fitted on the training folds). The vertices of the grid are
the single learners, so the cross-validation can choose one learner; it is not
forced to combine.

What it does not guarantee. The contrast standard errors are HC0 sandwiches on
each stage regression with the pseudo-outcomes treated as fixed, so they are
too narrow; they are labelled so TreatmentRx's inflation guard applies. The
combination's standard error is the weighted sum of the members' (TreatmentRx's
conservative upper bound for a model average). Doubly robust values with four
decisions are noisy at N = 1,000; the exact benchmark is what judges them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product
import math

from agent_loop import rules
from patient_agents import persona as personas
from patient_agents.learners import GRID, choose_penalty, moments, ridge_solve
from patient_agents.sequential import ACTIONS, DECISIONS
from treatmentrx.estimation.linalg import inverse, matmul, quadratic_form

TREATED = "intensified"
LEARNERS = ("markov", "history", "persona", "tabular")
NUISANCE = "history"
SHRINK = 10.0
WEIGHT_STEPS = 4
FOLDS = 5
CAVEAT = ("Sandwich interval on a backward Q-learning stage with pseudo-outcomes treated as fixed; "
          "it ignores later-stage estimation error and is too narrow.")


@dataclass(frozen=True)
class Trajectory:
    """One patient's observed records: what Layer 6 hands Layer 2."""
    key: str
    observations: tuple
    actions: tuple
    propensities: tuple
    y: float


def persona_columns(trajectories):
    """Indicator columns for every visible persona attribute, first level as reference."""
    keys = sorted({k for t in trajectories for k in t.observations[0]["persona"]})
    return tuple((k, level) for k in keys for level in personas.ATTRIBUTES[k][1:])


def _state(visit):
    return {"controlled": 0, "active": 1, "advanced": 2}[visit["disease"]], visit["function"]


def changes(observation):
    history = observation["history"]
    d, f = _state(history[-1])
    if len(history) == 1:
        return d, f, 0, 0, 0
    d0, f0 = _state(history[-2])
    return d, f, int(f < f0), int(f > f0), int(d0 == 0 and d == 1)


def features(kind, observation, columns=()):
    d, f, fell, rose, relapsed = changes(observation)
    x = [1.0, float(d == 1), float(d == 2), f / 3.0]
    if kind == "markov":
        return x
    orders = observation["orders"]
    previous = float(bool(orders) and orders[-1]["action"] == TREATED)
    share = sum(o["action"] == TREATED for o in orders) / len(orders) if orders else 0.0
    x += [float(fell), float(rose), float(relapsed), previous, share]
    if kind == "history":
        return x
    persona = observation["persona"]
    return x + [float(persona.get(k) == level) for k, level in columns]


def cell(observation):
    d, f, fell, _, _ = changes(observation)
    return d, f, fell


def design(phi, treated):
    return phi + [v if treated else 0.0 for v in phi]


def _feasible(observation):
    return rules.feasible(observation)[0]


@dataclass(frozen=True)
class RidgeStage:
    kind: str
    columns: tuple
    beta: tuple
    covariance: list = field(hash=False, compare=False)
    penalty: float = 0.0

    def phi(self, observation):
        return features(self.kind, observation, self.columns)

    def q(self, observation, action):
        x = design(self.phi(observation), action == TREATED)
        return sum(b * v for b, v in zip(self.beta, x) if v)

    def contrast(self, observation):
        phi = self.phi(observation)
        z = [0.0] * len(phi) + phi
        difference = sum(b * v for b, v in zip(self.beta, z) if v)
        return difference, math.sqrt(max(quadratic_form(z, self.covariance), 0.0))


def _sandwich(rows, y, beta, gram, penalty):
    p = len(beta)
    unpenalized = (0, p // 2)
    a = [[g + (penalty if j == k and j not in unpenalized else 0.0) for k, g in enumerate(row)]
         for j, row in enumerate(gram)]
    a_inv = inverse(a)
    scaled = []
    for x, t in zip(rows, y):
        e = t - sum(b * v for b, v in zip(beta, x) if v)
        scaled.append([v * e for v in x])
    meat, _ = moments(scaled, [0.0] * len(scaled))
    return matmul(matmul(a_inv, meat), a_inv)


def fit_ridge(kind, observations, actions, y, keys, columns):
    rows = [design(features(kind, o, columns), a == TREATED) for o, a in zip(observations, actions)]
    penalty = choose_penalty(rows, y, keys)
    gram, rhs = moments(rows, y)
    beta = ridge_solve(gram, rhs, penalty)
    return RidgeStage(kind, columns, tuple(beta), _sandwich(rows, y, beta, gram, penalty), penalty)


@dataclass(frozen=True)
class TabularStage:
    base: RidgeStage
    cells: dict = field(hash=False)

    def _arm(self, observation, action):
        n, mean, var = self.cells.get((cell(observation), action), (0, 0.0, 0.0))
        w = n / (n + SHRINK)
        return w * mean + (1 - w) * self.base.q(observation, action), w, var / n if n > 1 else 0.0

    def q(self, observation, action):
        return self._arm(observation, action)[0]

    def contrast(self, observation):
        q1, w1, v1 = self._arm(observation, TREATED)
        q0, w0, v0 = self._arm(observation, "standard")
        base_var = self.base.contrast(observation)[1] ** 2
        shrunk = ((1 - w1) + (1 - w0)) / 2
        return q1 - q0, math.sqrt(w1 * w1 * v1 + w0 * w0 * v0 + shrunk * shrunk * base_var)


def fit_tabular(observations, actions, y, keys):
    base = fit_ridge("markov", observations, actions, y, keys, ())
    sums = {}
    for o, a, t in zip(observations, actions, y):
        n, s, ss = sums.get((cell(o), a), (0, 0.0, 0.0))
        sums[(cell(o), a)] = (n + 1, s + t, ss + t * t)
    cells = {}
    for key, (n, s, ss) in sums.items():
        mean = s / n
        cells[key] = (n, mean, max(ss / n - mean * mean, 0.0) * n / (n - 1) if n > 1 else 0.0)
    return TabularStage(base, cells)


@dataclass(frozen=True)
class Learner:
    name: str
    stages: tuple

    def q(self, observation, action):
        return self.stages[observation["decision"]].q(observation, action)

    def contrast(self, observation):
        """(Q(intensified) - Q(standard), standard error) at this observation."""
        return self.stages[observation["decision"]].contrast(observation)

    def value(self, observation):
        return max(self.q(observation, a) for a in _feasible(observation))


def fit_learner(name, trajectories, columns):
    keys = [t.key for t in trajectories]
    stages = [None] * DECISIONS
    target = [t.y for t in trajectories]
    for k in reversed(range(DECISIONS)):
        observations = [t.observations[k] for t in trajectories]
        actions = [t.actions[k] for t in trajectories]
        if name == "tabular":
            stages[k] = fit_tabular(observations, actions, target, keys)
        else:
            stages[k] = fit_ridge(name, observations, actions, target, keys, columns)
        if k:
            fitted = Learner(name, tuple(stages))
            target = [fitted.value(t.observations[k]) for t in trajectories]
    return Learner(name, tuple(stages))


def fit_library(trajectories, names=LEARNERS):
    columns = persona_columns(trajectories)
    return {name: fit_learner(name, trajectories, columns) for name in names}


@dataclass(frozen=True)
class Combination:
    """Q_w = sum_j w_j Q_j; the contrast's standard error is the weighted sum of the members'."""
    learners: dict = field(hash=False)
    weights: tuple

    @property
    def name(self):
        return "combination " + " ".join("{}={:g}".format(n, w) for n, w in self.weights if w)

    def q(self, observation, action):
        return sum(w * self.learners[n].q(observation, action) for n, w in self.weights if w)

    def contrast(self, observation):
        parts = [(w, self.learners[n].contrast(observation)) for n, w in self.weights if w]
        return sum(w * c for w, (c, _) in parts), sum(w * s for w, (_, s) in parts)


def greedy(model, observation):
    """The model's best feasible action; ties go to standard."""
    allowed = _feasible(observation)
    if len(allowed) == 1:
        return allowed[0]
    return TREATED if model.q(observation, TREATED) > model.q(observation, "standard") else "standard"


def weight_grid(names=LEARNERS, steps=WEIGHT_STEPS):
    out = []
    for counts in product(range(steps + 1), repeat=len(names)):
        if sum(counts) == steps:
            out.append(tuple((n, c / steps) for n, c in zip(names, counts)))
    return out


def doubly_robust(trajectory, policy_actions, nuisance_q):
    """Backward doubly robust value of one trajectory under a policy.

    `policy_actions[k]` is the policy's action at stage k; `nuisance_q[k]` maps an
    action to the nuisance Q at the logged stage-k history.
    """
    v = trajectory.y
    for k in reversed(range(DECISIONS)):
        star = policy_actions[k]
        q = nuisance_q[k]
        rho = (trajectory.actions[k] == star) / trajectory.propensities[k]
        v = q[star] + rho * (v - q[trajectory.actions[k]])
    return v


def fold_of(key):
    return sum(map(ord, key)) % FOLDS


def cross_validate(trajectories, names=LEARNERS, steps=WEIGHT_STEPS):
    """Cross-validated doubly robust value of every grid weight, its standard error, and held-out
    final-stage predictions. The standard error is over held-out trajectories and ignores fold-to-fold
    refitting; with four decisions and propensities down to 0.10 it is large, which is the point of
    reporting it."""
    grid = weight_grid(names, steps)
    totals = {w: 0.0 for w in grid}
    squares = {w: 0.0 for w in grid}
    calibration = []
    count = 0
    for f in range(FOLDS):
        train = [t for t in trajectories if fold_of(t.key) != f]
        held = [t for t in trajectories if fold_of(t.key) == f]
        if not held or not train:
            continue
        library = fit_library(train, names)
        nuisance = library[NUISANCE]
        for t in held:
            q = {n: [{a: library[n].q(o, a) for a in ACTIONS} for o in t.observations] for n in names}
            nq = [{a: nuisance.q(o, a) for a in ACTIONS} for o in t.observations]
            allowed = [_feasible(o) for o in t.observations]
            for w in grid:
                acts = []
                for k in range(DECISIONS):
                    if len(allowed[k]) == 1:
                        acts.append(allowed[k][0])
                        continue
                    qi = sum(wt * q[n][k][TREATED] for n, wt in w if wt)
                    qs = sum(wt * q[n][k]["standard"] for n, wt in w if wt)
                    acts.append(TREATED if qi > qs else "standard")
                v = doubly_robust(t, acts, nq)
                totals[w] += v
                squares[w] += v * v
            calibration.append((t.key, {n: q[n][DECISIONS - 1][t.actions[-1]] for n in names}, t.y))
            count += 1
    means = {w: v / count for w, v in totals.items()}
    ses = {w: math.sqrt(max(squares[w] / count - means[w] ** 2, 0.0) / (count - 1)) for w in grid}
    return means, ses, calibration


def expected_calibration_error(pairs, bins=10):
    pairs = sorted(pairs)
    n = len(pairs)
    error = 0.0
    for b in range(bins):
        chunk = pairs[b * n // bins:(b + 1) * n // bins]
        if chunk:
            error += len(chunk) / n * abs(sum(p for p, _ in chunk) / len(chunk) - sum(y for _, y in chunk) / len(chunk))
    return error


@dataclass(frozen=True)
class AgentFit:
    """Everything Layer 2 hands Layer 3 after one refit."""
    library: dict = field(hash=False)
    combination: Combination
    cv_values: dict = field(hash=False)
    cv_se: dict = field(hash=False)
    calibration_error: float
    support: dict = field(hash=False)
    n_trajectories: int

    def single(self, name):
        return tuple((m, 1.0 if m == name else 0.0) for m in self.library)

    @property
    def single_learner_cv(self):
        return {n: self.cv_values[self.single(n)] for n in self.library}


def fit_agent(trajectories, names=LEARNERS, steps=WEIGHT_STEPS):
    trajectories = sorted(trajectories, key=lambda t: t.key)
    cv_values, cv_se, calibration = cross_validate(trajectories, names, steps)
    weights = max(cv_values, key=lambda w: (cv_values[w], tuple(-x for _, x in w)))
    library = fit_library(trajectories, names)
    combination = Combination(library, weights)
    pairs = [(sum(wt * preds[n] for n, wt in weights if wt), y) for _, preds, y in calibration]
    support = {}
    for t in trajectories:
        for o in t.observations:
            key = (o["decision"],) + cell(o)
            support[key] = support.get(key, 0) + 1
    return AgentFit(library, combination, cv_values, cv_se, expected_calibration_error(pairs), support,
                    len(trajectories))
