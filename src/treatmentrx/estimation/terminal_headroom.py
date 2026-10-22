"""Diversified learners and combination rules for the headroom screen.

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_HEADROOM_PROTOCOL_20261021.md`. Everything here uses observed
trajectories alone. Weights are supplied from outside: the feedback module chooses
them with simulator truth to bound what a combination family can represent,
which is a diagnostic, not a deployable selection rule.

Two combination rules are compared. A vote counts each learner's chosen action;
a stack sums each learner's estimated treatment contrast, Q(h,1) - Q(h,0), and
treats when the weighted sum is positive. The stack keeps how confident each
learner is, which a vote discards, and that is the only route by which averaging
can produce decisions better than every member. Every learner estimates the same
quantity in the same benefit units, so contrasts are combined unscaled, and the
sign of a positively weighted sum does not depend on the weights' total.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import random

from treatmentrx.estimation.terminal_ensemble import (
    LIBRARY, Spec, backend, design, fit_learner, forest_regressor, _operator, _rows,
)
from treatmentrx.simulation.terminal_benefit import validate_cohort

ORIGINAL = tuple(s.name for s in LIBRARY)
ADDED = ("q_shared_nonlinear", "q_pooled_nonlinear", "q_boost", "dr_forest")
NAMES = ORIGINAL + ADDED
ADDED_SPECS = (Spec("q_shared_nonlinear", "shared", "nonlinear"), Spec("q_pooled_nonlinear", "pooled", "nonlinear"))
# The DR learner's outcome model: the q_stage_Y design, refitted on each half.
OUTCOME_SPEC = Spec("dr_outcome", "stage", "Y")
DIRICHLET_DRAWS = 512


def boosting_regressor(seed):
    """The pinned boosting recipe. Early stopping is off so every fit is the same size."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=20, l2_regularization=1.0,
                                         early_stopping=False, random_state=seed % (2**32))


def _stage(stage):
    if type(stage) is not int or stage not in range(4):
        raise ValueError("No decision at month 24")


def _arrays(cohort, target):
    np = backend()
    validate_cohort(cohort, target)
    if target.n_actions != 2:
        raise ValueError("The headroom screen is binary")
    hs = [[p.histories[t] for p in cohort] for t in range(4)]
    actions = np.asarray([p.actions for p in cohort])
    if any(sum(actions[:, t] == a) < 5 for t in range(4) for a in (0, 1)):
        raise ValueError("Fewer than five independent training patients in a stage/action cell")
    return hs, actions, np.asarray([p.endpoint for p in cohort], dtype=float)


@dataclass(frozen=True)
class BoostLearner:
    """Backward stage-specific Q with gradient boosting, the forest's twin in shape."""
    target: object
    models: tuple
    training_ids: frozenset
    name: str = "q_boost"

    def values(self, histories, stage):
        np = backend()
        _stage(stage)
        rows = _rows(histories, self.target)
        return np.column_stack([self.models[stage].predict(np.column_stack((rows, np.full(len(rows), a))))
                                for a in (0, 1)])

    def choose(self, histories, stage):
        return self.values(histories, stage).argmax(axis=1)


def fit_boost(cohort, target, seed):
    np = backend()
    hs, actions, pseudo = _arrays(cohort, target)
    models = [None]*4
    for t in reversed(range(4)):
        models[t] = boosting_regressor(seed + t).fit(np.column_stack((_rows(hs[t], target), actions[:, t])), pseudo)
        if t:
            partial = BoostLearner(target, tuple(models), frozenset())
            pseudo = partial.values(hs[t], t).max(axis=1)
    return BoostLearner(target, tuple(models), frozenset(p.patient_id for p in cohort))


def aipw_contrast(mu0, mu1, actions, outcome, propensity=.5):
    """Doubly robust contrast pseudo-outcome under a known treatment probability.

    Its conditional mean is the true contrast whenever the propensity is right,
    even if mu0 and mu1 are wrong; the outcome model only reduces its variance.
    """
    np = backend()
    mu0, mu1, actions, outcome = (np.asarray(v, dtype=float) for v in (mu0, mu1, actions, outcome))
    if not 0 < propensity < 1:
        raise ValueError("Propensity must lie strictly between 0 and 1")
    return (mu1 - mu0 + actions/propensity*(outcome - mu1)
            - (1 - actions)/(1 - propensity)*(outcome - mu0))


@dataclass(frozen=True)
class DRLearner:
    """Backward DR-learner: a forest models the contrast directly from AIPW targets.

    Q(h,0) is the average of the two cross-fitted outcome models and
    Q(h,1) = Q(h,0) + tau(h), so its contrast is the forest's, not a difference
    of two outcome regressions.
    """
    target: object
    outcome: tuple
    contrast: tuple
    training_ids: frozenset
    name: str = "dr_forest"

    def baseline(self, histories, stage):
        x = design(histories, stage, [0]*len(histories), OUTCOME_SPEC, self.target)
        return x @ self.outcome[stage]

    def values(self, histories, stage):
        np = backend()
        _stage(stage)
        base = self.baseline(histories, stage)
        tau = self.contrast[stage].predict(_rows(histories, self.target))
        return np.column_stack((base, base + tau))

    def choose(self, histories, stage):
        return self.values(histories, stage).argmax(axis=1)


def fit_dr(cohort, target, seed):
    np = backend()
    hs, actions, pseudo = _arrays(cohort, target)
    n = len(cohort)
    order = list(range(n))
    random.Random(seed).shuffle(order)
    halves = [np.asarray(sorted(order[:n//2])), np.asarray(sorted(order[n//2:]))]
    outcome, contrast = [None]*4, [None]*4
    for t in reversed(range(4)):
        x = design(hs[t], t, actions[:, t], OUTCOME_SPEC, target)
        x0 = design(hs[t], t, [0]*n, OUTCOME_SPEC, target)
        x1 = design(hs[t], t, [1]*n, OUTCOME_SPEC, target)
        mu0, mu1, betas = np.zeros(n), np.zeros(n), []
        for k in (0, 1):
            fit_on, predict_on = halves[k], halves[1 - k]
            beta = _operator(x[fit_on], OUTCOME_SPEC.ridge) @ pseudo[fit_on]
            mu0[predict_on], mu1[predict_on] = x0[predict_on] @ beta, x1[predict_on] @ beta
            betas.append(beta)
        outcome[t] = (betas[0] + betas[1]) / 2
        phi = aipw_contrast(mu0, mu1, actions[:, t], pseudo)
        rows = _rows(hs[t], target)
        contrast[t] = forest_regressor(seed + 100 + t).fit(rows, phi)
        if t:
            # Value under the learner's own decision, from out-of-fold outcomes.
            pseudo = mu0 + np.maximum(contrast[t].predict(rows), 0.)
    return DRLearner(target, tuple(outcome), tuple(contrast), frozenset(p.patient_id for p in cohort))


def fit_library(cohort, target, seed):
    """All eleven learners in `NAMES` order. A failed fit is recorded, not raised."""
    makers = [lambda s=s, i=i: fit_learner(cohort, s, target, seed + i) for i, s in enumerate(LIBRARY + ADDED_SPECS)]
    makers += [lambda: fit_boost(cohort, target, seed + 200), lambda: fit_dr(cohort, target, seed + 300)]
    models, failures = {}, {}
    for name, make in zip(NAMES, makers):
        try:
            models[name] = make()
        except (ValueError, ArithmeticError) as error:
            failures[name] = f"{type(error).__name__}: {error}"
    return models, failures


def weight_bank(k, seed, draws=DIRICHLET_DRAWS):
    """Vertices, equal weights, pairs at quarters, equal triples, Dirichlet(1) draws.

    The vertices come first, so every single learner is a candidate and exact
    ties in a candidate search resolve toward a single learner.
    """
    np = backend()
    if type(k) is not int or k < 1 or type(draws) is not int or draws < 0:
        raise ValueError("Invalid weight bank size")
    rows = np.eye(k).tolist() + [[1/k]*k]
    for i, j in combinations(range(k), 2):
        for w in (.25, .5, .75):
            row = [0.]*k
            row[i], row[j] = w, 1 - w
            rows.append(row)
    for trio in combinations(range(k), 3):
        rows.append([1/3 if i in trio else 0. for i in range(k)])
    rng = random.Random(seed)
    for _ in range(draws):
        g = [rng.expovariate(1) for _ in range(k)]
        rows.append([v/sum(g) for v in g])
    return np.asarray(rows)


def bank_size(k, draws=DIRICHLET_DRAWS):
    return k + 1 + 3*k*(k - 1)//2 + k*(k - 1)*(k - 2)//6 + draws


def _weights(weights, k):
    np = backend()
    w = np.atleast_2d(np.asarray(weights, dtype=float))
    if w.ndim != 2 or w.shape[1] != k or not np.isfinite(w).all() or (w < 0).any() or (w.sum(axis=1) <= 0).any():
        raise ValueError("Weights must be nonnegative with a positive total per candidate")
    return w


def stacked_actions(contrasts, weights):
    """(patients, K) contrasts and (candidates, K) weights to (patients, candidates) actions.

    An exact zero combined contrast chooses action 0, as an exact Q tie does.
    """
    np = backend()
    c = np.asarray(contrasts, dtype=float)
    return (c @ _weights(weights, c.shape[1]).T > 0).astype(int)


def voted_actions(proposals, weights):
    """(patients, K) binary proposals to (patients, candidates) actions; ties choose 0."""
    np = backend()
    p = np.asarray(proposals)
    if not np.isin(p, (0, 1)).all():
        raise ValueError("Binary proposals required")
    w = _weights(weights, p.shape[1])
    return ((p == 1) @ w.T > (p == 0) @ w.T).astype(int)


@dataclass(frozen=True)
class CombinedPolicy:
    """One combination rule with a weight vector per stage (repeat it for a global rule)."""
    models: tuple
    weights: tuple
    rule: str

    def __post_init__(self):
        if self.rule not in ("stack", "vote") or len(self.weights) != 4 or not self.models:
            raise ValueError("A stack or vote rule with four stage weight vectors is required")
        for w in self.weights:
            _weights(w, len(self.models))

    def choose(self, histories, stage):
        np = backend()
        _stage(stage)
        values = [m.values(histories, stage) for m in self.models]
        if self.rule == "stack":
            return stacked_actions(np.column_stack([v[:, 1] - v[:, 0] for v in values]), [self.weights[stage]])[:, 0]
        return voted_actions(np.column_stack([v.argmax(axis=1) for v in values]), [self.weights[stage]])[:, 0]
