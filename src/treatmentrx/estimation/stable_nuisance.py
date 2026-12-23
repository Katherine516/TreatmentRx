"""Prespecified partial pooling of terminal dose outcome regressions.

The reference dose has a common 13-term basis. Each other dose has a full
13-term deviation. Penalization borrows information without equating doses or
using simulation truth. Intercept and measured-modifier dose contrasts have
only the numerical 1e-8 ridge; other deviations are shrunk toward the reference.
"""
from __future__ import annotations

import math

from treatmentrx.estimation.linalg import weighted_least_squares
from treatmentrx.simulation.dose_cohort import ARMS

MIN_DOSE_PATIENTS = 9  # numerical support convention, not a power calculation
COMMON_OPTIONAL_RIDGE = 1.
DEVIATION_CORE_RIDGE = .5
DEVIATION_OPTIONAL_RIDGE = 2.
CORE = ("intercept", "activity", "age", "sex", "prior_response", "renal", "toxicity", "modifier")


def pooled_terminal_regression(cohort, design):
    names = design.free_names
    width = len(names)
    counts = {a: len({p.patient_index for p in cohort if p.stages[1].arm == a}) for a in ARMS}
    if any(n < MIN_DOSE_PATIENTS for n in counts.values()):
        raise ValueError(f"Insufficient pooled terminal dose support: counts={counts}, minimum={MIN_DOSE_PATIENTS}")
    if len({p.patient_index for p in cohort}) <= width*len(ARMS):
        raise ValueError("Insufficient independent patients for pooled terminal regression")
    for action in ARMS:
        modifiers = [design.modifier(p.stages[1].features) for p in cohort if p.stages[1].arm == action]
        if max(modifiers)-min(modifiers) <= 1e-8:
            raise ValueError("No within-dose modifier variation for pooled terminal regression")
    common_penalty = [1e-8 if name in CORE else COMMON_OPTIONAL_RIDGE for name in names]
    deviation_penalty = [1e-8 if name in ("intercept", "modifier") else
                         DEVIATION_CORE_RIDGE if name in CORE else DEVIATION_OPTIONAL_RIDGE for name in names]
    penalty = common_penalty + deviation_penalty*(len(ARMS)-1)
    rows, targets = [], []
    for patient in cohort:
        stage = patient.stages[1]
        basis = design.free(stage.features)
        row = list(basis)
        for action in ARMS[1:]:
            row += basis if stage.arm == action else [0.]*width
        rows.append(row)
        targets.append(stage.outcome)
    coefficients = weighted_least_squares(rows, targets, [1.]*len(rows), ridge=penalty)
    if not all(math.isfinite(x) for x in coefficients):
        raise ValueError("Nonfinite pooled terminal regression")
    shared = coefficients[:width]
    parameters = {ARMS[0]: shared}
    for i, action in enumerate(ARMS[1:], 1):
        parameters[action] = [x+y for x,y in zip(shared, coefficients[i*width:(i+1)*width])]
    return parameters, dict(method="pooled", reference_dose=ARMS[0], independent_counts=counts,
        minimum_dose_patients=MIN_DOSE_PATIENTS, total_coefficients=width*len(ARMS),
        term_names=list(names), common_penalties=common_penalty, deviation_penalties=deviation_penalty,
        protected_dose_terms=["intercept", "modifier"],
        caveat="Fixed shrinkage can bias dose contrasts; experimental bootstrap does not remove that bias")
