"""Prespecified retention stress worlds; truth stays outside fitted estimators."""
from __future__ import annotations

import math

from treatmentrx.simulation import ra_cohort as rc

SCENARIOS = ("baseline", "group_violation", "stage_shift", "auxiliary_case_mix", "auxiliary_followup",
             "auxiliary_response_slope", "auxiliary_burden_shift", "auxiliary_burden_small",
             "auxiliary_burden_moderate")
# Worlds where only the auxiliary source's follow-up differs; the target keeps
# the baseline mechanism. `auxiliary_followup` is a constant log-odds change,
# which a stage-intercept calibration can absorb by construction. The two
# added worlds are built so that it cannot: one changes how steeply dropout
# depends on response, the other changes the burdensome arms only. Fictional
# log-odds changes, not pharmacological or clinical claims.
SOURCE_ONLY = ("auxiliary_followup", "auxiliary_response_slope", "auxiliary_burden_shift",
               "auxiliary_burden_small", "auxiliary_burden_moderate")
SOURCE_RESPONSE_SLOPE = -2.0
SOURCE_BURDEN_SHIFT = 1.0
# The same burden-arm change at three sizes, so a diagnostic's power can be
# set against the coverage damage each size does.
SOURCE_BURDEN_SHIFTS = {"auxiliary_burden_small": .25, "auxiliary_burden_moderate": .5,
                        "auxiliary_burden_shift": SOURCE_BURDEN_SHIFT}
# Deviations deliberately break the favorable two-group restriction. They are
# fictional log-odds changes, not pharmacological or clinical claims.
ARM_OFFSETS = {"continue-current": -.6, "methotrexate-optimization": .6,
               "TNF-inhibitor": -.6, "IL-6 inhibitor": .6,
               "JAK-inhibitor": .6, "rituximab": -.6}


def dropout_probability(features, outcome, arm, stage, scenario="baseline", auxiliary=False):
    if scenario not in SCENARIOS or type(stage) is not int or stage not in (0, 1, 2):
        raise ValueError("Known retention stress world and zero-based stage required")
    probability = rc.dropout_probability(features, outcome, arm)
    if scenario in ("baseline", "auxiliary_case_mix") or (scenario in SOURCE_ONLY and not auxiliary):
        return probability
    logit = math.log(probability/(1-probability))
    if scenario == "group_violation":
        logit += ARM_OFFSETS[arm]*(1+2*(outcome-.5))
    elif scenario == "stage_shift":
        logit += -.7 if stage == 0 else .7
    elif scenario == "auxiliary_followup":
        logit += .8
    elif scenario == "auxiliary_response_slope":
        logit += SOURCE_RESPONSE_SLOPE*(outcome-.5)
    elif scenario in SOURCE_BURDEN_SHIFTS:
        logit += SOURCE_BURDEN_SHIFTS[scenario] if arm in rc.HIGH_BURDEN_ARMS else 0.
    return 1/(1+math.exp(-logit))


def cohort(n, seed, scenario="baseline", auxiliary=False, dropout=True):
    if scenario not in SCENARIOS:
        raise ValueError("Unknown retention stress world")
    shift = (rc.CohortShift(name="auxiliary_case_mix_only", das28_range=(4., 9.),
             crp_range=(15., 80.), anti_ccp_rate=.8, prior_tnf_rate=.65)
             if auxiliary and scenario == "auxiliary_case_mix" else None)
    return rc.generate_ra_cohort(n, seed, dropout=dropout, shift=shift,
        dropout_fn=lambda f,y,a,j: dropout_probability(f,y,a,j,scenario,auxiliary))
