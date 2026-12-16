"""Exploratory grouped LP and bounded integer witnesses on four archived cohorts."""

import argparse
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

from e5e.policy import allocate
from e5k.run import read, label
from e5m import policy, experiment
from e5m.feasibility import write, LOCK
from selection_timing.snapshots import sha, atomic

SCALE = 1e5
ORIGINAL = policy.window


def solve(d, eligible, tie, x, c, b, menus):
    # One variable counts switches in a homogeneous group (separate additions
    # and removals). A binary flag per cell enables the conditional floors.
    idx = np.flatnonzero(eligible & np.isin(c, list(menus)))
    if not len(idx):
        return dict(upper=0.0, integer=0.0, status="fixed", moved=0)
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

    def search(integer):
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message="Unrecognized options detected: .*threads.*",
                category=RuntimeWarning,
            )
            return milp(
                objective,
                integrality=int(integer),
                bounds=bounds,
                constraints=LinearConstraint(csc_matrix(matrix), lo, hi),
                options=dict(threads=1, node_limit=8, mip_rel_gap=0.01),
            )

    lp = search(False)
    if not lp.success:
        raise ValueError(lp.message)
    # Use slightly interior numerical thresholds for integer search.
    for j in range(len(cells)):
        matrix[6 * j + 2][len(n) + j] = -1e-3
    for i, v in enumerate(lo):
        if v == -1e-5:
            lo[i] = 0.0
    res = search(True)
    out = dict(
        upper=float(-lp.fun / SCALE),
        integer=0.0,
        status=f"no_witness_{res.status}",
        moved=0,
    )
    if res.x is None or np.max(abs(res.x - np.rint(res.x))) > 1e-6:
        return out
    switches = np.rint(res.x[: len(n)]).astype(int)
    if (switches < 0).any() or (switches > n).any():
        return out
    order = np.lexsort((np.where(d[idx], -tie[idx], tie[idx]), group))
    rank = np.arange(len(idx)) - np.repeat(np.cumsum(n) - n, n)
    y = d.copy()
    y[idx[order[rank < switches[group[order]]]]] ^= True
    try:
        info = policy.verify("B", y, d, eligible, c, b, x, menus)
    except ValueError:
        out["status"] = "rejected"
        return out
    if info["net"] > out["upper"] + 1e-7:
        raise ArithmeticError("Integer above bound")
    if info["moved"]:
        out.update(
            integer=info["net"], moved=info["moved"], status=f"verified_{res.status}"
        )
    return out


def task(args):
    root, s, i, svc = args
    name = label(s, i, svc) + ".json"
    path = root / "blocks" / name
    if sha(path) != read(root / "completed.json")["records"][name]:
        raise ValueError(name)
    rows = []

    def test(eligible, tie, k, age, x, c, b, t, h=None):
        d, picks, logs = ORIGINAL(eligible, tie, k, age, x, c, b, t, h)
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
        out = solve(d, eligible, tie, x, c, b, menus)
        if out["upper"] + 1e-7 < logs["B"]["net"]:
            raise ArithmeticError("B above bound")
        rows.append(
            dict(
                source=s,
                block=i,
                service=svc,
                month=6 * t,
                window=len(rows) % (10 if svc == "rolling" else 1),
                original=logs["B"]["net"],
                h=logs["H"]["net"],
                **out,
            )
        )
        return d, picks, logs

    with patch.object(policy, "window", test), patch.object(experiment, "PROBES", 1):
        experiment.probe(read(path), s, i, svc)
    return rows


def run(root, out):
    work = [
        (root, s, i, svc)
        for i in range(2)
        for s in ("e5i", "e5j")
        for svc in ("base", "rolling")
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=2) as pool:
        for i, x in enumerate(pool.map(task, work)):
            rows.extend(x)
            print(i + 1, flush=True)
    out.mkdir(parents=True, exist_ok=False)
    write(out / "bounds.csv", rows)
    atomic(
        out / "audit.json",
        dict(
            status="exploratory",
            code=sha(Path(__file__)),
            data=sha(out / "bounds.csv"),
            lock=sha(LOCK / "decision.json"),
            archive=sha(root / "completed.json"),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.root, a.out)
