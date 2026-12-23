"""Rolling terminal diagnostic, varying objective training only."""

from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import time
import numpy as np
import pandas as pd
from e5.patient import simulate
from e5k.experiment import SCENARIOS, redraw
from e5l.experiment import prepare_case
from e5o.policy import features, schedule
from e5b.forecast import scores
from e5o_analysis.calibration import simulator
from e5p.policy import SHARED, QUOTAS, fit
from .analysis import load, RAW, DEST, require, label, sha, atomic, read, SUB

PLAN = SUB / "docs/STUDY_E5Q_REFIT_PLAN_20261215.md"
CACHE = RAW / "terminal_refits"


class Fixed:
    def __init__(self, request):
        self.request = request

    def scores(self, arm, view, t, wait, svc):
        if t == 3:
            self.view = view
            self.wait = wait.copy()
        return self.request[t - 1].astype(float)


def relaxed(exact, old, eligible, cells):
    total = 0.0
    for c in np.unique(cells[old]):
        k = int((old & (cells == c)).sum())
        total += np.sort(exact[eligible & (cells == c)])[-k:].sum()
    return total - exact[old].sum()


def worker(task):
    source, i, svc = task
    name = label(*task)
    path = RAW / (name + "-equal-0.json")
    until = time.monotonic() + 10800
    while not path.exists():
        require(time.monotonic() < until, "Run replay first")
        time.sleep(10)
    identity = dict(script=sha(Path(__file__)), plan=sha(PLAN), input=sha(path))
    dest = CACHE / (name + ".json")
    if dest.exists() and read(dest)["identity"] == identity:
        return read(dest)["rows"]
    raw = load(task, 0, "equal")
    seed, pop, params, _ = prepare_case(source, i)
    pop = redraw(pop, seed, 0)
    service = SCENARIOS[svc]
    requests = raw["CW_request"]
    queue = Fixed(requests)
    trace = simulate(pop, queue, "G", service, QUOTAS["equal"])
    require(np.array_equal(trace.states, raw["CW_states"]), "Reconstructed state")
    args = queue.view, 3, queue.wait, service
    data = features(params, requests[:2].any(0), *args)
    eligible, age, cells, _, _, orig = data
    target = requests[2]
    from e5b.queue import allocate

    oldest, _ = allocate("D", eligible, pop.tie[3], 1666, 10, age)
    chosen = [target]
    info = [None]
    forecasts = [orig]
    for s in SHARED:
        alt = scores(*fit(s), *args)[0]
        d, y, details = schedule((*data[:-1], alt), pop.tie[3], 3, 1666, 10, ("CW",))
        require(np.array_equal(d, oldest), "Inconsistent oldest")
        forecasts.append(alt)
        chosen.append(y["CW"])
        info.append(details)
    # Read hidden truth only once all choices are frozen.
    pool = np.flatnonzero(eligible)
    exact, realized, _, _ = simulator(
        pop, queue.view, service, pool, trace.states[3, pool]
    )
    truth = np.zeros(len(eligible))
    obs = truth.copy()
    truth[pool] = exact.sum(axis=1)
    obs[pool] = realized.sum(axis=1)
    rows = []
    for w, sl in enumerate(np.split(np.arange(len(eligible)), 10)):
        o = oldest[sl]
        start = target[sl]
        upper = relaxed(truth[sl], o, eligible[sl], cells[sl])
        for j, seed in enumerate((191212000, *SHARED)):
            y = chosen[j][sl]
            diff = y.astype(int) - o
            gain = float(diff @ truth[sl])
            pred = float(diff @ forecasts[j][sl])
            require(gain <= upper + 1e-8, "Simulator bound")
            if j:
                check = info[j][w]
                require(
                    abs(pred - check["net"]) < 1e-8
                    and check["margin_moves"] == 0
                    and check["negative_bands"] == 0,
                    "Forecast or margin",
                )
            rows.append(
                dict(
                    source=source,
                    block=i,
                    window=w,
                    seed=seed,
                    quota=int(y.sum()),
                    moved=int((y & ~o).sum()),
                    retained=int((start & y).sum()),
                    shared_additions=int((start & y & ~o).sum()),
                    forecast=pred,
                    fixed_score=float((start.astype(int) - o) @ forecasts[j][sl]),
                    exact=gain,
                    realized=float(diff @ obs[sl]),
                    relaxed=float(upper),
                    solver_upper=float(check["upper"]) if j else None,
                )
            )
    atomic(dest, dict(identity=identity, rows=rows))
    print("refitted", name, flush=True)
    return rows


def main():
    CACHE.mkdir(exist_ok=True)
    tasks = [(s, i, "rolling") for i in (*range(2, 20), 0, 1) for s in ("e5i", "e5j")]
    with ProcessPoolExecutor(max_workers=2) as pool:
        df = pd.DataFrame([r for rows in pool.map(worker, tasks) for r in rows])
    old = pd.read_csv(SUB / "docs/e5p_replay/windows.csv")
    old = old[
        (old.policy == "CW")
        & (old.service == "rolling")
        & (old.rep == 0)
        & (old.vector == "equal")
        & (old.month == 18)
    ]
    keys = ["source", "block", "window"]
    require(len(old) == 400 and len(df) == 1200, "Window coverage")
    ref = df[df.seed == 191212000].merge(old, on=keys, validate="one_to_one")
    np.testing.assert_allclose(ref.forecast, ref.cw_corrected, atol=1e-10)
    np.testing.assert_array_equal(ref.moved_x, ref.moved_y)
    df = df.merge(
        old[keys + ["upper", "cw_rep1", "cw_rep2"]], on=keys, validate="many_to_one"
    )
    for s, k in zip(SHARED, ("cw_rep1", "cw_rep2")):
        d = df[df.seed == s]
        np.testing.assert_allclose(d.fixed_score, d[k], atol=1e-10)
    df["solver_upper"] = df.solver_upper.fillna(df.upper)
    df["best_feasible"] = df.groupby(keys).exact.transform("max").clip(lower=0)
    df.drop(columns=["upper", "cw_rep1", "cw_rep2"]).to_csv(
        DEST / "terminal_refits.csv", index=False, float_format="%.12g"
    )


if __name__ == "__main__":
    main()
