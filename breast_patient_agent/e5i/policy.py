"""Compose unchanged K and H visit rules, sharing decisions only on a common prefix."""

from itertools import product


from e5d.policy import AccessQueue
from e5e.policy import HistoryQueue
from e5f.policy import SearchQueue
from e5h.policy import SharedStart

SCHEDULES = tuple("".join(x) for x in product("HK", repeat=3))
ARMS = ("D", *SCHEDULES)
EDGES = tuple(
    (i + 1, a[:i] + "K" + a[i + 1 :], a)
    for i in range(3)
    for a in SCHEDULES
    if a[i] == "H"
)


class Schedule(SharedStart):
    def __init__(self, code, cache, *args):
        if code not in SCHEDULES:
            raise ValueError("Invalid rule sequence")
        super().__init__("H", None, *args)
        self.code = code
        self.cache = cache
        self.grid = None

    def scores(self, arm, view, t, wait, service):
        if arm != "G" or t != len(self.audit) + 1 or t not in (1, 2, 3):
            raise ValueError("Unexpected decision")
        key = self.code[:t]
        if key in self.cache:
            pick, record, grid = self.cache[key]
            if t == 2:
                self.grid = grid
            self.prior |= pick
            self.audit.append(record)
            return pick.astype(float)
        args = (arm, view, t, wait, service)
        if key[-1] == "K":
            self.strategy = "K"
            decision = AccessQueue.scores(self, *args)
            self.strategy = "T"
        elif t == 1:
            decision = SearchQueue.scores(self, *args)
        else:
            if t == 2:
                # Reconstruct the T incumbent on precisely this history for the audit.
                witness = HistoryQueue(
                    "T",
                    self.planner,
                    self.q,
                    self.function,
                    self.risk,
                    self.ties,
                    self.counts,
                    self.windows,
                )
                witness.prior = self.prior.copy()
                witness.audit = list(self.audit)
                witness.scores(*args)
                self.grid = witness.audit[-1]
            decision = SharedStart.scores(self, *args)
        if t < 3:
            self.cache[key] = (decision.astype(bool), self.audit[-1], self.grid)
        return decision
