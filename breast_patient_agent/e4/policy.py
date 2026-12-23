"""E4 action learners. Inputs are released records and training endpoints."""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from followup import stack
from selection_timing.policies import ACCEPTANCE
from .belief import Learned, probability

FUNCTION_MARGIN = .05
CLASS_LOSS = .01


def filtered_simple(estimator):
    def policy(view, t):
        active = probability(view,t,estimator) > .5
        return active, np.zeros_like(active)
    return policy


def matrix(view, estimator, persona, exclude=False):
    return np.stack([view.features(t, probability(view,t,estimator,exclude), persona) for t in range(4)])


class Selector:
    def __init__(self, models, weights, estimator, persona):
        self.models, self.weights = models, weights
        self.estimator, self.persona = estimator, persona
        self.cache = [{} for _ in range(4)]

    def choose(self, view, t):
        # Score each distinct observable feature vector once per fitted policy.
        p = probability(view,t,self.estimator)
        x = view.features(t,p,self.persona)
        rows, inverse = np.unique(x, axis=0, return_inverse=True)
        cache = self.cache[t]
        keys = [row.tobytes() for row in rows]
        unseen = [i for i,k in enumerate(keys) if k not in cache]
        if unseen:
            q = stack.values(self.models, rows[unseen], t)
            effects = (q[:,1]-q[:,0]) @ self.weights
            if not np.isfinite(effects).all():
                raise ArithmeticError("Invalid predicted effect")
            cache.update((keys[i], effect) for i,effect in zip(unseen,effects))
        return np.array([cache[k] for k in keys])[inverse] > 0

    def __call__(self, view, t):
        action = self.choose(view,t)
        return action, np.zeros_like(action)


def fit(view, endpoint, seed, kind, persona=True):
    """Nested patient splits. Each outer holdout is excluded from its filter and LS models."""
    n = len(endpoint)
    indices = np.arange(n)
    a = np.asarray(view.orders)
    p = np.stack([view.usual(t) for t in range(4)])
    if not np.array_equal(a,view.received) or not np.array_equal(p == 0, np.array(view.reports)==2):
        raise ValueError("Require unassisted training with complete receipt")
    def features(train):
        est = Learned(view,train) if kind == "learned" else kind
        return est, matrix(view,est,persona,exclude=(kind == "learned"))

    folds = np.asarray(stack.ls.inner_folds(n,seed))
    q = np.full((4,n,2,len(stack.NAMES)),np.nan)
    for f in range(stack.ls.INNER_FOLDS):
        train, held = indices[folds != f], indices[folds == f]
        _, x = features(train)
        models = stack.fit_library(x[:,train], a[:,train], endpoint[train], p[:,train], seed+10*f)
        for t in range(4):
            q[t,held] = stack.values(models,x[t,held],t)
    if not np.isfinite(q).all():
        raise ArithmeticError("Missing out-of-fold prediction")
    weights, audit = stack.weight_fit(q,a,endpoint,p,seed+200)
    est, x = features(indices)
    models = stack.fit_library(x,a,endpoint,p,seed+300)
    audit.update(weights=weights["ls11"].tolist(), names=stack.NAMES)
    return Selector(models,weights["ls11"],est,persona), audit


def guard_features(view,t,estimator,exclude=False):
    belief = probability(view,t,estimator,exclude)
    return np.column_stack((view.features(t,belief,True), view.reports[t], view.ages[t]/180.,
                             view.missing[t], belief*(1-belief)))


def predict_both(model,x):
    return np.stack([model.predict(np.column_stack((x,np.full(len(x),a)))) for a in range(2)],axis=1)


class Guard:
    """Estimate consequences of each order under a simple-advice continuation."""
    def __init__(self, view, terminal_advanced, terminal_function, seed):
        self.estimator = Learned(view, np.arange(len(terminal_advanced)))
        self.models = [None]*4
        target = np.column_stack((terminal_advanced,terminal_function))
        for t in reversed(range(4)):
            x = guard_features(view,t,self.estimator,True)
            model = ExtraTreesRegressor(n_estimators=48, min_samples_leaf=12, random_state=seed+t, n_jobs=1)
            model.fit(np.column_stack((x,view.orders[t])),target)
            self.models[t] = model
            q = predict_both(model,x)
            prob = (1-ACCEPTANCE)*view.usual(t)+ACCEPTANCE*(view.reports[t] == 1)
            target = q[:,0]+prob[:,None]*(q[:,1]-q[:,0])
            target[view.reports[t]==2,0] = 1.

    @staticmethod
    def restrict(q, baseline, proposal):
        delta = (q[:,1]-q[:,0])*(proposal.astype(int)-baseline.astype(int))[:,None]
        veto = (delta[:,0] > 0) | (delta[:,1] < -FUNCTION_MARGIN)
        return np.where(veto,baseline,proposal), veto

    def wrap(self, selector):
        def policy(view,t):
            base = view.reports[t] == 1
            proposal = selector.choose(view,t) & (view.reports[t] != 2)
            q = predict_both(self.models[t],guard_features(view,t,self.estimator))
            return self.restrict(q,base,proposal)
        return policy
