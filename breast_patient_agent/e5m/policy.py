"""Whole-patient reassignment using visible function and report histories only."""

from itertools import product

import numpy as np
from e5.policy import select
from e5b.forecast import scores
from e5c.policy import EPS, function_gain
from e5d.policy import strata
from e5e.forecast import prevention
from e5e.policy import allocate

WEIGHTS = np.array(
    [
        (1, p, f, s)
        for p, f, s in product((0, 0.5, 2, 6, 16), (0, 0.1, 0.4, 1.6), (0, 1))
    ]
)
# Row zero leaves the margins fixed. Remaining rows move one seat from i to j.
TRANSFERS = [(i, j) for i in range(4) for j in range(4) if i != j]
MOVES = np.array(
    [[0] * 4] + [[int(j == k) - int(i == k) for k in range(4)] for i, j in TRANSFERS]
)
REVERSE = [0] + [1 + TRANSFERS.index((j, i)) for i, j in TRANSFERS]


def bands(start, now):
    if not np.isin(start, (2, 3)).all() or not np.isin(now, range(4)).all():
        raise ValueError("Invalid observed function")
    return np.where(now < start, 0, np.where(now > start, 3, start - 1))


def valid(g, target):
    return (g[..., 0] > EPS) & (g[..., 1:] >= target - EPS).all(axis=-1)


class Menu:
    """A feasible cell assignment for each ranking and allowed transfer."""

    def __init__(self, c, pool, x, d, tie, b, target):
        self.c, self.pool, self.target = c, pool, target
        self.lists = []
        gain = np.zeros((13, len(WEIGHTS), 4))
        self.progress = np.zeros_like(gain)
        allowed = np.ones(13, bool)
        self.ties = 0
        for j in range(4):
            ids = pool[b[pool] == j]
            ids = ids[np.argsort(tie[ids], kind="stable")]
            k = int(d[ids].sum())
            counts = k + MOVES[:, j]
            allowed &= (counts >= 0) & (counts <= len(ids))
            score = WEIGHTS @ x[ids].T
            order = np.argsort(-score, axis=1, kind="stable")
            ranked = ids[order[:, : k + 1]]
            self.lists.append((ranked, k))
            if 0 < k < len(ids):
                self.ties += int(score[0, order[0, k]] == score[0, order[0, k - 1]])
            base = x[ranked[:, :k]].sum(1) - x[ids[d[ids]]].sum(0)
            delta = np.broadcast_to(base, gain.shape).copy()
            if k:
                delta[MOVES[:, j] < 0] -= x[ranked[:, k - 1]]
            if k < len(ids):
                delta[MOVES[:, j] > 0] += x[ranked[:, k]]
            gain += delta
            self.progress[:, :, j] = delta[:, :, 1]
        self.net = np.where(
            allowed[:, None] & valid(gain, target), gain[:, :, 0], -np.inf
        )

    def pick(self, y, move, rank):
        y[self.pool] = False
        for j, (ids, k) in enumerate(self.lists):
            y[ids[rank, : k + MOVES[move, j]]] = True


def choose(menus, d, protect):
    """Start with local gains, then admit disjoint reciprocal transfers."""
    y = d.copy()
    slack = np.zeros(4)
    choice = {}
    for c, m in menus.items():
        net = m.net[0]
        if protect:
            net = np.where((m.progress[0] >= -EPS / 32).all(axis=1), net, -np.inf)
        r = int(net.argmax())
        if net[r] > EPS:
            choice[c] = (0, r, float(net[r]), m.progress[0, r])
            slack += m.progress[0, r]
        else:
            choice[c] = (0, -1, 0.0, np.zeros(4))
    # Pool forecast slack within the deadline window, without changing any margin.
    if protect:
        for c, m in menus.items():
            left = slack - choice[c][3]
            net = np.where((m.progress[0] + left >= -EPS / 2).all(1), m.net[0], -np.inf)
            r = int(net.argmax())
            if net[r] > choice[c][2] + EPS:
                choice[c] = (0, r, float(net[r]), m.progress[0, r])
                slack = left + m.progress[0, r]
    # Keep the top-net witness for each one-seat move and try its reverse
    # from a different cell with the same first/repeat status.
    options = {}
    for c, m in menus.items():
        idx = m.net.argmax(1)
        options[c] = {
            a: (a, int(r), float(m.net[a, r]), m.progress[a, r])
            for a, r in enumerate(idx)
            if a and m.net[a, r] > EPS
        }
    pairs = []
    for c, opts in options.items():
        for h, other in options.items():
            if h <= c or (h - c) % 2:
                continue
            for a, u in opts.items():
                v = other.get(REVERSE[a])
                if v is None:
                    continue
                gain = u[2] + v[2] - choice[c][2] - choice[h][2]
                if gain > EPS:
                    pairs.append((gain, c, h, a))
    locked = set()
    for gain, c, h, a in sorted(pairs, reverse=True):
        if c in locked or h in locked:
            continue
        u, v = options[c][a], options[h][REVERSE[a]]
        new = slack - choice[c][3] - choice[h][3] + u[3] + v[3]
        if protect and new.min() < -EPS / 2:
            continue
        choice[c], choice[h] = u, v
        slack = new
        locked.update((c, h))
    for c, (a, r, _, _) in choice.items():
        if r >= 0:
            menus[c].pick(y, a, r)
    return y


def count(ids, y, n):
    return np.bincount(ids[y], minlength=n)


def verify(rule, y, d, eligible, c, b, x, menus):
    if (y & ~eligible).any() or not np.array_equal(count(c, y, 16), count(c, d, 16)):
        raise ValueError("Invalid eligibility or cell quota")
    margin = 2 * b + c % 2
    shift = count(margin, y, 8) - count(margin, d, 8)
    prog = np.bincount(b, weights=(y.astype(int) - d) * x[:, 1], minlength=4)
    if rule != "H" and (shift.any() or (rule == "B" and prog.min() < -EPS)):
        raise ValueError("Function constraint")
    active = 0
    for cell in np.unique(c[y ^ d]):
        if cell not in menus:
            raise ValueError("Changed fixed cell")
        m = menus[cell]
        idx = m.pool
        g = x[idx[y[idx]]].sum(0) - x[idx[d[idx]]].sum(0)
        if not valid(g, m.target):
            raise ValueError("Invalid cell gain")
        active += 1
    gains = x[y].sum(0) - x[d].sum(0)
    if not np.isclose(gains[1], prog.sum(), atol=1e-9, rtol=0):
        raise ValueError("Progression accounting")
    return dict(
        net=float(gains[0]),
        reduction=float(gains[1]),
        function=float(gains[2]),
        prevention=float(gains[3]),
        moved=int((y & ~d).sum()),
        changed=active,
        fallback=len(menus) - active,
        margin_moves=int(abs(shift).sum() // 2),
        cross=int(abs(count(4 * c + b, y, 64) - count(4 * c + b, d, 64)).sum() // 2),
        negative_bands=int((prog < -EPS).sum()),
        **{f"band{j}": float(z) for j, z in enumerate(prog)},
    )


def window(eligible, tie, k, age, x, c, b, t, h=None):
    d = select(eligible, age, tie, k)
    _, audit = allocate("T", eligible, tie, k, age, x, c)
    menus = {}
    for row in audit["cells"]:
        if 0 < row["quota"] < row["eligible"]:
            i = row["cell"]
            floor = max(0.0, row["prevention"]) if t == 2 else 0.0
            menus[i] = Menu(
                i,
                np.flatnonzero(eligible & (c == i)),
                x,
                d,
                tie,
                b,
                np.array([row["target"], 0.0, floor]),
            )
    labels = 2 * b + c % 2
    n = count(labels, eligible, 8)
    slots = count(labels, d, 8)
    meta = dict(
        quota=k,
        eligible=int(eligible.sum()),
        flexible=len(menus),
        sparse=int(((n > 0) & ((slots == 0) | (slots == n))).sum()),
        present=int((n > 0).sum()),
        ties=sum(m.ties for m in menus.values()),
    )
    picks = {"B": choose(menus, d, True), "A": choose(menus, d, False)}
    if x[picks["B"], 0].sum() > x[picks["A"], 0].sum() + EPS:
        picks["A"] = picks["B"]
    if h is not None:
        picks["H"] = h
    records = {
        a: dict(**meta, **verify(a, y, d, eligible, c, b, x, menus))
        for a, y in picks.items()
    }
    return d, picks, records


def schedule(q, view, t, wait, service, prior, h=None, rule=None):
    args = view, t, wait, service
    age = q.planner.scores("D", *args)
    eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
    x = np.column_stack(
        (
            *scores(q.planner, q.q, *args),
            function_gain(q.planner, q.function, *args),
            prevention(q.planner, q.risk, *args),
        )
    )
    c = 2 * strata(view.persona[:, :3]) + prior
    b = bands(view.functions[0], view.functions[t])
    y = np.zeros_like(eligible)
    d = y.copy()
    base, extra = divmod(q.counts[t - 1], q.windows)
    logs = []
    for j, idx in enumerate(np.split(np.arange(len(y)), q.windows)):
        d[idx], picks, record = window(
            eligible[idx],
            q.ties[t, idx],
            base + int(j < extra),
            age[idx],
            x[idx],
            c[idx],
            b[idx],
            t,
            None if h is None else h[idx],
        )
        if rule:
            y[idx] = picks[rule]
        logs.append(record)
    return y, d, logs
