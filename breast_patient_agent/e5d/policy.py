"""Reassign within visible cells while preserving D's local first/repeat slots."""

from __future__ import annotations

import numpy as np

from e5.policy import select
from e5b.forecast import scores
from e5c.policy import EPS, WEIGHTS, JointQueue, function_gain

BUFFER = 0.25
COEFFICIENTS = np.array([(1.0, a, b) for a, b in WEIGHTS])


def strata(attributes):
    """Three baseline attributes only. Prior requests form the fourth bit later."""
    x = np.asarray(attributes)
    if x.ndim != 2 or x.shape[1] != 3 or not np.isin(x, [0, 1]).all():
        raise ValueError("Expected binary age, comorbidity and fitness")
    return x.astype(int) @ np.array([4, 2, 1])


def candidates(pool, tie, effects, oldest):
    """One row per weight pair. Prefix ties use preassigned patient uniforms."""
    k = int(oldest[pool].sum())
    if k in (0, len(pool)):
        ids = np.broadcast_to(pool[:k], (len(WEIGHTS), k))
        return ids, np.zeros((len(WEIGHTS), 3))
    pool = pool[np.argsort(tie[pool], kind="stable")]
    ranked = COEFFICIENTS @ effects[pool].T
    ids = pool[np.argsort(-ranked, axis=1, kind="stable")[:, :k]]
    delta = effects[ids].sum(axis=1) - effects[pool[oldest[pool]]].sum(axis=0)
    return ids, delta


def preferred(delta, buffer):
    feasible = (delta[:, 0] > EPS) & (delta[:, 1] >= -EPS) & (delta[:, 2] >= -EPS)
    if not feasible.any():
        return None, 0.0
    floor = buffer * max(0.0, float(delta[feasible, 1].max()))
    allowed = feasible & (delta[:, 1] >= floor - EPS)
    return int(np.argmax(np.where(allowed, delta[:, 0], -np.inf))), floor


def allocate(arm, eligible, tie, count, age, effects, cells):
    if arm not in ("A", "K") or not np.isfinite(effects[eligible]).all():
        raise ValueError("Invalid arm or scores")
    if cells.shape != eligible.shape or not np.isin(cells, np.arange(16)).all():
        raise ValueError("Invalid allocation cells")
    oldest = select(eligible, age, tie, count)
    chosen = oldest.copy()
    options = []
    for cell in np.unique(cells[eligible]):
        pool = np.flatnonzero(eligible & (cells == cell))
        ids, delta = candidates(pool, tie, effects, oldest)
        options.append((int(cell), pool, ids, delta))
    common = None
    if arm == "A" and options:
        common, _ = preferred(sum(opt[-1] for opt in options), 0.0)
    records = []
    for cell, pool, ids, delta in options:
        rank, floor = preferred(delta, BUFFER) if arm == "K" else (common, 0.0)
        if rank is not None:
            chosen[pool] = False
            chosen[ids[rank]] = True
        selected = pool[chosen[pool]]
        original = pool[oldest[pool]]
        if len(selected) != len(original):
            raise ArithmeticError("Changed access quota")
        gain = effects[selected].sum(0) - effects[original].sum(0)
        if arm == "K" and (gain[1] < floor - EPS or min(gain) < -EPS):
            raise ArithmeticError("Cell protection failed")
        records.append(
            dict(
                cell=cell,
                eligible=len(pool),
                quota=len(original),
                assigned=len(selected),
                displaced=int((~oldest[selected]).sum()),
                ranking=rank,
                floor=floor,
                net=float(gain[0]),
                reduction=float(gain[1]),
                function=float(gain[2]),
            )
        )
    if chosen.sum() != count or (chosen & ~eligible).any():
        raise ArithmeticError("Invalid eligibility or quota")
    gain = effects[chosen].sum(0) - effects[oldest].sum(0)
    if min(gain) < -EPS:
        raise ArithmeticError("Overall predicted loss")
    return chosen, dict(eligible=int(eligible.sum()), quota=count, cells=records)


class AccessQueue(JointQueue):
    """Fresh object per pathway. The queue remembers attempts, including failures."""

    def __init__(self, arm, planner, q, function, ties, counts, windows):
        super().__init__(planner, q, function, ties, counts, windows)
        self.strategy = arm
        self.prior = np.zeros(ties.shape[1], dtype=bool)

    def scores(self, arm, view, t, previous_wait, service):
        if arm != "G" or t != len(self.audit) + 1 or len(view.persona) % self.windows:
            raise ValueError("Invalid visit, bridge or windows")
        args = (view, t, previous_wait, service)
        age = self.planner.scores("D", *args)
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
        effects = np.column_stack(
            (
                *scores(self.planner, self.q, *args),
                function_gain(self.planner, self.function, *args),
            )
        )
        cells = 2 * strata(view.persona[:, :3]) + self.prior
        chosen = np.zeros_like(eligible)
        base, rem = divmod(self.counts[t - 1], self.windows)
        records = []
        for j, idx in enumerate(np.split(np.arange(len(age)), self.windows)):
            chosen[idx], record = allocate(
                self.strategy,
                eligible[idx],
                self.ties[t, idx],
                base + int(j < rem),
                age[idx],
                effects[idx],
                cells[idx],
            )
            records.append(dict(window=j, **record))
        self.prior |= chosen
        self.audit.append(records)
        return chosen.astype(float)
