"""Allocate visit-level reassessments using only the current deadline window."""

from __future__ import annotations

import numpy as np

from e5.policy import select
from .forecast import scores


def reserve(eligible, net, reduction, tie, count, oldest, constrained):
    """Keep the top half fixed. Swap at most the remaining half."""
    pool = np.flatnonzero(eligible)
    if (
        count < 0
        or count > len(pool)
        or oldest.sum() != count
        or (oldest & ~eligible).any()
    ):
        raise ValueError("Invalid queue or comparator")
    if not (np.isfinite(net[pool]).all() and np.isfinite(reduction[pool]).all()):
        raise ValueError("Invalid score")
    ordered = pool[np.lexsort((tie[pool], -net[pool], -reduction[pool]))]
    fixed = (count + 1) // 2
    free = np.zeros_like(eligible)
    free[ordered[fixed:]] = True
    chosen = select(free, net, tie, count - fixed)
    chosen[ordered[:fixed]] = True
    baseline = reduction[oldest].sum()
    best = reduction[ordered[:count]].sum()
    target = baseline + 0.25 * (best - baseline)
    short = target - reduction[chosen].sum()
    swaps = 0
    if constrained and short > 1e-12:
        rest = ordered[fixed:]
        drop = rest[chosen[rest]][::-1]
        add = rest[~chosen[rest]]
        pairs = min(len(drop), len(add))
        gains = reduction[add[:pairs]] - reduction[drop[:pairs]]
        reached = np.flatnonzero(gains.cumsum() >= short - 1e-12)
        if not reached.size:
            raise ArithmeticError("Progression floor infeasible")
        swaps = int(reached[0]) + 1
        chosen[drop[:swaps]] = False
        chosen[add[:swaps]] = True
    if constrained and reduction[chosen].sum() < target - 1e-10:
        raise ArithmeticError("Missed progression floor")
    return chosen, dict(
        reserved=fixed,
        swaps=swaps,
        target_gain=float(target - baseline),
        predicted_gain=float(reduction[chosen].sum() - baseline),
        predicted_net=float(net[chosen].sum() - net[oldest].sum()),
        displaced=int((chosen & ~oldest).sum()),
    )


def allocate(arm, eligible, tie, count, windows, priority, estimates=None):
    """Scores are patient-local. Each window sees only its own rows at allocation."""
    if windows < 1 or len(tie) % windows:
        raise ValueError("Use equal deadline windows")
    width = len(tie) // windows
    chosen = np.zeros_like(eligible)
    details = []
    for j in range(windows):
        idx = slice(j * width, (j + 1) * width)
        quota = count // windows + int(j < count % windows)
        pick = select(eligible[idx], priority[idx], tie[idx], quota)
        record = dict(window=j, quota=quota, eligible=int(eligible[idx].sum()))
        if arm in ("R", "P"):
            net, reduction = estimates
            pick, diag = reserve(
                eligible[idx],
                net[idx],
                reduction[idx],
                tie[idx],
                quota,
                pick,
                arm == "P",
            )
            record.update(diag)
        chosen[idx] = pick
        details.append(record)
    return chosen, details


class Queue:
    """Bridge to E5's fixed patient engine. No unobserved population fields."""

    def __init__(self, planner, q, arm, ties, counts, windows):
        self.planner, self.q, self.arm = planner, q, arm
        self.ties, self.counts, self.windows = ties, counts, windows
        self.audit = []

    def scores(self, arm, view, t, previous_wait, service):
        if arm != "G" or self.arm not in ("C", "D", "G", "V", "R", "P"):
            raise ValueError("Unexpected strategy")
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
        estimates = None
        if self.arm in ("V", "R", "P"):
            estimates = scores(self.planner, self.q, view, t, previous_wait, service)
        if self.arm == "V":
            priority = estimates[0]
        else:
            ranking = "D" if self.arm in ("P", "R") else self.arm
            priority = self.planner.scores(ranking, view, t, previous_wait, service)
        chosen, details = allocate(
            self.arm,
            eligible,
            self.ties[t],
            self.counts[t - 1],
            self.windows,
            priority,
            estimates,
        )
        if chosen.sum() != self.counts[t - 1] or (chosen & ~eligible).any():
            raise ArithmeticError("Visit allocation mismatch")
        self.audit.append(details)
        # E5 selects exactly this many eligible rows, so all ones are taken.
        return chosen.astype(float)
