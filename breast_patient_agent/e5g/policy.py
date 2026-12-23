"""Use only current observed queues for the two benchmark forecasts."""

from __future__ import annotations

import numpy as np
from e5.policy import select
from e5b.forecast import scores
from e5c.policy import function_gain, EPS
from e5d.policy import allocate as buffered, strata
from e5e.forecast import prevention
from e5e.policy import allocate, HistoryQueue
from e5f.policy import SearchQueue
from .solver import solve

LEVELS = (
    (1.0, 1.0),
    (1.0, 0.0),
    (0.0, 1.0),
    (0.75, 0.75),
    (0.5, 0.5),
    (0.25, 0.25),
    (0.0, 0.0),
)


def protect(eligible, tie, count, age, effects, cells, replay=False):
    oldest = select(eligible, age, tie, count)
    kt, ka = buffered("K", eligible, tie, count, age, effects[:, :3], cells)
    tt, ta = allocate("T", eligible, tie, count, age, effects, cells)
    chosen = tt.copy()
    records = []
    for k, t in zip(ka["cells"], ta["cells"]):
        if (
            k["cell"] != t["cell"]
            or k["quota"] != t["quota"]
            or abs(k["floor"] - t["target"]) > EPS
        ):
            raise ArithmeticError("Different local benchmarks")
        if not 0 < t["quota"] < t["eligible"]:
            continue
        idx = np.flatnonzero(eligible & (cells == t["cell"]))
        x = effects[idx]
        d = oldest[idx]
        ref = x[d].sum(0)
        witnesses = [tt[idx], kt[idx]]
        anchor = dict(
            cell=t["cell"],
            quota=t["quota"],
            eligible=t["eligible"],
            buffer=t["target"],
            k=max(0.0, k["reduction"]),
            t=max(0.0, t["prevention"]),
            t_net=t["net"],
            k_net=k["net"],
            t_reduction=t["reduction"],
        )
        for a, b in LEVELS if replay else LEVELS[:1]:
            floor = max(anchor["buffer"], a * anchor["k"])
            guard = b * anchor["t"]
            pick, stats = solve(x, d, tie[idx], floor, guard, witnesses)
            info = dict(**anchor, alpha=a, beta=b, **stats)
            if pick is not None:
                g = x[pick].sum(0) - ref
                if (
                    pick.sum() != t["quota"]
                    or g[0] <= EPS
                    or g[0] != stats["gain"]
                    or g[1] < floor - EPS
                    or g[2] < -EPS
                    or g[3] < guard - EPS
                ):
                    raise ArithmeticError("Joint solution failed independent check")
                info.update(
                    verified_reduction=float(g[1]),
                    verified_function=float(g[2]),
                    verified_prevention=float(g[3]),
                )
                witnesses.append(pick)
                if not replay:
                    chosen[idx] = pick
                    t.update(
                        assigned=int(pick.sum()),
                        displaced=int((pick & ~d).sum()),
                        floor=floor,
                        net=float(g[0]),
                        reduction=float(g[1]),
                        function=float(g[2]),
                        prevention=float(g[3]),
                    )
            if replay:
                records.append(info)
            else:
                t["joint"] = info
    if int(chosen.sum()) != count or (chosen & ~eligible).any():
        raise ArithmeticError("Invalid reassessment allocation")
    return chosen, ta, records


class TimingQueue(SearchQueue):
    """Use the unchanged E5f policy at exactly one visit."""

    def __init__(self, arm, *args):
        super().__init__("F", *args)
        self.visit = {"E": 1, "L": 2}[arm]

    def scores(self, arm, view, t, previous_wait, service):
        if t == self.visit:
            return super().scores(arm, view, t, previous_wait, service)
        return HistoryQueue.scores(self, arm, view, t, previous_wait, service)


class ProtectedQueue(HistoryQueue):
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
            chosen[idx], record, diagnostic = protect(
                eligible[idx],
                self.ties[t, idx],
                base + int(j < rem),
                age[idx],
                effects[idx],
                cells[idx],
                replay=self.mode == "replay",
            )
            records.append(dict(window=j, **record))
            if diagnostic is not None:
                self.diagnostics.extend(dict(month=6 * t, **r) for r in diagnostic)
        self.prior |= chosen
        self.audit.append(records)
        return chosen.astype(float)
