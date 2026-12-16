"""Compare a continuous bound with verified integer reassessment assignments."""

from __future__ import annotations

from itertools import combinations
from math import comb
from e5f.solver import _roundings, SCALE, NODES, GAP
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, linprog, milp

from e5c.policy import EPS


def _lp(values, lo, hi, guard):
    with warnings.catch_warnings():
        # SciPy forwards threads to HiGHS. Keep each study worker single threaded.
        warnings.filterwarnings(
            "ignore",
            message="Unrecognized options detected: .*threads.*",
            category=OptimizeWarning,
        )
        return linprog(
            -SCALE * values[:, 0],
            A_ub=-SCALE * values[:, 1:].T,
            b_ub=-SCALE * (guard - EPS),
            A_eq=np.ones((1, len(lo))),
            b_eq=[0.0],
            bounds=np.column_stack((lo, hi)),
            method="highs-ds",
            options=dict(
                threads=1,
                primal_feasibility_tolerance=1e-9,
                dual_feasibility_tolerance=1e-9,
            ),
        )


def _integer(values, lo, hi, guard):
    mat = np.vstack((np.ones(len(lo)), SCALE * values[:, 1:].T))
    rhs = np.r_[0.0, SCALE * (guard - EPS)]
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="Unrecognized options detected: .*threads.*",
            category=RuntimeWarning,
        )
        return milp(
            -SCALE * values[:, 0],
            integrality=1,
            bounds=Bounds(lo, hi),
            constraints=LinearConstraint(mat, rhs, [0.0, np.inf, np.inf, np.inf]),
            options=dict(threads=1, node_limit=NODES, mip_rel_gap=GAP),
        )


def solve(effects, oldest, tie, progression, prevention, candidates=()):
    """Return None on failure. Never count a fallback as jointly feasible."""
    n = len(oldest)
    k = int(oldest.sum())
    guard = np.array([progression, 0.0, prevention])
    if (
        not 0 < k < n
        or effects.shape != (n, 4)
        or not np.isfinite(effects).all()
        or not np.isfinite(guard).all()
        or min(guard) < 0
    ):
        raise ValueError("Invalid cell or forecasts")
    baseline = effects[oldest].sum(0)
    values, index, counts = np.unique(
        effects, axis=0, return_inverse=True, return_counts=True
    )
    initial = np.bincount(index[oldest], minlength=len(counts))
    lo, hi = -initial, counts - initial
    order = np.lexsort((tie, index))
    rank = np.arange(n) - np.repeat(np.cumsum(counts) - counts, counts)
    best = None
    net = 0.0

    def consider(pick):
        nonlocal best, net
        if pick is None or pick.sum() != k:
            return False
        g = effects[pick].sum(0) - baseline
        if g[0] <= EPS or (g[1:] < guard - EPS).any():
            return False
        if g[0] > net + EPS:
            best = pick.copy()
            net = float(g[0])
        return True

    for witness in candidates:
        consider(witness)

    def accept(x):
        if x is None or not np.isfinite(x).all() or np.max(abs(x - np.rint(x))) > 1e-6:
            return False
        y = np.rint(x).astype(int)
        if y.sum() != 0 or (y < lo).any() or (y > hi).any():
            return False
        pick = np.zeros(n, bool)
        pick[order] = rank < (initial + y)[index[order]]
        return consider(pick)

    lp = _lp(values, lo, hi, guard)
    bound = -float(lp.fun) / SCALE if lp.success else None
    state = (
        ("positive" if bound > EPS else "no_gain")
        if lp.success
        else ("infeasible" if lp.status == 2 else "unknown")
    )
    mip = "skipped"
    if state in ("positive", "unknown"):
        if lp.success and accept(lp.x):
            mip = "integral_lp"
        else:
            if lp.success:
                for trial in _roundings(lp.x):
                    accept(trial)
            res = _integer(values, lo, hi, guard)
            ok = accept(res.x)
            if res.status == 0:
                mip = (
                    "within_gap"
                    if ok
                    else (
                        "no_gain"
                        if res.fun is not None and -res.fun / SCALE <= EPS
                        else "unverified"
                    )
                )
            elif res.status == 2:
                mip = "infeasible"
            else:
                mip = (
                    "limited"
                    if res.status == 1 or "limit" in res.message.lower()
                    else "unknown"
                )
    exact = 0
    if (
        best is None
        and state in ("positive", "unknown")
        and mip not in ("infeasible", "no_gain")
        and comb(n, k) <= 5000
    ):
        for ids in combinations(range(n), k):
            a = np.zeros(n, bool)
            a[list(ids)] = True
            consider(a)
            exact += 1
    if best is not None:
        if state in ("infeasible", "no_gain") or (
            bound is not None and net > bound + 1e-8
        ):
            state, bound = "unknown", None
        outcome = "feasible"
    elif state in ("infeasible", "no_gain"):
        outcome = "lp_blocked"
    elif mip in ("infeasible", "no_gain") or exact:
        outcome = "integer_blocked"
    else:
        outcome = "unresolved"
    return best, dict(
        progression=progression,
        prevention=prevention,
        lp=state,
        bound=bound,
        mip=mip,
        enumerated=exact,
        outcome=outcome,
        gain=net,
    )
