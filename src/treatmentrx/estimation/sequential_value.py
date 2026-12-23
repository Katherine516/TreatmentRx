"""Cross-fitted, fixed-policy continuation targets for the two-visit dose study.

No simulator reward, transition, truth or recorded assignment probability is
used. These are conditional regression estimators, not calibrated causal bands.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, replace

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.linalg import weighted_least_squares
from treatmentrx.estimation.model_registry import MANDATORY
from treatmentrx.estimation.propensity import PropensityModel
from treatmentrx.estimation.regimen_study import folds, raw_probabilities, SUPPORT_FLOOR
from treatmentrx.simulation.dose_cohort import ARMS, ESTIMAND, feasible_actions

SEQUENTIAL_SPECS = ("sequential_linear", "sequential_spline")
STABLE_SPECS = ("stable_linear", "stable_interaction", "stable_spline")
ALL_SEQUENTIAL_SPECS = SEQUENTIAL_SPECS + STABLE_SPECS + ("switching_continuation",)
STABLE_PROPENSITY_RIDGE = .25
NUISANCE_SPEC = "nonlinear_modifier"
KNOT_VARIABLES = ("activity", "renal", "toxicity")


@dataclass(frozen=True)
class ContinuationDesign:
    base: InferenceDesign
    specification: str
    knots: tuple

    @classmethod
    def fit(cls, cohort, specification):
        if specification not in SEQUENTIAL_SPECS + STABLE_SPECS:
            raise ValueError("Unknown sequential specification")
        # Stage zero preprocessing cannot use a patient's later measurements.
        first = [replace(p, stages=(p.stages[0],)) for p in cohort]
        base = InferenceDesign.fit(first, "linear_modifier")
        knots = []
        if specification in ("sequential_spline", "stable_spline"):
            for name in KNOT_VARIABLES:
                values = sorted((p.stages[0].features[name]-base.base.means[name]) /
                                base.base.scales[name] for p in cohort)
                knots.extend((name, values[int(q*(len(values)-1))]) for q in (1/3, 2/3))
        return cls(base, specification, tuple(knots))

    @property
    def free_names(self):
        names = self.base.free_names
        if self.specification in ("sequential_spline", "stable_spline", "stable_interaction"):
            names += tuple(name+"_x_modifier" for name in MANDATORY)
        if self.specification in ("sequential_spline", "stable_spline"):
            names += ("activity_x_renal", "sex_x_renal", "activity_squared", "renal_squared")
            names += tuple(f"{name}_hinge_{i}{suffix}" for i, (name, _) in enumerate(self.knots)
                           for suffix in ("", "_x_modifier"))
        return names

    @property
    def support_names(self):
        return self.base.support_names

    def support_vector(self, features):
        return self.base.support_vector(features)

    def free(self, features):
        result = self.base.free(features)
        if self.specification in ("sequential_spline", "stable_spline", "stable_interaction"):
            z = dict(zip(MANDATORY, result[1:7]))
            modifier = result[-1]
            result += [z[name]*modifier for name in MANDATORY]
        if self.specification in ("sequential_spline", "stable_spline"):
            result += [z["activity"]*z["renal"], z["sex"]*z["renal"],
                       z["activity"]**2, z["renal"]**2]
            for name, knot in self.knots:
                hinge = max(0., z[name]-knot)
                result += [hinge, hinge*modifier]
        return result


def _regression(cohort, design, stage, targets, ridge):
    width = len(design.free_names)
    parameters, counts = {}, {}
    for action in ARMS:
        rows = [p for p in cohort if p.stages[stage].arm == action]
        counts[action] = len({p.patient_index for p in rows})
        if counts[action] <= width:
            raise ValueError(f"Insufficient independent patients: stage={stage}, action={action}, "
                             f"count={counts[action]}, terms={width}")
        parameters[action] = weighted_least_squares(
            [design.free(p.stages[stage].features) for p in rows],
            [targets[p.patient_index] for p in rows], [1.]*len(rows), ridge=ridge)
        if not all(math.isfinite(x) for x in parameters[action]):
            raise ValueError("Nonfinite sequential value regression")
    return parameters, counts


@dataclass
class TerminalNuisance:
    design: InferenceDesign
    parameters: dict
    propensity: object
    patient_ids: frozenset
    diagnostics: dict = field(default_factory=dict)

    def values(self, features):
        basis = self.design.free(features)
        return {a: sum(x*b for x, b in zip(basis, beta)) for a, beta in self.parameters.items()}


def fit_terminal_nuisance(cohort, *, method="independent", assignment_spec=None):
    if method not in ("independent", "pooled"):
        raise ValueError("Unknown terminal nuisance method")
    terminal = [replace(p, stages=(p.stages[1],)) for p in cohort]
    design = InferenceDesign.fit(terminal, NUISANCE_SPEC)
    if method == "pooled":
        from treatmentrx.estimation.stable_nuisance import pooled_terminal_regression
        parameters, diagnostics = pooled_terminal_regression(cohort, design)
    else:
        parameters, counts = _regression(cohort, design, 1,
            {p.patient_index: p.stages[1].outcome for p in cohort}, 1e-8)
        diagnostics = dict(method=method, independent_counts=counts)
    # Assignment models include the measured modifier as well as mandatory
    # histories. Raw probabilities are used; no clipping or oracle propensity.
    prop_design = InferenceDesign.fit(terminal, "linear_modifier")
    propensity_options = dict(ridge=STABLE_PROPENSITY_RIDGE) if method == "pooled" else {}
    if assignment_spec is None:
        propensity = PropensityModel(terminal, arms=ARMS, basis_fn=prop_design.free,
                                     feasible_fn=feasible_actions, **propensity_options)
    else:
        from treatmentrx.estimation.assignment_calibration import fit_assignment
        propensity = fit_assignment(cohort, 1, assignment_spec)
    if not propensity.fit.converged:
        raise ValueError("Terminal propensity did not converge")
    diagnostics["assignment_ridge"] = propensity.ridge
    diagnostics["assignment_specification"] = asdict(assignment_spec) if assignment_spec is not None else None
    return TerminalNuisance(design, parameters, propensity,
                           frozenset(p.patient_index for p in cohort), diagnostics)


def continuation_targets(cohort, policy, nuisance):
    """R0 + m1(H1,pi) + I(A1=pi)/e1(pi|H1) * (R1-m1(H1,A1)).

    Conditional expectation identifies Q0^pi if the terminal reward or
    propensity model is correct, given sequential exchangeability/positivity.
    The first-stage conditional regression still needs to approximate Q0^pi.
    """
    if {p.patient_index for p in cohort} & nuisance.patient_ids:
        raise ValueError("Continuation targets require out-of-fold nuisance fits")
    targets, weights, probabilities = {}, [], []
    for patient in cohort:
        first, last = patient.stages
        action = policy(last.features, 1)
        if action not in feasible_actions(last.features, 1):
            raise ValueError("Continuation policy selected an infeasible action")
        probability = raw_probabilities(nuisance.propensity, last.features, 1)[action]
        if not math.isfinite(probability) or probability < SUPPORT_FLOOR:
            raise ValueError(f"Unsupported continuation propensity: {probability:.6g}")
        values = nuisance.values(last.features)
        weight = float(last.arm == action)/probability
        target = first.outcome + values[action] + weight*(last.outcome-values[last.arm])
        if not math.isfinite(target):
            raise ValueError("Nonfinite sequential pseudo-outcome")
        targets[patient.patient_index] = target
        weights.append(weight)
        probabilities.append(probability)
    denominator = sum(w*w for w in weights)
    return targets, dict(patients=len(cohort), minimum_continuation_propensity=min(probabilities),
        maximum_residual_weight=max(weights), matched=sum(w > 0 for w in weights),
        residual_weight_ess=sum(weights)**2/denominator if denominator else 0.)


def cross_fitted_targets(cohort, policy, folds_count=3, *, nuisance_method="independent", assignment_spec=None):
    targets, audit = {}, []
    for train, heldout in folds(cohort, folds_count):
        options = dict(assignment_spec=assignment_spec) if assignment_spec is not None else {}
        nuisance = fit_terminal_nuisance(train, method=nuisance_method, **options)
        values, diagnostics = continuation_targets(heldout, policy, nuisance)
        targets.update(values)
        audit.append(dict(training_ids=sorted(nuisance.patient_ids),
                          heldout_ids=sorted({p.patient_index for p in heldout}),
                          terminal_fit=nuisance.diagnostics, **diagnostics))
    return targets, audit


@dataclass
class SequentialEvaluationModel:
    design: ContinuationDesign
    parameters: list
    terminal_design: InferenceDesign
    policy_fingerprint: str
    fitted_patient_ids: frozenset
    diagnostics: dict

    @property
    def target(self):
        return dict(estimand=ESTIMAND.fingerprint, continuation_policy=self.policy_fingerprint,
            value_scope="conditional remaining utility under frozen continuation",
            contrast_scale="utility per remaining visit", inference_basis=self.design.specification,
            inference_terms=list(self.design.free_names),
            stage_terms={"0": list(self.design.free_names), "1": list(self.terminal_design.free_names)},
            first_stage_target="cross-fitted R0 + terminal policy value + inverse-propensity residual",
            diagnostics=self.diagnostics, clinical_release=False)

    def values(self, features, stage):
        if type(stage) is not int or stage not in (0, 1):
            raise ValueError("Unknown stage")
        basis = (self.design if stage == 0 else self.terminal_design).free(features)
        return {a: sum(x*b for x, b in zip(basis, beta)) for a, beta in self.parameters[stage].items()}


def fit_first_stage(cohort, specification, targets):
    design = ContinuationDesign.fit(cohort, specification)
    # Freeze regularization in the specification; do not tune on inference data.
    # Only optional terms receive substantial shrinkage.
    penalties = [1e-8]*8 + [.1]*(len(design.free_names)-8)
    parameters, counts = _regression(cohort, design, 0, targets, penalties)
    return design, parameters, counts


def fit_sequential_evaluation(cohort, policy, specification, *, assignment_specs=None):
    # Entry-point validation (policy integrity, unique IDs, complete follow-up,
    # separation from policy/selection patients) lives in policy_evaluation.
    nuisance_method = "pooled" if specification in STABLE_SPECS + ("switching_continuation",) else "independent"
    options = dict(assignment_spec=assignment_specs[1]) if assignment_specs is not None else {}
    targets, audit = cross_fitted_targets(cohort, policy, nuisance_method=nuisance_method, **options)
    if specification == "switching_continuation":
        from treatmentrx.estimation.switching_continuation import fit_boundary_first_stage, BoundaryEvaluationModel
        terminal=fit_terminal_nuisance(cohort,method=nuisance_method,**options)
        component=fit_boundary_first_stage(cohort,policy,targets,terminal)
        return BoundaryEvaluationModel(component,policy.fingerprint,frozenset(p.patient_index for p in cohort),
            dict(nuisance_folds=audit,terminal_fit=terminal.diagnostics,
                 transition_training_ids=sorted(component.transition.patient_ids),transition_counts=component.transition.counts,
                 first_stage_independent_counts=component.counts,positivity_floor=SUPPORT_FLOOR,
                 uncertainty="Experimental pipeline bootstrap; generated transitions, switching boundaries and conditional regression bias remain model-dependent"))
    design, first, counts = fit_first_stage(cohort, specification, targets)
    terminal = fit_terminal_nuisance(cohort, method=nuisance_method, **options)
    return SequentialEvaluationModel(design, [first, terminal.parameters], terminal.design,
        policy.fingerprint, frozenset(p.patient_index for p in cohort),
        dict(nuisance_folds=audit, terminal_fit=terminal.diagnostics, first_stage_independent_counts=counts,
             regularization_optional_terms=.1, positivity_floor=SUPPORT_FLOOR,
             uncertainty="Experimental patient bootstrap; conditional regression bias remains possible"))
