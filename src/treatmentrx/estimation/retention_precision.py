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


def logistic_objective(beta, design, targets, penalties, derivatives=True, offsets=None):
    """Penalized Bernoulli negative log likelihood, summed over risk records."""
    width = len(beta)
    loss = .5*sum(p*b*b for p,b in zip(penalties,beta))
    gradient = [p*b for p,b in zip(penalties,beta)]
    hessian = [[0.]*width for _ in beta]
    for i,p in enumerate(penalties):
        hessian[i][i] = p
    for index,(row,y) in enumerate(zip(design,targets)):
        eta = linalg.dot(row,beta)+(0. if offsets is None else offsets[index])
        loss += max(eta,0)-y*eta+math.log1p(math.exp(-abs(eta)))
        if derivatives:
            probability = sigmoid(eta)
            active = [(i,v) for i,v in enumerate(row) if v]
            for i,a in active:
                gradient[i] += a*(probability-y)
                for j,b in active:
                    hessian[i][j] += probability*(1-probability)*a*b
    return loss,gradient,hessian


def fit_logistic(design, targets, penalties, max_iterations=100, offsets=None):
    """Shared damped Newton solver; offsets are fixed within this fit only."""
    if (not design or len(design)!=len(targets) or not penalties
            or any(len(row)!=len(penalties) for row in design)
            or any(not math.isfinite(v) for row in design for v in row)
            or any(y not in (0,1) for y in targets)
            or any(not math.isfinite(p) or p<=0 for p in penalties)
            or type(max_iterations) is not int or max_iterations<1
            or (offsets is not None and (len(offsets)!=len(targets)
                or any(not math.isfinite(v) for v in offsets)))):
        raise ValueError("Finite aligned Bernoulli design, offsets and positive penalties required")
    beta,history = [0.]*len(penalties),[]
    for iteration in range(1,max_iterations+1):
        loss,gradient,hessian = logistic_objective(beta,design,targets,penalties,offsets=offsets)
        direction = linalg.solve(hessian,gradient)
        decrement = linalg.dot(gradient,direction)
        if not math.isfinite(decrement) or decrement < -1e-10:
            raise ValueError("Invalid retention likelihood direction")
        history.append(loss)
        if max(decrement,0.)<=1e-14*(1+abs(loss)):
            return tuple(beta),{"iterations":iteration,"objective_history":history,
                                "newton_decrement":max(decrement,0.)}
        step = 1.
        for _ in range(60):
            trial = [b-step*d for b,d in zip(beta,direction)]
            next_loss,_,_ = logistic_objective(trial,design,targets,penalties,False,offsets)
            if math.isfinite(next_loss) and next_loss<=loss-1e-4*step*decrement+1e-12:
                beta = trial
                break
            step *= .5
        else:
            raise ValueError("Retention likelihood line search failed")
    raise ValueError("Retention likelihood did not converge within its iteration budget")


class PrecisionRetentionModel:
    """Damped Newton logit fit, with patient-level support and fit diagnostics.

    Arm deviations can be shrunk toward a common learned intercept/response
    slope. Grouping instead shares these deviations within an explicit map;
    it is a structural assumption requiring clinical review outside simulation.
    Ridge magnitude is fixed, not selected using assessment outcomes. Return
    probability flooring is explicit and separate from the optimization.
    """

    def __init__(self, cohort, n_stages=3, arm_penalty=1e-4, arm_groups=None,
                 grouping_id=None, probability_floor=0., max_iterations=100,
                 stage_terms="pooled", stage_penalty=.1, window_id=None):
        if (not cohort or type(n_stages) is not int or n_stages<2
                or not math.isfinite(arm_penalty) or arm_penalty<=0
                or not 0<=probability_floor<.5 or type(max_iterations) is not int or max_iterations<1):
            raise ValueError("Explicit cohort, horizon, positive penalty and valid probability floor required")
        if (stage_terms not in ("pooled","intercept","response")
                or not math.isfinite(stage_penalty) or stage_penalty<=0
                or (stage_terms!="pooled" and (not isinstance(window_id,str) or not window_id.strip()))):
            raise ValueError("Stage-aware fits require explicit terms, positive penalty and observation-window identity")
        self.n_stages,self.stage_terms,self.window_id = n_stages,stage_terms,window_id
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
        stage_support = {j:{"ids":set(),"returns":0,"losses":0} for j in range(n_stages-1)}
        for patient in cohort:
            if not patient.stages or len(patient.stages)>n_stages or (len(patient.stages)<n_stages and not patient.censored):
                raise ValueError("Unclassified missing follow-up or trajectory outside declared horizon")
            if stage_terms!="pooled" and any(type(r.stage) is not int or r.stage!=j+1 for j,r in enumerate(patient.stages)):
                raise ValueError("Stage-aware fitting requires contiguous ordered one-based stage records")
            for j,record in enumerate(patient.stages):
                if j==n_stages-1:
                    continue
                row = self.row(record.features,record.outcome,record.arm,j)
                returned = int(j+1<len(patient.stages))
                design.append(row)
                targets.append(returned)
                support = supports[record.arm]
                support["ids"].add(patient.patient_index)
                support["rows"] += 1
                support["returns" if returned else "losses"] += 1
                stage_support[j]["ids"].add(patient.patient_index)
                stage_support[j]["returns" if returned else "losses"] += 1
        if (not design or len(design)<=len(design[0]) or not 0<sum(targets)<len(targets)
                or min(len(v["ids"]) for v in supports.values())<5):
            raise ValueError("Insufficient independent action support or observed return/loss events")
        if stage_terms!="pooled" and any(len(s["ids"])<5 or not s["returns"] or not s["losses"] for s in stage_support.values()):
            raise ValueError("Each risk stage requires independent support and observed return/loss events")
        penalties = [1e-4]*7+[arm_penalty]*(2*len(self.labels))
        if stage_terms!="pooled":
            penalties += [1e-4]*(n_stages-2)
        if stage_terms=="response":
            penalties += [stage_penalty]*(n_stages-2)
        self.beta,optimization = fit_logistic(design,targets,penalties,max_iterations)
        self._fit_data,self._covariance = (design,targets,penalties),None
        self.diagnostics = {**optimization,"parameters":len(self.beta),
                    "arm_penalty":arm_penalty,"grouping_id":self.grouping_id,"action_groups":self.groups,
                    "probability_floor":probability_floor,"risk_rows":len(targets),"observed_losses":len(targets)-sum(targets),
                    "independent_patients":len({p.patient_index for p in cohort}),
                    "support":{a:{**{k:v for k,v in s.items() if k!="ids"},"independent_patients":len(s["ids"])} for a,s in supports.items()},
                    "stage_support":{str(j):{"independent_patients":len(s["ids"]),"returns":s["returns"],"losses":s["losses"]} for j,s in stage_support.items()},
                    "stage_terms":stage_terms,"stage_penalty":stage_penalty,"window_id":window_id,
                    "pooled_over_stages":stage_terms=="pooled","fit_scope":"observed_data_no_reason_labels_no_truth"}

    def row(self, features, outcome, arm, stage=None):
        if arm not in self.groups or not math.isfinite(outcome) or not 0<=outcome<=1:
            raise ValueError("Known action and finite bounded response required")
        base = treatment_free_basis(features)
        if any(not math.isfinite(v) for v in base):
            raise ValueError("Retention history must be finite")
        indicators = [float(self.groups[arm]==g) for g in self.labels]
        row = base+[outcome]+indicators+[v*(outcome-.5) for v in indicators]
        if self.stage_terms!="pooled":
            if type(stage) is not int or not 0<=stage<self.n_stages-1:
                raise ValueError("Explicit nonterminal risk stage required")
            stage_indicators = [float(stage==j) for j in range(1,self.n_stages-1)]
            row += stage_indicators
            if self.stage_terms=="response":
                row += [v*(outcome-.5) for v in stage_indicators]
        return row

    def covariance(self):
        """Inverse penalized information at the fit: the coefficients' model-based covariance.

        Computed on first request only, since most fits never need it. Used by
        `stage_retention.arm_transport_test` to carry this source model's own
        estimation error into a target-side test instead of treating its
        logits as known.
        """
        if self._covariance is None:
            design,targets,penalties = self._fit_data
            self._covariance = linalg.inverse(logistic_objective(self.beta,design,targets,penalties)[2])
        return self._covariance

    def predict_logit(self, features, outcome, arm=REFERENCE_ARM, stage=None):
        return linalg.dot(self.row(features,outcome,arm,stage),self.beta)

    def continuation_probability(self, features, outcome, arm=REFERENCE_ARM, stage=None):
        probability = sigmoid(self.predict_logit(features,outcome,arm,stage))
        return max(self.probability_floor,probability)

    def continuation_probability_at_stage(self, features, outcome, arm, stage):
        if type(stage) is not int or not 0<=stage<self.n_stages-1:
            raise ValueError("Explicit nonterminal risk stage required")
        return self.continuation_probability(features,outcome,arm,stage)
