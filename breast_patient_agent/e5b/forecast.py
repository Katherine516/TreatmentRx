"""Two endpoint forecasts with a common, training-only continuation policy."""

from __future__ import annotations

import numpy as np

from e4.simulation import DAYS, DELAYS, MISSING
from e5.policy import assisted, quotas
from followup.worlds import B

AGES = np.array((*DELAYS, DAYS))
MASS = np.array([(1 - MISSING) / len(DELAYS)] * len(DELAYS) + [MISSING])


def transitions(logs, model):
    """E5 smoothing retained to isolate the change in continuation."""
    disease = model.counts.reshape(3, 2, 3)[:2].copy()
    disease /= disease.sum(axis=-1, keepdims=True)
    moves = np.zeros((2, 4, 2, 4))
    for t in (0, 1):
        d = logs.reconciled[t]
        m = d < 2
        np.add.at(
            moves,
            (d[m], logs.functions[t][m], logs.received[t][m], logs.functions[t + 1][m]),
            1.0,
        )
    pooled = moves.sum(axis=0) + 0.5 * (
        abs(np.arange(4)[:, None, None] - np.arange(4)) <= 1
    )
    moves += 12 * pooled / pooled.sum(axis=-1, keepdims=True)
    moves /= moves.sum(axis=-1, keepdims=True)
    return disease[:, None, :, :, None] * moves[:, :, :, None, :]


def continuation(logs, budget):
    """Fractions selected by the age rule, including a separate missing bin."""
    rates = np.zeros((4, len(AGES)))
    for t, left in enumerate(quotas(len(logs.persona), budget), 1):
        bins = np.where(
            logs.missing[t], len(DELAYS), np.searchsorted(DELAYS, logs.ages[t])
        )
        sizes = np.bincount(bins[logs.reports[t] < 2], minlength=len(AGES))
        for j in reversed(range(1, len(AGES))):
            take = min(left, sizes[j])
            rates[t, j] = take / sizes[j] if sizes[j] else 0.0
            left -= take
        if left:
            raise ValueError("Training queue too small")
    return rates


def expected(q, request, disease, function, report, fell, service):
    """Average over reassessment outcomes and orders given current disease."""
    prob = assisted(report, fell)
    if request:
        revised = service.accuracy * assisted(disease, fell) + (
            1 - service.accuracy
        ) * assisted(1 - disease, fell)
        prob = prob + service.completion * (revised - prob)
    low = q[request, disease, function, 0]
    high = q[request, disease, function, 1]
    result = low + prob[..., None] * (high - low)
    if request:
        risk = service.risk * disease
        result = result + risk[..., None] * (np.array([0.0, 1.0]) - result)
        result[..., 0] -= service.cost
    return result


def backward(kernel, rates, service):
    """Return net B24 and advanced risk by visit, wait flag, disease, function, order."""
    q = np.empty((4, 2, 2, 4, 2, 2))
    future = np.zeros((2, 4, 3, 4, 2))
    future[..., 0] = B.reshape(3, 4)
    future[:, :, 2, :, 1] = 1
    old, prev, new, f = np.ogrid[:2, :4, :2, :4]
    for t in reversed(range(4)):
        if t < 3:
            # Each conditional mean is shared by all report ages.
            terms = []
            for b in (0, 1):
                chance = rates[t + 1] if b else 1 - rates[t + 1]
                for stale, report in ((True, old), (False, new)):
                    outcome = expected(q[t + 1], b, new, f, report, f < prev, service)
                    terms.append((chance * MASS, stale, outcome))
        for wait in (0, 1):
            if t < 3:
                lag = np.minimum(1.0, AGES / (DAYS - wait * service.days))
                future[:, :, :2] = sum(
                    (mass @ (lag if stale else 1 - lag)) * x for mass, stale, x in terms
                )
            q[t, wait] = np.einsum("dfajk,dfjkl->dfal", kernel, future)
    return q


def scores(planner, q, view, t, previous_wait, service):
    report, f, _, fell = view.variables(t)
    p = planner.active(view, t, previous_wait)
    gain = np.zeros((len(report), 2))
    for d, weight in ((0, 1 - p), (1, p)):
        args = (np.full_like(report, d), f, report, fell, service)
        gain += weight[:, None] * (expected(q[t], 1, *args) - expected(q[t], 0, *args))
    return gain[:, 0], -gain[:, 1]
