"""Prespecified stage/transport retention ablations; no selection or promotion."""
from __future__ import annotations

from copy import copy

from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel
from treatmentrx.estimation.stage_retention import TargetCalibratedRetentionModel, StageObservationWeights

METHODS = ("integrated_complete","integrated_retained_full","integrated_retained_stage",
           "integrated_retained_stage_response","integrated_retained_stage_weights",
           "integrated_retained_aux_stage","integrated_retained_aux_calibrated",
           "integrated_retained_aux_calibrated_small")
# Visit intervals vary with disease activity and noise. This identifies a
# next-decision event, not an equal calendar-time window or fixed-time estimand.
WINDOW_ID = "synthetic_ra_next_decision_variable_intervals_v1"


def joint_resample(cohort, small_size, rng):
    """Resample nested calibration patients jointly with main outcome fitting."""
    if type(small_size) is not int or not 0<small_size<len(cohort):
        raise ValueError("Calibration subset must be nonempty and smaller than the main cohort")
    return ([cohort[rng.randrange(small_size)] for _ in range(small_size)]
            +[cohort[rng.randrange(small_size,len(cohort))] for _ in range(len(cohort)-small_size)])


def batch(cohort, auxiliary, policy, config):
    """All estimated components are rebuilt on each joint patient resample.

    Shared objects only avoid algebraically identical fits within one draw.
    The observation-weight ablation has a separate reward/transition backbone.
    Source-fit failure propagates to all dependent calibration candidates.
    """
    models,failures,fits,fit_errors = {},{},{},{}

    def fit(name):
        if name in fit_errors:
            raise ValueError(fit_errors[name])
        if name not in fits:
            try:
                kwargs = {"probability_floor":config["retention_probability_floor"],
                          "window_id":config["observation_window_id"]}
                if name=="full":
                    value = PrecisionRetentionModel(cohort,**kwargs)
                elif name in ("stage","response","aux"):
                    value = PrecisionRetentionModel(auxiliary if name=="aux" else cohort,
                        stage_terms="response" if name=="response" else "intercept",
                        stage_penalty=config["retention_stage_response_penalty"],**kwargs)
                else:
                    sample = cohort[:config["target_calibration_small_patients"]] if name=="cal_small" else cohort
                    value = TargetCalibratedRetentionModel(fit("aux"),sample,config["observation_window_id"],
                        probability_floor=config["retention_probability_floor"])
                fits[name] = value
            except (ValueError,ArithmeticError) as exc:
                fit_errors[name] = str(exc)
                raise
        return fits[name]

    try:
        backbone = IntegratedContinuationModel(cohort,policy,policy.policy_id,target="complete_followup",
            integration_nodes=config["integration_nodes"]//2,bounded_solver="newton")
    except (ValueError,ArithmeticError) as exc:
        return {},{m:{"kind":"fit","type":type(exc).__name__,"error":str(exc)} for m in config["methods"]}
    mapping = {"integrated_retained_full":"full","integrated_retained_stage":"stage",
        "integrated_retained_stage_response":"response","integrated_retained_stage_weights":"stage",
        "integrated_retained_aux_stage":"aux","integrated_retained_aux_calibrated":"cal",
        "integrated_retained_aux_calibrated_small":"cal_small"}
    for method in config["methods"]:
        try:
            if method not in METHODS:
                raise ValueError("Unknown stage/transport candidate")
            retention = fit(mapping[method]) if method!="integrated_complete" else backbone.censoring
            weighted = method=="integrated_retained_stage_weights"
            if weighted:
                model = IntegratedContinuationModel(cohort,policy,policy.policy_id,target="retained",
                    integration_nodes=config["integration_nodes"]//2,bounded_solver="newton",
                    retention_model=retention,censoring_model=StageObservationWeights(cohort,retention))
            else:
                model = copy(backbone)
                model.diagnostics = dict(backbone.diagnostics)
                model._cache = {}
                model.target = "complete_followup" if method=="integrated_complete" else "retained"
                model.retention = retention
            model.diagnostics.update(retention_model=method,retention_fit=getattr(retention,"diagnostics",None),
                shared_backbone_refitted_per_bootstrap=not weighted,
                stage_weight_ablation=weighted,calibration_bootstrap="joint_nested_target_independent_source")
            models[method] = model
        except (ValueError,ArithmeticError) as exc:
            failures[method] = {"kind":"fit","type":type(exc).__name__,"error":str(exc)}
    return models,failures
