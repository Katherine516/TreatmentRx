"""H changes only the month-12 decision relative to E and F."""

from __future__ import annotations

import numpy as np
from e5.policy import select
from e5b.forecast import scores
from e5c.policy import EPS, function_gain
from e5d.policy import strata
from e5e.forecast import prevention
from e5e.policy import allocate, HistoryQueue
from e5f.policy import SearchQueue
from e5g.solver import solve


def protected(eligible, tie, count, age, effects, cells):
    grid, audit = allocate("T", eligible, tie, count, age, effects, cells)
    oldest = select(eligible, age, tie, count)
    chosen = grid.copy()
    for r in audit["cells"]:
        if not 0 < r["quota"] < r["eligible"]:
            continue
        ids = np.flatnonzero(eligible & (cells == r["cell"]))
        d, t = oldest[ids], grid[ids]
        x = effects[ids]
        floor = max(0.0, r["prevention"])
        pick, info = solve(x, d, tie[ids], r["target"], floor, [t])
        changed = False
        if pick is not None:
            g = x[pick].sum(0) - x[d].sum(0)
            if (
                pick.sum() != r["quota"]
                or g[0] <= EPS
                or g[0] != info["gain"]
                or g[1] < r["target"] - EPS
                or g[2] < -EPS
                or g[3] < floor - EPS
            ):
                raise ArithmeticError("Invalid month-12 assignment")
            changed = bool(g[0] > r["net"] + EPS)
        info.update(
            t_net=r["net"],
            t_prevention=r["prevention"],
            improved=changed,
            swaps=int((pick & ~t).sum()) if changed else 0,
        )
        r["protection"] = info
        if changed:
            chosen[ids] = pick
            r.update(
                assigned=int(pick.sum()),
                displaced=int((pick & ~d).sum()),
                floor=r["target"],
                net=float(g[0]),
                reduction=float(g[1]),
                function=float(g[2]),
                prevention=float(g[3]),
            )
        if r["net"] + EPS < info["t_net"] or r["prevention"] < floor - EPS:
            raise ArithmeticError("Lost incumbent protection")
    if chosen.sum() != count or (chosen & ~eligible).any():
        raise ArithmeticError("Invalid coverage")
    return chosen, audit


class SharedStart(SearchQueue):
    """Reuse the exact F decision at month 6 on the common visible prefix."""

    def __init__(self, policy, first, *args):
        super().__init__("F", *args)
        self.policy = policy
        self.first = first

    def scores(self, arm, view, t, previous_wait, service):
        if arm != "G" or t != len(self.audit) + 1 or t not in (1, 2, 3):
            raise ValueError("Unexpected visit")
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
        if t == 1:
            chosen, record = self.first
            if chosen.sum() != self.counts[0] or (chosen & ~eligible).any():
                raise ArithmeticError("Incompatible prefix")
            self.prior |= chosen
            self.audit.append(record)
            return chosen.astype(float)
        if t == 3 or self.policy == "E":
            return HistoryQueue.scores(self, arm, view, t, previous_wait, service)
        if self.policy != "H":
            raise ValueError("Unknown policy")
        args = (view, t, previous_wait, service)
        age = self.planner.scores("D", *args)
        effects = np.column_stack(
            (
                *scores(self.planner, self.q, *args),
                function_gain(self.planner, self.function, *args),
                prevention(self.planner, self.risk, *args),
            )
        )
        cells = 2 * strata(view.persona[:, :3]) + self.prior
        chosen = np.zeros_like(eligible)
        base, rem = divmod(self.counts[t - 1], self.windows)
        rows = []
        for j, idx in enumerate(np.split(np.arange(len(age)), self.windows)):
            chosen[idx], r = protected(
                eligible[idx],
                self.ties[t, idx],
                base + int(j < rem),
                age[idx],
                effects[idx],
                cells[idx],
            )
            rows.append(dict(window=j, **r))
        self.prior |= chosen
        self.audit.append(rows)
        return chosen.astype(float)
