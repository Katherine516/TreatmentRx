"""Risk of ever having two consecutive visits below one's own baseline."""

from __future__ import annotations

import numpy as np

from e4.simulation import DAYS
from e5b.forecast import AGES, MASS
from e5c.policy import function_mean


def forecast(kernel, rates, service):
    # Store risk conditional on no event yet. Advanced disease still permits
    # changes in function, even though there are no more queue decisions.
    q = np.zeros((4, 4, 2, 2, 4, 2))
    advanced = np.zeros((4, 5, 4))
    standard = kernel[1, :, 0].sum(axis=1)
    old, prev, new, f = np.ogrid[:2, :4, :2, :4]
    for start in range(1, 4):
        pair = (np.arange(4)[:, None] < start) & (np.arange(4) < start)
        future = np.zeros((2, 4, 3, 4))
        for t in reversed(range(4)):
            after = np.where(pair, 1.0, advanced[start, t + 1])
            advanced[start, t] = (standard * after).sum(axis=1)
            future[:, :, 2] = after
            terms = []
            if t < 3:
                for b in (0, 1):
                    mass = MASS * (rates[t + 1] if b else 1 - rates[t + 1])
                    for stale, report in ((True, old), (False, new)):
                        outcome = function_mean(
                            q[start, t + 1],
                            advanced[start, t + 1],
                            b,
                            new,
                            f,
                            report,
                            f < prev,
                            service,
                        )
                        terms.append((mass, stale, outcome))
            for wait in (0, 1):
                lag = np.minimum(1.0, AGES / (DAYS - wait * service.days))
                later = sum(
                    (mass @ (lag if stale else 1 - lag)) * value
                    for mass, stale, value in terms
                )
                future[:, :, :2] = np.where(pair[None, :, None, :], 1.0, later)
                q[start, t, wait] = np.einsum("dfajk,dfjk->dfa", kernel, future)
    return q, advanced


def prevention(planner, tables, view, t, wait, service):
    """Positive values favor a new assessment. Already completed events persist."""
    q, advanced = tables
    start = view.functions[0]
    report, f, _, fell = view.variables(t)
    below = np.asarray(view.functions[1 : t + 1]) < start
    already = (below[1:] & below[:-1]).any(axis=0)
    active = planner.active(view, t, wait)
    gain = np.zeros(len(start))
    for level in range(1, 4):
        use = (start == level) & ~already & (report < 2)
        for d, w in ((0, 1 - active), (1, active)):
            args = (np.full_like(f[use], d), f[use], report[use], fell[use], service)
            table = (q[level, t], advanced[level, t])
            gain[use] += w[use] * (
                function_mean(*table, 0, *args) - function_mean(*table, 1, *args)
            )
    return gain
