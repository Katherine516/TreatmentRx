"""Learned transition integration through a frozen continuation policy.

This is a model-based offset plus corrected-residual regression, not an oracle
transition model. Training can use observed successor histories; prediction
requires only the current history. Joint residual quadrature exposes policy
and safety-menu switches that a regression on smooth current-history terms
alone can miss. Transition misspecification remains a source of bias.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.linalg import weighted_least_squares
from treatmentrx.estimation.model_registry import FeatureDesign
from treatmentrx.estimation.regimen_study import raw_probabilities, SUPPORT_FLOOR
from treatmentrx.estimation.sequential_value import ContinuationDesign, fit_first_stage
from treatmentrx.simulation.dose_cohort import ARMS, ESTIMAND, feasible_actions

SWITCHING_SPEC="switching_continuation"
DYNAMIC=("activity","prior_response","toxicity")
STATIC=("age","sex","renal","modifier")
QUADRATURE_NODES=9


@dataclass(frozen=True)
class LearnedTransition:
    design: object
    coefficients: dict
    residual_nodes: dict
    patient_ids: frozenset
    counts: dict

    def histories(self,features,action):
        if action not in feasible_actions(features,0):
            raise ValueError('Cannot integrate an infeasible first-stage dose')
        basis=self.design.free(features)
        means={k:sum(x*b for x,b in zip(basis,self.coefficients[action][k])) for k in DYNAMIC}
        result=[]
        for weight,residual in self.residual_nodes[action]:
            h=dict(features)
            for i,k in enumerate(DYNAMIC):
                h[k]=max(0.,min(1.,means[k]+residual[i]))
            result.append((weight,h))
        return result


def fit_transition(cohort):
    if not cohort:
        raise ValueError('Empty transition training cohort')
    for p in cohort:
        if len(p.stages)!=2:
            raise ValueError('Two observed histories required for transition learning')
        first,last=p.stages
        FeatureDesign.validate(first.features); FeatureDesign.validate(last.features)
        InferenceDesign.modifier(first.features); InferenceDesign.modifier(last.features)
        if any(abs(first.features[k]-last.features[k])>1e-8 for k in STATIC):
            raise ValueError('Transition profile requires invariant age, sex, renal and modifier across visits')
        if first.arm not in feasible_actions(first.features,0):
            raise ValueError('Infeasible observed first-stage transition dose')
    design=ContinuationDesign.fit(cohort,'stable_interaction')
    width=len(design.free_names)
    coefficients,nodes,counts={},{},{}
    for action in ARMS:
        rows=[p for p in cohort if p.stages[0].arm==action]
        counts[action]=len({p.patient_index for p in rows})
        if counts[action]<=width:
            raise ValueError('Insufficient independent transition patients per dose')
        basis=[design.free(p.stages[0].features) for p in rows]
        coefficients[action]={k:weighted_least_squares(basis,[p.stages[1].features[k] for p in rows],
            [1.]*len(rows),ridge=[1e-8]*8+[.1]*(width-8)) for k in DYNAMIC}
        if not all(math.isfinite(x) for beta in coefficients[action].values() for x in beta):
            raise ValueError('Nonfinite learned transition')
        residuals=[tuple(p.stages[1].features[k]-sum(x*b for x,b in zip(z,coefficients[action][k]))
                         for k in DYNAMIC) for p,z in zip(rows,basis)]
        # Joint bins preserve the residual-vector dependence and empirical mass.
        # No future observation from a prediction patient is queried.
        residuals.sort()
        bins=[residuals[i*len(rows)//QUADRATURE_NODES:(i+1)*len(rows)//QUADRATURE_NODES]
              for i in range(QUADRATURE_NODES)]
        nodes[action]=tuple((len(bucket)/len(rows),tuple(sum(r[j] for r in bucket)/len(bucket)
                             for j in range(len(DYNAMIC)))) for bucket in bins if bucket)
    return LearnedTransition(design,coefficients,nodes,frozenset(p.patient_index for p in cohort),counts)


@dataclass(frozen=True)
class BoundaryFirstStage:
    design: object
    parameters: dict
    counts: dict
    transition: LearnedTransition
    terminal: object
    policy: object
    _cache: dict = field(default_factory=dict,compare=False,repr=False)

    def continuation(self,features,action):
        key=(action,tuple((k,features[k]) for k in self.design.support_names))
        if key not in self._cache:
            value=0.
            for probability,h in self.transition.histories(features,action):
                chosen=self.policy(h,1)
                if chosen not in feasible_actions(h,1):
                    raise ValueError('Continuation policy selected an infeasible successor dose')
                support_probability=raw_probabilities(self.terminal.propensity,h,1)[chosen]
                if not math.isfinite(support_probability) or support_probability < SUPPORT_FLOOR:
                    raise ValueError('Unsupported integrated continuation dose')
                value+=probability*self.terminal.values(h)[chosen]
            if not math.isfinite(value):
                raise ValueError('Nonfinite integrated continuation')
            if len(self._cache)>=8192:
                self._cache.clear()
            self._cache[key]=value
        return self._cache[key]

    def values(self,features):
        basis=self.design.free(features)
        return {a:sum(x*b for x,b in zip(basis,self.parameters[a]))+self.continuation(features,a)
                for a in feasible_actions(features,0)}


def fit_boundary_first_stage(cohort,policy,targets,terminal):
    ids=frozenset(p.patient_index for p in cohort)
    if ids != terminal.patient_ids:
        raise ValueError('Boundary transition and terminal training identities must match')
    transition=fit_transition(cohort)
    component=BoundaryFirstStage(transition.design,{},transition.counts,transition,terminal,policy)
    residual_targets={p.patient_index:targets[p.patient_index]-component.continuation(p.stages[0].features,p.stages[0].arm)
                      for p in cohort}
    design,parameters,counts=fit_first_stage(cohort,'stable_interaction',residual_targets)
    return BoundaryFirstStage(design,parameters,counts,transition,terminal,policy,component._cache)


@dataclass(frozen=True)
class BoundaryEvaluationModel:
    component: BoundaryFirstStage
    policy_fingerprint: str
    fitted_patient_ids: frozenset
    diagnostics: dict

    @property
    def design(self):
        return self.component.design

    def values(self,features,stage):
        if type(stage) is not int or stage not in (0,1):
            raise ValueError('Unknown stage')
        return self.component.values(features) if stage==0 else self.component.terminal.values(features)

    @property
    def target(self):
        return dict(estimand=ESTIMAND.fingerprint,continuation_policy=self.policy_fingerprint,
            value_scope='conditional remaining utility under frozen continuation',contrast_scale='utility per remaining visit',
            inference_basis=SWITCHING_SPEC,inference_terms=list(self.design.free_names),
            first_stage_target='cross-fitted corrected target minus learned policy-integrated continuation offset',
            transition_dynamic=list(DYNAMIC),transition_static=list(STATIC),quadrature_nodes=QUADRATURE_NODES,
            transition_assumption='Per-dose joint residual distribution is independent of current history; dynamic values bounded to [0,1]',
            diagnostics=self.diagnostics,clinical_release=False)
