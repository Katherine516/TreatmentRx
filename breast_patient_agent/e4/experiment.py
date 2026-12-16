"""One paired development block. Evaluator-only data never enter deployed selectors."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from followup.worlds import B, STATES, transition
from patient_agents.world import TRAIT_CELLS
from .belief import Learned, diagnostics, fit_logistic
from .policy import Guard, filtered_simple, fit
from .simulation import DELAYS, Draws, simple, simulate

SEED = 41212000
BLOCKS = 20
TRAIN = 1000
TEST = 10000
ARMS = tuple("ABCDEFGH")


@lru_cache(None)
def oracle(world):
    """Privileged one-decision contrast with optimal future receipt, F0 only."""
    prob = np.zeros((len(TRAIT_CELLS),12,2,12))
    for j,trait in enumerate(TRAIT_CELLS):
        for s,state in enumerate(STATES):
            for a in range(2):
                for nxt,p in transition(world,trait,state,a):
                    prob[j,s,a,STATES.index(nxt)] += p
    value = np.tile(B,(len(TRAIT_CELLS),1))
    effects = []
    for _ in range(4):
        q = np.einsum("jsak,jk->jsa",prob,value)
        effects.append(q[:,:,1]-q[:,:,0])
        value = q.max(axis=2)
    return np.stack(effects[::-1])


def summary(result, base, draws, world, detail=True):
    end, ref = result.outcomes(), base.outcomes()
    out = {k:float(x.mean()) for k,x in end.items()}
    delta = end["value"]-ref["value"]
    out["gain"] = float(delta.mean())
    out["mcse"] = float(delta.std(ddof=1)/np.sqrt(len(delta)))
    for k in ("accepted","veto","order","received","changed"):
        out[k] = float(sum(e[k].mean() for e in result.events))
    out["offers"] = float(sum((e["advice"]>=0).mean() for e in result.events))
    out["declined"] = out["order"]-out["received"]
    if not detail:
        return out
    gap, margin = 0., 0.
    for t,e in enumerate(result.events):
        effect = oracle(world)[t,draws.trait,result.states[t]]
        can = e["advice"]>=0
        gap += np.mean(np.where(can, np.maximum(effect,0.)-effect*e["advice"],0.))
        margin += np.mean(np.where(can, np.abs(effect), 0.))
    out["regret_per_offer"] = float(gap/out["offers"])
    out["absolute_contrast"] = float(margin/out["offers"])
    out["groups"] = {}
    traits = np.asarray([[t.susceptibility=="high", t.recovery=="slow"] for t in TRAIT_CELLS])[draws.trait]
    columns = np.column_stack((draws.persona[:,0:3],traits))
    for name, col in zip(("older","comorbid","fit","susceptible","slow_recovery"),columns.T):
        for flag in (0,1):
            m = col == flag
            out["groups"][f"{name}={flag}"] = {k:float(np.mean(x[m]-ref[k][m])) for k,x in end.items()}
    out["class_gain_sum"] = np.bincount(draws.classes,delta,minlength=256).tolist()
    return out


def block(world, i, n=TRAIN, assessment=TEST):
    seed = SEED + i*1000
    train = simulate(Draws(seed,n),world)
    v, out = train.view, train.outcomes()
    draws = Draws(seed+1,assessment)
    base = simulate(draws,world,simple)
    learned = Learned(v,np.arange(n))
    logistic = fit_logistic(v)
    diagnostics_main = diagnostics(base,learned,logistic)
    guard = Guard(v,out["advanced"],out["function"],seed+4)
    results, audits, sensitivity, delay_tests = {}, {}, {}, {}
    results["A"] = summary(base,base,draws,world)
    c = filtered_simple(learned)
    results["C"] = summary(simulate(draws,world,c),base,draws,world)
    timely = simulate(draws,world,simple,delay=0) if world=="S3" else base
    results["G"] = summary(timely,base,draws,world)
    if world == "S3":
        for days in DELAYS:
            r = simulate(draws,world,simple,delay=days)
            estimate = simulate(draws,world,c,delay=days)
            delay_tests[str(days)] = dict(A=summary(r,r,draws,world,False),
                                          C=summary(estimate,r,draws,world,False),
                                          filters=diagnostics(r,learned,logistic))
    raw = None
    for name, kind, persona in (("B",None,True),("D","learned",False),
                               ("E","learned",True),("F","known",True)):
        if world != "S3" and name in ("E","F"):
            # Immediate observations make all three sets of regressors identical.
            selector = raw
            audits[name] = dict(identical_to="B")
        else:
            selector, audits[name] = fit(v,train.endpoint,seed+10,kind,persona)
            if name == "B":
                raw = selector
        results[name] = (results["B"] if name in ("E","F") and world!="S3"
                         else summary(simulate(draws,world,selector),base,draws,world))
        if name == "E":
            h = guard.wrap(selector)
            results["H"] = summary(simulate(draws,world,h),base,draws,world)
            if world == "S3":
                for mode in ("F1","F2","F3"):
                    ref = simulate(draws,world,simple,mode=mode)
                    constrained = simulate(draws,world,h,mode=mode)
                    sensitivity[mode] = dict(A=summary(ref,ref,draws,world,False),
                                             H=summary(constrained,ref,draws,world,False))
    if set(results) != set(ARMS):
        raise ArithmeticError("Incomplete block")
    return dict(world=world,block=i,training_seed=seed,assessment_seed=seed+1,n=n,assessment=assessment,
                arms=results, filters=diagnostics_main, audits=audits, delays=delay_tests, choice=sensitivity,
                classes=np.bincount(draws.classes,minlength=256).tolist())
