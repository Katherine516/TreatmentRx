"""Observed-data mechanism controls and nested selection of complete policies.

Every outer fold refits the whole candidate procedure. Role rotation combines
actions and is scored as its own policy; component validation scores are not
reused to assess the aggregate. No simulator truth is available in this module.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random

from treatmentrx.estimation.terminal_ensemble import (
    LIBRARY, backend, fit_learner, weight_library, _nuisance_design, _operator,
)
from treatmentrx.estimation.terminal_revision import (
    BackwardPolicy, StageRule, bank_scores, choices, fit_common, fit_global,
    score_actions, stable_winner, suffix_return, vote_library,
)
from treatmentrx.simulation.terminal_benefit import validate_cohort

NONLINEAR = next(i for i, spec in enumerate(LIBRARY) if spec.name == "q_nonlinear")
PENALTIES = (0., .5, 1.)
CANDIDATES = ("selected_single", "global_0", "global_0.5", "global_1",
              "backward_legacy", "backward_rich", "backward_rotated")


def split_roles(cohort, seed, rotation=0):
    if type(rotation) is not int or rotation not in range(10) or len(cohort) < 200:
        raise ValueError("At least 200 patients and a rotation from zero to nine required")
    order = list(range(len(cohort)))
    random.Random(seed).shuffle(order)
    size = len(cohort)//10
    shift = rotation*size
    order = order[shift:]+order[:shift]
    core = tuple(cohort[i] for i in order[5*size:])
    blocks = tuple(tuple(cohort[i] for i in order[b*size:(b+1)*size]) for b in range(5))
    return core, blocks


@dataclass(frozen=True)
class ActionRegression:
    target: object
    stage: int
    coefficients: object
    training_ids: frozenset

    def values(self, histories, stage):
        if stage != self.stage:
            raise ValueError("Wrong continuation stage")
        np = backend()
        return np.column_stack([_nuisance_design(histories, self.target, [a]*len(histories)) @
                                self.coefficients for a in (0, 1)])


def fit_rich(core, target, stage, response):
    np = backend()
    hs = [p.histories[stage] for p in core]
    actions = [p.actions[stage] for p in core]
    if any(actions.count(a) < 5 for a in (0, 1)):
        raise ValueError("Insufficient core action support")
    y = np.asarray(response)
    if y.shape != (len(core),) or not np.isfinite(y).all():
        raise ValueError("Invalid continuation response")
    beta = _operator(_nuisance_design(hs, target, actions), 1.) @ y
    return ActionRegression(target, stage, beta, frozenset(p.patient_id for p in core))


@dataclass(frozen=True)
class BackwardFit:
    policy: object
    nuisances: tuple
    audit: dict


def fit_backward_variant(cohort, target, seed, nuisance="legacy", penalty=1.,
                         rotation=0, fixed_index=None, random_draws=32, *, role_partition=None):
    np = backend()
    validate_cohort(cohort, target)
    if (target.n_actions != 2 or nuisance not in ("legacy", "rich") or
            not math.isfinite(penalty) or penalty < 0 or
            (fixed_index is not None and (type(fixed_index) is not int or fixed_index not in range(len(LIBRARY))))):
        raise ValueError("Invalid backward variant")
    if role_partition is None:
        core, blocks = split_roles(cohort, seed, rotation)
    else:
        # An explicit partition changes allocation only, never the fitting recipe.
        # Reject omissions, duplicates and substituted outcomes before any fitting.
        core, blocks = role_partition
        original = {p.patient_id: p for p in cohort}
        assigned = tuple(core) + tuple(p for block in blocks for p in block)
        if (rotation != 0 or len(blocks) != 5 or not core or any(not b for b in blocks)
                or len(assigned) != len(cohort)
                or len({p.patient_id for p in assigned}) != len(cohort)
                or any(original.get(p.patient_id) != p for p in assigned)):
            raise ValueError("Role partition must contain each original patient exactly once")
    anchor_models = tuple(fit_learner(core, s, target, seed+i) for i, s in enumerate(LIBRARY))
    weights, ties, _ = vote_library(len(LIBRARY), seed+1, random_draws)
    scores, _, _, _ = bank_scores(core, blocks[0], anchor_models, weights, ties, target)
    anchor_single = int(scores[:, :len(LIBRARY)].mean(axis=0).argmax())
    anchor, _ = stable_winner(scores, anchor_single, penalty)
    anchor_weight = weights[anchor].copy()
    weights = np.concatenate((weight_library(len(LIBRARY), seed+1, random_draws), anchor_weight[None]))
    anchor = len(weights)-1
    if fixed_index is not None:
        anchor_weight = np.eye(len(LIBRARY))[fixed_index]
    rules, nuisances = [None]*4, [None]*4
    targets = [None]*3+[np.asarray([p.endpoint for p in core])]
    audits = []
    for t in reversed(range(4)):
        validation = blocks[t+1]
        models = tuple(fit_common(core, target, t, targets, s, seed+100*t+i)
                       for i, s in enumerate(LIBRARY))
        nuisances[t] = models[NONLINEAR] if nuisance == "legacy" else fit_rich(core, target, t, targets[t])
        hs = [p.histories[t] for p in validation]
        predictions = np.stack([m.values(hs, t) for m in models], axis=1)
        margins = (predictions[:, :, 1]-predictions[:, :, 0]) @ weights.T
        proposals = (margins > 0).astype(int)
        future = suffix_return(validation, target, t+1, rules, nuisances)
        q = nuisances[t].values(hs, t)
        actual = np.asarray([p.actions[t] for p in validation])
        action_scores = q.copy()
        for a in (0, 1):
            action_scores[:, a] += (actual == a)/np.asarray([p.probabilities[t] for p in validation])*(future-q[:, a])
        scores = np.take_along_axis(action_scores, proposals, axis=1)
        winner, selection = stable_winner(scores, anchor, penalty,
                                          .01*np.abs(weights-anchor_weight).sum(axis=1))
        chosen = anchor_weight if fixed_index is not None else weights[winner]
        rules[t] = StageRule(models, tuple(chosen), 0, "contrast")
        if t:
            hc = [p.histories[t] for p in core]
            d = rules[t].choose(hc, t)
            targets[t-1] = nuisances[t].values(hc, t)[np.arange(len(core)), d]
        audits.append(dict(stage=t, validation_ids=[p.patient_id for p in validation],
                           outcome_fit_ids=[p.patient_id for p in core],
                           continuation_tuning_ids=[p.patient_id for b in blocks[t+2:] for p in b],
                           anchor_ids=[p.patient_id for p in blocks[0]], weights=list(chosen),
                           selected=None if fixed_index is not None else winner,
                           selection=selection, action_scores=action_scores.tolist(),
                           proposals=proposals.tolist(), nuisance=nuisance,
                           common_target=f"B24 under this frozen suffix after stage {t}"))
    policy = BackwardPolicy(tuple(rules), target, frozenset(p.patient_id for p in cohort))
    return BackwardFit(policy, tuple(nuisances), dict(stages=audits, rotation=rotation,
                       nuisance=nuisance, fixed_index=fixed_index, core_n=len(core),
                       stage_n=len(blocks[0]), refit_on_validation=False))


def fit_frozen_suffix(core, target, policy, nuisance):
    """Both nuisance families evaluate the same supplied continuation policy."""
    if nuisance not in ("legacy", "rich") or policy.target != target:
        raise ValueError("Invalid fixed-suffix evaluation")
    np = backend()
    models, targets = [None]*4, [None]*3+[np.asarray([p.endpoint for p in core])]
    for t in reversed(range(4)):
        models[t] = (fit_common(core, target, t, targets, LIBRARY[NONLINEAR], 0)
                     if nuisance == "legacy" else fit_rich(core, target, t, targets[t]))
        if t:
            hs = [p.histories[t] for p in core]
            d = np.asarray(policy.choose(hs, t))
            targets[t-1] = models[t].values(hs, t)[np.arange(len(core)), d]
    return tuple(models)


@dataclass(frozen=True)
class MajorityPolicy:
    policies: tuple
    target: object

    def __post_init__(self):
        if len(self.policies) % 2 != 1 or any(p.target != self.target for p in self.policies):
            raise ValueError("Odd number of target-compatible policies required")

    def choose(self, histories, stage):
        np = backend()
        proposals = np.column_stack([p.choose(histories, stage) for p in self.policies])
        if not np.isin(proposals, (0, 1)).all():
            raise ValueError("Invalid component action")
        return (proposals.sum(axis=1) > len(self.policies)//2).astype(int)


@dataclass(frozen=True)
class ProcedureFit:
    policies: dict
    audit: dict


def fit_procedures(cohort, target, seed, inner_folds=3, random_draws=32):
    np = backend()
    global_fit = fit_global(cohort, target, seed, folds=inner_folds, repeats=1, random_draws=random_draws)
    scores = np.asarray(global_fit.audit["patient_scores"]).mean(axis=0)
    anchor = global_fit.audit["selected"]["repeated_single"]
    policies = {"selected_single": global_fit.models[anchor]}
    indices = {}
    for penalty in PENALTIES:
        chosen, _ = stable_winner(scores, anchor, penalty)
        name = f"global_{penalty:g}"
        policies[name] = global_fit.bank[chosen]
        indices[name] = chosen
    legacy = fit_backward_variant(cohort, target, seed+40001, random_draws=random_draws)
    rotations = [fit_backward_variant(cohort, target, seed+40001, nuisance="rich", rotation=r,
                                     random_draws=random_draws) for r in (0, 3, 6)]
    policies.update(backward_legacy=legacy.policy, backward_rich=rotations[0].policy,
                    backward_rotated=MajorityPolicy(tuple(r.policy for r in rotations), target))
    return ProcedureFit(policies, dict(global_fit=global_fit.audit, penalty_indices=indices,
                        legacy=legacy.audit, rotations=[r.audit for r in rotations]))


def procedure_scores(train, heldout, target, policies):
    np = backend()
    actions = [[np.column_stack([p.choose([row.histories[t] for row in cohort], t) for p in policies])
                for t in range(4)] for cohort in (train, heldout)]
    return score_actions(train, heldout, target, *actions)


@dataclass(frozen=True)
class NestedFit:
    policy: object
    unpenalized_policy: object
    full_fit: ProcedureFit
    audit: dict


def fit_nested(cohort, target, seed, outer_folds=3, inner_folds=3, random_draws=32):
    np = backend()
    validate_cohort(cohort, target)
    if type(outer_folds) is not int or not 2 <= outer_folds <= 5 or len(cohort)*(outer_folds-1)//outer_folds < 200:
        raise ValueError("At least 200 training patients per outer fold required")
    order = list(range(len(cohort)))
    random.Random(seed).shuffle(order)
    scores = np.zeros((len(cohort), len(CANDIDATES)))
    folds = []
    for fold in range(outer_folds):
        vi = order[fold::outer_folds]
        vi_set = set(vi)
        train = tuple(p for i, p in enumerate(cohort) if i not in vi_set)
        validation = tuple(cohort[i] for i in vi)
        fit = fit_procedures(train, target, seed+100003*(fold+1), inner_folds, random_draws)
        scores[vi], paths = procedure_scores(train, validation, target, [fit.policies[n] for n in CANDIDATES])
        folds.append(dict(fold=fold, training_ids=[p.patient_id for p in train],
                          validation_ids=[p.patient_id for p in validation],
                          inner_audit=fit.audit, matched_paths=(paths > 0).sum(axis=0).tolist()))
    chosen, selection = stable_winner(scores, 0, 1.)
    unpenalized = int(scores.mean(axis=0).argmax())
    final = fit_procedures(cohort, target, seed+900001, inner_folds, random_draws)
    audit = dict(patient_ids=[p.patient_id for p in cohort], candidates=list(CANDIDATES),
                 folds=folds, patient_scores=scores.tolist(), selected=CANDIDATES[chosen],
                 unpenalized_selected=CANDIDATES[unpenalized], selection=selection,
                 final_audit=final.audit, scores_are_training_data=True,
                 whole_procedure_refit=True, clinical_release=False)
    return NestedFit(final.policies[CANDIDATES[chosen]], final.policies[CANDIDATES[unpenalized]], final, audit)
