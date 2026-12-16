"""All-group B proposal using the E5m witness formulation. E5n supplies the LP bound."""

import warnings
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix
from e5m import policy
from e5c.policy import EPS

SCALE = 1e5


def wider(d, eligible, tie, x, c, b, menus, incumbent, value):
    idx = np.flatnonzero(eligible & np.isin(c, list(menus)))
    if not len(idx):
        return incumbent, dict(status="fixed", nodes=0)
    rows, group, n = np.unique(
        np.column_stack([c[idx], b[idx], d[idx], x[idx]]),
        axis=0,
        return_inverse=True,
        return_counts=True,
    )
    cell, band, initial = rows[:, :3].astype(int).T
    sign = 1 - 2 * initial
    values = rows[:, 3:] * sign[:, None] * SCALE
    cells = list(menus)
    width = len(n) + len(cells)
    matrix = []
    lo = []
    hi = []

    def add(coeff, lower, upper, j=None, a=0.0):
        r = np.zeros(width)
        r[: len(n)] = coeff
        if j is not None:
            r[len(n) + j] = a
        matrix.append(r)
        lo.append(lower)
        hi.append(upper)

    for j, i in enumerate(cells):
        m = cell == i
        add(sign * m, 0, 0)
        add(m, -np.inf, 0, j, -2 * int(d[menus[i].pool].sum()))
        for h, floor in enumerate([0.0, *menus[i].target]):
            add(values[:, h] * m, -1e-5, np.inf, j, -SCALE * floor)
    for a in range(8):
        add(sign * ((2 * band + cell % 2) == a), 0, 0)
    for a in range(4):
        add(values[:, 1] * (band == a), -1e-5, np.inf)
    bounds = Bounds(np.zeros(width), np.r_[n, np.ones(len(cells))])
    objective = np.r_[-values[:, 0], np.zeros(len(cells))]

    # Use slightly interior numerical thresholds for integer search.
    for j in range(len(cells)):
        matrix[6 * j + 2][len(n) + j] = -1e-3
    for i, v in enumerate(lo):
        if v == -1e-5:
            lo[i] = 0.0

    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="Unrecognized options detected: .*threads.*",
            category=RuntimeWarning,
        )
        res = milp(
            objective,
            integrality=1,
            bounds=bounds,
            constraints=LinearConstraint(csc_matrix(matrix), lo, hi),
            options=dict(threads=1, node_limit=8, mip_rel_gap=0.01),
        )
    out = dict(
        status=f"no_witness_{res.status}",
        nodes=int(getattr(res, "mip_node_count", 0) or 0),
    )
    if (
        res.x is None
        or not np.isfinite(res.x).all()
        or np.max(abs(res.x - np.rint(res.x))) > 1e-6
    ):
        return incumbent, out
    switches = np.rint(res.x[: len(n)]).astype(int)
    if (switches < 0).any() or (switches > n).any():
        return incumbent, out
    order = np.lexsort((np.where(d[idx], -tie[idx], tie[idx]), group))
    rank = np.arange(len(idx)) - np.repeat(np.cumsum(n) - n, n)
    y = d.copy()
    y[idx[order[rank < switches[group[order]]]]] ^= True

    try:
        info = policy.verify("B", y, d, eligible, c, b, x, menus)
    except ValueError:
        out["status"] = "rejected"
        return incumbent, out
    better = info["net"] > value + EPS
    out["status"] = ("improved_" if better else "retained_") + str(res.status)
    return (y if better else incumbent), out
