"""E5f search on a visible queue. Historical replay always returns T's actions."""

from __future__ import annotations

import numpy as np

from e5.policy import select
from e5b.forecast import scores
from e5c.policy import function_gain, EPS
from e5d.policy import strata
from e5e.forecast import prevention
from e5e.policy import allocate, HistoryQueue
from .solver import solve


def optimize(mode, eligible, tie, count, age, effects, cells):
    if mode not in ("replay", "R", "F"):
        raise ValueError("Unknown optimizer")
    grid, audit = allocate("T", eligible, tie, count, age, effects, cells)
    chosen = grid.copy()
    oldest = select(eligible, age, tie, count)
    records = []
    for item in audit["cells"]:
        row = dict(item)
        records.append(row)
        if not 0 < item["quota"] < item["eligible"] or (
            mode == "R" and item["ranking"] is not None
        ):
            continue
        ids = np.flatnonzero(eligible & (cells == item["cell"]))
        pick, diag = solve(
            effects[ids],
            oldest[ids],
            grid[ids],
            tie[ids],
            item["target"],
            diagnose=mode == "replay",
        )
        chosen[ids] = pick
        gain = effects[ids[pick]].sum(0) - effects[ids[oldest[ids]]].sum(0)
        changed = not np.array_equal(pick, oldest[ids])
        floor = item["target"] if changed else 0.0
        if (
            int(pick.sum()) != item["quota"]
            or gain[0] + EPS < item["net"]
            or gain[1] < floor - EPS
            or min(gain[2:]) < -EPS
        ):
            raise ArithmeticError("Invalid patient assignment")
        row.update(
            search=diag,
            assigned=int(pick.sum()),
            floor=floor,
            displaced=int((pick & ~oldest[ids]).sum()),
            **dict(
                zip(("net", "reduction", "function", "prevention"), map(float, gain))
            ),
        )
    if int(chosen.sum()) != count or (chosen & ~eligible).any():
        raise ArithmeticError("Invalid queue")
    if mode == "replay":
        return grid, audit, records
    return chosen, dict(audit, cells=records), None


class SearchQueue(HistoryQueue):
    def __init__(self, mode, *args):
        super().__init__("T", *args)
        self.mode = mode
        self.diagnostics = []

    def scores(self, arm, view, t, previous_wait, service):
        if t == 3:
            return super().scores(arm, view, t, previous_wait, service)
        if arm != "G" or t != len(self.audit) + 1 or len(view.persona) % self.windows:
            raise ValueError("Invalid visit")
        args = (view, t, previous_wait, service)
        age = self.planner.scores("D", *args)
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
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
        records = []
        for j, idx in enumerate(np.split(np.arange(len(age)), self.windows)):
            chosen[idx], record, diagnostic = optimize(
                self.mode,
                eligible[idx],
                self.ties[t, idx],
                base + int(j < rem),
                age[idx],
                effects[idx],
                cells[idx],
            )
            records.append(dict(window=j, **record))
            if diagnostic is not None:
                self.diagnostics.extend(dict(month=6 * t, **r) for r in diagnostic)
        self.prior |= chosen
        self.audit.append(records)
        return chosen.astype(float)
