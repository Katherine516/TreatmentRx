"""Development-only assignment specification selection for synthetic benefit.

No outcomes, latent states, reference values or simulator probabilities enter
selection. An independent audit describes calibration; it cannot tune the fit.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
from statistics import mean
from types import SimpleNamespace

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.propensity import PropensityModel
from treatmentrx.estimation.patient_benefit import ACTION_SUPPORT_FLOOR
from treatmentrx.patient_benefit import design, feasible_actions, fingerprint, validate_cohort


@dataclass(frozen=True)
class AssignmentSpec:
    basis: str = "full"
    ridge: float = .5

    def __post_init__(self):
        if self.basis not in ("lean", "full") or isinstance(self.ridge, bool) or not isinstance(self.ridge, (int, float)) or not math.isfinite(self.ridge) or self.ridge <= 0:
            raise ValueError("Invalid assignment specification")


CANDIDATES = tuple(AssignmentSpec(basis, ridge) for basis in ("lean", "full") for ridge in (.5, 4., 16.))


def assignment_basis(state, specification):
    base = design(state)
    # Keep history/feasibility state in both specifications. Lean excludes
    # CRP, eGFR and ALT slopes, not their role in the feasible action menu.
    return base if specification.basis == "full" else [base[i] for i in (0, 1, 3, 4, 7, 8, 9, 10, 11, 12, 13)]


def fit_assignment(data, specification):
    validate_cohort(data)
    if not isinstance(specification, AssignmentSpec):
        raise ValueError("A validated assignment specification is required")
    rows = [SimpleNamespace(stages=(SimpleNamespace(features=p.visits[0].state, arm=p.visits[0].action),)) for p in data]
    if set(p.visits[0].action for p in data) != set(TREATMENT_ARMS):
        raise ValueError("Assignment training is missing an action")
    model = PropensityModel(rows, ridge=specification.ridge,
                            basis_fn=lambda state: assignment_basis(state, specification), feasible_fn=feasible_actions)
    if not model.fit.converged:
        raise ValueError("Assignment model did not converge")
    return model


def probability_scores(data, model):
    validate_cohort(data)
    rows, losses, briers = [], [], []
    for patient in data:
        visit = patient.visits[0]
        ps = model.probabilities(visit.state)
        if (set(ps) != set(TREATMENT_ARMS) or any(not math.isfinite(p) or not 0 <= p <= 1 for p in ps.values()) or
                not math.isclose(sum(ps.values()), 1., abs_tol=1e-8) or ps[visit.action] <= 0):
            raise ValueError("Invalid assignment probabilities")
        losses.append(-math.log(ps[visit.action]))
        briers.append(sum((ps[a]-float(a == visit.action))**2 for a in TREATMENT_ARMS))
        rows.append((visit.action, ps, feasible_actions(visit.state)))
    boundaries = (0., .025, .05, .1, .2, .4, 1.000001)
    reliability = {}
    for action in TREATMENT_ARMS:
        reliability[action] = []
        for lo, hi in zip(boundaries, boundaries[1:]):
            cell = [r for r in rows if action in r[2] and lo <= r[1][action] < hi]
            reliability[action].append({"lower": lo, "upper": min(hi, 1.), "patients": len(cell),
                "predicted": mean(r[1][action] for r in cell) if cell else None,
                "observed": mean(r[0] == action for r in cell) if cell else None})
    return {"patients": len(data), "log_loss": mean(losses), "brier": mean(briers),
            "min_raw_probability": min(r[1][a] for r in rows for a in r[2]),
            "below_support_patients": sum(min(r[1][a] for a in r[2]) < ACTION_SUPPORT_FLOOR for r in rows),
            "reliability_feasible_actions_only": reliability,
            "log_losses": losses}


def fold_number(identity, folds=3):
    return int(hashlib.sha256(identity.encode()).hexdigest(), 16) % folds


@dataclass(frozen=True)
class FrozenAssignment:
    specification: AssignmentSpec
    development_ids: tuple

    def __post_init__(self):
        if not isinstance(self.specification, AssignmentSpec) or type(self.development_ids) is not tuple or not self.development_ids or any(not isinstance(x, str) or not x for x in self.development_ids) or len(set(self.development_ids)) != len(self.development_ids):
            raise ValueError("An immutable assignment development record is required")

    @property
    def fingerprint(self):
        return fingerprint({"specification": asdict(self.specification), "development_ids": self.development_ids,
                            "purpose": "stage_zero_observed_action_log_loss", "version": 1})


def select_assignment(development):
    validate_cohort(development)
    if len(development) < 300:
        raise ValueError("At least 300 assignment development patients required")
    reports = []
    for spec in CANDIDATES:
        losses, failures = [], []
        for fold in range(3):
            train = [p for p in development if fold_number(p.patient_id) != fold]
            heldout = [p for p in development if fold_number(p.patient_id) == fold]
            try:
                fitted = fit_assignment(train, spec)
                losses.extend(probability_scores(heldout, fitted)["log_losses"])
            except (ValueError, ArithmeticError) as exc:
                failures.append({"fold": fold, "error": str(exc)})
        reports.append({"specification": asdict(spec), "failures": failures,
                        "cv_log_loss": mean(losses) if not failures and len(losses) == len(development) else None})
    valid = [i for i, r in enumerate(reports) if r["cv_log_loss"] is not None]
    if not valid:
        raise ValueError("No assignment candidate completed every development fold")
    chosen = min(valid, key=lambda i: (reports[i]["cv_log_loss"], CANDIDATES[i].basis != "lean", -CANDIDATES[i].ridge))
    frozen = FrozenAssignment(CANDIDATES[chosen], tuple(sorted(p.patient_id for p in development)))
    return frozen, {"candidates": reports, "selected": asdict(frozen.specification),
                    "selection_reads": "decision_states_and_observed_actions_only",
                    "fingerprint": frozen.fingerprint}


def audit_assignment(development, audit, frozen):
    validate_cohort(development)
    validate_cohort(audit)
    if tuple(sorted(p.patient_id for p in development)) != frozen.development_ids:
        raise ValueError("Audit development data do not match the frozen record")
    if set(frozen.development_ids) & {p.patient_id for p in audit}:
        raise ValueError("Assignment audit must be independent of specification development")
    reports = {}
    for name, specification in (("baseline", AssignmentSpec()), ("frozen_selected", frozen.specification)):
        try:
            reports[name] = probability_scores(audit, fit_assignment(development, specification))
            reports[name].pop("log_losses")
        except (ValueError, ArithmeticError) as exc:
            reports[name] = {"error": str(exc)}
    return {"audit_ids": sorted(p.patient_id for p in audit), "scores": reports,
            "scope": "independent_descriptive_calibration_audit_not_a_local_positivity_certificate",
            "used_for_tuning": False, "clinical_release": False}
