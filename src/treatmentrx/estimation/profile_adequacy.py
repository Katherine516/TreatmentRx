"""Independent local sequential-residual checks for fixed first-stage profiles.

The target is neighborhood-average contrast bias, not exact pointwise bias.
Passing this experimental equivalence screen does not validate effect bands.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from treatmentrx.estimation.inference import student_t_critical_value
from treatmentrx.estimation.regimen_study import raw_probabilities, effective_size, SUPPORT_FLOOR
from treatmentrx.simulation.dose_cohort import feasible_actions


@dataclass(frozen=True)
class ProfileCheckSpec:
    radius: float = 1.
    minimum_count: int = 5
    minimum_ess: float = 5.
    tolerance: float = .02
    alpha: float = .05

    def __post_init__(self):
        if (any(not math.isfinite(x) or x <= 0 for x in (self.radius,self.minimum_ess,self.tolerance)) or
                type(self.minimum_count) is not int or self.minimum_count < 2 or not 0 < self.alpha < 1):
            raise ValueError("Invalid profile-check specification")


def in_profile_neighborhood(design, features, query, specification=ProfileCheckSpec()):
    if (any(features[k] != query[k] for k in ("sex", "modifier")) or
            feasible_actions(features,0) != feasible_actions(query,0)):
        return False
    names=design.support_names
    a=dict(zip(names,design.support_vector(features)))
    b=dict(zip(names,design.support_vector(query)))
    continuous=[k for k in names if k not in ("sex","modifier")]
    return math.sqrt(sum((a[k]-b[k])**2 for k in continuous)/len(continuous)) <= specification.radius


def summarize_profile_groups(groups, nearby, failure, menu, pairs, specification=ProfileCheckSpec()):
    """Shared screen for operational audits and explicitly labeled size controls."""
    statistics = {}
    for action, rows in groups.items():
        weights = [w for w,_ in rows]
        ess = effective_size(weights) if weights else 0.
        total = sum(weights)
        mean = sum(w*r for w,r in rows)/total if total else None
        variance = (sum(w*w*(r-mean)**2 for w,r in rows)/total**2 * len(rows)/(len(rows)-1)
                    if len(rows) > 1 else None)
        statistics[action] = dict(count=len(rows),ess=ess,mean_residual=mean,variance=variance)
    supported = failure is None and all(s["count"] >= specification.minimum_count and s["ess"] >= specification.minimum_ess for s in statistics.values())
    contrasts = []
    if supported:
        for i,a in enumerate(menu):
            for b in menu[i+1:]:
                sa,sb = statistics[a],statistics[b]
                estimate = sa["mean_residual"]-sb["mean_residual"]
                se = math.sqrt(sa["variance"]+sb["variance"])
                df = max(1,math.floor(min(sa["ess"],sb["ess"]))-1)
                critical = student_t_critical_value(specification.alpha/pairs,df)
                lo,hi = estimate-critical*se,estimate+critical*se
                contrasts.append(dict(action=a,comparator=b,estimated_local_bias=estimate,
                    interval=[lo,hi],equivalent=lo >= -specification.tolerance and hi <= specification.tolerance,
                    detected_bias=lo > 0 or hi < 0))
    passed = bool(contrasts) and all(c["equivalent"] for c in contrasts)
    status = ("unsupported" if not supported else "passed" if passed else
              "detected_bias" if any(c["detected_bias"] for c in contrasts) else "inconclusive")
    return dict(status=status,passed=passed,nearby_patients=nearby,actions=statistics,
        contrasts=contrasts,reason=failure,required_comparators=list(menu),
        caveat="Approximate neighborhood bias check; not proof of pointwise adequacy or calibrated bands")


def local_contrast_checks(model, policy, audit_patients, assignment_models, probes, *, forbidden_ids=(), specification=ProfileCheckSpec()):
    ids = {p.patient_index for p in audit_patients}
    if not audit_patients or len(ids) != len(audit_patients):
        raise ValueError("Unique nonempty profile-audit patients required")
    if ids & (set(forbidden_ids) | set(model.fitted_patient_ids)):
        raise ValueError("Profile-audit patients overlap model development or inference")
    if any(ids & set(m.patient_ids) for m in assignment_models):
        raise ValueError("Profile audit overlaps assignment training")
    if policy.fingerprint != model.policy_fingerprint:
        raise ValueError("Profile audit continuation policy mismatch")
    first_probes = [(name,x,j) for name,x,j in probes if j == 0]
    if not first_probes or len({name for name,_,_ in first_probes}) != len(first_probes):
        raise ValueError("Unique first-stage profiles required")
    pairs = sum(len(feasible_actions(x,0))*(len(feasible_actions(x,0))-1)//2 for _,x,_ in first_probes)
    result = {}
    for name, x, _ in first_probes:
        menu = feasible_actions(x,0)
        local = [p for p in audit_patients if in_profile_neighborhood(model.design,p.stages[0].features,x,specification)]
        groups = {a: [] for a in menu}
        failure = None
        for p in local:
            first,last = p.stages
            ps0 = raw_probabilities(assignment_models[0],first.features,0)
            chosen = policy(last.features,1)
            if chosen not in feasible_actions(last.features,1):
                raise ValueError("Profile audit continuation selected an infeasible action")
            ps1 = raw_probabilities(assignment_models[1],last.features,1)
            if any(not math.isfinite(ps0[a]) or ps0[a] < SUPPORT_FLOOR for a in menu) or not math.isfinite(ps1[chosen]) or ps1[chosen] < SUPPORT_FLOOR:
                failure = "Unsupported propensity in profile neighborhood"
                break
            q1 = model.values(last.features,1)
            z = first.outcome+q1[chosen]+float(last.arm == chosen)/ps1[chosen]*(last.outcome-q1[last.arm])
            residual = (z-model.values(first.features,0)[first.arm])/2
            if not math.isfinite(residual):
                failure = "Nonfinite profile residual"
                break
            groups[first.arm].append((1/ps0[first.arm],residual))
        result[name] = summarize_profile_groups(groups,len(local),failure,menu,pairs,specification)
    return dict(profiles=result,audit_patient_ids=sorted(ids),clinical_release=False)
