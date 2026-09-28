"""Select first-stage conditional value models on independent development rows.

The continuation policy is learned on a separate development partition and
frozen before this selector is called. Every candidate faces the same held-out
DR continuation target and action-balanced inverse-propensity loss.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import replace
from itertools import combinations

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.propensity import PropensityModel
from treatmentrx.estimation.regimen_study import folds, raw_probabilities, validate_cohort, SUPPORT_FLOOR
from treatmentrx.estimation.policy_evaluation import policy_fingerprint
from treatmentrx.estimation.sequential_value import (
    SEQUENTIAL_SPECS, STABLE_SPECS, STABLE_PROPENSITY_RIDGE,
    continuation_targets, cross_fitted_targets, fit_first_stage, fit_terminal_nuisance,
)
from treatmentrx.simulation.dose_cohort import ARMS, feasible_actions


def contrast_pseudo_values(target, observed, probabilities, nuisance):
    """Common held-out AIPW action values; no candidate-specific nuisance.

    The target is total sequential utility. Contrasts are divided by two at
    scoring, so their scale is utility per remaining visit. No clipping or
    additional IPW is applied to these already augmented targets.
    """
    if observed not in nuisance or len(nuisance) < 2 or not math.isfinite(target):
        raise ValueError("Invalid contrast target/menu")
    if any(not math.isfinite(nuisance[a]) or not math.isfinite(probabilities.get(a, float('nan')))
           or not SUPPORT_FLOOR <= probabilities[a] <= 1 for a in nuisance):
        raise ValueError("Unsupported or nonfinite contrast nuisance")
    if not math.isclose(sum(probabilities[a] for a in nuisance), 1., abs_tol=1e-8):
        raise ValueError("Contrast probabilities must sum to one on feasible menu")
    return {a: nuisance[a] + (target-nuisance[a])/probabilities[a] if a == observed
            else nuisance[a] for a in nuisance}


def contrast_loss(predictions, targets):
    if set(predictions) != set(targets) or len(targets) < 2:
        raise ValueError("Matching multi-dose contrast menus required")
    if not all(math.isfinite(x) for x in list(predictions.values())+list(targets.values())):
        raise ValueError("Nonfinite contrast prediction/target")
    return statistics.mean((((targets[a]-targets[b])-(predictions[a]-predictions[b]))/2)**2
                           for a, b in combinations(targets, 2))


def select_sequential_specification(development, policy, *, policy_patient_ids=(), folds_count=3, mode="v1", assignment_specs=None):
    if mode not in ("v1", "stable_pair", "stable", "boundary", "boundary_only", "contrast"):
        raise ValueError("Unknown sequential selection mode")
    candidates = (("switching_continuation",) if mode == "boundary_only" else
                  STABLE_SPECS + ("switching_continuation",) if mode in ("boundary", "contrast") else
                  SEQUENTIAL_SPECS if mode == "v1" else STABLE_SPECS if mode == "stable"
                  else (STABLE_SPECS[0], STABLE_SPECS[-1]))
    target_options = {} if mode == "v1" else dict(nuisance_method="pooled")
    terminal_options = {} if mode == "v1" else dict(method="pooled")
    if assignment_specs is not None:
        target_options["assignment_spec"] = assignment_specs[1]
        terminal_options["assignment_spec"] = assignment_specs[1]
    validate_cohort(development)
    ids = {p.patient_index for p in development}
    if ids & set(policy_patient_ids):
        raise ValueError("Policy-learning patients may not enter sequential model selection")
    if policy.models and not policy_patient_ids:
        raise ValueError("Policy-learning patient provenance is required")
    if policy.fingerprint != policy_fingerprint(policy.models, policy.weights):
        raise ValueError("Frozen continuation policy was mutated")
    if type(folds_count) is not int or folds_count < 2 or len(ids) < 60:
        raise ValueError("Insufficient sequential selection patients/folds")
    losses = {spec: {} for spec in candidates}
    value_losses = {spec: {} for spec in candidates}
    failures = {spec: [] for spec in candidates}
    audits = []
    for fold, (train, heldout) in enumerate(folds(development, folds_count)):
        audit = dict(fold=fold, training_ids=sorted(p.patient_index for p in train),
                     heldout_ids=sorted(p.patient_index for p in heldout))
        audits.append(audit)
        try:
            # Cross-fit candidate TRAINING targets too. The held-out target is
            # common to all candidates, from nuisances fitted only on train.
            training_targets, inner_audit = cross_fitted_targets(train, policy, **target_options)
            terminal=fit_terminal_nuisance(train, **terminal_options)
            validation_targets, diagnostics = continuation_targets(heldout, policy, terminal)
            audit.update(nuisance_folds=inner_audit, validation_target=diagnostics)
            first = [replace(p, stages=(p.stages[0],)) for p in train]
            design = InferenceDesign.fit(first, "linear_modifier")
            propensity_options = {} if mode == "v1" else dict(ridge=STABLE_PROPENSITY_RIDGE)
            if assignment_specs is None:
                propensity = PropensityModel(first, arms=ARMS, basis_fn=design.free,
                                             feasible_fn=feasible_actions, **propensity_options)
            else:
                from treatmentrx.estimation.assignment_calibration import fit_assignment
                propensity = fit_assignment(train, 0, assignment_specs[0])
            if not propensity.fit.converged:
                raise ValueError("First-stage selection propensity did not converge")
            weights, contrast_targets = {}, {}
            if mode == "contrast":
                # Fixed working nuisance, trained inside this outer fold. It
                # sees cross-fitted TRAINING targets, never held-out outcomes.
                working_design, working_coefficients, _ = fit_first_stage(train, "stable_interaction", training_targets)
                audit["contrast_nuisance"] = dict(spec="stable_interaction", training_ids=audit["training_ids"])
            for p in heldout:
                s = p.stages[0]
                menu = feasible_actions(s.features, 0)
                probabilities = raw_probabilities(propensity, s.features, 0)
                if any(probabilities[a] < SUPPORT_FLOOR for a in menu):
                    raise ValueError("Unsupported feasible first-stage comparator in selection")
                weights[p.patient_index] = 1/(len(menu)*probabilities[s.arm])
                if mode == "contrast":
                    basis = working_design.free(s.features)
                    working = {a: sum(x*b for x,b in zip(basis,working_coefficients[a])) for a in menu}
                    contrast_targets[p.patient_index] = contrast_pseudo_values(
                        validation_targets[p.patient_index], s.arm, probabilities, working)
            audit["maximum_action_balance_weight"] = max(weights.values())
        except (ValueError, ArithmeticError) as error:
            audit["failure"] = str(error)
            for spec in candidates:
                failures[spec].append(dict(fold=fold, reason=str(error)))
            continue
        for spec in candidates:
            try:
                boundary=None
                if spec == "switching_continuation":
                    from treatmentrx.estimation.switching_continuation import fit_boundary_first_stage
                    boundary=fit_boundary_first_stage(train,policy,training_targets,terminal)
                    counts=boundary.counts
                    audit['boundary_transition_training_ids']=sorted(boundary.transition.patient_ids)
                else:
                    design, coefficients, counts = fit_first_stage(train, spec, training_targets)
                for p in heldout:
                    s = p.stages[0]
                    predictions = (boundary.values(s.features) if boundary else
                        {a: sum(x*b for x,b in zip(design.free(s.features),coefficients[a]))
                         for a in feasible_actions(s.features,0)})
                    predicted = predictions[s.arm]
                    # Divide total two-visit utility by two before taking loss.
                    value_losses[spec][p.patient_index] = weights[p.patient_index] * (
                        (validation_targets[p.patient_index]-predicted)/2)**2
                    losses[spec][p.patient_index] = (contrast_loss(predictions,contrast_targets[p.patient_index])
                        if mode == "contrast" else value_losses[spec][p.patient_index])
                audit.setdefault("candidate_counts", {})[spec] = counts
            except (ValueError, ArithmeticError) as error:
                failures[spec].append(dict(fold=fold, reason=str(error)))
    valid = {s: not failures[s] and set(losses[s]) == ids and
             all(math.isfinite(x) for x in losses[s].values()) for s in candidates}
    means = {s: statistics.mean(losses[s].values()) if valid[s] else None for s in candidates}
    lean, rich = candidates[0], candidates[-1]
    paired_se, improvement = None, None
    selected = lean
    if valid[lean] and valid[rich]:
        differences = [losses[lean][key]-losses[rich][key] for key in sorted(ids)]
        paired_se = statistics.stdev(differences)/math.sqrt(len(differences))
        improvement = statistics.mean(differences)
    # Among valid models choose the least complex whose paired excess loss is
    # within one SE of the best mean loss. This agrees with v1 for two models.
    comparisons = {}
    best = min((s for s in candidates if valid[s]), key=lambda s: means[s], default=None)
    if best is not None:
        eligible = []
        for spec in candidates:
            if not valid[spec]:
                continue
            differences = [losses[spec][key]-losses[best][key] for key in sorted(ids)]
            excess = statistics.mean(differences)
            se = statistics.stdev(differences)/math.sqrt(len(differences))
            comparisons[spec] = dict(excess_loss=excess, paired_standard_error=se,
                                     within_one_se=excess <= se)
            if excess <= se:
                eligible.append(spec)
        selected = eligible[0]
    return selected, dict(method=("patient-grouped cross-validated sequential AIPW dose-contrast loss; paired one-SE rule"
                                  if mode == "contrast" else "patient-grouped cross-validated DR sequential-value loss; paired one-SE rule"),
        target=("Mean squared Q0^pi dose-contrast error per visit, uniform feasible pairs within patient, frozen future policy"
                if mode == "contrast" else "Q0^pi, two-visit utility per visit; uniform feasible first action, frozen future policy"),
        objective="dose_contrast" if mode == "contrast" else "action_balanced_value",
        mean_value_loss={s: statistics.mean(value_losses[s].values()) if valid[s] else None for s in candidates},
        contrast_nuisance_spec="stable_interaction" if mode == "contrast" else None,
        risk_caveat="AIPW score targets contrast risk up to candidate-independent noise only under sufficient sequential nuisance consistency; fitted nuisance bias and large variance remain",
        candidates=list(candidates), mean_loss=means, paired_standard_error=paired_se,
        mean_rich_improvement=improvement, failures=failures, selection_support_passed=any(valid.values()),
        mode=mode, nuisance_method="independent" if mode == "v1" else "pooled",
        best_mean_loss_candidate=best, comparisons_to_best=comparisons,
        selected=selected, patients=len(ids), selection_patient_ids=sorted(ids),
        policy_patient_ids=sorted(set(policy_patient_ids)), policy_fingerprint=policy.fingerprint,
        folds=audits, criterion_caveat="One-SE is a complexity heuristic, not an independent-fold confidence interval",
        clinical_release=False)
