"""Retain matched fold policies and stabilize complete-procedure selection.

Repeated scores are averaged within patients, never treated as new patients.
The penalties are heuristics, not calibrated inference. Simulator evaluation
must happen after this module returns all fitted policies and selections.
"""
from __future__ import annotations

from dataclasses import dataclass
import random

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_mechanism import (
    CANDIDATES, fit_procedures, procedure_scores,
)
from treatmentrx.estimation.terminal_revision import stable_winner
from treatmentrx.simulation.terminal_benefit import validate_cohort


def select_repeated(patient_scores):
    """Select full procedures using observed outcomes only; anchor index is zero."""
    np = backend()
    scores = np.asarray(patient_scores, dtype=float)
    if (scores.ndim != 3 or scores.shape[0] not in (1, 2) or scores.shape[1] < 2
            or scores.shape[2] != len(CANDIDATES) or not np.isfinite(scores).all()):
        raise ValueError("Finite repeat-by-patient-by-candidate scores required")
    averaged = scores.mean(axis=0)
    gains = (scores-scores[:, :, :1]).mean(axis=1)
    eligible = (gains > 1e-12).all(axis=0)
    eligible[0] = True
    selected, audits = {}, {}
    for name, data, penalty in (("original", scores[0], 1.),
                                ("repeated", averaged, 1.),
                                ("conservative", averaged, 2.)):
        selected[name], audits[name] = stable_winner(data, 0, penalty)
    # Restrict the candidate set rather than manufacturing pseudo-observations.
    allowed = np.flatnonzero(eligible)
    index, audit = stable_winner(averaged[:, allowed], 0, 1.)
    selected["consensus"] = int(allowed[index])
    audits["consensus"] = dict(audit, candidate_indices=allowed.tolist())
    return selected, dict(rules=audits, repeat_mean_gains=gains.tolist(),
                          consensus_eligible=eligible.tolist(), patient_n=scores.shape[1],
                          repeats=scores.shape[0], inference_valid=False,
                          repeats_are_independent_patients=False)


@dataclass(frozen=True)
class FoldFit:
    repeat: int
    fold: int
    train: tuple
    validation_indices: tuple
    fit: object


@dataclass(frozen=True)
class SelectionFit:
    folds: tuple
    full_fit: object
    second_full_fit: object
    scores: object
    selected: dict
    audit: dict

    @property
    def policies(self):
        return {name: self.full_fit.policies[CANDIDATES[index]]
                for name, index in self.selected.items()}


def fit_selection(cohort, target, seed, repeats=2, outer_folds=3, inner_folds=3,
                  random_draws=32, second_refit=False):
    """First repeat/full refit exactly match the legacy nested-fit recipe.

Retained objects are for feedback diagnostics, never for selecting using truth.
The second same-cohort fit diagnoses algorithmic randomness, not patient noise.
"""
    np = backend()
    validate_cohort(cohort, target)
    if (type(repeats) is not int or repeats not in (1, 2)
            or type(outer_folds) is not int or not 2 <= outer_folds <= 5
            or len(cohort)*(outer_folds-1)//outer_folds < 200):
        raise ValueError("One/two repeats and at least 200 outer-training patients required")
    scores = np.zeros((repeats, len(cohort), len(CANDIDATES)))
    retained, fold_audits = [], []
    for repeat in range(repeats):
        split_seed = seed+10000019*repeat
        order = list(range(len(cohort)))
        random.Random(split_seed).shuffle(order)
        for fold in range(outer_folds):
            vi = order[fold::outer_folds]
            vi_set = set(vi)
            train = tuple(p for i, p in enumerate(cohort) if i not in vi_set)
            validation = tuple(cohort[i] for i in vi)
            fit_seed = split_seed+100003*(fold+1)
            fit = fit_procedures(train, target, fit_seed, inner_folds, random_draws)
            values, paths = procedure_scores(train, validation, target,
                                            [fit.policies[n] for n in CANDIDATES])
            if values.shape != (len(vi), len(CANDIDATES)) or not np.isfinite(values).all():
                raise ValueError("Invalid held-out procedure scores")
            scores[repeat, vi] = values
            retained.append(FoldFit(repeat, fold, train, tuple(vi), fit))
            fold_audits.append(dict(repeat=repeat, fold=fold, fit_seed=fit_seed,
                training_ids=[p.patient_id for p in train],
                validation_ids=[p.patient_id for p in validation],
                validation_indices=vi, inner_audit=fit.audit,
                matched_paths=(paths > 0).sum(axis=0).tolist()))
    selected, selection = select_repeated(scores)
    final = fit_procedures(cohort, target, seed+900001, inner_folds, random_draws)
    second = (fit_procedures(cohort, target, seed+1900001, inner_folds, random_draws)
              if second_refit else None)
    audit = dict(patient_ids=[p.patient_id for p in cohort], candidates=list(CANDIDATES),
                 folds=fold_audits, patient_scores=scores.tolist(), selection=selection,
                 selected={name: CANDIDATES[i] for name, i in selected.items()},
                 final_audit=final.audit, final_fit_seed=seed+900001,
                 second_full_audit=None if second is None else second.audit,
                 second_fit_seed=None if second is None else seed+1900001,
                 clinical_release=False, scores_are_training_data=True)
    return SelectionFit(tuple(retained), final, second, scores, selected, audit)
