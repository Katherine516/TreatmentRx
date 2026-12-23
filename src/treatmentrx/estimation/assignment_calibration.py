"""Development-selected assignment regularization and temperature scaling.

Selection reads histories and observed actions only. Nested patient folds assess
the selection procedure; raw assignment truth and reward outcomes are unused.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import asdict, dataclass, replace

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.propensity import PropensityModel
from treatmentrx.estimation.regimen_study import folds
from treatmentrx.simulation.dose_cohort import ARMS, feasible_actions

RIDGES = (.25, 1., 4.)
TEMPERATURES = (.75, 1., 1.5)


@dataclass(frozen=True)
class AssignmentSpec:
    ridge: float = .25
    temperature: float = 1.

    def __post_init__(self):
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0
               for x in (self.ridge, self.temperature)):
            raise ValueError("Positive finite assignment ridge and temperature required")


def rescale_probabilities(probabilities, temperature):
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid assignment temperature")
    if set(probabilities) != set(ARMS) or any(not math.isfinite(x) or x < 0 for x in probabilities.values()):
        raise ValueError("Invalid assignment probabilities")
    positive = {a: math.log(p)/temperature for a,p in probabilities.items() if p > 0}
    if not positive:
        raise ValueError("Empty assignment menu")
    maximum = max(positive.values())
    weights = {a: math.exp(x-maximum) for a,x in positive.items()}
    total = sum(weights.values())
    return {a: weights.get(a, 0.)/total for a in ARMS}


@dataclass(frozen=True)
class AssignmentModel:
    model: object
    specification: AssignmentSpec
    patient_ids: frozenset

    @property
    def fit(self):
        return self.model.fit

    @property
    def ridge(self):
        return self.specification.ridge

    def probabilities(self, features):
        return rescale_probabilities(self.model.probabilities(features), self.specification.temperature)


def fit_assignment(cohort, stage, specification):
    if type(stage) is not int or stage not in (0, 1) or not isinstance(specification, AssignmentSpec):
        raise ValueError("Invalid assignment stage/specification")
    counts = {a: len({p.patient_index for p in cohort if p.stages[stage].arm == a}) for a in ARMS}
    if any(n == 0 for n in counts.values()):
        raise ValueError("An assignment dose has no independent observations")
    rows = [replace(p, stages=(p.stages[stage],)) for p in cohort]
    design = InferenceDesign.fit(rows, "linear_modifier")
    model = PropensityModel(rows, arms=ARMS, ridge=specification.ridge,
                            basis_fn=design.free, feasible_fn=feasible_actions)
    if not model.fit.converged:
        raise ValueError("Assignment calibration fit did not converge")
    return AssignmentModel(model, specification, frozenset(p.patient_index for p in cohort))


def probability_scores(rows):
    """Proper scores and fixed per-dose reliability bins on observed labels."""
    if not rows:
        return dict(patients=0, log_loss=None, brier=None, reliability={})
    log_losses, briers = [], []
    for _, action, probabilities in rows:
        if (set(probabilities) != set(ARMS) or action not in ARMS or
                any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities.values()) or
                not math.isclose(sum(probabilities.values()),1.,abs_tol=1e-8)):
            raise ValueError("Invalid probability score row")
        p = probabilities[action]
        if p <= 0 or not math.isfinite(p):
            raise ValueError("Nonpositive observed-action probability")
        log_losses.append(-math.log(p))
        briers.append(sum((probabilities[a]-float(a == action))**2 for a in ARMS))
    bins = (0., .05, .1, .2, .4, .6, .8, 1.0000001)
    reliability = {}
    for action in ARMS:
        cells = []
        for lo, hi in zip(bins, bins[1:]):
            # Structural zeros are included but counted separately, so an
            # apparently good lowest bin cannot conceal safety exclusions.
            group = [r for r in rows if lo <= r[2][action] < hi]
            cells.append(dict(lower=lo, upper=min(1.,hi), count=len(group),
                structural_zero_count=sum(r[2][action] == 0 for r in group),
                predicted=statistics.mean(r[2][action] for r in group) if group else None,
                observed=statistics.mean(float(r[1] == action) for r in group) if group else None))
        reliability[action] = cells
    return dict(patients=len(rows), log_loss=statistics.mean(log_losses),
                brier=statistics.mean(briers), reliability=reliability)


def _select(cohort, stage):
    candidates = [AssignmentSpec(r,t) for r in RIDGES for t in TEMPERATURES]
    rows = {spec: [] for spec in candidates}
    failures = {spec: [] for spec in candidates}
    for fold, (train, heldout) in enumerate(folds(cohort, 3)):
        for ridge in RIDGES:
            try:
                fitted = fit_assignment(train, stage, AssignmentSpec(ridge,1.))
                raw = [(p.patient_index, p.stages[stage].arm,
                        fitted.probabilities(p.stages[stage].features)) for p in heldout]
                for temp in TEMPERATURES:
                    spec = AssignmentSpec(ridge,temp)
                    rows[spec].extend((i,a,rescale_probabilities(ps,temp)) for i,a,ps in raw)
            except (ValueError, ArithmeticError) as error:
                for temp in TEMPERATURES:
                    failures[AssignmentSpec(ridge,temp)].append(dict(fold=fold, reason=str(error)))
    scores = {s: probability_scores(rows[s]) if not failures[s] and len(rows[s]) == len(cohort) else None
              for s in candidates}
    valid = [s for s in candidates if scores[s] is not None]
    selected = min(valid, key=lambda s: (scores[s]["log_loss"], -s.ridge, abs(s.temperature-1.))) if valid else None
    return selected, [dict(specification=asdict(s), scores=scores[s], failures=failures[s]) for s in candidates]


def select_assignment_specifications(development):
    ids = [p.patient_index for p in development]
    if len(set(ids)) != len(ids) or len(ids) < 60:
        raise ValueError("At least 60 unique assignment-development patients required")
    selected_specs, stage_reports = [], []
    for stage in (0, 1):
        nested_rows, fixed_rows, audit, failures = [], [], [], []
        for fold, (train, heldout) in enumerate(folds(development, 3)):
            record = dict(fold=fold, training_ids=sorted(p.patient_index for p in train),
                          heldout_ids=sorted(p.patient_index for p in heldout))
            audit.append(record)
            try:
                spec, _ = _select(train, stage)
                if spec is None:
                    raise ValueError("No valid inner assignment specification")
                fitted = fit_assignment(train, stage, spec)
                reference = fit_assignment(train, stage, AssignmentSpec())
                record["selected"] = asdict(spec)
                for p in heldout:
                    s = p.stages[stage]
                    nested_rows.append((p.patient_index,s.arm,fitted.probabilities(s.features)))
                    fixed_rows.append((p.patient_index,s.arm,reference.probabilities(s.features)))
            except (ValueError, ArithmeticError) as error:
                failures.append(dict(fold=fold, reason=str(error)))
        spec, candidates = _select(development, stage)
        selected_specs.append(spec or AssignmentSpec())
        complete = not failures and len(nested_rows) == len(development)
        stage_reports.append(dict(stage=stage, selected=asdict(spec) if spec else None,
            candidates=candidates, nested_folds=audit, failures=failures,
            nested_selected_scores=probability_scores(nested_rows) if complete else None,
            nested_fixed_scores=probability_scores(fixed_rows) if complete else None,
            support_passed=spec is not None and complete))
    return tuple(selected_specs), dict(method="Nested patient-fold log-loss selection of ridge and temperature",
        patients=sorted(ids), stages=stage_reports,
        support_passed=all(x["support_passed"] for x in stage_reports),
        caveat="Proper-score improvement does not establish conditional probability calibration or positivity",
        clinical_release=False)
