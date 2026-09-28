"""Development-only selection of optional inference curvature.

Mandatory histories and the recorded modifier remain in both candidates.
The criterion predicts observed immediate rewards on held-out development
patients. It cannot inspect inference/test patients or simulator truth.
"""
from __future__ import annotations

import math
import statistics

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.linalg import weighted_least_squares, cholesky_inverse
from treatmentrx.estimation.regimen_study import folds, validate_cohort
from treatmentrx.simulation.dose_cohort import ARMS

CANDIDATES = ("linear_modifier", "nonlinear_modifier")


def design_diagnostics(cohort, specification):
    """Unpenalized Gram conditioning, recorded separately for each dose/stage."""
    design = InferenceDesign.fit(cohort, specification)
    width = len(design.free_names)
    report = {}
    for stage in (0, 1):
        for action in ARMS:
            rows = [design.free(p.stages[stage].features) for p in cohort
                    if p.stages[stage].arm == action]
            gram = [[sum(row[i]*row[j] for row in rows) for j in range(width)]
                    for i in range(width)]
            inverse = cholesky_inverse(gram) if len(rows) > width else None
            condition = (max(sum(abs(x) for x in row) for row in gram) *
                         max(sum(abs(x) for x in row) for row in inverse)) if inverse else None
            if condition is not None and not math.isfinite(condition):
                condition = None
            report[f"{action}:stage-{stage}"] = dict(count=len(rows), terms=width,
                gram_condition_inf=condition,
                weak_design=condition is None or condition > 1e10)
    return report


def select_inference_specification(development, *, folds_count=3):
    """Select optional curvature by paired out-of-fold reward loss.

    The larger basis wins only when its patient-paired loss improvement exceeds
    one standard error. A failed fit cannot win. An all-failed selection returns
    the lean reference with support_passed=False; subsequent decisions review.
    """
    validate_cohort(development)
    if len(development) < 60 or type(folds_count) is not int or folds_count < 2:
        raise ValueError("Insufficient development patients/folds")
    losses = {name: {} for name in CANDIDATES}
    failures = {name: [] for name in CANDIDATES}
    for train, heldout in folds(development, folds_count):
        for spec in CANDIDATES:
            if failures[spec]:
                continue
            try:
                design = InferenceDesign.fit(train, spec)
                width = len(design.free_names)
                coefficients = [{}, {}]
                for stage in (0, 1):
                    for action in ARMS:
                        examples = [p.stages[stage] for p in train if p.stages[stage].arm == action]
                        if len(examples) <= width:
                            raise ValueError(f"Insufficient {action} stage-{stage} development support")
                        rows = [design.free(s.features) for s in examples]
                        coefficients[stage][action] = weighted_least_squares(
                            rows, [s.outcome for s in examples], [1.]*len(rows), ridge=1e-8)
                for patient in heldout:
                    squared = []
                    for stage, observation in enumerate(patient.stages):
                        basis = design.free(observation.features)
                        predicted = sum(x*b for x,b in zip(basis,coefficients[stage][observation.arm]))
                        squared.append((observation.outcome-predicted)**2)
                    losses[spec][patient.patient_index] = statistics.mean(squared)
            except (ValueError, ArithmeticError) as error:
                failures[spec].append(str(error))
    expected = {p.patient_index for p in development}
    valid = {s: not failures[s] and set(losses[s]) == expected and all(
        math.isfinite(x) for x in losses[s].values()) for s in CANDIDATES}
    means = {s: statistics.mean(losses[s].values()) if valid[s] else None for s in CANDIDATES}
    lean, rich = CANDIDATES
    paired_se = None
    if valid[lean] and valid[rich]:
        differences = [losses[lean][key]-losses[rich][key] for key in sorted(expected)]
        paired_se = statistics.stdev(differences)/math.sqrt(len(differences))
        selected = rich if statistics.mean(differences) > paired_se else lean
    elif valid[lean]:
        selected = lean
    elif valid[rich]:
        selected = rich
    else:
        selected = lean
    return selected, dict(method="three-fold patient-paired immediate reward loss; one-SE complexity rule",
        candidates=list(CANDIDATES), mean_loss=means, paired_standard_error=paired_se,
        failures=failures, selection_support_passed=any(valid.values()),
        selected=selected, patients=len(development), clinical_release=False)
