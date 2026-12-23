"""Rank observable, stale reports. No evaluation labels enter the queue."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from e4.belief import Learned
from e4.simulation import DAYS
from followup.worlds import B
from selection_timing.policies import ACCEPTANCE

BUDGETS = (0.5, 1.0, 2.0)
RANKINGS = ("C", "D", "E", "F", "G")


@dataclass(frozen=True)
class Service:
    days: int
    completion: float
    accuracy: float
    daily_risk: float
    extra_visit: float = 0.5
    fee: float = 0.001

    def __post_init__(self):
        if type(self.days) is not int or self.days not in range(DAYS):
            raise ValueError("Reassessment must finish within the interval")
        if not all(
            0 <= x <= 1
            for x in (self.completion, self.accuracy, self.daily_risk, self.extra_visit)
        ):
            raise ValueError("Invalid service probability")

    @property
    def risk(self):
        return 1 - (1 - self.daily_risk) ** self.days

    @property
    def cost(self):
        return self.fee + 0.001 * self.extra_visit + 0.0001 * self.days


SERVICES = {
    "base": Service(7, 0.90, 0.98, 0.0005),
    "instant": Service(0, 1.0, 1.0, 0.0, 0.0, 0.0),
    "no_hazard": Service(7, 0.90, 0.98, 0.0),
    "slow": Service(21, 0.75, 0.90, 0.0005),
    "high_hazard": Service(7, 0.90, 0.98, 0.002),
}


def assisted(report, fell):
    usual = np.where(report == 1, np.where(fell, 0.35, 0.75), 0.15)
    return ACCEPTANCE * (report == 1) + (1 - ACCEPTANCE) * usual


def quotas(n, budget):
    if budget not in BUDGETS:
        raise ValueError("Unknown budget")
    total = round(n * budget)
    return tuple(total // 3 + int(t < total % 3) for t in range(3))


def select(eligible, scores, tie, count, positive=False):
    """Quota is per visit per cohort. Only a preassigned uniform breaks ties."""
    if count < 0 or count > eligible.sum():
        raise ValueError("Unfillable visit quota")
    if not np.isfinite(scores[eligible]).all():
        raise ValueError("Nonfinite score")
    pool = np.flatnonzero(eligible & ((scores > 0) if positive else True))
    order = np.lexsort((tie[pool], -scores[pool]))
    chosen = np.zeros_like(eligible, dtype=bool)
    chosen[pool[order[:count]]] = True
    return chosen


def forecast(view, model):
    """Plug-in Q by visit, current disease, function and order.

    Fit disease and function separately using only the two fully reconciled
    intervals in usual-care logs. Future visits assume timely simple advice.
    """
    disease = model.counts.reshape(3, 2, 3)[:2].copy()
    disease /= disease.sum(axis=-1, keepdims=True)
    moves = np.zeros((2, 4, 2, 4))
    for t in (0, 1):
        d = view.reconciled[t]
        m = d < 2
        np.add.at(
            moves,
            (d[m], view.functions[t][m], view.received[t][m], view.functions[t + 1][m]),
            1.0,
        )
    # Shrink sparse cells toward the same function and action pooled across disease.
    pool = moves.sum(axis=0) + 0.5 * (
        abs(np.arange(4)[:, None, None] - np.arange(4)) <= 1
    )
    moves += 12 * pool / pool.sum(axis=-1, keepdims=True)
    moves /= moves.sum(axis=-1, keepdims=True)
    transition = disease[:, None, :, :, None] * moves[:, :, :, None, :]
    q = np.empty((4, 2, 4, 2))
    for t in reversed(range(4)):
        future = np.zeros((4, 3, 4))
        if t == 3:
            future[:] = B.reshape(3, 4)
        else:
            for prev in range(4):
                p = assisted(np.arange(2)[:, None], np.arange(4) < prev)
                future[prev, :2] = q[t + 1, :, :, 0] + p * (
                    q[t + 1, :, :, 1] - q[t + 1, :, :, 0]
                )
        q[t] = np.einsum("dfajk,fjk->dfa", transition, future)
    return q


class Planner:
    def __init__(self, logs):
        self.model = Learned(logs, np.arange(len(logs.persona)))
        self.q = forecast(logs, self.model)

    def active(self, view, t, previous_wait):
        """E4 update with the previous order's actual remaining interval."""
        prior = self.model.prior(view, t)
        report = view.reports[t]
        old = view.reconciled[t - 1]
        lag = np.minimum(1.0, view.ages[t] / (DAYS - previous_wait))
        w0, w1 = [
            prior[:, d] * ((1 - lag) * (report == d) + lag * (report == old))
            for d in (0, 1)
        ]
        if ((report < 2) & (w0 + w1 <= 0)).any():
            raise ArithmeticError("Invalid visible history")
        return np.divide(w1, w0 + w1, where=report < 2, out=np.zeros_like(w1))

    def scores(self, arm, view, t, previous_wait, service):
        report, f, _, fell = view.variables(t)
        if arm == "C":
            return np.zeros(len(report))
        if arm == "D":
            return view.ages[t].astype(float) + 0.5 * view.missing[t]
        p = self.active(view, t, previous_wait)
        if arm == "E":
            return p * (1 - p)
        if arm == "F":
            # Chance the new report would change the order using the same
            # clinician uniforms, excluding changes due to an advanced event.
            active = p * (1 - service.risk)
            changed = np.where(report == 1, 1 - p, active)
            same = 1 - p + active - changed
            gap = ACCEPTANCE + (1 - ACCEPTANCE) * np.where(fell, 0.20, 0.60)
            return (
                service.completion
                * gap
                * (service.accuracy * changed + (1 - service.accuracy) * same)
            )
        if arm != "G":
            raise ValueError(arm)
        # Expected B24 difference from changing the report. A new advanced
        # event during the wait has zero terminal benefit in this model.
        gain = np.zeros(len(p))
        current = assisted(report, fell)
        for d, weight in ((0, 1 - p), (1, p)):
            q0, q1 = self.q[t, d, f].T
            correct = assisted(np.full_like(report, d), fell)
            incorrect = assisted(np.full_like(report, 1 - d), fell)
            new = service.accuracy * correct + (1 - service.accuracy) * incorrect
            base = q0 + current * (q1 - q0)
            updated = base + service.completion * (new - current) * (q1 - q0)
            gain += weight * ((1 - service.risk * d) * updated - base)
        return gain - service.cost
