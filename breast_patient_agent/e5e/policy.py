"""Zero-buffer ablation and sustained-decline constraint on E5d access cells."""

from __future__ import annotations

import numpy as np

from e5.policy import select
from e5b.forecast import scores
from e5c.policy import EPS, WEIGHTS, function_gain
from e5d.policy import BUFFER, COEFFICIENTS, AccessQueue, candidates, preferred, strata
from .forecast import prevention

EXTRA = (0.25, 1.0)


def choose_cell(arm, pool, tie, effects, oldest):
    """Z reuses the exact K ranking grid. T preserves the original K floor."""
    ids, delta = candidates(pool, tie, effects[:, :3], oldest)
    k = ids.shape[1]
    zero, _ = preferred(delta, 0.0)
    buffered, floor = preferred(delta, BUFFER)
    changed = zero is not None and not np.array_equal(
        np.sort(ids[zero]), np.sort(ids[buffered])
    )
    if arm == "Z":
        return (None if zero is None else ids[zero]), zero, 0.0, changed
    if arm != "T":
        raise ValueError("Unexpected strategy")
    if not k or k == len(pool):
        return None, None, 0.0, False
    sorted_pool = pool[np.argsort(tie[pool], kind="stable")]
    base = COEFFICIENTS @ effects[sorted_pool, :3].T
    prevented = effects[sorted_pool, 3]
    extra = [
        sorted_pool[np.argsort(-(base + c * prevented), axis=1, kind="stable")[:, :k]]
        for c in EXTRA
    ]
    ids = np.concatenate([ids, *extra])
    diff = effects[ids].sum(axis=1) - effects[pool[oldest[pool]]].sum(axis=0)
    ok = (
        (diff[:, 0] > EPS)
        & (diff[:, 1] >= floor - EPS)
        & (diff[:, 2] >= -EPS)
        & (diff[:, 3] >= -EPS)
    )
    if not ok.any():
        return None, None, floor, changed
    rank = int(np.argmax(np.where(ok, diff[:, 0], -np.inf)))
    return ids[rank], rank, floor, changed


def allocate(arm, eligible, tie, count, age, effects, cells):
    if (
        arm not in ("Z", "T")
        or effects.shape != (len(eligible), 4)
        or not np.isfinite(effects[eligible]).all()
    ):
        raise ValueError("Invalid policy or estimates")
    oldest = select(eligible, age, tie, count)
    chosen = oldest.copy()
    rows = []
    for cell in np.unique(cells[eligible]):
        pool = np.flatnonzero(eligible & (cells == cell))
        original = pool[oldest[pool]]
        selected, rank, target, changed = choose_cell(arm, pool, tie, effects, oldest)
        if selected is None:
            selected = original
        chosen[pool] = False
        chosen[selected] = True
        gain = effects[selected].sum(0) - effects[original].sum(0)
        floor = target if rank is not None else 0.0
        if (
            len(selected) != len(original)
            or gain[1] < floor - EPS
            or min(gain[:3]) < -EPS
            or (arm == "T" and gain[3] < -EPS)
        ):
            raise ArithmeticError("Invalid cell allocation")
        rows.append(
            dict(
                cell=int(cell),
                eligible=len(pool),
                quota=len(original),
                assigned=len(selected),
                displaced=int((~oldest[selected]).sum()),
                ranking=rank,
                floor=floor,
                target=target,
                buffer_changed=bool(changed),
                extended=rank is not None and rank >= len(WEIGHTS),
                **dict(
                    zip(
                        ("net", "reduction", "function", "prevention"), map(float, gain)
                    )
                ),
            )
        )
    if chosen.sum() != count or (chosen & ~eligible).any():
        raise ArithmeticError("Invalid quota")
    return chosen, dict(eligible=int(eligible.sum()), quota=count, cells=rows)


class HistoryQueue(AccessQueue):
    def __init__(self, arm, planner, q, function, risk, ties, counts, windows):
        super().__init__(arm, planner, q, function, ties, counts, windows)
        self.risk = risk

    def scores(self, arm, view, t, previous_wait, service):
        if arm != "G" or t != len(self.audit) + 1 or len(view.persona) % self.windows:
            raise ValueError("Invalid queue call")
        args = (view, t, previous_wait, service)
        age = self.planner.scores("D", *args)
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
        effects = np.column_stack(
            (
                *scores(self.planner, self.q, *args),
                function_gain(self.planner, self.function, *args),
                prevention(self.planner, self.risk, *args)
                if self.strategy == "T"
                else np.zeros(len(age)),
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
