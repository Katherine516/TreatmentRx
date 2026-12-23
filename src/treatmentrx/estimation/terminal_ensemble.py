"""Opt-in policy-value-trained terminal ensemble; not a serving estimator.

Optional numerical imports are lazy. All selection uses observed trajectories;
only the feedback study may access counterfactual generator/reference functions.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import random

from treatmentrx.simulation.terminal_benefit import Target, validate_cohort


def backend():
    try:
        import numpy
    except ImportError as error:
        raise RuntimeError("Install the optional terminal-research extra in an isolated environment") from error
    return numpy


def forest_regressor(seed):
    """The pinned forest recipe, also used by opt-in continuation experiments."""
    from sklearn.ensemble import RandomForestRegressor
    return RandomForestRegressor(n_estimators=64, min_samples_leaf=15,
                                 max_depth=6, max_features=1.0,
                                 random_state=seed % (2**32), n_jobs=1)


@dataclass(frozen=True)
class Spec:
    name: str
    kind: str
    tailoring: str
    ridge: float = 1.0

    def __post_init__(self):
        if self.kind not in ("stage", "shared", "pooled", "forest") or self.tailoring not in ("X", "Y", "nonlinear"):
            raise ValueError("Unknown terminal learner")
        if not self.name or not math.isfinite(self.ridge) or self.ridge <= 0:
            raise ValueError("Invalid learner specification")


LIBRARY = (Spec("q_stage_X", "stage", "X"), Spec("q_shared_X", "shared", "X"),
           Spec("q_stage_Y", "stage", "Y"), Spec("q_shared_Y", "shared", "Y"),
           Spec("q_pooled_Y", "pooled", "Y"), Spec("q_nonlinear", "stage", "nonlinear"),
           Spec("q_forest", "forest", "Y"))


def _rows(histories, target):
    for h in histories:
        h.validate(target)
    return backend().asarray([[h.biomarker / 5, h.x, h.y, h.state, h.previous] for h in histories])


def basis(histories, target, tailoring, prognostic=False):
    np = backend()
    r = _rows(histories, target)
    one = np.ones(len(r))
    if prognostic:
        return np.column_stack((one, r))
    if tailoring == "X":
        return np.column_stack((one, r[:, 1], r[:, 3]))
    if tailoring == "Y":
        return np.column_stack((one, r[:, 1:]))
    x, y, z, prior = r[:, 1:].T
    return np.column_stack((one, x, y, z, prior, x*y, x*z, y*z, x*x, y*y))


def design(histories, stage, actions, spec, target):
    np = backend()
    if type(stage) is not int or stage not in range(4):
        raise ValueError("Stage outside four-decision target")
    f = basis(histories, target, spec.tailoring, prognostic=True)
    b = basis(histories, target, spec.tailoring)
    actions = np.asarray(actions)
    if actions.shape != (len(histories),) or not np.isin(actions, range(target.n_actions)).all():
        raise ValueError("Infeasible action vector")
    blip = np.concatenate([b * (actions == a)[:, None] for a in range(1, target.n_actions)], axis=1)
    if spec.kind in ("stage", "forest"):
        return np.column_stack((f, blip))
    free = np.zeros((len(histories), 4*f.shape[1]))
    free[:, stage*f.shape[1]:(stage+1)*f.shape[1]] = f
    if spec.kind == "shared":
        return np.column_stack((free, blip))
    deviations = np.zeros((len(histories), 4*blip.shape[1]))
    deviations[:, stage*blip.shape[1]:(stage+1)*blip.shape[1]] = blip
    return np.column_stack((free, blip, deviations))


def _operator(x, penalties):
    np = backend()
    return np.linalg.solve(x.T @ x + np.diag(np.broadcast_to(penalties, x.shape[1])), x.T)


@dataclass(frozen=True)
class Learner:
    spec: Spec
    target: Target
    coefficients: tuple
    training_ids: frozenset
    iterations: int
    residual: float

    def values(self, histories, stage):
        np = backend()
        if type(stage) is not int or stage not in range(4):
            raise ValueError("No decision at month 24")
        if self.spec.kind == "forest":
            rows = _rows(histories, self.target)
            return np.column_stack([self.coefficients[stage].predict(
                np.column_stack((rows, np.full(len(rows), a)))) for a in range(self.target.n_actions)])
        beta = self.coefficients[stage if self.spec.kind == "stage" else 0]
        return np.column_stack([design(histories, stage, [a]*len(histories), self.spec, self.target) @ beta
                                for a in range(self.target.n_actions)])

    def choose(self, histories, stage):
        return self.values(histories, stage).argmax(axis=1)


def fit_learner(cohort, spec, target, seed=0, deviation_penalty=50.0):
    np = backend()
    validate_cohort(cohort, target)
    if isinstance(deviation_penalty, bool) or not isinstance(deviation_penalty, (int, float)) \
            or not math.isfinite(deviation_penalty) or deviation_penalty <= 0:
        raise ValueError("Stage-departure penalty must be finite and positive")
    ids = frozenset(p.patient_id for p in cohort)
    hs = [[p.histories[t] for p in cohort] for t in range(4)]
    actions = np.asarray([p.actions for p in cohort])
    if any(sum(actions[:, t] == a) < 5 for t in range(4) for a in range(target.n_actions)):
        raise ValueError("Fewer than five independent training patients in a stage/action cell")
    endpoint = np.asarray([p.endpoint for p in cohort])
    if spec.kind in ("stage", "forest"):
        fits = [None] * 4
        pseudo = endpoint
        for t in reversed(range(4)):
            if spec.kind == "forest":
                from sklearn.ensemble import RandomForestRegressor
                model = RandomForestRegressor(n_estimators=64, min_samples_leaf=15,
                                              max_depth=6, max_features=1.0,
                                              random_state=(seed + t) % (2**32), n_jobs=1)
                model.fit(np.column_stack((_rows(hs[t], target), actions[:, t])), pseudo)
                fits[t] = model
            else:
                x = design(hs[t], t, actions[:, t], spec, target)
                fits[t] = _operator(x, spec.ridge) @ pseudo
            learner = Learner(spec, target, tuple(fits), ids, 1, 0.)
            if t:
                pseudo = learner.values(hs[t], t).max(axis=1)
        return learner
    xs = [design(hs[t], t, actions[:, t], spec, target) for t in range(4)]
    x = np.concatenate(xs)
    penalty = np.full(x.shape[1], spec.ridge)
    if spec.kind == "pooled":
        # Global treatment contrast plus penalized stage-specific departures.
        # 50 is the historical default every earlier study used; the sharing
        # study varies it to move between stage-specific and shared contrasts.
        width = basis(hs[0], target, spec.tailoring).shape[1] * (target.n_actions - 1)
        penalty[-4*width:] = deviation_penalty
    op = _operator(x, penalty)
    all_actions = [np.stack([design(hs[t], t, [a]*len(cohort), spec, target)
                            for a in range(target.n_actions)], axis=1) for t in range(4)]
    beta = np.zeros(x.shape[1])
    residual = math.inf
    for iteration in range(1, 201):
        targets = [np.max(all_actions[t+1] @ beta, axis=1) for t in range(3)] + [endpoint]
        updated = op @ np.concatenate(targets)
        residual = float(np.max(np.abs(updated - beta)))
        beta = updated
        if not np.isfinite(beta).all():
            raise ValueError("Nonfinite shared-Q iteration")
        if residual < 1e-7:
            return Learner(spec, target, (beta,), ids, iteration, residual)
    raise ValueError(f"Shared-Q fixed point did not converge: residual={residual}")


def weight_library(k, seed, random_draws=32):
    np = backend()
    if type(k) is not int or k < 1 or type(random_draws) is not int or random_draws < 0:
        raise ValueError("Invalid weight search size")
    rows = np.eye(k).tolist() + [[1/k]*k]
    for i in range(k):
        for j in range(i+1, k):
            for w in (.25, .5, .75):
                row = [0.]*k
                row[i], row[j] = w, 1-w
                rows.append(row)
    rng = random.Random(seed)
    for _ in range(random_draws):
        row = [rng.expovariate(1) for _ in range(k)]
        rows.append([v/sum(row) for v in row])
    return np.asarray(rows)


def vote(proposals, weights, n_actions):
    np = backend()
    proposals, weights = np.asarray(proposals), np.asarray(weights)
    if (proposals.ndim != 2 or weights.ndim != 2 or proposals.shape[1] != weights.shape[1]
            or not np.isfinite(weights).all() or (weights < 0).any()
            or not np.allclose(weights.sum(axis=1), 1, atol=1e-10, rtol=0)
            or not np.isin(proposals, range(n_actions)).all()):
        raise ValueError("Invalid voting proposals or simplex weights")
    totals = np.stack([(proposals == a) @ weights.T for a in range(n_actions)], axis=2)
    return totals.argmax(axis=2)


@dataclass(frozen=True)
class VotePolicy:
    models: tuple[Learner, ...]
    weights: tuple[float, ...]
    target: Target

    def __post_init__(self):
        if not self.models or any(m.target != self.target for m in self.models):
            raise ValueError("Incompatible policy targets")
        vote([[0]*len(self.models)], [self.weights], self.target.n_actions)

    def choose(self, histories, stage):
        np = backend()
        proposals = np.column_stack([m.choose(histories, stage) for m in self.models])
        return vote(proposals, [self.weights], self.target.n_actions)[:, 0]


@dataclass(frozen=True)
class FixedPolicy:
    action: int
    target: Target

    def choose(self, histories, stage):
        if type(stage) is not int or stage not in range(4) or type(self.action) is not int or self.action not in range(self.target.n_actions):
            raise ValueError("Invalid fixed policy")
        for h in histories:
            h.validate(self.target)
        return [self.action]*len(histories)


def _nuisance_design(histories, target, actions):
    np = backend()
    b = np.column_stack((basis(histories, target, "nonlinear"), _rows(histories, target)[:, 0]))
    return np.concatenate([b * (np.asarray(actions) == a)[:, None]
                           for a in range(target.n_actions)], axis=1)


def augmented_scores(train, heldout, models, weights, target):
    """Batched policy-specific FQE plus sequential augmentation on held-out rows.

Correct known randomization identifies the value even with misspecified FQE.
The diagnostics describe path support, not an effective sample size for DR.
"""
    np = backend()
    validate_cohort(train, target)
    validate_cohort(heldout, target)
    train_ids = {p.patient_id for p in train}
    test_ids = {p.patient_id for p in heldout}
    if train_ids & test_ids or any(m.training_ids != train_ids or m.target != target for m in models):
        raise ValueError("Policy/nuisance fitting and held-out evaluation must be patient-disjoint")
    n, m = len(train), len(heldout)
    c = len(weights)
    observed = np.asarray([p.actions for p in heldout])
    train_actions = np.asarray([p.actions for p in train])
    pseudo = np.repeat(np.asarray([p.endpoint for p in train])[:, None], c, axis=1)
    dr = np.repeat(np.asarray([p.endpoint for p in heldout])[:, None], c, axis=1)
    path = np.ones((m, c))
    for t in reversed(range(4)):
        ht, hv = [p.histories[t] for p in train], [p.histories[t] for p in heldout]
        dt = vote(np.column_stack([model.choose(ht, t) for model in models]), weights, target.n_actions)
        dv = vote(np.column_stack([model.choose(hv, t) for model in models]), weights, target.n_actions)
        x = _nuisance_design(ht, target, train_actions[:, t])
        beta = _operator(x, 1.0) @ pseudo
        qt = np.stack([_nuisance_design(ht, target, [a]*n) @ beta for a in range(target.n_actions)], axis=2)
        qv = np.stack([_nuisance_design(hv, target, [a]*m) @ beta for a in range(target.n_actions)], axis=2)
        pseudo = np.take_along_axis(qt, dt[:, :, None], axis=2)[:, :, 0]
        chosen = np.take_along_axis(qv, dv[:, :, None], axis=2)[:, :, 0]
        actual = np.take_along_axis(qv, np.broadcast_to(observed[:, t, None, None], (m, c, 1)), axis=2)[:, :, 0]
        probability = np.asarray([p.probabilities[t] for p in heldout])[:, None]
        ratio = (dv == observed[:, t, None]) / probability
        dr = chosen + ratio*(dr - actual)
        path *= ratio
    if not np.isfinite(dr).all():
        raise ValueError("Nonfinite sequential evaluation")
    return dr, path


@dataclass(frozen=True)
class FitResult:
    policy: VotePolicy
    best_single: Learner
    models: tuple[Learner, ...]
    audit: dict


def fit_ensemble(cohort, target, fold_seed, search_seed, model_seed=0, folds=5,
                 specs=LIBRARY, random_draws=32):
    np = backend()
    validate_cohort(cohort, target)
    if type(folds) is not int or not 2 <= folds <= len(cohort)//20 or not specs:
        raise ValueError("Invalid patient-fold design")
    if len({s.name for s in specs}) != len(specs):
        raise ValueError("Duplicate learner identities")
    weights = weight_library(len(specs), search_seed, random_draws)
    order = list(range(len(cohort)))
    random.Random(fold_seed).shuffle(order)
    scores = np.zeros((len(cohort), len(weights)))
    paths = np.zeros_like(scores)
    audits = []
    for fold in range(folds):
        vi = order[fold::folds]
        vi_set = set(vi)
        train = tuple(p for i, p in enumerate(cohort) if i not in vi_set)
        heldout = tuple(cohort[i] for i in vi)
        models = tuple(fit_learner(train, s, target, model_seed + fold*100 + i)
                       for i, s in enumerate(specs))
        scores[vi], paths[vi] = augmented_scores(train, heldout, models, weights, target)
        audits.append(dict(fold=fold, training_ids=sorted(p.patient_id for p in train),
                           heldout_ids=[p.patient_id for p in heldout],
                           convergences={m.spec.name: dict(iterations=m.iterations, residual=m.residual) for m in models}))
    means = scores.mean(axis=0)
    winner = int(means.argmax())
    best = int(means[:len(specs)].argmax())
    models = tuple(fit_learner(cohort, s, target, model_seed + 1000 + i) for i, s in enumerate(specs))
    denom = (paths*paths).sum(axis=0)
    ess = np.divide(paths.sum(axis=0)**2, denom, out=np.zeros_like(denom), where=denom > 0)
    audit = dict(target=target.contract(), training_n=len(cohort), folds=audits,
                 library=[s.__dict__ for s in specs], weight_candidates=weights.tolist(),
                 oof_values=means.tolist(), selected_index=winner, best_single=specs[best].name,
                 selected_weights=weights[winner].tolist(), selection_criterion="mean OOF E[B24^pi]",
                 selection_value_is_final_evidence=False, matched_paths=(paths > 0).sum(axis=0).tolist(),
                 path_ess=ess.tolist(), patient_scores_sha256=hashlib.sha256(scores.tobytes()).hexdigest(),
                 final_convergences={m.spec.name: dict(iterations=m.iterations, residual=m.residual) for m in models},
                 clinical_release=False)
    return FitResult(VotePolicy(models, tuple(weights[winner]), target), models[best], models, audit)


def example(result, history, stage=0):
    """An actual fitted example, with vote shares explicitly not probabilities."""
    proposals = {m.spec.name: int(m.choose([history], stage)[0]) for m in result.models}
    return dict(month=stage*6, history=history.__dict__, learner_proposals=proposals,
                weights=dict(zip(proposals, result.policy.weights)),
                research_action=int(result.policy.choose([history], stage)[0]),
                clinical_action=None, clinical_release=False,
                note="Weighted votes are not probabilities of benefit; no individual uncertainty claim")
