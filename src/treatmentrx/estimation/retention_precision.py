"""Opt-in retention multiplier models with explicit shrinkage or grouping.

No clinical grouping is inferred. A grouped model requires a caller-owned,
versioned map of every action. These are observed-data probability fits, not
censoring weights; the integration model keeps its weight fit unchanged.
"""
from __future__ import annotations

import math

from treatmentrx.arms import REFERENCE_ARM, TREATMENT_ARMS
from treatmentrx.estimation import linalg
from treatmentrx.estimation.basis import treatment_free_basis


def sigmoid(value):
    if value >= 0:
        return 1/(1+math.exp(-value))
    exp = math.exp(value)
    return exp/(1+exp)


def logistic_objective(beta, design, targets, penalties, derivatives=True):
    """Penalized Bernoulli negative log likelihood, summed over risk records."""
    width = len(beta)
    loss = .5*sum(p*b*b for p,b in zip(penalties,beta))
    gradient = [p*b for p,b in zip(penalties,beta)]
    hessian = [[0.]*width for _ in beta]
    for i,p in enumerate(penalties):
        hessian[i][i] = p
    for row,y in zip(design,targets):
        eta = linalg.dot(row,beta)
        loss += max(eta,0)-y*eta+math.log1p(math.exp(-abs(eta)))
        if derivatives:
            probability = sigmoid(eta)
            active = [(i,v) for i,v in enumerate(row) if v]
            for i,a in active:
                gradient[i] += a*(probability-y)
                for j,b in active:
                    hessian[i][j] += probability*(1-probability)*a*b
    return loss,gradient,hessian


class PrecisionRetentionModel:
    """Damped Newton logit fit, with patient-level support and fit diagnostics.

    Arm deviations can be shrunk toward a common learned intercept/response
    slope. Grouping instead shares these deviations within an explicit map;
    it is a structural assumption requiring clinical review outside simulation.
    Ridge magnitude is fixed, not selected using assessment outcomes. Return
    probability flooring is explicit and separate from the optimization.
    """

    def __init__(self, cohort, n_stages=3, arm_penalty=1e-4, arm_groups=None,
                 grouping_id=None, probability_floor=0., max_iterations=100):
        if (not cohort or type(n_stages) is not int or n_stages<2
                or not math.isfinite(arm_penalty) or arm_penalty<=0
                or not 0<=probability_floor<.5 or type(max_iterations) is not int or max_iterations<1):
            raise ValueError("Explicit cohort, horizon, positive penalty and valid probability floor required")
        if arm_groups is not None and (set(arm_groups)!=set(TREATMENT_ARMS)
                or not isinstance(grouping_id,str) or not grouping_id.strip()
                or any(not isinstance(g,str) or not g for g in arm_groups.values())):
            raise ValueError("Grouping needs a complete action map and a nonempty versioned identity")
        self.groups = dict(arm_groups) if arm_groups is not None else {a:a for a in TREATMENT_ARMS}
        self.grouping_id = grouping_id or "unpooled_action_deviations"
        self.labels = tuple(sorted(set(self.groups.values())-{self.groups[REFERENCE_ARM]}))
        self.probability_floor = probability_floor
        design, targets = [],[]
        supports = {a:{"ids":set(),"returns":0,"losses":0,"rows":0} for a in TREATMENT_ARMS}
        for patient in cohort:
            if not patient.stages or len(patient.stages)>n_stages or (len(patient.stages)<n_stages and not patient.censored):
                raise ValueError("Unclassified missing follow-up or trajectory outside declared horizon")
            for j,record in enumerate(patient.stages):
                if j==n_stages-1:
                    continue
                row = self.row(record.features,record.outcome,record.arm)
                returned = int(j+1<len(patient.stages))
                design.append(row)
                targets.append(returned)
                support = supports[record.arm]
                support["ids"].add(patient.patient_index)
                support["rows"] += 1
                support["returns" if returned else "losses"] += 1
        if (not design or len(design)<=len(design[0]) or not 0<sum(targets)<len(targets)
                or min(len(v["ids"]) for v in supports.values())<5):
            raise ValueError("Insufficient independent action support or observed return/loss events")
        penalties = [1e-4]*7+[arm_penalty]*(2*len(self.labels))
        beta = [0.]*len(design[0])
        history = []
        for iteration in range(1,max_iterations+1):
            loss,gradient,hessian = logistic_objective(beta,design,targets,penalties)
            direction = linalg.solve(hessian,gradient)
            decrement = linalg.dot(gradient,direction)
            if not math.isfinite(decrement) or decrement < -1e-10:
                raise ValueError("Invalid retention likelihood direction")
            history.append(loss)
            if max(decrement,0.)<=1e-14*(1+abs(loss)):
                self.beta = tuple(beta)
                self.diagnostics = {"iterations":iteration,"parameters":len(beta),
                    "arm_penalty":arm_penalty,"grouping_id":self.grouping_id,"action_groups":self.groups,
                    "probability_floor":probability_floor,"risk_rows":len(targets),"observed_losses":len(targets)-sum(targets),
                    "independent_patients":len({p.patient_index for p in cohort}),
                    "support":{a:{**{k:v for k,v in s.items() if k!="ids"},"independent_patients":len(s["ids"])} for a,s in supports.items()},
                    "objective_history":history,"newton_decrement":max(decrement,0.),
                    "pooled_over_stages":True,"fit_scope":"observed_data_no_reason_labels_no_truth"}
                return
            step = 1.
            for _ in range(60):
                trial = [b-step*d for b,d in zip(beta,direction)]
                next_loss,_,_ = logistic_objective(trial,design,targets,penalties,False)
                if math.isfinite(next_loss) and next_loss<=loss-1e-4*step*decrement+1e-12:
                    beta = trial
                    break
                step *= .5
            else:
                raise ValueError("Retention likelihood line search failed")
        raise ValueError("Retention likelihood did not converge within its iteration budget")

    def row(self, features, outcome, arm):
        if arm not in self.groups or not math.isfinite(outcome) or not 0<=outcome<=1:
            raise ValueError("Known action and finite bounded response required")
        base = treatment_free_basis(features)
        if any(not math.isfinite(v) for v in base):
            raise ValueError("Retention history must be finite")
        indicators = [float(self.groups[arm]==g) for g in self.labels]
        return base+[outcome]+indicators+[v*(outcome-.5) for v in indicators]

    def continuation_probability(self, features, outcome, arm=REFERENCE_ARM):
        probability = sigmoid(linalg.dot(self.row(features,outcome,arm),self.beta))
        return max(self.probability_floor,probability)
