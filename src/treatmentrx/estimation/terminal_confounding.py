"""Stack-11 and LS-11 when treatment probabilities must be estimated.

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_CONFOUNDING_PROTOCOL_20261207.md`. The frozen modules assume a
known probability of 0.5 in three places: the DR learner's contrast targets, the
sequential policy scores that choose Stack-11's weights and the CV-chosen
learner, and LS-11's pseudo-outcomes. This module repeats those steps with a
probability per patient and reuses everything else. At probability 0.5 it
reproduces the frozen code, which the tests require.

Adjustment assumes the recorded history explains treatment choice. If doctors
reacted to something unrecorded, every score here is biased and nothing in the
observed data reveals it.

A probability used for a patient always comes from a model fitted without that
patient.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random

from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation import terminal_loss_stack as ls
from treatmentrx.estimation import terminal_stack as stack
from treatmentrx.estimation.terminal_ensemble import (
    LIBRARY, _nuisance_design, _operator, _rows, backend, design, fit_learner, forest_regressor,
)
from treatmentrx.simulation.terminal_benefit import Trajectory, validate_cohort

CLIP = .05
RIDGE = 1.
DR = "dr_forest"
FAMILIES = ("stack_11",)


def nominal(records, target):
    """Records in the frozen learners' input type.

    That type demands a recorded probability of 0.5. The learners given these
    rows never read it, and everything that does use a probability is
    re-implemented below.
    """
    cohort = tuple(Trajectory(p.patient_id, p.histories, p.actions, (.5,)*4) for p in records)
    validate_cohort(cohort, target)
    return cohort


def ids(records):
    return frozenset(p.patient_id for p in records)


# Treatment probabilities ----------------------------------------------------
def logistic(x, a, ridge=RIDGE, max_iterations=100):
    """Ridge logistic regression by damped Newton steps. Column 0 is the unpenalized intercept."""
    np = backend()
    x, a = np.asarray(x, dtype=float), np.asarray(a, dtype=float)
    if not np.isfinite(x).all() or not np.isin(a, (0, 1)).all() or not 0 < a.mean() < 1:
        raise ValueError("Finite design and both treatments are required")
    penalty = np.full(x.shape[1], float(ridge))
    penalty[0] = 0.

    def objective(b):
        eta = x @ b
        return float(np.logaddexp(0, eta).sum() - a @ eta + .5*(penalty*b) @ b)
    b = np.zeros(x.shape[1])
    current = objective(b)
    for _ in range(max_iterations):
        p = 1/(1 + np.exp(-(x @ b)))
        gradient = x.T @ (a - p) - penalty*b
        if np.abs(gradient).max() < 1e-8*len(a):
            return b
        step = np.linalg.solve((x*(p*(1 - p))[:, None]).T @ x + np.diag(penalty), gradient)
        scale = 1.
        while (proposed := objective(b + scale*step)) > current + 1e-12*abs(current):
            scale /= 2
            if scale < 1e-8:
                raise ArithmeticError("Logistic regression did not converge")
        b, current = b + scale*step, proposed
    raise ArithmeticError("Logistic regression did not converge")


def _logistic_design(records, stage, target):
    np = backend()
    rows = _rows([p.histories[stage] for p in records], target)
    return np.column_stack((np.ones(len(rows)), rows))


@dataclass(frozen=True)
class Assignment:
    """Fitted probabilities of action 1, one logistic model per visit."""
    target: object
    coefficients: tuple
    training_ids: frozenset
    clip: float = CLIP

    def raw(self, records, stage):
        np = backend()
        return 1/(1 + np.exp(-(_logistic_design(records, stage, self.target) @ self.coefficients[stage])))

    def treated(self, records, stage):
        return backend().clip(self.raw(records, stage), self.clip, 1 - self.clip)


def estimated(records, target):
    """The study's rule: main effects of the recorded history."""
    return Assignment(target, tuple(logistic(_logistic_design(records, t, target), [p.actions[t] for p in records])
                                    for t in range(4)), ids(records))


@dataclass(frozen=True)
class Known:
    """Probabilities supplied from outside: a constant, or a table by patient id.

    The table holds simulator truth and exists only for the labelled comparison
    of estimated with true probabilities.
    """
    constant: float = .5
    table: object = None
    training_ids: frozenset = frozenset()

    def treated(self, records, stage):
        np = backend()
        if self.table is None:
            return np.full(len(records), self.constant)
        return np.asarray([self.table[p.patient_id][stage] for p in records])


def probabilities(model, records):
    """P(action 1) as (patients, visits), refusing a model that saw any of them."""
    np = backend()
    if model.training_ids & ids(records):
        raise ValueError("Treatment probabilities must come from a model fitted without these patients")
    p = np.column_stack([model.treated(records, t) for t in range(4)])
    if not np.isfinite(p).all() or (p <= 0).any() or (p >= 1).any():
        raise ValueError("Treatment probabilities must lie strictly between 0 and 1")
    return p


def aipw(mu0, mu1, actions, outcome, probability):
    """`terminal_headroom.aipw_contrast` with one probability per row."""
    return (mu1 - mu0 + actions/probability*(outcome - mu1)
            - (1 - actions)/(1 - probability)*(outcome - mu0))


# Learners --------------------------------------------------------------------
def fit_outcome_learners(records, target, seed):
    """The ten learners that never use a treatment probability, with `fit_library`'s seeds."""
    cohort = nominal(records, target)
    makers = [lambda s=s, i=i: fit_learner(cohort, s, target, seed + i)
              for i, s in enumerate(LIBRARY + lib.ADDED_SPECS)]
    makers.append(lambda: lib.fit_boost(cohort, target, seed + 200))
    models, failures = {}, {}
    for name, make in zip((n for n in lib.NAMES if n != DR), makers):
        try:
            models[name] = make()
        except (ValueError, ArithmeticError) as error:
            failures[name] = f"{type(error).__name__}: {error}"
    return models, failures


def fit_dr(records, target, seed, assignment):
    """`terminal_headroom.fit_dr` with estimated probabilities, fitted on the opposite half."""
    np = backend()
    hs, actions, pseudo = lib._arrays(nominal(records, target), target)
    n = len(records)
    order = list(range(n))
    random.Random(seed).shuffle(order)
    halves = [np.asarray(sorted(order[:n//2])), np.asarray(sorted(order[n//2:]))]
    treated = np.zeros((n, 4))
    for k in (0, 1):
        held = [records[i] for i in halves[1 - k]]
        treated[halves[1 - k]] = probabilities(assignment([records[i] for i in halves[k]], target), held)
    outcome, contrast = [None]*4, [None]*4
    for t in reversed(range(4)):
        x, x0, x1 = (design(hs[t], t, a, lib.OUTCOME_SPEC, target) for a in (actions[:, t], [0]*n, [1]*n))
        mu0, mu1, betas = np.zeros(n), np.zeros(n), []
        for k in (0, 1):
            fit_on, predict_on = halves[k], halves[1 - k]
            beta = _operator(x[fit_on], lib.OUTCOME_SPEC.ridge) @ pseudo[fit_on]
            mu0[predict_on], mu1[predict_on] = x0[predict_on] @ beta, x1[predict_on] @ beta
            betas.append(beta)
        outcome[t] = (betas[0] + betas[1])/2
        rows = _rows(hs[t], target)
        contrast[t] = forest_regressor(seed + 100 + t).fit(
            rows, aipw(mu0, mu1, actions[:, t].astype(float), pseudo, treated[:, t]))
        if t:
            pseudo = mu0 + np.maximum(contrast[t].predict(rows), 0.)
    return lib.DRLearner(target, tuple(outcome), tuple(contrast), ids(records))


# Stack-11 --------------------------------------------------------------------
def score_actions(train, heldout, target, train_actions, heldout_actions, treated):
    """`terminal_revision.score_actions` with a probability per held-out patient and visit.

    Doubly robust: consistent if either the probabilities or the fitted-Q
    models are right. The path weight multiplies four visits, so poor overlap
    inflates its variance sharply.
    """
    np = backend()
    if ids(train) & ids(heldout):
        raise ValueError("Training/validation overlap")
    n, m, c = len(train), len(heldout), heldout_actions[0].shape[1]
    pseudo = np.repeat(np.asarray([p.endpoint for p in train])[:, None], c, axis=1)
    dr = np.repeat(np.asarray([p.endpoint for p in heldout])[:, None], c, axis=1)
    path = np.ones((m, c))
    for t in reversed(range(4)):
        ht, hv = [p.histories[t] for p in train], [p.histories[t] for p in heldout]
        at, av = [p.actions[t] for p in train], np.asarray([p.actions[t] for p in heldout])
        beta = _operator(_nuisance_design(ht, target, at), 1.) @ pseudo
        qt = np.stack([_nuisance_design(ht, target, [a]*n) @ beta for a in (0, 1)], axis=2)
        qv = np.stack([_nuisance_design(hv, target, [a]*m) @ beta for a in (0, 1)], axis=2)
        pseudo = np.take_along_axis(qt, train_actions[t][:, :, None], axis=2)[:, :, 0]
        chosen = np.take_along_axis(qv, heldout_actions[t][:, :, None], axis=2)[:, :, 0]
        actual = np.take_along_axis(qv, np.broadcast_to(av[:, None, None], (m, c, 1)), axis=2)[:, :, 0]
        observed = np.where(av == 1, treated[:, t], 1 - treated[:, t])
        ratio = (heldout_actions[t] == av[:, None]) / observed[:, None]
        dr = chosen + ratio*(dr - actual)
        path *= ratio
    if not np.isfinite(dr).all():
        raise ValueError("Nonfinite sequential scores")
    return dr, path


@dataclass(frozen=True)
class Folds:
    """The patient folds and every learner that does not depend on the probabilities."""
    records: tuple
    target: object
    fit_seed: int
    repeats: int
    folds: int
    splits: tuple
    fits: tuple
    full: tuple


def fit_folds(records, target, fit_seed, fold_seed, repeats=stack.REPEATS, folds=stack.FOLDS):
    """`fit_stack`'s fold design and seeds. Shared by every probability mode."""
    n = len(records)
    if type(repeats) is not int or repeats < 1 or type(folds) is not int or not 2 <= folds <= n // 20:
        raise ValueError("Invalid repeated patient-fold design")
    nominal(records, target)
    splits, fits = [], []
    for r in range(repeats):
        order = list(range(n))
        random.Random(fold_seed + 100003*r).shuffle(order)
        splits += [(r, f, sorted(order[f::folds])) for f in range(folds)]
    for r, f, held in splits:
        held_set = set(held)
        train = tuple(p for i, p in enumerate(records) if i not in held_set)
        models, failed = fit_outcome_learners(train, target, fit_seed + 1000*(r*folds + f + 1))
        fits.append((train, tuple(records[i] for i in held), models, failed))
    return Folds(tuple(records), target, fit_seed, repeats, folds, tuple(splits), tuple(fits),
                 fit_outcome_learners(records, target, fit_seed))


@dataclass(frozen=True)
class AdjustedFit:
    """Both methods under one way of obtaining the treatment probabilities."""
    models: dict
    names: tuple
    selected: dict
    audit: dict

    def policy(self, name):
        spec = self.selected[name]
        return lib.CombinedPolicy(tuple(self.models[self.names[c]] for c in spec["columns"]),
                                  (spec["weights"],)*4, spec["rule"])


def effective_size(paths):
    """Effective number of held-out patients whose four treatments match the policy."""
    total = float((paths**2).sum())
    return float(paths.sum())**2/total if total else 0.


def fit_methods(shared, assignment, weights_seed, inner_seed, draws=lib.DIRICHLET_DRAWS, lambdas=ls.LAMBDAS,
                passes=ls.PASSES, inner=ls.INNER_FOLDS, families=FAMILIES):
    """Stack-11, the CV-chosen learner and LS-11 from one set of folds.

    `assignment(records, target)` returns a probability model. The vote banks of
    the earlier study are scored only on request: they double the cost and no
    hypothesis here uses them.
    """
    np = backend()
    records, target, n = shared.records, shared.target, len(shared.records)
    failures = {}

    def add_dr(train, models, failed, seed, label):
        models, failed = dict(models), dict(failed)
        try:
            models[DR] = fit_dr(train, target, seed + 300, assignment)
        except (ValueError, ArithmeticError) as error:
            failed[DR] = f"{type(error).__name__}: {error}"
        for name, error in failed.items():
            failures.setdefault(name, []).append(f"{label}: {error}")
        if any(m.training_ids != ids(train) for m in models.values()):
            raise ValueError("Held-out scoring must use learners fitted without the held-out patients")
        return models
    fits = [(train, held, add_dr(train, models, failed, shared.fit_seed + 1000*(r*shared.folds + f + 1),
                                 f"repeat {r} fold {f}"))
            for (r, f, _), (train, held, models, failed) in zip(shared.splits, shared.fits)]
    full = add_dr(records, *shared.full, shared.fit_seed, "full")
    available = tuple(name for name in lib.NAMES if name not in failures)
    if not available:
        raise ValueError("Every learner failed to fit")
    every = list(range(len(available)))
    original = [i for i, name in enumerate(available) if name in lib.ORIGINAL]
    bank = lib.weight_bank(len(every), weights_seed + len(every), draws)
    banks = [dict(family="stack_11", rule="stack", columns=every, weights=bank),
             dict(family="vote_11", rule="vote", columns=every, weights=bank)]
    if original:
        banks.append(dict(family="vote_7", rule="vote", columns=original,
                          weights=lib.weight_bank(len(original), weights_seed + len(original), draws)))
    banks = [b for b in banks if b["family"] in families]
    if not banks or banks[0]["family"] != "stack_11":
        raise ValueError("The stack bank is required")
    total = sum(len(b["weights"]) for b in banks)
    scores, paths = np.zeros((shared.repeats, n, total)), np.zeros((shared.repeats, n, total))
    treated = np.zeros((shared.repeats, n, 4))
    clipped = []
    for (r, _, held), (train, heldout, models) in zip(shared.splits, fits):
        model = assignment(train, target)
        treated[r, held] = probabilities(model, heldout)
        if isinstance(model, Assignment):
            raw = np.column_stack([model.raw(heldout, t) for t in range(4)])
            clipped.append(float(((raw < model.clip) | (raw > 1 - model.clip)).mean()))
        scores[r, held], paths[r, held] = score_actions(
            train, heldout, target, stack.candidate_actions(models, available, train, banks),
            stack.candidate_actions(models, available, heldout, banks), treated[r, held])
    chosen, means, _ = stack.select(scores.mean(axis=0), banks)
    flat = [(b, i) for b in banks for i in range(len(b["weights"]))]
    selected = {}
    for name in stack.POLICIES:
        if name in chosen:
            b, i = flat[chosen[name]]
            selected[name] = dict(
                rule=b["rule"], columns=list(b["columns"]), weights=[float(w) for w in b["weights"][i]],
                cv_score=float(means[chosen[name]]),
                matching_patients=float(np.mean([effective_size(paths[r, :, chosen[name]]) for r in range(shared.repeats)])))
    selected["single"]["learner"] = available[int(np.argmax(selected["single"]["weights"]))]
    loss, loss_audit = _loss_stack(shared, fits, available, treated, inner_seed, lambdas, passes, inner)
    selected.update(loss)
    audit = dict(available=list(available), failures=failures, loss=loss_audit,
                 learner_cv_scores={name: float(means[i]) for i, name in enumerate(available)},
                 clipped_share=float(np.mean(clipped)) if clipped else None,
                 cv_score_is_evidence=False, clinical_release=False)
    return AdjustedFit({name: full[name] for name in available}, available, selected, audit), treated


# LS-11 -----------------------------------------------------------------------
def pseudo_outcomes(data, beta, treated):
    """`terminal_loss_stack.pseudo_outcomes` with probabilities [repeat, patient, visit].

    Each row divides by one visit's probability, never by a product of four.
    """
    np = backend()
    repeats, stages, n, _ = data.shape
    gamma = np.empty((repeats, stages, n))
    for r in range(repeats):
        combined = data.tau[r] @ beta
        regret = np.maximum(combined, 0.) - data.actions.T*combined
        later = np.zeros(n)
        for t in reversed(range(stages)):
            gamma[r, t] = aipw(data.mu0[r, t], data.mu1[r, t], data.actions[:, t], data.endpoint + later, treated[r, :, t])
            later = later + regret[t]
    return gamma


def _loss_stack(shared, fits, names, treated, inner_seed, lambdas, passes, inner):
    """LS-11's passes and deployment rule, unchanged except for the pseudo-outcomes."""
    np = backend()
    target = shared.target
    trace = dict(splits=shared.splits, fits=[(nominal(train, target), nominal(held, target), models)
                                             for train, held, models in fits])
    data = ls.level_one(nominal(shared.records, target), target, trace, names)
    assignment = ls.inner_folds(len(shared.records), inner_seed, inner)
    lambdas = tuple(sorted(float(v) for v in lambdas))
    k = len(names)
    beta, history = np.full(k, 1/k), []
    for _ in range(passes):
        tau, y, patients = ls._rows(data, pseudo_outcomes(data, beta, treated))
        # Arguments as in the frozen `_passes`, which leaves the inner folds at their default.
        losses = ls.cross_validated_losses(tau, y, patients, assignment, lambdas)
        lam = ls.choose_lambda(losses, lambdas)
        fitted = ls.fit_weights(tau, y, lam)
        w, fallback = ls.deployed(fitted)
        if math.isinf(lam) and not fallback:
            w = np.full(k, 1/k)
        history.append(dict(lambda0=lam, weights=w.tolist(), fallback=fallback))
        beta = fitted if not fallback else np.full(k, 1/k)
    last = history[-1]
    spec = dict(rule="stack", columns=list(range(k)), **last, **ls._summary(last["weights"]))
    return dict(loss_stack_11=spec), dict(passes=history, fallbacks=sum(h["fallback"] for h in history))
