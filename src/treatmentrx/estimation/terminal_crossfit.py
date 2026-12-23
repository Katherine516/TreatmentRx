"""Repeated patient-held-out policy scoring with persistent backward-fit roles.

This opt-in research procedure returns one complete policy. Its empirical-SE
penalty is a regularizer, not an uncertainty guarantee. No simulator truth enters
fitting, allocation, nuisance regression or selection.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import random

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_mechanism import fit_backward_variant, MajorityPolicy
from treatmentrx.estimation.terminal_precision import (
    FIT_SEED_STRIDE, StabilizedFit, fit_stabilized, precision_scores,
)
from treatmentrx.estimation.terminal_revision import fit_global, stable_winner
from treatmentrx.simulation.terminal_benefit import validate_cohort

NAMES = ("selected_single", "shuffled", "persistent")
METHODS = ("legacy", "spline")


def patient_role(patient_id, seed):
    """Stable under cohort expansion/reordering; never uses outcomes or covariates."""
    if not isinstance(patient_id, str) or not patient_id or type(seed) is not int or seed < 0:
        raise ValueError("Nonempty patient ID and nonnegative integer seed required")
    key = f"terminal-persistent-roles-v1/{seed}/{len(patient_id)}:{patient_id}"
    bucket = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big") % 10
    return "core" if bucket >= 5 else ("anchor" if bucket == 0 else f"stage_{bucket-1}")


def persistent_partition(cohort, target, seed):
    validate_cohort(cohort, target)
    if len(cohort) < 200:
        raise ValueError("At least 200 patients required")
    roles = {name: [] for name in ("core", "anchor", "stage_0", "stage_1", "stage_2", "stage_3")}
    for p in cohort:
        roles[patient_role(p.patient_id, seed)].append(p)
    # Do not rebalance or retry a seed: that would erase the persistence property.
    for name, rows in roles.items():
        stages = range(4) if name in ("core", "anchor") else (int(name[-1]),)
        if any(sum(p.actions[t] == a for p in rows) < 5 for t in stages for a in (0, 1)):
            raise ValueError(f"Insufficient persistent role/action support: {name}")
    return tuple(roles["core"]), tuple(tuple(roles[name]) for name in
        ("anchor", "stage_0", "stage_1", "stage_2", "stage_3"))


def fit_persistent(cohort, target, seed, random_draws=32):
    seeds = [seed+i*FIT_SEED_STRIDE for i in range(3)]
    partitions = [persistent_partition(cohort, target, s) for s in seeds]
    fits = tuple(fit_backward_variant(cohort, target, s, nuisance="rich", random_draws=random_draws,
                                     role_partition=partition) for s, partition in zip(seeds, partitions))
    return StabilizedFit(MajorityPolicy(tuple(f.policy for f in fits), target), fits,
        dict(seeds=seeds, training_ids=[p.patient_id for p in cohort],
             components=[f.audit for f in fits], role_rule="patient-ID SHA256; no rebalancing",
             role_counts=[dict(core=len(c), blocks=[len(b) for b in bs]) for c, bs in partitions],
             clinical_release=False))


@dataclass(frozen=True)
class MenuFit:
    policies: tuple
    individuals: tuple
    audit: dict


def fit_menu(cohort, target, seed, random_draws=32):
    global_fit = fit_global(cohort, target, seed, folds=3, repeats=1, random_draws=random_draws)
    anchor = global_fit.models[global_fit.audit["selected"]["repeated_single"]]
    shuffled = fit_stabilized(cohort, target, seed+40001, random_draws)
    persistent = fit_persistent(cohort, target, seed+40001, random_draws)
    return MenuFit((anchor, shuffled.policy, persistent.policy), global_fit.models,
        dict(global_fit=global_fit.audit, shuffled=shuffled.audit, persistent=persistent.audit))


def select_scores(patient_scores):
    """Average repeats WITHIN patients; overlapping folds do not create new N.

The reported SE does not account for shared training sets or adaptive selection
and is deliberately not used as a calibrated confidence interval.
"""
    np = backend()
    scores = np.asarray(patient_scores, dtype=float)
    if (scores.ndim != 3 or scores.shape[0] not in (1, 2) or scores.shape[1] < 2
            or scores.shape[2] != len(NAMES) or not np.isfinite(scores).all()):
        raise ValueError("Finite repeat-by-patient-by-three-candidate scores required")
    averaged = scores.mean(axis=0)
    gains = (scores-scores[:, :, :1]).mean(axis=1)
    eligible = (gains > 1e-12).all(axis=0)
    eligible[0] = True
    selected, audits = {}, {}
    for name, values in (("one_repeat", scores[0]), ("repeated", averaged)):
        selected[name], audits[name] = stable_winner(values, 0, 1.)
    allowed = np.flatnonzero(eligible)
    j, audit = stable_winner(averaged[:, allowed], 0, 1.)
    selected["consensus"] = int(allowed[j])
    audits["consensus"] = dict(audit, candidate_indices=allowed.tolist())
    return selected, dict(rules=audits, patient_n=scores.shape[1], repeats=scores.shape[0],
                         repeat_gains=gains.tolist(), inference_valid=False,
                         repeats_are_independent_patients=False)


@dataclass(frozen=True)
class Fold:
    repeat: int
    fold: int
    validation_indices: tuple
    fit: MenuFit


@dataclass(frozen=True)
class CrossFit:
    folds: tuple
    full: MenuFit
    scores: dict
    selected: dict
    audit: dict


def fit_crossfit(cohort, target, seed, repeats=2, outer_folds=3, random_draws=32):
    np = backend()
    validate_cohort(cohort, target)
    if (type(repeats) is not int or repeats not in (1, 2) or type(outer_folds) is not int
            or not 2 <= outer_folds <= 5 or len(cohort)*(outer_folds-1)//outer_folds < 200):
        raise ValueError("One/two repeats and at least 200 outer-training patients required")
    scores = {m: np.zeros((repeats, len(cohort), len(NAMES))) for m in METHODS}
    folds, audits = [], []
    for repeat in range(repeats):
        order = list(range(len(cohort)))
        random.Random(seed+10000019*repeat).shuffle(order)
        for fold in range(outer_folds):
            vi = order[fold::outer_folds]
            held = set(vi)
            train = tuple(p for i, p in enumerate(cohort) if i not in held)
            validation = tuple(cohort[i] for i in vi)
            # Fix algorithmic seeds across all folds and the full refit. This
            # isolates cohort/role changes, not fresh forest/proposal randomness.
            fitted = fit_menu(train, target, seed, random_draws)
            paths = {}
            for method in METHODS:
                values, path = precision_scores(train, validation, target, fitted.policies, method)
                scores[method][repeat, vi] = values
                paths[method] = (path > 0).sum(axis=0).tolist()
            folds.append(Fold(repeat, fold, tuple(vi), fitted))
            audits.append(dict(repeat=repeat, fold=fold, fit_seed=seed,
                training_ids=[p.patient_id for p in train], validation_ids=[p.patient_id for p in validation],
                validation_indices=vi, matched_paths=paths, fit=fitted.audit))
    selected, selection_audits = {}, {}
    for method in METHODS:
        selected[method], selection_audits[method] = select_scores(scores[method])
    full = fit_menu(cohort, target, seed, random_draws)
    return CrossFit(tuple(folds), full, scores, selected,
        dict(patient_ids=[p.patient_id for p in cohort], candidates=list(NAMES), folds=audits,
             patient_scores={m: x.tolist() for m, x in scores.items()}, selected=selected,
             selections=selection_audits, full=full.audit, shared_algorithm_seed=seed,
             clinical_release=False, scores_are_selection_data=True))
