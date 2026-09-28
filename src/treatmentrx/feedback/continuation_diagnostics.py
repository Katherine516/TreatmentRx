"""Simulator-only factorial accounting of a frozen boundary candidate's error.

Never import this module from estimation or use its output to select a model.
Oracle replacements are diagnostics, not operational estimators or refits.
"""
from __future__ import annotations

import math
import statistics
from itertools import combinations

from treatmentrx.estimation.profile_adequacy import in_profile_neighborhood
from treatmentrx.simulation.dose_cohort import feasible_actions
from treatmentrx.simulation.uncertainty_scenarios import TRANSITIONS

COMPONENTS = ('residual', 'terminal', 'transition', 'interaction', 'total')


def decompose_at(component, scenario, features):
    """Exact additive accounting; total and contrasts use per-visit units."""
    actions = {}
    fitted = component.values(features)  # Keep operational support checks.
    for action in feasible_actions(features, 0):
        true_nodes = [(w, scenario.transition(features, action, noise)) for noise,w in TRANSITIONS]
        learned_nodes = component.transition.histories(features, action)

        def integrate(nodes, oracle_terminal):
            return sum(w*(scenario.reward(h, component.policy(h,1)) if oracle_terminal else
                          component.terminal.values(h)[component.policy(h,1)]) for w,h in nodes)

        c00 = integrate(true_nodes, True)
        c01 = integrate(true_nodes, False)
        c10 = integrate(learned_nodes, True)
        c11 = component.continuation(features, action)
        rhat = sum(x*b for x,b in zip(component.design.free(features),component.parameters[action]))
        truth = scenario.reward(features, action)+c00
        errors = dict(residual=(rhat-scenario.reward(features,action))/2,
            terminal=(c01-c00)/2, transition=(c10-c00)/2,
            interaction=(c11-c01-c10+c00)/2, total=(fitted[action]-truth)/2)
        if not math.isclose(sum(errors[k] for k in COMPONENTS[:-1]), errors['total'], abs_tol=1e-10):
            raise ArithmeticError('Continuation error decomposition does not close')
        chosen = {component.policy(h,1) for _,h in learned_nodes}
        actions[action] = dict(errors=errors, learned_policy_switch=len(chosen)>1,
            learned_continuation_actions=sorted(chosen))
    return [dict(action=a,comparator=b,
        errors={k:actions[a]['errors'][k]-actions[b]['errors'][k] for k in COMPONENTS},
        learned_policy_switch=actions[a]['learned_policy_switch'] or actions[b]['learned_policy_switch'])
        for a,b in combinations(actions,2)]


def _aggregate(rows, attempted, failures):
    return dict(attempted_patients=attempted, available_patients=attempted-len(failures),
        failures=failures, contrast_count=len(rows),
        mean_error={k:statistics.mean(r['errors'][k] for r in rows) if rows else None for k in COMPONENTS},
        rms_error={k:math.sqrt(statistics.mean(r['errors'][k]**2 for r in rows)) if rows else None for k in COMPONENTS})


def diagnose_boundary(model, scenario, patients, probes, *, forbidden_ids=()):
    ids = [p.patient_index for p in patients]
    if not ids or len(ids)!=len(set(ids)) or set(ids)&(set(model.fitted_patient_ids)|set(forbidden_ids)):
        raise ValueError('Unique independent diagnostic patients required')
    component = model.component
    if component.policy.fingerprint != model.policy_fingerprint:
        raise ValueError('Diagnostic continuation policy mismatch')
    records, failures = {}, []
    for p in patients:
        try:
            records[p.patient_index] = decompose_at(component,scenario,p.stages[0].features)
        except (ValueError,ArithmeticError) as error:
            failures.append(dict(patient_index=p.patient_index,reason=str(error)))
    all_rows = [r for rows in records.values() for r in rows]
    neighborhoods, points = {}, {}
    for name,x,stage in probes:
        if stage != 0:
            continue
        local = {p.patient_index for p in patients if in_profile_neighborhood(model.design,p.stages[0].features,x)}
        local_rows = [r for key,rows in records.items() if key in local for r in rows]
        neighborhoods[name] = _aggregate(local_rows,len(local),[f for f in failures if f['patient_index'] in local])
        neighborhoods[name]['pairs'] = [dict(action=a,comparator=b,**_aggregate(
            [r for r in local_rows if r['action']==a and r['comparator']==b],len(local),
            [f for f in failures if f['patient_index'] in local])) for a,b in combinations(feasible_actions(x,0),2)]
        try:
            points[name] = dict(status='available',contrasts=decompose_at(component,scenario,x))
        except (ValueError,ArithmeticError) as error:
            points[name] = dict(status='unavailable',reason=str(error))
    return dict(status='completed_oracle_diagnostic',candidate='switching_continuation',
        diagnostic_patient_ids=ids, overall=_aggregate(all_rows,len(patients),failures),
        switch_strata={str(flag):dict(contrast_count=sum(r['learned_policy_switch']==flag for r in all_rows),
            rms_error={k:math.sqrt(statistics.mean(r['errors'][k]**2 for r in all_rows if r['learned_policy_switch']==flag))
                if any(r['learned_policy_switch']==flag for r in all_rows) else None for k in COMPONENTS}) for flag in (False,True)},
        neighborhoods=neighborhoods, points=points,
        definition='Qhat-Qtruth = residual + terminal + transition + interaction; contrasts and components divided by two',
        caveat='Descriptive conditional accounting, not causal error attribution or uncertainty intervals. Components can cancel; oracle substitutions do not refit the residual. RMS components do not add. Switch strata depend only on the fitted policy/transition. Complete-case diagnostics retain failure counts.',
        clinical_release=False)
