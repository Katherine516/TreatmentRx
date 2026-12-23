"""Research-only stage-aware transport calibration and observation weights.

Observation-window identifiers are caller declarations, not proof of compatible
measurement or transportability. Calibration needs target follow-up labels;
stage intercept corrections cannot repair arbitrary effect modification.
"""
from __future__ import annotations

import math

from treatmentrx.arms import REFERENCE_ARM, TREATMENT_ARMS
from treatmentrx.estimation import linalg
from treatmentrx.estimation.inference import chi_square_survival
from treatmentrx.estimation.retention_precision import fit_logistic, sigmoid

# Non-reference arms, in vocabulary order: the columns of an arm correction.
CORRECTED_ARMS = tuple(a for a in TREATMENT_ARMS if a != REFERENCE_ARM)


def return_probability(model, features, outcome, arm, stage):
    """Dispatch explicitly by capability; never guess from caught TypeErrors."""
    stage_method = getattr(model,"continuation_probability_at_stage",None)
    probability = (stage_method(features,outcome,arm,stage) if callable(stage_method)
                   else model.continuation_probability(features,outcome,arm))
    if not math.isfinite(probability) or not 0<=probability<=1:
        raise ValueError("Retention multiplier returned an invalid probability")
    return probability


class TargetCalibratedRetentionModel:
    """Stage-specific target intercepts with the source latent logit as offset.

    `terms="response"` adds one slope per risk stage on centered response,
    (outcome - 0.5), shrunk by `slope_penalty`. An intercept alone can absorb
    only a constant source/target log-odds change. A slope can also absorb a
    change in how steeply dropout tracks response. Neither can repair a change
    confined to particular arms, which is the negative control in
    `transport_calibration.py`.

    `terms="arm"` keeps the stage slopes and adds one correction per
    non-reference arm, pooled over stages and shrunk by `arm_penalty`. It is the
    repair for an arm-confined change. Every arm correction is estimated from
    target data alone, so on arm differences it borrows nothing from the source.

    Source fitting and target calibration must both be repeated per bootstrap.
    If the calibration cohort overlaps outcome fitting, resample those patients
    jointly. This class does not claim to account for uncertainty on its own.
    """

    def __init__(self, source, cohort, window_id, n_stages=3, probability_floor=.05,
                 terms="intercept", slope_penalty=.1, arm_penalty=2.):
        if (not cohort or type(n_stages) is not int or n_stages<2
                or not isinstance(window_id,str) or not window_id.strip()
                or getattr(source,"window_id",None)!=window_id
                or getattr(source,"n_stages",None)!=n_stages
                or not callable(getattr(source,"predict_logit",None))
                or not 0<=probability_floor<.5
                or terms not in ("intercept","response","arm")
                or not math.isfinite(slope_penalty) or slope_penalty<=0
                or not math.isfinite(arm_penalty) or arm_penalty<=0):
            raise ValueError("Calibration needs compatible explicit horizon/window, latent logits and target data")
        self.source,self.window_id,self.n_stages = source,window_id,n_stages
        self.probability_floor,self.terms = probability_floor,terms
        self.slope_penalty,self.arm_penalty = slope_penalty,arm_penalty
        risk = n_stages-1
        rows,targets,offsets = [],[],[]
        support = {j:{"ids":set(),"returns":0,"losses":0} for j in range(n_stages-1)}
        for patient in cohort:
            if not patient.stages or len(patient.stages)>n_stages or (len(patient.stages)<n_stages and not patient.censored):
                raise ValueError("Unclassified missing follow-up or trajectory outside declared horizon")
            if any(type(r.stage) is not int or r.stage!=j+1 for j,r in enumerate(patient.stages)):
                raise ValueError("Calibration requires contiguous ordered one-based stage records")
            for j,record in enumerate(patient.stages[:n_stages-1]):
                returned = int(j+1<len(patient.stages))
                rows.append(self.design_row(j,record.outcome,record.arm))
                targets.append(returned)
                offsets.append(source.predict_logit(record.features,record.outcome,record.arm,stage=j))
                support[j]["ids"].add(patient.patient_index)
                support[j]["returns" if returned else "losses"] += 1
        if any(len(s["ids"])<5 or not s["returns"] or not s["losses"] for s in support.values()):
            raise ValueError("Calibration requires independent support and return/loss events at every risk stage")
        self.beta,optimization = fit_logistic(rows,targets,self.penalties(),offsets=offsets)
        self.diagnostics = {**optimization,"parameters":len(self.beta),"stage_intercepts":list(self.beta[:risk]),
            "calibration_terms":terms,"stage_response_slopes":list(self.beta[risk:2*risk]),
            "arm_corrections":dict(zip(CORRECTED_ARMS,self.beta[2*risk:])) if terms=="arm" else None,
            "slope_penalty":slope_penalty if terms!="intercept" else None,
            "arm_penalty":arm_penalty if terms=="arm" else None,
            "window_id":window_id,"risk_rows":len(rows),"source_fit":source.diagnostics,
            "independent_patients":len({p.patient_index for p in cohort}),
            "stage_support":{str(j):{"independent_patients":len(s["ids"]),"returns":s["returns"],"losses":s["losses"]} for j,s in support.items()},
            "fit_scope":{"intercept":"target_stage_intercepts_source_unfloored_logit_offset",
                         "response":"target_stage_intercepts_and_response_slopes_source_unfloored_logit_offset",
                         "arm":"target_stage_intercepts_slopes_and_shrunken_arm_corrections_source_unfloored_logit_offset"}[terms]}

    def design_row(self, stage, outcome, arm):
        """Calibration columns: stage intercepts, then stage slopes, then arm corrections."""
        risk = self.n_stages-1
        indicators = [float(stage==k) for k in range(risk)]
        row = indicators+([v*(outcome-.5) for v in indicators] if self.terms!="intercept" else [])
        if self.terms=="arm":
            if arm not in TREATMENT_ARMS:
                raise ValueError("Arm correction requested for an unknown action")
            row += [float(arm==a) for a in CORRECTED_ARMS]
        return row

    def penalties(self):
        risk = self.n_stages-1
        return ([1e-4]*risk+([self.slope_penalty]*risk if self.terms!="intercept" else [])
                +([self.arm_penalty]*len(CORRECTED_ARMS) if self.terms=="arm" else []))

    def predict_logit(self, features, outcome, arm, stage=None):
        if type(stage) is not int or not 0<=stage<self.n_stages-1:
            raise ValueError("Explicit nonterminal risk stage required")
        slope = self.beta[self.n_stages-1+stage]*(outcome-.5) if self.terms!="intercept" else 0.
        logit = self.source.predict_logit(features,outcome,arm,stage=stage)+self.beta[stage]+slope
        if self.terms=="arm" and arm!=REFERENCE_ARM:
            logit += self.beta[2*(self.n_stages-1)+CORRECTED_ARMS.index(arm)]
        return logit

    def continuation_probability(self, features, outcome, arm, stage=None):
        return max(self.probability_floor,sigmoid(self.predict_logit(features,outcome,arm,stage)))

    def continuation_probability_at_stage(self, features, outcome, arm, stage):
        return self.continuation_probability(features,outcome,arm,stage)


def arm_transport_test(model, cohort, by_stage=False, source_uncertainty=True):
    """Score test of a calibrated source against per-arm target corrections.

    H0: the calibration model (`model`, fitted on this `cohort`) already
    describes target returns, so per-arm corrections add nothing. The
    alternative adds one correction per non-reference arm, pooled over risk
    stages (5 df), or per arm and stage with `by_stage` (10 df). This is
    the efficient score: the arm score is adjusted for the calibration terms
    estimated on the same rows, so calibration-in-the-large forced by those
    terms does not masquerade as agreement. Rows are sequential return
    events, whose likelihood factorizes over stages.

    **The source is estimated, not known.** Treating its logit as a fixed
    offset ignores the source fit's own error, which enters the arm score
    through every target row. With a target half the source's size that
    inflates the statistic by about half and the false-alarm rate several-fold.
    By default (`source_uncertainty=True`) the score variance therefore adds
    D Sigma D', where D is the efficient score's derivative in the source
    coefficients and Sigma is the source's model-based covariance. The source
    must expose `row` and `covariance()`. The known-offset statistic is
    reported alongside, for comparison.

    Passing means no *detectable* arm disagreement at the target's size, not
    transportability. Size and power are measured in `transport_diagnostic.py`.
    """
    if not isinstance(model, TargetCalibratedRetentionModel) or model.terms == "arm":
        raise ValueError("The arm test needs a calibration model without arm corrections")
    risk = model.n_stages-1
    columns = ([(a, j) for j in range(risk) for a in CORRECTED_ARMS] if by_stage
               else [(a, None) for a in CORRECTED_ARMS])
    width_n, width_e = len(model.beta), len(columns)
    score_n, score_e = [0.]*width_n, [0.]*width_e
    info_nn = [[0.]*width_n for _ in range(width_n)]
    info_en = [[0.]*width_n for _ in range(width_e)]
    info_ee = [[0.]*width_e for _ in range(width_e)]
    source = model.source
    if source_uncertainty and not (callable(getattr(source, "row", None)) and callable(getattr(source, "covariance", None))):
        raise ValueError("Source uncertainty needs a source exposing row() and covariance()")
    width_s = len(source.beta) if source_uncertainty else 0
    sensitivity_n = [[0.]*width_s for _ in range(width_n)]
    sensitivity_e = [[0.]*width_s for _ in range(width_e)]
    arms = {a: {"observed": 0, "expected": 0., "variance": 0., "rows": 0} for a in TREATMENT_ARMS}
    for patient in cohort:
        if not patient.stages or len(patient.stages) > model.n_stages or (len(patient.stages) < model.n_stages and not patient.censored):
            raise ValueError("Unclassified missing follow-up or trajectory outside declared horizon")
        for j, record in enumerate(patient.stages[:risk]):
            returned = int(j+1 < len(patient.stages))
            probability = sigmoid(model.predict_logit(record.features, record.outcome, record.arm, j))
            weight, residual = probability*(1-probability), returned-probability
            n = model.design_row(j, record.outcome, record.arm)
            e = [float(record.arm == a and (stage is None or stage == j)) for a, stage in columns]
            if width_s:
                active = [(m, v) for m, v in enumerate(source.row(record.features, record.outcome, record.arm, j)) if v]
                for i in range(width_n):
                    if n[i]:
                        for m, v in active:
                            sensitivity_n[i][m] += weight*n[i]*v
                for i in range(width_e):
                    if e[i]:
                        for m, v in active:
                            sensitivity_e[i][m] += weight*v
            for i in range(width_n):
                score_n[i] += n[i]*residual
                for k in range(width_n):
                    info_nn[i][k] += weight*n[i]*n[k]
            for i in range(width_e):
                if e[i]:
                    score_e[i] += residual
                    info_ee[i][i] += weight
                    for k in range(width_n):
                        info_en[i][k] += weight*n[k]
            cell = arms[record.arm]
            cell["observed"] += returned
            cell["expected"] += probability
            cell["variance"] += weight
            cell["rows"] += 1
    if any(info_ee[i][i] <= 0 for i in range(width_e)):
        raise ValueError("An arm has no target risk rows; the arm test is undefined")
    # The penalized calibration's own score is not exactly zero; project it out too.
    penalties = model.penalties()
    score_n = [u-p*b for u, p, b in zip(score_n, penalties, model.beta)]
    for i, p in enumerate(penalties):
        info_nn[i][i] += p
    inverse_nn = linalg.inverse(info_nn)
    projection = linalg.matmul(info_en, inverse_nn)
    efficient_score = [score_e[i]-linalg.dot(projection[i], score_n) for i in range(width_e)]
    efficient_info = [[info_ee[i][k]-linalg.dot(projection[i], [info_en[k][m] for m in range(width_n)])
                       for k in range(width_e)] for i in range(width_e)]
    known_offset = max(linalg.dot(efficient_score, linalg.solve(efficient_info, efficient_score)), 0.)
    variance = efficient_info
    if width_s:
        derivative = [[sensitivity_e[i][m]-linalg.dot(projection[i], [sensitivity_n[k][m] for k in range(width_n)])
                       for m in range(width_s)] for i in range(width_e)]
        carried = linalg.matmul(linalg.matmul(derivative, source.covariance()),
                                [list(column) for column in zip(*derivative)])
        variance = [[efficient_info[i][k]+carried[i][k] for k in range(width_e)] for i in range(width_e)]
    statistic = max(linalg.dot(efficient_score, linalg.solve(variance, efficient_score)), 0.)
    return {"statistic": statistic, "degrees_of_freedom": width_e,
            "p_value": chi_square_survival(statistic, width_e),
            "source_uncertainty": bool(width_s), "known_offset_statistic": known_offset,
            "known_offset_p_value": chi_square_survival(known_offset, width_e),
            "by_stage": bool(by_stage), "calibration_terms": model.terms,
            "arms": {a: {**c, "standardized": (c["observed"]-c["expected"])/math.sqrt(c["variance"])
                         if c["variance"] > 0 else None} for a, c in arms.items()}}


class StageObservationWeights:
    """Separate ablation: fitted stage-aware stabilized observation weights.

    Retains the legacy cumulative-probability floor and weight cap. Marginal
    rates include bootstrap multiplicity; support is checked by the fit using
    independent patient IDs. Only actually observed regression rows are valid.
    """

    def __init__(self, cohort, retention_model, n_stages=3):
        if (not cohort or type(n_stages) is not int or n_stages<2
                or getattr(retention_model,"n_stages",None)!=n_stages):
            raise ValueError("Weights require compatible declared horizon and fitted retention")
        self.n_stages,self.retention = n_stages,retention_model
        self._cache = {}
        for patient in cohort:
            if not patient.stages or len(patient.stages)>n_stages or (len(patient.stages)<n_stages and not patient.censored):
                raise ValueError("Unclassified missing follow-up or trajectory outside declared horizon")
            if any(type(r.stage) is not int or r.stage!=j+1 for j,r in enumerate(patient.stages)):
                raise ValueError("Weights require contiguous ordered one-based stage records")
        self._marginal = [max(.05,sum(len(t.stages)>j for t in cohort)/len(cohort)) for j in range(n_stages)]
        self.diagnostics = {"weight_probability_floor":.05,"weight_ceiling":10.,
                            "marginal_reach":self._marginal,"retention_fit":retention_model.diagnostics}

    def survival_probabilities(self, trajectory):
        if id(trajectory) not in self._cache:
            probabilities = [1.]
            for j,record in enumerate(trajectory.stages[:-1]):
                probabilities.append(probabilities[-1]*return_probability(
                    self.retention,record.features,record.outcome,record.arm,j))
            self._cache[id(trajectory)] = probabilities
        return self._cache[id(trajectory)]

    def row_weight(self, trajectory, position, needs_next):
        if type(position) is not int or type(needs_next) is not bool:
            raise ValueError("Explicit integer position and next-observation flag required")
        index = position+int(needs_next)
        if position<0 or not 0<=index<len(trajectory.stages) or index>=self.n_stages:
            raise ValueError("Weight requested for an unobserved or out-of-horizon row")
        probability = self.survival_probabilities(trajectory)[index]
        return min(10.,max(.1,self._marginal[index]/max(.05,probability)))

    def weights(self, trajectory):
        return [self.row_weight(trajectory,j,False) for j in range(len(trajectory.stages))]
