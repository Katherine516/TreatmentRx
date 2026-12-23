"""Compare a continuous bound with verified integer reassessment assignments."""

from __future__ import annotations

from itertools import combinations
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, linprog, milp

from e5c.policy import EPS

SCALE = 1e5
NODES = 16
GAP = 0.01


def _lp(values, lo, hi, target, drop=None):
    guard = np.array([target, 0.0, 0.0])
    use = [0, 1, 2]
    if drop == 0:
        guard[0] = 0.0
    elif drop is not None:
        use.remove(drop)
    with warnings.catch_warnings():
        # SciPy forwards threads to HiGHS. Keep each study worker single threaded.
        warnings.filterwarnings(
            "ignore",
            message="Unrecognized options detected: .*threads.*",
            category=OptimizeWarning,
        )
        return linprog(
            -SCALE * values[:, 0],
            A_ub=-SCALE * values[:, 1:].T[use],
            b_ub=-SCALE * (guard[use] - EPS),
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


def _integer(values, lo, hi, target):
    mat = np.vstack((np.ones(len(lo)), SCALE * values[:, 1:].T))
    rhs = np.r_[0.0, SCALE * (np.array([target, 0.0, 0.0]) - EPS)]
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


def _roundings(x):
    base = np.floor(x).astype(int)
    frac = np.flatnonzero(x != base)
    count = -int(base.sum())
    if len(frac) <= 8 and 0 <= count <= len(frac):
        for subset in combinations(frac, count):
            trial = base.copy()
            trial[list(subset)] += 1
            yield trial


def solve(effects, oldest, incumbent, tie, target, diagnose=False):
    """Aggregate exactly equal columns. Input and returned masks are cell-local."""
    n = len(oldest)
    k = int(oldest.sum())
    if (
        effects.shape != (n, 4)
        or not np.isfinite(effects).all()
        or not np.isfinite(target)
        or target < 0
    ):
        raise ValueError("Invalid forecasts or target")
    if k != incumbent.sum() or not 0 < k < n:
        raise ValueError("Expected a flexible, quota-matched cell")
    baseline = effects[oldest].sum(0)
    best = incumbent.copy()
    best_gain = effects[best].sum(0) - baseline
    original = float(best_gain[0])
    grid = not np.array_equal(oldest, incumbent)

    def valid(g):
        return g[0] > EPS and g[1] >= target - EPS and min(g[2:]) >= -EPS

    if grid and not valid(best_gain):
        raise ArithmeticError("Invalid grid incumbent")
    values, index, counts = np.unique(
        effects, axis=0, return_inverse=True, return_counts=True
    )
    initial = np.bincount(index[oldest], minlength=len(counts))
    lo = -initial
    hi = counts - initial
    order = np.lexsort((tie, index))
    rank = np.arange(n) - np.repeat(np.cumsum(counts) - counts, counts)

    def accept(x):
        nonlocal best, best_gain
        if x is None or not np.isfinite(x).all() or np.max(abs(x - np.rint(x))) > 1e-6:
            return False
        y = np.rint(x).astype(int)
        if y.sum() != 0 or (y < lo).any() or (y > hi).any():
            return False
        pick = np.zeros(n, bool)
        pick[order] = rank < (initial + y)[index[order]]
        gain = effects[pick].sum(axis=0) - baseline
        if int(pick.sum()) != k or not valid(gain):
            return False
        if gain[0] > best_gain[0] + EPS:
            best, best_gain = pick, gain
        return True

    lp = _lp(values, lo, hi, target)
    bound = -float(lp.fun) / SCALE if lp.success else None
    state = (
        ("positive" if bound > EPS else "no_gain")
        if lp.success
        else ("infeasible" if lp.status == 2 else "unknown")
    )
    if grid and (bound is None or bound < original - 1e-8):
        state = "unknown"
        bound = None
    record = dict(
        lp=state,
        bound=bound,
        grid=grid,
        grid_net=original,
        types=len(counts),
        mip="skipped",
        relax={},
    )
    if diagnose and state in ("infeasible", "no_gain"):
        for j, key in enumerate(("buffer", "function", "prevention")):
            relaxed = _lp(values, lo, hi, target, j)
            record["relax"][key] = (
                bool(-relaxed.fun / SCALE > EPS)
                if relaxed.success
                else (False if relaxed.status == 2 else None)
            )
    if state in ("positive", "unknown"):
        if lp.success and accept(lp.x):
            record["mip"] = "integral_lp"
        else:
            if lp.success:
                for trial in _roundings(lp.x):
                    accept(trial)
            result = _integer(values, lo, hi, target)
            accepted = accept(result.x)
            if result.status == 0:
                status = (
                    "within_gap"
                    if accepted
                    else (
                        "no_gain"
                        if result.fun is not None and -result.fun / SCALE <= EPS
                        else "unverified"
                    )
                )
            elif result.status == 2:
                status = "infeasible"
            else:
                status = (
                    "limited"
                    if result.status == 1 or "limit" in result.message.lower()
                    else "unknown"
                )
            record["mip"] = status
    if bound is not None and best_gain[0] > bound + 1e-8 and (grid or valid(best_gain)):
        raise ArithmeticError("Feasible integer exceeds LP bound")
    if valid(best_gain):
        outcome = "feasible"
    elif state in ("infeasible", "no_gain"):
        outcome = "lp_blocked"
    elif record["mip"] in ("infeasible", "no_gain"):
        outcome = "integer_blocked"
    else:
        outcome = "unresolved"
    record.update(
        outcome=outcome,
        improved=bool(best_gain[0] > original + EPS),
        gain=float(best_gain[0]),
        residual=None if bound is None else max(0.0, bound - float(best_gain[0])),
    )
    return best, record
