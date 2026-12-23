"""Regularized backward Q-learning from observed records.

The learner sees only `datasets.Record` fields. At each decision it fits a
linear Q-function with every history feature also interacted with the action
(one-hot categories, first level dropped), penalized by ridge. The penalty is
chosen per stage by 5-fold cross-validated squared error from a fixed grid, so
nothing is tuned against the exact benchmark. Stage 1 is fitted to the
pseudo-outcome max_a Q2(H2, a), the standard Q-learning backup.

What it does not guarantee: the linear basis has no persona-by-observation
interaction, so it is misspecified whenever the true contrast depends on such a
combination, and plain Q-learning does not use the logged propensities. Under
the confounded clinician its consistency rests on the main-effect model being
adequate. These are the properties the exact benchmark is meant to expose.
"""
from __future__ import annotations

from dataclasses import dataclass

from treatmentrx.estimation.linalg import solve

GRID = (.1, 1., 10., 100.)
FOLDS = 5
TREATED = {1: "lower", 2: "escalated"}
REFERENCE = {1: "continue", 2: "standard"}


def history(stage, persona, obs1, a1=None, obs2=None):
    """Categorical history as (field, value) pairs; what a decision may use."""
    pairs = list(persona) + [("response", obs1[0]), ("toxicity1", obs1[1]), ("symptoms1", obs1[2])]
    if stage == 2:
        pairs += [("a1", a1), ("residual", obs2[0]), ("toxicity2", obs2[1]), ("symptoms2", obs2[2])]
    return tuple(pairs)


def vocabulary(histories):
    """Indicator columns: every observed level of each field except the first, in sorted order."""
    levels = {}
    for h in histories:
        for field, value in h:
            levels.setdefault(field, set()).add(value)
    return tuple((field, value) for field in sorted(levels) for value in sorted(levels[field])[1:])


def encode(columns, h):
    present = set(h)
    return [1.] + [1. if c in present else 0. for c in columns]


def design(base, treated):
    return base + [v if treated else 0. for v in base]


def moments(rows, y):
    """X'X and X'y, accumulated over the nonzero entries of each row."""
    p = len(rows[0])
    gram = [[0.]*p for _ in range(p)]
    rhs = [0.]*p
    for x, t in zip(rows, y):
        nz = [(j, v) for j, v in enumerate(x) if v]
        for j, v in nz:
            rhs[j] += v*t
            row = gram[j]
            for k, w in nz:
                row[k] += v*w
    return gram, rhs


def ridge_solve(gram, rhs, penalty):
    """Ridge solution leaving the intercept and the treatment main effect unpenalized."""
    p = len(rhs)
    unpenalized = (0, p // 2)
    return solve([[g + (penalty if j == k and j not in unpenalized else 0.) for k, g in enumerate(row)]
                  for j, row in enumerate(gram)], rhs)


def _predict(beta, x):
    return sum(b*v for b, v in zip(beta, x) if v)


def choose_penalty(rows, y, keys):
    """Grid penalty with the smallest 5-fold squared error; folds by a fixed key order."""
    order = sorted(range(len(rows)), key=lambda i: keys[i])
    folds = [order[f::FOLDS] for f in range(FOLDS)]
    parts = [moments([rows[i] for i in fold], [y[i] for i in fold]) for fold in folds]
    gram, rhs = moments(rows, y)
    errors = {}
    for penalty in GRID:
        total = 0.
        for fold, (g, r) in zip(folds, parts):
            beta = ridge_solve([[a - b for a, b in zip(ra, rb)] for ra, rb in zip(gram, g)],
                               [a - b for a, b in zip(rhs, r)], penalty)
            total += sum((y[i] - _predict(beta, rows[i]))**2 for i in fold)
        errors[penalty] = total
    return min(GRID, key=lambda penalty: (errors[penalty], penalty))


@dataclass(frozen=True)
class StageModel:
    stage: int
    columns: tuple
    beta: tuple
    penalty: float

    def q(self, h, action):
        return _predict(self.beta, design(encode(self.columns, h), action == TREATED[self.stage]))

    def contrast(self, h):
        return self.q(h, TREATED[self.stage]) - self.q(h, REFERENCE[self.stage])

    def best(self, h):
        # Ties go to the reference pathway: a learner should not move without evidence.
        return TREATED[self.stage] if self.contrast(h) > 0 else REFERENCE[self.stage]

    def value(self, h):
        return max(self.q(h, TREATED[self.stage]), self.q(h, REFERENCE[self.stage]))


def fit_stage(stage, histories, actions, y, keys):
    columns = vocabulary(histories)
    rows = [design(encode(columns, h), a == TREATED[stage]) for h, a in zip(histories, actions)]
    penalty = choose_penalty(rows, y, keys)
    return StageModel(stage, columns, tuple(ridge_solve(*moments(rows, y), penalty)), penalty)


@dataclass(frozen=True)
class LearnedPolicy:
    """Backward Q-learning policy; reads only what `engine.info1`/`info2` expose to a same-information policy."""
    name: str
    stage1: StageModel
    stage2: StageModel
    privileged: bool = False

    def first(self, info):
        return self.stage1.best(history(1, info["persona"], info["obs1"]))

    def second(self, info):
        return self.stage2.best(history(2, info["persona"], info["obs1"], info["a1"], info["obs2"]))


def q_learning(records, name="backward Q (ridge)"):
    keys = [r.patient_id for r in records]
    h2 = [history(2, r.persona, r.obs1, r.a1, r.obs2) for r in records]
    stage2 = fit_stage(2, h2, [r.a2 for r in records], [r.r24 for r in records], keys)
    pseudo = [stage2.value(h) for h in h2]
    h1 = [history(1, r.persona, r.obs1) for r in records]
    stage1 = fit_stage(1, h1, [r.a1 for r in records], pseudo, keys)
    return LearnedPolicy(name, stage1, stage2)
