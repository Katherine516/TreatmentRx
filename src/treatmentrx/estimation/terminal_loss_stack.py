"""Stack-11 weights fitted to a cross-validated contrast loss (LS-11).

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_LOSS_STACK_PROTOCOL_20261116.md`. Observed trajectories only.

Learned Stack-11 chose its weights as the best of 854 fixed vectors by
cross-validated policy value. The value of an argmax policy is a step function
of the weights, so small score noise decides the winner, and the score audit
found that search, not refitting, behind most of the gap to the headroom. LS-11
makes one change: the weights minimize a smooth held-out squared error on the
treatment contrast, pulled toward equal weights. Learners, folds, deployment and
evaluation are those of `terminal_stack.fit_stack`, whose `trace` supplies every
fold fit, so LS-11, learned Stack-11 and the CV-chosen learner share them all.

**Why the loss ranks contrasts honestly here.** Every stage is randomized with
known probability 0.5, so the doubly robust pseudo-outcome Γ has conditional
mean equal to the true contrast whatever outcome models built it, and
E[(Γ - τ)^2] is the contrast's mean squared error plus a constant. Two limits:
before the last stage the target is the contrast under the continuation built
into Γ, so the property holds only as far as that continuation is right; and
contrast error is a surrogate for decisions, which depend on the sign near zero.
Neither property survives an estimated propensity on observational data without
further argument.

The fitted loss is a training criterion, not evidence of performance. The
feedback module values every policy against simulator truth.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random

from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.simulation.terminal_benefit import validate_cohort

STAGES = 4
PASSES = 3
INNER_FOLDS = 5
# Ridge multipliers toward equal weights; inf is equal weights with a fitted scale.
LAMBDAS = (0., .01, .03, .1, .3, 1., 3., 10., math.inf)
TIE_RELATIVE = 1e-12
NEAR_SINGLE = .95
ACTIVE = .05
POLICIES = ("loss_stack_11", "nnls_11", "loss_single")


def _clean(values, name):
    np = backend()
    a = np.asarray(values, dtype=float)
    if not np.isfinite(a).all():
        raise ValueError(f"Non-finite {name}")
    return a


def nnls(design, response, tolerance=None, max_iterations=None):
    """Lawson-Hanson nonnegative least squares: argmin ||design b - response||, b >= 0.

    Written out because the core forbids new third-party imports and the
    research extra pins numpy and scikit-learn only. Subproblems use `lstsq`, so
    collinear learners give the minimum-norm passive solution instead of an
    exception.
    """
    np = backend()
    a, y = _clean(design, "design"), _clean(response, "response")
    if a.ndim != 2 or y.shape != (a.shape[0],) or a.shape[1] < 1:
        raise ValueError("Design must be rows x columns with one response per row")
    m, k = a.shape
    tolerance = 10*max(m, k)*np.finfo(float).eps*max(1., float(np.abs(a).max(initial=0.))) if tolerance is None else tolerance
    max_iterations = 3*k + 30 if max_iterations is None else max_iterations
    b = np.zeros(k)
    passive = np.zeros(k, dtype=bool)
    gradient = a.T @ (y - a @ b)
    for _ in range(max_iterations):
        if passive.all() or not (gradient[~passive] > tolerance).any():
            break
        candidates = np.where(~passive, gradient, -np.inf)
        passive[int(candidates.argmax())] = True
        while True:
            z = np.zeros(k)
            z[passive] = np.linalg.lstsq(a[:, passive], y, rcond=None)[0]
            if (z[passive] > 0).all():
                b = z
                break
            # Step back to the boundary and release every coordinate that hits zero.
            blocked = passive & (z <= 0)
            alpha = float(np.min(b[blocked]/(b[blocked] - z[blocked])))
            b = b + alpha*(z - b)
            passive &= b > tolerance
            b[~passive] = 0.
            if not passive.any():
                break
        gradient = a.T @ (y - a @ b)
    else:
        raise ArithmeticError("Nonnegative least squares did not converge")
    return np.maximum(b, 0.)


def fit_weights(tau, gamma, lambda0):
    """β >= 0 minimizing Σ(Γ - τβ)^2 + λ Σ(β_k - β̄)^2, λ = λ0 × mean diag(τ'τ).

    The penalty is βᵀPβ with P the centering projection, so it enters as the
    augmented rows sqrt(λ)P. λ0 = inf fits one common nonnegative scale on the
    row sums, which is equal weighting with a fitted scale.
    """
    np = backend()
    tau, gamma = _clean(tau, "contrasts"), _clean(gamma, "pseudo-outcomes")
    k = tau.shape[1]
    if math.isinf(lambda0):
        total = tau.sum(axis=1)
        denominator = float(total @ total)
        scale = max(float(total @ gamma)/denominator, 0.) if denominator > 0 else 0.
        return np.full(k, scale)
    if lambda0 < 0 or math.isnan(lambda0):
        raise ValueError("Penalty multiplier must be nonnegative")
    if lambda0 == 0 or k == 1:
        return nnls(tau, gamma)
    penalty = lambda0*float(np.mean(np.einsum("ij,ij->j", tau, tau)))
    centering = np.eye(k) - np.full((k, k), 1/k)
    return nnls(np.vstack((tau, math.sqrt(penalty)*centering)), np.concatenate((gamma, np.zeros(k))))


def choose_lambda(losses, lambdas):
    """Smallest held-out loss; ties within TIE_RELATIVE go to the larger λ0."""
    losses = [float(v) for v in losses]
    if len(losses) != len(lambdas) or not losses or not all(math.isfinite(v) for v in losses):
        raise ValueError("One finite loss per penalty multiplier is required")
    best = min(losses)
    tied = [lam for lam, v in zip(lambdas, losses) if v <= best + TIE_RELATIVE*abs(best)]
    return max(tied)


def inner_folds(n, seed, folds=INNER_FOLDS):
    """Patient index -> inner fold, so every row of a patient lands in one fold."""
    if type(n) is not int or type(folds) is not int or not 2 <= folds <= n:
        raise ValueError("Invalid inner fold design")
    order = list(range(n))
    random.Random(seed).shuffle(order)
    assignment = [0]*n
    for position, patient in enumerate(order):
        assignment[patient] = position % folds
    return assignment


def deployed(beta):
    """w = β/Σβ; the sign of a positively weighted sum does not depend on the total."""
    np = backend()
    beta = np.asarray(beta, dtype=float)
    total = float(beta.sum())
    if total <= 0:
        return np.full(len(beta), 1/len(beta)), True
    return beta/total, False


@dataclass(frozen=True)
class LevelOne:
    """Honest fold contrasts on the observed histories, indexed [repeat, stage, patient]."""
    tau: object
    mu0: object
    mu1: object
    actions: object
    endpoint: object
    names: tuple

    @property
    def shape(self):
        return self.tau.shape


def level_one(cohort, target, trace, names):
    """Every held-out patient's fold contrasts, from fold models that never saw them.

    Rows come from `fit_stack(..., trace=...)`. Each repeat must cover every
    patient exactly once, and a fold model whose training ids contain a
    held-out patient raises.
    """
    np = backend()
    validate_cohort(cohort, target)
    names = tuple(names)
    if not names:
        raise ValueError("At least one available learner is required")
    n = len(cohort)
    index = {p.patient_id: i for i, p in enumerate(cohort)}
    if len(index) != n:
        raise ValueError("Duplicate patient ids")
    repeats = 1 + max(r for r, _, _ in trace["splits"])
    k = len(names)
    tau = np.full((repeats, STAGES, n, k), np.nan)
    mu0 = np.full((repeats, STAGES, n), np.nan)
    mu1 = np.full((repeats, STAGES, n), np.nan)
    seen = np.zeros((repeats, n), dtype=int)
    for (r, _, held), (train, heldout, models) in zip(trace["splits"], trace["fits"]):
        held_ids = frozenset(p.patient_id for p in heldout)
        if [index.get(p.patient_id) for p in heldout] != list(held):
            raise ValueError("Fold provenance does not match the held-out patients")
        if held_ids & frozenset(p.patient_id for p in train):
            raise ValueError("A held-out patient is in its own fold's training data")
        for name in names:
            if held_ids & models[name].training_ids:
                raise ValueError("Level-one rows must come from learners fitted without that patient")
        rows = np.asarray(held)
        seen[r, rows] += 1
        for t in range(STAGES):
            hs = [p.histories[t] for p in heldout]
            values = [models[name].values(hs, t) for name in names]
            tau[r, t][rows] = np.column_stack([v[:, 1] - v[:, 0] for v in values])
            mu0[r, t][rows] = np.mean([v[:, 0] for v in values], axis=0)
            mu1[r, t][rows] = np.mean([v[:, 1] for v in values], axis=0)
    if not (seen == 1).all():
        raise ValueError("Each repeat must hold out every patient exactly once")
    for label, a in (("contrasts", tau), ("outcome means", mu0), ("outcome means", mu1)):
        _clean(a, label)
    actions = np.asarray([p.actions for p in cohort], dtype=float)
    endpoint = np.asarray([p.endpoint for p in cohort], dtype=float)
    return LevelOne(tau, mu0, mu1, actions, endpoint, names)


def pseudo_outcomes(data, beta, propensity=.5):
    """Γ[repeat, stage, patient] under the continuation of the stack with weights β.

    Ỹ_3 = B24; for t < 3, Ỹ_t adds Σ_{s>t} [max(τβ_s, 0) - A_s τβ_s], the
    estimated regret of the observed later actions against the stack's own,
    the backward correction dWOLS uses. β's scale matters here, not in actions.
    """
    np = backend()
    repeats, stages, n, k = data.shape
    beta = _clean(beta, "weights")
    if beta.shape != (k,) or (beta < 0).any():
        raise ValueError("One nonnegative weight per learner is required")
    gamma = np.empty((repeats, stages, n))
    for r in range(repeats):
        combined = data.tau[r] @ beta
        regret = np.maximum(combined, 0.) - data.actions.T*combined
        later = np.zeros(n)
        for t in reversed(range(stages)):
            outcome = data.endpoint + later
            gamma[r, t] = lib.aipw_contrast(data.mu0[r, t], data.mu1[r, t], data.actions[:, t], outcome, propensity)
            later = later + regret[t]
    return gamma


def _rows(data, gamma):
    """Flatten to (rows, K), (rows,), and each row's patient index."""
    np = backend()
    repeats, stages, n, k = data.shape
    patients = np.tile(np.arange(n), repeats*stages)
    return data.tau.reshape(-1, k), gamma.reshape(-1), patients


def cross_validated_losses(tau, gamma, patients, assignment, lambdas, folds=INNER_FOLDS):
    """Mean held-out squared error per λ0, refitting on the other inner folds."""
    np = backend()
    fold_of_row = np.asarray(assignment)[patients]
    losses = []
    for lam in lambdas:
        squared, count = 0., 0
        for f in range(folds):
            hold = fold_of_row == f
            beta = fit_weights(tau[~hold], gamma[~hold], lam)
            residual = gamma[hold] - tau[hold] @ beta
            squared += float(residual @ residual)
            count += int(hold.sum())
        losses.append(squared/count)
    return losses


def _passes(data, assignment, lambdas, passes):
    """Pass 1 continues with the equal stack; each later pass with the previous β."""
    np = backend()
    k = data.shape[3]
    beta = np.full(k, 1/k)
    history = []
    for p in range(passes):
        gamma = pseudo_outcomes(data, beta)
        tau, y, patients = _rows(data, gamma)
        losses = cross_validated_losses(tau, y, patients, assignment, lambdas)
        lam = choose_lambda(losses, lambdas)
        fitted = fit_weights(tau, y, lam)
        w, fallback = deployed(fitted)
        if math.isinf(lam) and not fallback:
            w = np.full(k, 1/k)  # exactly the equal stack, not a rounded quotient
        history.append(dict(lambda0=lam, cv_losses=losses, beta=fitted.tolist(), weights=w.tolist(),
                            fallback=fallback, training_loss=float(np.mean((y - tau @ fitted)**2))))
        # A zero fit continues with the weights actually deployed, at the equal stack's scale.
        beta = fitted if not fallback else np.full(k, 1/k)
    return history, (tau, y, patients)


def _summary(w):
    np = backend()
    w = np.asarray(w)
    return dict(near_single=bool(w.max() >= NEAR_SINGLE), active=int((w > ACTIVE).sum()))


@dataclass(frozen=True)
class LossStackFit:
    models: dict
    names: tuple
    selected: dict
    audit: dict

    def policy(self, name):
        spec = self.selected[name]
        return lib.CombinedPolicy(tuple(self.models[self.names[c]] for c in spec["columns"]),
                                  (spec["weights"],)*STAGES, spec["rule"])


def fit_loss_stack(cohort, target, stack_fit, trace, inner_seed, lambdas=LAMBDAS, passes=PASSES,
                   folds=INNER_FOLDS):
    """LS-11, NNLS-11 and the loss-chosen single learner from one `fit_stack` trace.

    Reads the trace and never writes it, so `fit_stack`'s selection is unchanged
    by calling this. Deployment uses `stack_fit`'s full-cohort refits.
    """
    np = backend()
    if type(passes) is not int or passes < 1:
        raise ValueError("At least one pass is required")
    lambdas = tuple(sorted(float(v) for v in lambdas))
    if not lambdas or len(set(lambdas)) != len(lambdas) or lambdas[0] < 0:
        raise ValueError("Distinct nonnegative penalty multipliers are required")
    names = tuple(stack_fit.names)
    data = level_one(cohort, target, trace, names)
    assignment = inner_folds(len(cohort), inner_seed, folds)
    k = len(names)
    every = list(range(k))
    main, (tau, y, patients) = _passes(data, assignment, lambdas, passes)
    unpenalized, _ = _passes(data, assignment, (0.,), passes)
    # One-column fits on LS-11's final level-one rows; ties go to the earlier learner.
    single_losses = [cross_validated_losses(tau[:, [j]], y, patients, assignment, (0.,), folds)[0] for j in every]
    best = min(range(k), key=lambda j: (single_losses[j], j))
    one_hot = [1. if j == best else 0. for j in every]
    selected = {
        "loss_stack_11": dict(rule="stack", columns=every, weights=main[-1]["weights"], lambda0=main[-1]["lambda0"],
                              fallback=main[-1]["fallback"], **_summary(main[-1]["weights"])),
        "nnls_11": dict(rule="stack", columns=every, weights=unpenalized[-1]["weights"], lambda0=0.,
                        fallback=unpenalized[-1]["fallback"], **_summary(unpenalized[-1]["weights"])),
        "loss_single": dict(rule="stack", columns=every, weights=one_hot, learner=names[best],
                            cv_loss=single_losses[best], **_summary(one_hot)),
    }

    def change(history):
        if len(history) < 2:
            return None
        return float(np.abs(np.asarray(history[-1]["weights"]) - np.asarray(history[-2]["weights"])).sum())
    audit = dict(available=list(names), rows=int(tau.shape[0]), passes=passes, lambdas=list(lambdas),
                 inner_folds=folds, inner_seed=inner_seed, loss_stack_passes=main, nnls_passes=unpenalized,
                 loss_stack_last_change=change(main), nnls_last_change=change(unpenalized),
                 fallbacks=sum(h["fallback"] for h in main + unpenalized),
                 single_cv_losses=dict(zip(names, single_losses)),
                 loss_is_evidence=False, clinical_release=False)
    return LossStackFit(dict(stack_fit.models), names, selected, audit)
