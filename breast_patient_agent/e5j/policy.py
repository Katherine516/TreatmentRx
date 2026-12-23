"""Partial month-6 protection with the original E5h fallback and later rules."""

from __future__ import annotations

import numpy as np
from e5.policy import select
from e5b.forecast import scores
from e5c.policy import EPS, function_gain
from e5d.policy import allocate, strata
from e5e.forecast import prevention
from e5f.policy import optimize
from e5g.solver import solve
from e5i.policy import Schedule

LEVELS = (0.0, 0.25, 0.5, 0.75, 1.0)
MID = 0.5
NAMES = ("net", "reduction", "function", "prevention")


def partial(x, d, h, k, tie, buffer, alpha):
    if (
        alpha not in LEVELS
        or not 0 < d.sum() < len(d)
        or not d.sum() == h.sum() == k.sum()
    ):
        raise ValueError("Invalid comparison")
    ref = x[d].sum(0)
    base = x[h].sum(0) - ref
    kp = float((x[k].sum(0) - ref)[1])
    gap = max(0.0, kp - float(base[1]))
    target = max(buffer, float(base[1]) + alpha * gap)
    floor = max(0.0, float(base[3]))
    if base[1] >= target - EPS:
        pick, info = (
            h,
            dict(outcome="retained", lp="unused", mip="unused", enumerated=0),
        )
    else:
        pick, info = solve(x, d, tie, target, floor, (h, k))
    fallback = pick is None
    if fallback:
        pick = h
    gain = x[pick].sum(0) - ref
    swaps = int((pick & ~h).sum())
    if (
        not np.isfinite(gain).all()
        or pick.sum() != d.sum()
        or gain[0] < -EPS
        or gain[2] < -EPS
        or gain[3] < floor - EPS
        or (not fallback and gain[1] < target - EPS)
        or (fallback and (swaps or gain[1] >= target - EPS))
        or (swaps and (gain[0] <= EPS or gain[0] != info["gain"]))
    ):
        raise ArithmeticError("Invalid partial assignment")
    return pick, dict(
        alpha=alpha,
        buffer=buffer,
        k=kp,
        gap=gap,
        target=target,
        guard=floor,
        swaps=swaps,
        outcome=info["outcome"],
        lp=info["lp"],
        mip=info["mip"],
        enumerated=info["enumerated"],
        **dict(zip(("h_" + key for key in NAMES), map(float, base))),
        **dict(zip(NAMES, map(float, gain))),
    )


class ReplayComplete(Exception):
    """Stop before any new month-6 outcome is simulated."""


class Midpoint(Schedule):
    def __init__(self, *args, replay=False):
        super().__init__("HHH", {}, *args)
        self.replay = replay
        self.records = []
        self.benchmarks = {"HHH": [], "KKK": []}

    def scores(self, arm, view, t, wait, service):
        if t != 1:
            return super().scores(arm, view, t, wait, service)
        if self.audit or arm != "G" or self.prior.any():
            raise ValueError("Expected initial reassessment")
        args = (view, t, wait, service)
        age = self.planner.scores("D", *args)
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
        effects = np.column_stack(
            (
                *scores(self.planner, self.q, *args),
                function_gain(self.planner, self.function, *args),
                prevention(self.planner, self.risk, *args),
            )
        )
        cells = 2 * strata(view.persona[:, :3])
        selected = np.zeros_like(eligible)
        base, rem = divmod(self.counts[0], self.windows)
        windows = []
        for j, idx in enumerate(np.split(np.arange(len(age)), self.windows)):
            tie = self.ties[t, idx]
            count = base + int(j < rem)
            args = (eligible[idx], tie, count, age[idx])
            d = select(eligible[idx], age[idx], tie, count)
            k, ka = allocate("K", *args, effects[idx, :3], cells[idx])
            h, ha, _ = optimize("F", *args, effects[idx], cells[idx])
            self.benchmarks["HHH"].append(dict(window=j, **ha))
            self.benchmarks["KKK"].append(dict(window=j, **ka))
            chosen = h.copy()
            records = []
            for a, b in zip(ha["cells"], ka["cells"]):
                if (a["cell"], a["quota"], a["target"]) != (
                    b["cell"],
                    b["quota"],
                    b["floor"],
                ):
                    raise ArithmeticError("Unequal benchmark groups")
                row = {
                    key: a[key]
                    for key in (
                        "cell",
                        "quota",
                        "assigned",
                        "eligible",
                        "displaced",
                        *NAMES,
                    )
                }
                records.append(row)
                if not 0 < a["quota"] < a["eligible"]:
                    continue
                ids = np.flatnonzero(eligible[idx] & (cells[idx] == a["cell"]))
                for alpha in LEVELS if self.replay else (MID,):
                    pick, r = partial(
                        effects[idx[ids]],
                        d[ids],
                        h[ids],
                        k[ids],
                        tie[ids],
                        a["target"],
                        alpha,
                    )
                    self.records.append(
                        dict(
                            window=j,
                            cell=a["cell"],
                            quota=a["quota"],
                            eligible=a["eligible"],
                            **r,
                        )
                    )
                    if alpha == MID:
                        chosen[ids] = pick
                        row.update(
                            {key: r[key] for key in NAMES},
                            displaced=int((pick & ~d[ids]).sum()),
                            partial=r,
                        )
            if (
                chosen.sum() != count
                or (chosen & ~eligible[idx]).any()
                or len(records) != len(ka["cells"])
            ):
                raise ArithmeticError("Invalid window allocation")
            windows.append(
                dict(
                    window=j,
                    eligible=int(eligible[idx].sum()),
                    quota=count,
                    cells=records,
                )
            )
            selected[idx] = chosen
        if self.replay:
            raise ReplayComplete()
        self.audit.append(windows)
        self.prior |= selected
        return selected.astype(float)
