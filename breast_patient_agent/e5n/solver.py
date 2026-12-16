"""Common bounded search across the three nested E5n protection settings."""

import warnings
from time import perf_counter
from types import SimpleNamespace

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

from e5c.policy import EPS
from e5e.policy import allocate
from e5m import policy

SCALE = 1e5


def solve(rule, visit, d, eligible, tie, x, c, b, menus, incumbent):
    if rule not in ("H", "A", "B"):
        raise ValueError("Unknown protections")
    start = perf_counter()
    y = incumbent

    def check(z):
        return policy.verify(rule, z, d, eligible, c, b, x, menus)

    info = check(y)
    diag = dict(
        upper=0.0,
        status="fixed",
        retry=0,
        rejected=0,
        limited=0,
        nodes=0,
        solver_gain=0.0,
        lp_retry=0,
        loose_bound=0,
    )

    def finish():
        if info["net"] > diag["upper"] + 1e-7:
            raise ArithmeticError("Verified gain above relaxation")
        return y, dict(**info, **diag, seconds=perf_counter() - start)

    idx = np.flatnonzero(eligible & np.isin(c, list(menus)))
    if not len(idx):
        return finish()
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
    for a in range(8 if rule != "H" else 0):
        add(sign * ((2 * band + cell % 2) == a), 0, 0)
    for a in range(4 if rule == "B" else 0):
        add(values[:, 1] * (band == a), -1e-5, np.inf)
    bounds = Bounds(np.zeros(width), np.r_[n, np.ones(len(cells))])
    objective = np.r_[-values[:, 0], np.zeros(len(cells))]

    def search(integer, nodes=16, numerical=False):
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message="Unrecognized options detected: .*threads.*",
                category=RuntimeWarning,
            )
            options = dict(threads=1, node_limit=nodes, mip_rel_gap=0.01)
            if numerical:
                options.update(
                    presolve=False,
                    primal_feasibility_tolerance=1e-9,
                    dual_feasibility_tolerance=1e-9,
                )
            return milp(
                objective,
                integrality=int(integer),
                bounds=bounds,
                constraints=LinearConstraint(csc_matrix(matrix), lo, hi),
                options=options,
            )

    lp = search(False)

    def consistent(lp):
        return (
            lp.success
            and np.isfinite(lp.x).all()
            and -lp.fun / SCALE >= info["net"] - 1e-7
        )

    if not consistent(lp):
        # Zero switches are feasible by construction. Never treat a
        # contradictory LP status as evidence against the protection.
        diag["lp_retry"] = 1
        lp = search(False, numerical=True)
    if not consistent(lp):
        # Dropping the constraints gives an explicitly loose valid bound.
        diag.update(
            upper=float(np.maximum(values[:, 0], 0) @ n / SCALE),
            loose_bound=1,
            status="unresolved",
        )
        return finish()
    diag["upper"] = max(0.0, float(-lp.fun / SCALE))
    if diag["upper"] <= info["net"] + EPS:
        diag["status"] = "bound"
        return finish()
    # Use slightly interior numerical thresholds for integer search.
    for j in range(len(cells)):
        matrix[6 * j + 2][len(n) + j] = -1e-3
    for i, v in enumerate(lo):
        if v == -1e-5:
            lo[i] = 0.0
    # Keep the full relaxation as the upper bound. Search the switches
    # it uses, with D always allowed. Widen the counts on retry.
    support = np.ceil(np.maximum(0.0, lp.x[: len(n)] - 1e-8))
    budget = 32 if visit == 2 else 16
    for attempt in range(2):
        cap = np.minimum(n, support) if not attempt else n * (support > 0)
        bounds = Bounds(np.zeros(width), np.r_[cap, np.ones(len(cells))])
        res = search(True, budget * (1 + attempt))
        diag.update(retry=attempt, status="unresolved", limited=int(res.status == 1))
        diag["nodes"] += int(getattr(res, "mip_node_count", 0) or 0)
        if (
            res.x is not None
            and np.isfinite(res.x).all()
            and np.max(abs(res.x - np.rint(res.x))) <= 1e-6
        ):
            switches = np.rint(res.x[: len(n)]).astype(int)
            if (switches >= 0).all() and (switches <= n).all():
                order = np.lexsort((np.where(d[idx], -tie[idx], tie[idx]), group))
                rank = np.arange(len(idx)) - np.repeat(np.cumsum(n) - n, n)
                z = d.copy()
                z[idx[order[rank < switches[group[order]]]]] ^= True
                try:
                    result = check(z)
                except ValueError:
                    diag["rejected"] += 1
                else:
                    diag["solver_gain"] = result["net"]
                    if result["net"] > info["net"] + EPS:
                        y, info = z, result
                        diag["status"] = "improved"
                        break
                    if res.success and attempt:
                        diag["status"] = "incumbent"
                        break
    return finish()


def window(eligible, tie, k, age, x, c, b, t, h=None, rule=None):
    d, picks, stats = policy.window(eligible, tie, k, age, x, c, b, t, h)
    _, grid = allocate("T", eligible, tie, k, age, x, c)
    menus = {}
    for r in grid["cells"]:
        if 0 < r["quota"] < r["eligible"]:
            cell = r["cell"]
            menus[cell] = SimpleNamespace(
                pool=np.flatnonzero(eligible & (c == cell)),
                target=np.array(
                    [r["target"], 0.0, max(0.0, r["prevention"]) if t == 2 else 0.0]
                ),
            )
    if h is not None:
        picks["H"] = h
    if rule is not None and rule not in ("NB", "NA"):
        raise ValueError(rule)
    tighter = None
    logs = {}
    for a in ("B", "A", "H"):
        n = "N" + a
        start = picks[a]
        inherited = tighter is not None and logs[tighter]["net"] > stats[a]["net"] + EPS
        if inherited:
            start = picks[tighter]
        picks[n], record = solve(a, t, d, eligible, tie, x, c, b, menus, start)
        logs[n] = dict(
            **record,
            quota=k,
            eligible=int(eligible.sum()),
            flexible=len(menus),
            original=stats[a]["net"],
            h=stats["H"]["net"] if h is not None else None,
            inherited=bool(inherited),
            old_moved=stats[a]["moved"],
        )
        tighter = n
        if n == rule:
            break
    return d, picks, logs, stats
