"""Observable-only E5o scheduling. No evaluator objects cross this interface."""

from functools import lru_cache
from types import SimpleNamespace
from time import perf_counter

import numpy as np
from e4.simulation import simulate as train
from e5.patient import Population
from e5.policy import Planner
from e5b.forecast import scores, backward, continuation, transitions
from e5c.policy import function_gain, EPS
from e5d.policy import strata
from e5e.forecast import prevention
from e5e.policy import allocate
from e5k.experiment import SCENARIOS
from e5m import policy
from e5n.solver import solve
from .wide import wider

FIT_SEED = 191212000
ARMS = ("OR", "OW", "CR", "CW")


@lru_cache(None)
def corrected():
    logs = train(Population(FIT_SEED, 40000), "S3").view
    model = Planner(logs)
    kernel = transitions(logs, model.model)
    return model, backward(kernel, continuation(logs, 0.5), SCENARIOS["base"]), kernel


def features(params, prior, view, t, wait, svc):
    p, q, f, r = params
    args = view, t, wait, svc
    age = p.scores("D", *args)
    e = (view.ages[t] > 0) & (view.reports[t] < 2)
    cells = 2 * strata(view.persona[:, :3]) + prior
    bands = policy.bands(view.functions[0], view.functions[t])
    x = np.column_stack(
        (*scores(p, q, *args), function_gain(p, f, *args), prevention(p, r, *args))
    )
    alt = scores(*corrected()[:2], *args)[0]
    return e, age, cells, bands, x, alt


def window(e, tie, k, age, c, b, x, alt, t, arms):
    d, picks, _ = policy.window(e, tie, k, age, x, c, b, t)
    _, audit = allocate("T", e, tie, k, age, x, c)
    menus = {}
    for row in audit["cells"]:
        if 0 < row["quota"] < row["eligible"]:
            i = row["cell"]
            menus[i] = SimpleNamespace(
                pool=np.flatnonzero(e & (c == i)),
                target=np.array(
                    [row["target"], 0.0, max(0.0, row["prevention"]) if t == 2 else 0.0]
                ),
            )
    out = {}
    for model in sorted({a[0] for a in arms}):
        z = x.copy()
        start = picks["B"]
        if model == "C":
            z[:, 0] = alt
            # Rebuild the ranking using the new objective and the original floors.
            choices = {
                i: policy.Menu(i, m.pool, z, d, tie, b, m.target)
                for i, m in menus.items()
            }
            start = policy.choose(choices, d, True)
            try:
                prior = policy.verify("B", picks["B"], d, e, c, b, z, menus)
            except ValueError:
                prior = None
            if (
                prior
                and prior["net"]
                > policy.verify("B", start, d, e, c, b, z, menus)["net"] + EPS
            ):
                start = picks["B"]
        args = d, e, tie, z, c, b, menus
        y, info = solve("B", t, *args, start)
        for method in ("R", "W"):
            arm = model + method
            if arm not in arms:
                continue
            pick = y
            extra = dict(status="off", seconds=0.0, nodes=0)
            if method == "W" and info["upper"] > info["net"] + EPS:
                before = perf_counter()
                pick, extra = wider(*args, y, info["net"])
                extra["seconds"] = perf_counter() - before
            checked = policy.verify("B", pick, d, e, c, b, z, menus)
            if not info["net"] - EPS <= checked["net"] <= info["upper"] + 1e-7:
                raise ArithmeticError("outside verified bounds")
            out[arm] = (
                pick,
                dict(
                    **checked,
                    quota=int(k),
                    restricted=info["net"],
                    upper=info["upper"],
                    original=float(x[pick, 0].sum() - x[d, 0].sum()),
                    rstatus=info["status"],
                    retry=info["retry"],
                    rejected=info["rejected"],
                    loose=info["loose_bound"],
                    lp_retry=info["lp_retry"],
                    seconds=info["seconds"],
                    wide=extra["status"],
                    wide_seconds=extra["seconds"],
                    wide_nodes=extra["nodes"],
                ),
            )
    return d, out


def schedule(features, ties, t, quota, nwin, arms):
    e, age, c, b, x, alt = features
    d = np.zeros_like(e)
    choices = {a: d.copy() for a in arms}
    records = []
    n, r = divmod(quota, nwin)
    for j, i in enumerate(np.split(np.arange(len(e)), nwin)):
        d[i], results = window(
            e[i], ties[i], n + int(j < r), age[i], c[i], b[i], x[i], alt[i], t, arms
        )
        for a, (y, detail) in results.items():
            choices[a][i] = y
            records.append(dict(month=6 * t, window=j, arm=a, **detail))
    return d, choices, records
