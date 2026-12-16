"""LS-11 adaptation for patient-agent data with known nonuniform propensities."""
from __future__ import annotations

import math
import numpy as np

from treatmentrx.estimation import terminal_ensemble as ensemble
from treatmentrx.estimation import terminal_headroom as library
from treatmentrx.estimation import terminal_loss_stack as ls

NAMES = library.NAMES
SPECS = ensemble.LIBRARY + library.ADDED_SPECS


def design(x, a, t, spec):
    base = np.column_stack((np.ones(len(x)), x))
    if spec.tailoring == "X":
        blip = base[:, :3]
    elif spec.tailoring == "Y":
        blip = base
    else:
        blip = np.column_stack((base, x[:, :1]*x[:, 1:], x[:, 1:2]*x[:, 1:]))
    blip = a[:, None]*blip
    if spec.kind == "stage":
        return np.column_stack((base, blip))
    stage = np.eye(4)[t]
    blocks = [np.kron(stage, base), blip]
    if spec.kind == "pooled":
        blocks.append(np.kron(stage, blip))
    return np.column_stack(blocks)


def aipw(mu, a, y, p):
    if np.any((p <= 0) | (p >= 1)):
        raise ValueError("Both actions must be supported")
    return mu[:, 1] - mu[:, 0] + a*(y-mu[:, 1])/p - (1-a)*(y-mu[:, 0])/(1-p)


def predict(model, spec, x, t):
    if spec.name == "dr_forest":
        beta, forest = model
        base = design(x, np.zeros(len(x)), t, library.OUTCOME_SPEC) @ beta
        return np.column_stack((base, base + forest.predict(x)))
    def values(a):
        if spec.kind == "forest":
            return model.predict(np.column_stack((x, a)))
        return design(x, a, t, spec) @ model
    return np.column_stack([values(np.full(len(x), a)) for a in range(2)])


def shared(spec, x, a, y, mask):
    matrices = [design(x[t, m], a[t, m], t, spec) for t, m in enumerate(mask)]
    width = matrices[0].shape[1]
    penalty = np.ones(width)
    if spec.kind == "pooled":
        penalty[-4*((width - 4*(x.shape[2]+1))//5):] = 50.
    op = ensemble._operator(np.vstack(matrices), penalty)
    options = [np.stack([design(x[t], np.full(len(y), j), t, spec)
                         for j in range(2)], axis=1) for t in range(1, 4)]
    beta = np.zeros(width)
    for _ in range(200):
        targets = [np.where(mask[t+1], (matrix @ beta).max(axis=1), 0.)[mask[t]]
                   for t, matrix in enumerate(options)] + [y[mask[3]]]
        updated = op @ np.concatenate(targets)
        if np.max(abs(updated-beta)) < 1e-7:
            return [updated]*4
        beta = updated
    raise ArithmeticError("Shared Q did not converge")


def dr_model(x, a, y, p, seed):
    folds = np.asarray(ls.inner_folds(len(y), seed, folds=2))
    spec = library.OUTCOME_SPEC
    rows = design(x, a, 0, spec)
    mu = np.empty((len(y), 2))
    betas = []
    for i in range(2):
        train = folds != i
        beta = ensemble._operator(rows[train], 1.) @ y[train]
        betas.append(beta)
        mu[~train] = predict(beta, spec, x[~train], 0)
    model = ensemble.forest_regressor(seed).fit(x, aipw(mu, a, y, p))
    return (np.mean(betas, axis=0), model), mu[:, 0] + np.maximum(model.predict(x), 0.)


TREE_SPECS = tuple(ensemble.Spec(name, "forest", "Y") for name in ("q_boost", "dr_forest"))


def fit_library(x, a, y, p, seed):
    """Rows with an absorbing state have known zero future benefit and no contrast."""
    mask = p > 0
    for t, m in enumerate(mask):
        if np.bincount(a[t, m], minlength=2).min() < 5:
            raise ValueError("Insufficient action support")
    models = []
    for spec in SPECS + TREE_SPECS:
        if spec.kind in ("shared", "pooled"):
            models.append(shared(spec, x, a, y, mask))
            continue
        stages = [None]*4
        pseudo = y
        for t in reversed(range(4)):
            m = mask[t]
            rows, actions, target = x[t, m], a[t, m], pseudo[m]
            if spec.name == "dr_forest":
                model, future = dr_model(rows, actions, target, p[t, m], seed+100+t)
            else:
                if spec.kind == "forest":
                    make = library.boosting_regressor if spec.name == "q_boost" else ensemble.forest_regressor
                    model = make(seed+t).fit(np.column_stack((rows, actions)), target)
                else:
                    model = ensemble._operator(design(rows, actions, t, spec), spec.ridge) @ target
                future = predict(model, spec, rows, t).max(axis=1)
            stages[t] = model
            pseudo = np.zeros_like(y)
            pseudo[m] = future
        models.append(stages)
    return models


def values(models, x, t):
    return np.stack([predict(model[t], spec, x, t)
                     for model, spec in zip(models, SPECS + TREE_SPECS)], axis=2)


def weight_fit(q, a, y, p, seed):
    mask = p > 0
    tau = np.where(mask[:, :, None], q[:, :, 1]-q[:, :, 0], 0.)
    mu = q.mean(axis=3)
    assignment = ls.inner_folds(len(y), seed)
    patients = np.nonzero(mask)[1]
    rows = tau[mask]
    equal = np.full(len(NAMES), 1/len(NAMES))

    def passes(lambdas):
        beta = equal
        log = []
        for _ in range(ls.PASSES):
            combined = tau @ beta
            later = np.zeros_like(y)
            gamma = np.zeros_like(a, dtype=float)
            for t in reversed(range(4)):
                m = mask[t]
                gamma[t, m] = aipw(mu[t, m], a[t, m], (y+later)[m], p[t, m])
                later += np.maximum(combined[t], 0.) - a[t]*combined[t]
            target = gamma[mask]
            losses = ls.cross_validated_losses(rows, target, patients, assignment, lambdas)
            lam = ls.choose_lambda(losses, lambdas)
            beta = ls.fit_weights(rows, target, lam)
            w, fallback = ls.deployed(beta)
            if fallback:
                beta = equal
            log.append(dict(penalty="inf" if math.isinf(lam) else lam, fallback=fallback, losses=losses))
        return w, target, log

    w, target, log = passes(ls.LAMBDAS)
    nnls, _, nnls_log = passes((0.,))
    losses = [ls.cross_validated_losses(rows[:, [i]], target, patients, assignment, (0.,))[0]
              for i in range(len(NAMES))]
    best = int(np.argmin(losses))
    return (dict(ls11=w, nnls=nnls, equal=equal, single=np.eye(len(w))[best]),
            dict(single=NAMES[best], single_losses=losses, passes=log, nnls=nnls_log,
                 supported=len(rows), forced=int((~mask).sum())))


def fit(record, y, p, seed, persona=True):
    """Outer folds are patient indices across all visits. Outcomes are noisy observations."""
    x = np.stack([record.features(t, persona) for t in range(4)])
    a = np.asarray(record.orders)
    if (np.any((p == 0) != (np.asarray(record.disease) == 2)) or np.any(a[p == 0])
            or not np.isfinite(p).all() or np.any((p < 0) | (p >= 1))):
        raise ValueError("Invalid logging probabilities")
    folds = np.array(ls.inner_folds(len(y), seed))
    q = np.full((4, len(y), 2, len(NAMES)), np.nan)
    for fold in range(ls.INNER_FOLDS):
        keep = folds != fold
        models = fit_library(x[:, keep], a[:, keep], y[keep], p[:, keep], seed+10*fold)
        for t in range(4):
            q[t, ~keep] = values(models, x[t, ~keep], t)
    if not np.isfinite(q).all():
        raise ArithmeticError("Missing predictions")
    weights, audit = weight_fit(q, a, y, p, seed+200)
    models = fit_library(x, a, y, p, seed+300)

    def policy(w):
        def choose(records, t):
            qs = values(models, records.features(t, persona), t)
            return (qs[:, 1]-qs[:, 0]) @ w > 0
        return choose

    audit.update(names=NAMES, weights={k: w.tolist() for k, w in weights.items()})
    return {k: policy(w) for k, w in weights.items()}, audit
