"""Estimators for the probability of active disease given an as-of record."""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression

from patient_agents import sequential as seq
from .simulation import DAYS


def kernel():
    # Only the known-model comparator may use these probabilities.
    prob = np.zeros((2,3,2,3))
    for i, level in enumerate(("low","high")):
        for j, a in enumerate(seq.ACTIONS):
            relapse, control, progress = seq.RELAPSE[level][a], seq.CONTROL[level][a], seq.PROGRESS[level][a]
            prob[i,0,j] = [1-relapse, relapse, 0]
            prob[i,1,j] = [control, 1-control-progress, progress]
            prob[i,2,j,2] = 1
    return prob


def known_prior(view, t):
    """Marginalize sensitivity under earlier reconciled transitions, never read patient truth."""
    table = kernel()
    posterior = np.full((2,len(view.persona)), .5)
    for j in range(t-1):
        posterior *= table[:,view.reconciled[j],view.received[j],view.reconciled[j+1]]
    prior = table[:,view.reconciled[t-1],view.received[t-1],:]
    return (posterior[:,:,None]*prior).sum(axis=0)


class Learned:
    """Pooled transition counts from subsequently reconciled training reports."""
    def __init__(self, view, indices):
        if len(view.reconciled) != 3:
            raise ValueError("Need a completed four-visit training log")
        # The first two transitions are reconciled by the last decision.
        # Use only these released data, even though the simulator knows more.
        self.codes = np.stack([view.reconciled[t]*6+view.received[t]*3+view.reconciled[t+1]
                               for t in range(2)])
        self.indices = np.asarray(indices)
        self.counts = np.bincount(self.codes[:,indices].ravel(), minlength=18) + .5

    def prior(self, view, t, exclude=False):
        keys = (view.reconciled[t-1]*6+view.received[t-1]*3)[:,None] + np.arange(3)
        result = self.counts[keys]
        if exclude:
            for codes in self.codes:
                result[self.indices] -= keys[self.indices] == codes[self.indices,None]
        return result


def probability(view, t, estimator=None, exclude=False):
    d = view.reports[t]
    if not t or estimator is None or not view.ages[t].any():
        return (d == 1).astype(float)
    prior = (known_prior(view,t) if estimator == "known" else estimator.prior(view,t,exclude))
    previous = view.reconciled[t-1]
    # If the state changed during the interval, the report still reflects
    # the old state with probability age/180. Advanced disease is signalled.
    lag = view.ages[t]/DAYS
    w0, w1 = [prior[:,a]*((1-lag)*(d == a)+lag*(d == previous)) for a in (0,1)]
    if ((d != 2) & (w0+w1 <= 0)).any():
        raise ArithmeticError("Impossible report")
    return np.divide(w1, w0+w1, where=d != 2, out=np.zeros_like(w1))


def logistic_features(view, t):
    d, f, prev, fell = view.variables(t)
    age = view.ages[t]/DAYS
    return np.column_stack((d, f/3, prev, fell, view.reconciled[t-1], age,
                            d*age, prev*age, view.missing[t]))


def fit_logistic(view):
    x = np.concatenate([logistic_features(view,t) for t in (1,2)])
    y = np.concatenate(view.reconciled[1:])
    valid = y != 2
    return LogisticRegression(max_iter=300).fit(x[valid],y[valid])


def diagnostics(run, learned, logistic):
    """Score all filters against exactly the same simple-policy histories."""
    v = run.view
    results = {}
    for label, estimator in (("last",None),("logistic",None),("learned",learned),("known","known")):
        predictions = []
        for t in (1,2,3):
            p = probability(v,t,estimator)
            if label == "logistic":
                p = logistic.predict_proba(logistic_features(v,t))[:,1]
                p = np.where(v.ages[t] == 0, v.reports[t] == 1, p)
            predictions.append(p)
        prob = np.array(predictions)
        target = run.truth[1:] == 1
        valid = np.array(v.reports[1:]) != 2
        for subset, keep in (("all",valid), ("stale",valid & (np.array(v.ages[1:])>0))):
            p, y = prob[keep], target[keep]
            if not len(p):
                continue
            bins = np.minimum(9, (p*10).astype(int))
            results[label+"_"+subset] = dict(n=len(y), brier=float(np.mean((p-y)**2)),
                accuracy=float(np.mean((p>.5)==y)), mean_probability=float(p.mean()),
                prevalence=float(y.mean()), uncertainty=float(np.mean(p*(1-p))),
                ece=float(np.abs(np.bincount(bins, p-y)).sum()/len(p)))
    return results
