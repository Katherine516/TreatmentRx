"""Fitted-model numerical diagnostics, not a truth oracle or served estimator."""
from __future__ import annotations

import argparse
from copy import copy
from functools import lru_cache
from itertools import combinations
import math
import random
from statistics import NormalDist
import time

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation import linalg
from treatmentrx.estimation.bounded_continuation import action_row, BoundedNormalRegression
from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel, normal_nodes, validate_state
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel
from treatmentrx.estimation.stage_retention import return_probability
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.continuation_support import support_plan
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.simulation.ra_cohort import generate_ra_cohort

PRIMES = (2,3,5,7,11,13,17,19,23,29)
PAIRS = tuple(combinations(TREATMENT_ARMS,2))


def joint_nodes(count, shift_seed=None):
    """Ten-dimensional Halton rule, paired antithetically in normal space.

    Each future step uses its own five coordinates. Optional fixed random
    shifts diagnose resolution dependence, not statistical model uncertainty.
    """
    if type(count) is not int or count<16 or count%2:
        raise ValueError("An even total count of at least 16 is required")
    rng = random.Random(shift_seed)
    shifts = [rng.random() if shift_seed is not None else 0. for _ in PRIMES]
    normal = NormalDist()
    for index in range(1,count//2+1):
        row = []
        for base,shift in zip(PRIMES,shifts):
            number,fraction,value = index,1.,0.
            while number:
                number,digit = divmod(number,base)
                fraction /= base
                value += digit*fraction
            row.append(normal.inv_cdf(max(1e-12,min(1-1e-12,(value+shift)%1))))
        yield tuple(row)
        yield tuple(-v for v in row)


def joint_path_value(model, features, arm, stage, count=1024, shift_seed=None):
    """Integrate two-step paths without squaring the number of quadrature nodes.

    Uses only fitted reward/transition/retention objects and a frozen policy.
    Enumerates the fitted binary transition exactly. Current-stage rewards
    are integrated analytically before drawing the response needed for the
    subsequent transition/retention. Never calls generator outcome functions.
    """
    validate_state(features)
    if model.n_stages!=3 or type(stage) is not int or stage not in (0,1,2) or arm not in model.arms:
        raise ValueError("Three-stage fitted model, valid stage and action required")

    def path(state, action, j, errors):
        row = action_row(state,action)
        immediate = model.rewards[j].predict(row)
        if j==2:
            return immediate
        offset = 5*(j-stage)
        outcome = min(1.,max(0.,linalg.dot(row,model.rewards[j].beta)+model.rewards[j].sd*errors[offset]))
        transition = model.transitions[j]
        means,probability = transition.distribution(state,action,outcome)
        retention = return_probability(model.retention,state,outcome,action,j) if model.target=="retained" else 1.
        if not math.isfinite(retention) or not 0<=retention<=1:
            raise ValueError("Invalid fitted retention probability")
        future = 0.
        for prior,mass in ((0.,1-probability),(1.,probability)):
            if mass:
                following = transition.successor(state,means,errors[offset+1:offset+5],prior)
                chosen = model.policy(dict(following),j+1)
                if chosen not in model.arms:
                    raise ValueError("Policy returned an unknown action")
                future += mass*path(following,chosen,j+1,errors)
        return immediate+retention*future

    values = [path(features,arm,stage,row) for row in joint_nodes(count,shift_seed)]
    result = sum(values)/len(values)
    if not math.isfinite(result):
        raise ValueError("Nonfinite joint-path integral")
    return result


@lru_cache(maxsize=8)
def _joint_node_table(count, shift_seed=None):
    return tuple(joint_nodes(count, shift_seed))


def shared_joint_path_values(models, features, arm, stage, count=1024, shift_seed=None):
    """`joint_path_value` for several models sharing one fitted backbone, in one walk.

    Rewards, transitions, successors and policy calls along every path are
    identical for copies of one backbone; only the retention multiplier
    differs. This walks each path once and keeps a per-model running value in
    the order `joint_path_value` uses, so each result is bit-identical to that
    model evaluated alone (asserted in `tests/test_stage_zero_inference.py`).
    """
    if not models or any(not models[0].shares_backbone(m) for m in models):
        raise ValueError("Shared joint paths require copies of one fitted backbone")
    base = models[0]
    validate_state(features)
    if base.n_stages != 3 or type(stage) is not int or stage not in (0, 1, 2) or arm not in base.arms:
        raise ValueError("Three-stage fitted model, valid stage and action required")

    def path(state, action, j, errors):
        row = action_row(state, action)
        immediate = base.rewards[j].predict(row)
        if j == 2:
            return [immediate for _ in models]
        offset = 5*(j-stage)
        outcome = min(1., max(0., linalg.dot(row, base.rewards[j].beta)+base.rewards[j].sd*errors[offset]))
        transition = base.transitions[j]
        means, probability = transition.distribution(state, action, outcome)
        retention = []
        for model in models:
            value = return_probability(model.retention, state, outcome, action, j) if model.target == "retained" else 1.
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("Invalid fitted retention probability")
            retention.append(value)
        future = [0.]*len(models)
        for prior, mass in ((0., 1-probability), (1., probability)):
            if mass:
                following = transition.successor(state, means, errors[offset+1:offset+5], prior)
                chosen = base.policy(dict(following), j+1)
                if chosen not in base.arms:
                    raise ValueError("Policy returned an unknown action")
                for i, value in enumerate(path(following, chosen, j+1, errors)):
                    future[i] += mass*value
        return [immediate+r*f for r, f in zip(retention, future)]

    values = [path(features, arm, stage, row) for row in _joint_node_table(count, shift_seed)]
    results = [sum(v[i] for v in values)/len(values) for i in range(len(models))]
    if any(not math.isfinite(r) for r in results):
        raise ValueError("Nonfinite joint-path integral")
    return results


def fine_terminal_support(cohort):
    patients = {p.patient_index:p for p in cohort}
    cells = []
    for arm in TREATMENT_ARMS:
        for prior in (0,1):
            for anti in (0,1):
                rows = [p.stages[2] for p in patients.values() if len(p.stages)>2
                        and p.stages[2].arm==arm and p.stages[2].features["prior_tnf"]==prior
                        and p.stages[2].features["anti_ccp"]==anti]
                interior = sum(0<s.outcome<1 for s in rows)
                cells.append({"arm":arm,"prior_tnf":prior,"anti_ccp":anti,
                    "independent_patients":len(rows),"interior_outcomes":interior,
                    "lower_clamped":sum(s.outcome==0 for s in rows),
                    "upper_clamped":sum(s.outcome==1 for s in rows),
                    "empty":not rows,"endpoint_only":bool(rows) and interior==0})
    return cells


def worker(seed):
    policy = qr.freeze_q_policy(QLearningModel(generate_ra_cohort(800,seed),
        pooling_ridge=DEFAULT_POOLING_RIDGE,compute_covariance=False))
    cohort = generate_ra_cohort(800,seed+1)
    profiles = generate_ra_cohort(2,seed+2,dropout=False)
    backbone = IntegratedContinuationModel(cohort,policy,policy.policy_id,
        bounded_solver="newton",integration_nodes=8)
    retention = PrecisionRetentionModel(cohort,probability_floor=.05)
    rows = []
    for target in ("complete_followup","retained"):
        model = copy(backbone)
        model.target,model.retention,model._cache = target,retention,{}
        for patient in profiles:
            features = patient.stages[0].features
            estimates = {}
            for kind,n,shift in (("nested16",16,None),("nested64",64,None),
                                 ("joint256",256,None),("joint1024",1024,None),
                                 ("joint4096",4096,None),("shiftA4096",4096,seed+4),
                                 ("shiftB4096",4096,seed+5)):
                start = time.monotonic()
                if kind.startswith("nested"):
                    model.nodes,model._cache = normal_nodes(n//2),{}
                    values = {a:model.raw_q(features,a,0) for a in TREATMENT_ARMS}
                else:
                    values = {a:joint_path_value(model,features,a,0,n,shift) for a in TREATMENT_ARMS}
                estimates[kind] = {"action_values":values,"contrasts":[(values[a]-values[b])/3 for a,b in PAIRS],
                                   "seconds":time.monotonic()-start}
            reference = estimates["joint4096"]["contrasts"]
            for name,estimate in estimates.items():
                estimate["maximum_contrast_difference_from_joint4096"] = max(abs(x-y) for x,y in zip(estimate["contrasts"],reference))
            rows.append({"patient":patient.patient_index,"features":features,"target":target,"estimates":estimates})
    design,values,weights = [],[],[]
    for patient in cohort:
        if len(patient.stages)>2:
            s = patient.stages[2]
            design.append(action_row(s.features,s.arm))
            values.append(s.outcome)
            weights.append(backbone.censoring.row_weight(patient,2,False))
    penalty = {}
    for ridge in (1e-8,1e-6,1e-4):
        fitted = BoundedNormalRegression(design,values,weights,solver="newton",ridge=ridge)
        penalty[str(ridge)] = [fitted.predict(action_row(p.stages[2].features,a))
                              -fitted.predict(action_row(p.stages[2].features,b)) for p in profiles for a,b in PAIRS]
    return {"seed":seed,"policy_id":policy.policy_id,"rows":rows,"support":support_plan(cohort),
            "fine_terminal_support":fine_terminal_support(cohort),"terminal_penalty_contrasts":penalty,
            "scope":"fitted_model_numerical_diagnostic_not_coverage_or_generator_validation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",required=True)
    args = parser.parse_args()
    config = {"version":"stage-zero-joint-path-screen-v1","seeds":[203910081,203910091],
              "cohort_size":800,"profiles":2,"budget":.001,"confirmation":False}
    store = StudyStore(args.output_dir,config)
    records = []
    for seed in config["seeds"]:
        saved = store.read((seed,))
        if saved is None:
            try:
                saved = {"result":worker(seed),"failure":None}
            except (ValueError,ArithmeticError) as exc:
                saved = {"result":None,"failure":{"seed":seed,"type":type(exc).__name__,"error":str(exc)}}
            store.save((seed,),saved)
        records.append(saved)
        print("saved",seed,flush=True)
    store.finish({"protocol":config,"records":records})


if __name__=="__main__":
    main()
