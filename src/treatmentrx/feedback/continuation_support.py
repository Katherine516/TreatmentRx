"""Observed support planning; absence risk is not statistical precision assurance."""
from __future__ import annotations

import math
from statistics import NormalDist

from treatmentrx.arms import TREATMENT_ARMS


def support_plan(cohort, bootstrap_replicates=80, family_risk=.01):
    """Use simultaneous Wilson lower bounds as conservative planning inputs.

    The union bound covers omission of any of 24 stage/action/history cells
    in any requested bootstrap draw. Wilson bounds are approximate, not an
    exact sample-size guarantee. Planning uses distinct original patients;
    repeat records in a bootstrap cannot increase the independent count.
    This does not certify conditional effects, positivity or interval coverage.
    """
    if not cohort or type(bootstrap_replicates) is not int or bootstrap_replicates < 1 or not 0 < family_risk < 1:
        raise ValueError("A cohort, positive bootstrap count and risk in (0,1) are required")
    patients = {p.patient_index:p for p in cohort}
    n, cells = len(patients), []
    count = 2*len(TREATMENT_ARMS)*2
    z = NormalDist().inv_cdf(1-.05/(2*count))
    for stage in (0,1):
        for arm in TREATMENT_ARMS:
            for prior in (0,1):
                k = sum(len(p.stages)>stage+1 and p.stages[stage].arm==arm
                        and p.stages[stage].features["prior_tnf"]==prior for p in patients.values())
                rate = k/n
                lower = max(0., (rate+z*z/(2*n)-z*math.sqrt(rate*(1-rate)/n+z*z/(4*n*n)))/(1+z*z/n))
                needed = math.ceil(math.log(family_risk/(count*bootstrap_replicates))/math.log1p(-lower)) if lower>0 else None
                cells.append({"stage":stage,"arm":arm,"prior_tnf":prior,"independent_patients":k,
                    "entry_cohort_rate":rate,"simultaneous_wilson_lower_rate":lower,
                    "empirical_single_draw_omission_probability":(1-rate)**n,
                    "planning_entry_n_for_omission_control":needed})
    terminal = []
    for arm in TREATMENT_ARMS:
        for prior in (0,1):
            records = [p.stages[2] for p in patients.values() if len(p.stages)>2
                       and p.stages[2].arm==arm and p.stages[2].features["prior_tnf"]==prior]
            terminal.append({"arm":arm,"prior_tnf":prior,"independent_patients":len(records),
                "interior_outcomes":sum(0<s.outcome<1 for s in records),
                "lower_clamped":sum(s.outcome==0 for s in records),
                "upper_clamped":sum(s.outcome==1 for s in records)})
    return {"entry_independent_patients":n,"bootstrap_replicates":bootstrap_replicates,
            "family_risk":family_risk,"cells":cells,
            "terminal_action_history_support":terminal,
            "empirical_family_omission_union_bound":min(1.,bootstrap_replicates*sum(c["empirical_single_draw_omission_probability"] for c in cells)),
            "planning_entry_n":max(c["planning_entry_n_for_omission_control"] for c in cells) if all(c["planning_entry_n_for_omission_control"] is not None for c in cells) else None,
            "scope":"approximate_cell_omission_planning_not_effect_precision"}


def arm_support_by_stage(cohort, stages=3):
    """Distinct patients observed on each arm at each stage, and the minimum.

    The quantity `support_sizing.py` relates to interval coverage. Total entry
    N hides it: dropout and confounded assignment thin some arms at later
    stages far faster than others. Counts distinct `patient_index` values, so a
    bootstrap resample cannot inflate them.
    """
    if not cohort or type(stages) is not int or stages < 1:
        raise ValueError("A cohort and a positive stage count are required")
    support = {}
    for stage in range(stages):
        ids = {arm: set() for arm in TREATMENT_ARMS}
        for patient in cohort:
            if len(patient.stages) > stage:
                ids[patient.stages[stage].arm].add(patient.patient_index)
        counts = {arm: len(group) for arm, group in ids.items()}
        support[str(stage)] = {"by_arm": counts, "minimum": min(counts.values()),
                               "minimum_arm": min(counts, key=counts.get)}
    return support
