"""A pooling-strength dial between stage-specific and shared terminal Q.

The pooled learner fits one treatment contrast common to all stages plus
stage-specific departures with a ridge penalty lam. Small lam lets each stage
have its own contrast; lam -> infinity is the shared model, which is fitted
exactly rather than approximated. Every dial member uses the same joint
fixed-point fit and Y basis, so moving along the dial changes how much is
shared and nothing else. The backward stage-specific learner is a reported
comparator, not a dial member: it also changes the fitting scheme.

Cross-validated selection uses held-out sequential augmented scores. Their
standard errors are selection heuristics after a data-driven choice, not
calibrated confidence intervals.
"""
from __future__ import annotations

import math
import random

from treatmentrx.estimation.terminal_ensemble import Spec, augmented_scores, backend, fit_learner
from treatmentrx.simulation.terminal_benefit import validate_cohort

# Ordered from least to most pooling; ties in selection go toward more pooling.
POOLING_GRID = (0.1, 1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0)
DIAL = tuple(f"pool_{lam:g}" for lam in POOLING_GRID) + ("shared",)
STAGE_COMPARATOR = "stage"


def fit_dial_member(cohort, target, name):
    if name == "shared":
        return fit_learner(cohort, Spec("shared", "shared", "Y"), target)
    if name == STAGE_COMPARATOR:
        return fit_learner(cohort, Spec("stage", "stage", "Y"), target)
    if name not in DIAL:
        raise ValueError("Unknown pooling candidate")
    return fit_learner(cohort, Spec(name, "pooled", "Y"), target,
                       deviation_penalty=POOLING_GRID[DIAL.index(name)])


def folds_for(cohort, fold_seed, folds):
    if type(folds) is not int or not 2 <= folds <= len(cohort)//20:
        raise ValueError("Invalid patient-fold design")
    order = list(range(len(cohort)))
    random.Random(fold_seed).shuffle(order)
    return [order[k::folds] for k in range(folds)]


def cross_validate(cohort, target, fold_seed, folds=5, names=DIAL):
    """Held-out augmented scores for every candidate, plus the fold-trained models.

    Returns a patient-by-candidate score matrix, every patient scored once by
    models that never saw them, and the fold models so their exact values can
    be compared with the scores that selected them.
    """
    np = backend()
    validate_cohort(cohort, target)
    scores = np.zeros((len(cohort), len(names)))
    fold_models = []
    for vi in folds_for(cohort, fold_seed, folds):
        held = set(vi)
        train = tuple(p for i, p in enumerate(cohort) if i not in held)
        heldout = tuple(cohort[i] for i in vi)
        models = tuple(fit_dial_member(train, target, name) for name in names)
        scores[vi], _ = augmented_scores(train, heldout, models, np.eye(len(names)), target)
        fold_models.append(models)
    return scores, fold_models


def select(scores):
    """CV argmax and a paired one-SE rule that moves toward more pooling.

    Both read the same scores. The one-SE rule keeps the most pooled candidate
    whose mean is within one paired standard error of the best, the
    conventional guard against choosing a noisier model on a noisy gain.
    """
    np = backend()
    scores = np.asarray(scores)
    n, k = scores.shape
    means = scores.mean(axis=0)
    best = max(range(k), key=lambda j: (means[j], j))
    eligible = []
    for j in range(k):
        diff = scores[:, best] - scores[:, j]
        se = float(diff.std(ddof=1) / math.sqrt(n)) if j != best else 0.
        if means[best] - means[j] <= se:
            eligible.append(j)
    se_mean = scores.std(axis=0, ddof=1) / math.sqrt(n)
    return dict(argmax=int(best), one_se=int(max(eligible)), means=means.tolist(),
                standard_errors=se_mean.tolist(), selection_heuristic_not_interval=True)
