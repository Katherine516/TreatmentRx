"""Observed-data-only ensemble revisions. No simulator truth is accessible here.

Global score penalties are regularizers, not confidence bounds. The backward
algorithm uses disjoint stage-specific tuning samples to prevent future-policy
learning from leaking outcomes into current-stage validation.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import math
import random

from treatmentrx.estimation.terminal_ensemble import (
    LIBRARY, Learner, backend, basis, design, fit_learner, forest_regressor,
    weight_library, vote, _operator, _rows, _nuisance_design,
)
from treatmentrx.simulation.terminal_benefit import validate_cohort


def choices(proposals, weights, ties):
    np = backend()
    low = vote(proposals, weights, 2)
    totals = (np.asarray(proposals) == 1) @ np.asarray(weights).T
    ties = np.asarray(ties)
    if ties.shape != (len(weights),) or not np.isin(ties, (0, 1)).all():
        raise ValueError("One binary tie rule per candidate required")
    # Compare both sums, as v1 does; do not turn near ties into exact ties.
    other = (np.asarray(proposals) == 0) @ np.asarray(weights).T
    return np.where(totals == other, ties[None, :], low)


def vote_library(k, seed, random_draws=32):
    np = backend()
    if not 1 <= k <= 10:
        raise ValueError("Exact binary vote deduplication is limited to ten learners")
    raw = weight_library(k, seed, random_draws)
    cube = np.asarray(list(product((0, 1), repeat=k)))
    seen, weights, ties, legacy = {}, [], [], []
    for tie in (0, 1):
        signatures = choices(cube, raw, [tie]*len(raw)).T
        for w, signature in zip(raw, signatures):
            key = tuple(int(x) for x in signature)
            if key not in seen:
                seen[key] = len(weights)
                weights.append(w)
                ties.append(tie)
            if tie == 0:
                legacy.append(seen[key])
    return np.asarray(weights), np.asarray(ties), tuple(legacy)


@dataclass(frozen=True)
class BankPolicy:
    models: tuple
    weights: tuple
    tie: int
    target: object

    def __post_init__(self):
        if self.target.n_actions != 2 or any(m.target != self.target for m in self.models):
            raise ValueError("Revision requires compatible binary terminal targets")
        choices([[0]*len(self.models)], [self.weights], [self.tie])

    def choose(self, histories, stage):
        np = backend()
        return choices(np.column_stack([m.choose(histories, stage) for m in self.models]),
                       [self.weights], [self.tie])[:, 0]


def score_actions(train, heldout, target, train_actions, heldout_actions):
    """Policy-specific FQE and sequential DR; callers supply fold-trained actions."""
    np = backend()
    validate_cohort(train, target)
    validate_cohort(heldout, target)
    if {p.patient_id for p in train} & {p.patient_id for p in heldout}:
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
        ratio = (heldout_actions[t] == av[:, None]) / np.asarray([p.probabilities[t] for p in heldout])[:, None]
        dr = chosen + ratio*(dr-actual)
        path *= ratio
    if not np.isfinite(dr).all():
        raise ValueError("Nonfinite sequential scores")
    return dr, path


def bank_scores(train, heldout, models, weights, ties, target):
    np = backend()
    ids = frozenset(p.patient_id for p in train)
    if any(m.training_ids != ids or m.target != target for m in models):
        raise ValueError("Wrong training provenance")
    proposals = []
    action_sets = []
    for cohort in (train, heldout):
        p = [np.column_stack([m.choose([row.histories[t] for row in cohort], t)
                              for m in models]) for t in range(4)]
        action_sets.append([choices(v, weights, ties) for v in p])
        proposals.append(p)
    scores, paths = score_actions(train, heldout, target, *action_sets)
    return scores, paths, proposals[1], action_sets[1]


def stable_winner(scores, anchor, penalty=1., extra=None):
    """Empirical paired-score penalty; no post-selection coverage guarantee."""
    np = backend()
    if not math.isfinite(penalty) or penalty < 0:
        raise ValueError("Nonnegative finite regularization required")
    delta = scores - scores[:, anchor, None]
    se = delta.std(axis=0, ddof=1)/math.sqrt(len(scores))
    objective = delta.mean(axis=0) - penalty*se
    if extra is not None:
        objective -= np.asarray(extra)
    best = int(objective.argmax())
    if objective[best] <= objective[anchor] + 1e-12:
        best = anchor
    return best, dict(paired_gain=delta.mean(axis=0).tolist(),
                      empirical_se=se.tolist(), objective=objective.tolist(),
                      penalty=penalty, inference_valid=False)


@dataclass(frozen=True)
class GlobalFit:
    policies: dict
    models: tuple
    bank: tuple
    legacy_map: tuple
    audit: dict


def fit_global(cohort, target, seed, folds=5, repeats=2, random_draws=32, specs=LIBRARY):
    np = backend()
    validate_cohort(cohort, target)
    if target.n_actions != 2 or not 2 <= folds <= len(cohort)//20 or repeats < 1:
        raise ValueError("Invalid revision fold/menu design")
    k, n = len(specs), len(cohort)
    weights, ties, legacy = vote_library(k, seed+1, random_draws)
    scores = np.zeros((repeats, n, len(weights)))
    paths = np.zeros_like(scores)
    proposals = np.zeros((repeats, n, 4, k), dtype=int)
    audits = []
    for repeat in range(repeats):
        order = list(range(n))
        random.Random(seed+repeat*100003).shuffle(order)
        for fold in range(folds):
            vi = order[fold::folds]
            vi_set = set(vi)
            train = tuple(p for i, p in enumerate(cohort) if i not in vi_set)
            heldout = tuple(cohort[i] for i in vi)
            models = tuple(fit_learner(train, s, target, seed+repeat*100003+100*fold+i)
                           for i, s in enumerate(specs))
            sc, pa, pr, _ = bank_scores(train, heldout, models, weights, ties, target)
            scores[repeat, vi], paths[repeat, vi] = sc, pa
            proposals[repeat, vi] = np.stack(pr, axis=1)
            audits.append(dict(repeat=repeat, fold=fold,
                               training_ids=[p.patient_id for p in train],
                               validation_ids=[p.patient_id for p in heldout],
                               mean_scores=sc.mean(axis=0).tolist()))
    first, averaged = scores[0], scores.mean(axis=0)
    old_index = legacy[int(first[:, legacy].mean(axis=0).argmax())]
    old_single = int(first[:, :k].mean(axis=0).argmax())
    repeated_single = int(averaged[:, :k].mean(axis=0).argmax())
    chosen, selection = stable_winner(averaged, repeated_single)
    unpenalized = int(averaged.mean(axis=0).argmax())
    models = tuple(fit_learner(cohort, s, target, seed+1000+i) for i, s in enumerate(specs))
    bank = tuple(BankPolicy(models, tuple(w), int(t), target) for w, t in zip(weights, ties))
    policies = {s.name: models[i] for i, s in enumerate(specs)}
    policies.update(legacy_vote=bank[old_index], selected_single=models[old_single],
                    repeated_single=models[repeated_single], regularized_vote=bank[chosen],
                    repeated_vote=bank[unpenalized], equal_vote=bank[legacy[k]])
    final_proposals = np.stack([np.column_stack([m.choose([p.histories[t] for p in cohort], t)
                                                for m in models]) for t in range(4)], axis=1)
    audit = dict(patient_ids=[p.patient_id for p in cohort], folds=audits,
                 score_axes=["repeat", "patient", "candidate"], patient_scores=scores.tolist(),
                 proposal_axes=["repeat", "patient", "stage", "learner"], proposals=proposals.tolist(),
                 final_proposals=final_proposals.tolist(),
                 oof_to_refit_disagreement=(proposals != final_proposals[None]).mean(axis=(0, 1)).tolist(),
                 weights=weights.tolist(), ties=ties.tolist(), legacy_map=list(legacy),
                 selected=dict(legacy_vote=old_index, selected_single=old_single,
                               repeated_single=repeated_single, regularized_vote=chosen,
                               repeated_vote=unpenalized), selection=selection,
                 matched_paths=(paths > 0).sum(axis=1).tolist(),
                 library=[s.__dict__ for s in specs], clinical_release=False)
    return GlobalFit(policies, models, bank, legacy, audit)


@dataclass(frozen=True)
class StageRule:
    models: tuple
    weights: tuple
    tie: int
    mode: str

    def choose(self, histories, stage):
        np = backend()
        values = np.stack([m.values(histories, stage) for m in self.models], axis=1)
        if self.mode == "vote":
            return choices(values.argmax(axis=2), [self.weights], [self.tie])[:, 0]
        contrast = (values[:, :, 1]-values[:, :, 0]) @ np.asarray(self.weights)
        return np.where(contrast == 0, self.tie, (contrast > 0).astype(int))


@dataclass(frozen=True)
class BackwardPolicy:
    rules: tuple
    target: object
    training_ids: frozenset

    def choose(self, histories, stage):
        if type(stage) is not int or stage not in range(4):
            raise ValueError("Invalid decision stage")
        return self.rules[stage].choose(histories, stage)


def fit_common(core, target, stage, targets, spec, seed):
    """Q at the current stage, sharing only common-continuation suffix targets."""
    np = backend()
    hs = [[p.histories[t] for p in core] for t in range(4)]
    actions = [[p.actions[t] for p in core] for t in range(4)]
    if any(sum(a == arm for a in actions[t]) < 5 for arm in (0, 1) for t in range(stage, 4)):
        raise ValueError("Insufficient independent core stage/action support")
    if spec.kind == "forest":
        model = forest_regressor(seed+stage)
        model.fit(np.column_stack((_rows(hs[stage], target), actions[stage])), targets[stage])
        coefficients = [None]*4
        coefficients[stage] = model
    else:
        stages = [stage] if spec.kind == "stage" else list(range(stage, 4))
        x = np.concatenate([design(hs[t], t, actions[t], spec, target) for t in stages])
        penalty = np.full(x.shape[1], spec.ridge)
        if spec.kind == "pooled":
            width = basis(hs[stage], target, spec.tailoring).shape[1]
            penalty[-4*width:] = 50.
        beta = _operator(x, penalty) @ np.concatenate([targets[t] for t in stages])
        coefficients = [None]*4 if spec.kind == "stage" else [beta]
        if spec.kind == "stage":
            coefficients[stage] = beta
    return Learner(spec, target, tuple(coefficients), frozenset(p.patient_id for p in core), 1, 0.)


def suffix_return(cohort, target, start, rules, nuisances):
    np = backend()
    out = np.asarray([p.endpoint for p in cohort])
    for t in reversed(range(start, 4)):
        hs = [p.histories[t] for p in cohort]
        q = nuisances[t].values(hs, t)
        d = rules[t].choose(hs, t)
        a = np.asarray([p.actions[t] for p in cohort])
        idx = np.arange(len(cohort))
        out = q[idx, d] + (d == a)/np.asarray([p.probabilities[t] for p in cohort])*(out-q[idx, a])
    return out


def fit_backward(cohort, target, seed, mode="vote", random_draws=32, specs=LIBRARY):
    np = backend()
    validate_cohort(cohort, target)
    if target.n_actions != 2 or mode not in ("vote", "contrast") or len(cohort) < 200:
        raise ValueError("Backward binary study requires >=200 patients and a known combination")
    order = list(range(len(cohort)))
    random.Random(seed).shuffle(order)
    size = len(cohort)//10
    core = tuple(cohort[i] for i in order[5*size:])
    blocks = [tuple(cohort[i] for i in order[b*size:(b+1)*size]) for b in range(5)]
    anchor_models = tuple(fit_learner(core, s, target, seed+i) for i, s in enumerate(specs))
    weights, ties, _ = vote_library(len(specs), seed+1, random_draws)
    anchor_scores, _, _, _ = bank_scores(core, blocks[0], anchor_models, weights, ties, target)
    anchor_single = int(anchor_scores[:, :len(specs)].mean(axis=0).argmax())
    anchor, _ = stable_winner(anchor_scores, anchor_single)
    # For contrast stacking retain all numeric mixtures: vote-equivalent weights
    # need not be equivalent when applied to continuous treatment contrasts.
    if mode == "contrast":
        raw = weight_library(len(specs), seed+1, random_draws)
        anchor_weight = weights[anchor].copy()
        weights = np.concatenate((raw, anchor_weight[None]))
        ties = np.zeros(len(weights), dtype=int)
        anchor = len(weights)-1
    anchor_weight = weights[anchor]
    rules, nuisances = [None]*4, [None]*4
    targets = [None]*3 + [np.asarray([p.endpoint for p in core])]
    audits = []
    for t in reversed(range(4)):
        validation = blocks[t+1]
        models = tuple(fit_common(core, target, t, targets, s, seed+100*t+i)
                       for i, s in enumerate(specs))
        # The richest prespecified linear candidate supplies augmentation; it
        # never supplies simulator truth, and misspecification is allowed.
        nuisance_index = next(i for i, s in enumerate(specs) if s.tailoring == "nonlinear")
        nuisances[t] = models[nuisance_index]
        hs = [p.histories[t] for p in validation]
        values = np.stack([m.values(hs, t) for m in models], axis=1)
        if mode == "vote":
            proposals = choices(values.argmax(axis=2), weights, ties)
        else:
            margins = (values[:, :, 1]-values[:, :, 0]) @ weights.T
            proposals = np.where(margins == 0, ties[None], (margins > 0).astype(int))
        future = suffix_return(validation, target, t+1, rules, nuisances)
        q = nuisances[t].values(hs, t)
        actual = np.asarray([p.actions[t] for p in validation])
        action_scores = q.copy()
        for a in (0, 1):
            action_scores[:, a] += (actual == a)/np.asarray([p.probabilities[t] for p in validation])*(future-q[:, a])
        scores = np.take_along_axis(action_scores, proposals, axis=1)
        extra = .01*np.abs(weights-anchor_weight).sum(axis=1)
        winner, selection = stable_winner(scores, anchor, extra=extra)
        rules[t] = StageRule(models, tuple(weights[winner]), int(ties[winner]), mode)
        if t:
            hc = [p.histories[t] for p in core]
            d = rules[t].choose(hc, t)
            targets[t-1] = nuisances[t].values(hc, t)[np.arange(len(core)), d]
        audits.append(dict(stage=t, validation_ids=[p.patient_id for p in validation],
                           outcome_fit_ids=[p.patient_id for p in core],
                           continuation_tuning_ids=[p.patient_id for b in blocks[t+2:] for p in b],
                           anchor_ids=[p.patient_id for p in blocks[0]],
                           weights=list(rules[t].weights), tie=rules[t].tie,
                           selected=winner, anchor=anchor, selection=selection,
                           action_scores=action_scores.tolist(), proposals=proposals.tolist(),
                           common_target=f"B24 under frozen {mode} suffix after stage {t}"))
    policy = BackwardPolicy(tuple(rules), target, frozenset(p.patient_id for p in cohort))
    return policy, dict(mode=mode, core_n=len(core), stage_n=size, stages=audits,
                        refit_on_validation=False, clinical_release=False)
