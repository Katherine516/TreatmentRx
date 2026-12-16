"""Score function separately, including after progression. No evaluator state."""

from __future__ import annotations

from itertools import product

import numpy as np

from e4.simulation import DAYS
from e5.policy import assisted, select
from e5b.forecast import AGES, MASS, scores

WEIGHTS = tuple(
    product(
        (0, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8, 12, 16),
        (0, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6),
    )
)
EPS = 1e-10


def function_mean(q, advanced, request, disease, f, report, fell, service):
    prob = assisted(report, fell)
    if request:
        revised = service.accuracy * assisted(disease, fell) + (
            1 - service.accuracy
        ) * assisted(1 - disease, fell)
        prob = prob + service.completion * (revised - prob)
    low, high = q[request, disease, f, 0], q[request, disease, f, 1]
    value = low + prob * (high - low)
    if request:
        value += service.risk * disease * (advanced[f] - value)
    return value


def function_forecast(kernel, rates, service):
    """Use the learned active/standard function dynamics for advanced visits."""
    q = np.empty((4, 2, 2, 4, 2))
    advanced = np.empty((5, 4))
    advanced[4] = np.arange(4)
    standard = kernel[1, :, 0].sum(axis=1)
    old, prev, new, f = np.ogrid[:2, :4, :2, :4]
    future = np.broadcast_to(advanced[4], (2, 4, 3, 4)).copy()
    for t in reversed(range(4)):
        advanced[t] = standard @ advanced[t + 1]
        future[:, :, 2] = advanced[t + 1]
        terms = []
        if t < 3:
            for b in (0, 1):
                mass = MASS * (rates[t + 1] if b else 1 - rates[t + 1])
                for stale, report in ((True, old), (False, new)):
                    values = function_mean(
                        q[t + 1], advanced[t + 1], b, new, f, report, f < prev, service
                    )
                    terms.append((mass, stale, values))
        for wait in (0, 1):
            if terms:
                lag = np.minimum(1.0, AGES / (DAYS - wait * service.days))
                future[:, :, :2] = sum(
                    (mass @ (lag if stale else 1 - lag)) * x for mass, stale, x in terms
                )
            q[t, wait] = np.einsum("dfajk,dfjk->dfa", kernel, future)
    return q, advanced


def function_gain(planner, forecast, view, t, wait, service):
    q, advanced = forecast
    report, f, _, fell = view.variables(t)
    active = planner.active(view, t, wait)
    gain = np.zeros_like(active)
    for d, weight in ((0, 1 - active), (1, active)):
        args = (np.full_like(report, d), f, report, fell, service)
        gain += weight * (
            function_mean(q[t], advanced[t], 1, *args)
            - function_mean(q[t], advanced[t], 0, *args)
        )
    return gain


def choose(eligible, tie, count, age, effects):
    """Search a fixed family. Compare on the same queue and prefer D on ties."""
    oldest = select(eligible, age, tie, count)
    pool = np.flatnonzero(eligible)
    pool = pool[np.argsort(tie[pool], kind="stable")]
    if not np.isfinite(effects[pool]).all():
        raise ValueError("Nonfinite forecast")
    baseline = effects[oldest].sum(axis=0)
    winner = oldest
    best = np.zeros(3)
    weights = None
    net, reduction, function = effects[pool].T
    for a, b in WEIGHTS:
        ranking = net + a * reduction + b * function
        ids = pool[np.argsort(-ranking, kind="stable")[:count]]
        diff = effects[ids].sum(axis=0) - baseline
        if diff[0] > best[0] + EPS and min(diff[1:]) >= -EPS:
            winner = np.zeros_like(oldest)
            winner[ids] = True
            best, weights = diff, (a, b)
    return winner, dict(
        quota=count,
        eligible=len(pool),
        fallback=weights is None,
        weights=weights,
        displaced=int((winner & ~oldest).sum()),
        net=float(best[0]),
        reduction=float(best[1]),
        function=float(best[2]),
    )


class JointQueue:
    def __init__(self, planner, q, function, ties, counts, windows):
        self.planner, self.q, self.function = planner, q, function
        self.ties, self.counts, self.windows = ties, counts, windows
        self.audit = []

    def scores(self, arm, view, t, previous_wait, service):
        if arm != "G" or len(view.persona) % self.windows:
            raise ValueError("Invalid E5 bridge or windows")
        args = (view, t, previous_wait, service)
        age = self.planner.scores("D", *args)
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
        effects = np.column_stack(
            (
                *scores(self.planner, self.q, *args),
                function_gain(self.planner, self.function, *args),
            )
        )
        chosen = np.zeros_like(eligible)
        details = []
        base, rem = divmod(self.counts[t - 1], self.windows)
        for j, idx in enumerate(np.split(np.arange(len(age)), self.windows)):
            chosen[idx], record = choose(
                eligible[idx],
                self.ties[t, idx],
                base + int(j < rem),
                age[idx],
                effects[idx],
            )
            details.append(record)
        if chosen.sum() != self.counts[t - 1] or (chosen & ~eligible).any():
            raise ArithmeticError("Queue mismatch")
        self.audit.append(details)
        return chosen.astype(float)
