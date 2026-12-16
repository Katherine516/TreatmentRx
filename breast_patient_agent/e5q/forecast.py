"""Evaluate terminal priority changes against oldest first on each incoming queue.

Only the evaluator sees hidden states. At month 18 the last transition to B24
can be integrated exactly with no approximation for subsequent scheduling.
"""

from functools import lru_cache
import numpy as np
import pandas as pd
from e5.patient import Population
from e5b.queue import allocate
from e5k.experiment import redraw, SCENARIOS
from e5o_analysis.calibration import marginal, PART
from followup.cohort import tables
from .replay import QUOTAS, require


@lru_cache(maxsize=1)
def kernel():
    return np.diff(tables()[-1], axis=-1, prepend=0) @ PART


def terminal(raw, seed, svc, rep, vector):
    tie = redraw(Population(seed + 1, 10000), seed, rep).tie[3]
    n = 10 if svc == "rolling" else 1
    quota = QUOTAS[vector][2]
    truth = kernel()
    for p in ("DDD", "DCW", "CW"):

        def get(k):
            return raw[p + "_" + k][2]

        age = get("age") + 0.5 * get("missing")
        old, _ = allocate("D", get("eligible"), tie, quota, n, age)
        chosen = get("request")
        if p == "DDD":
            require(np.array_equal(chosen, old), "Oldest queue mismatch")
            continue
        idx = np.flatnonzero(old != chosen)
        state = raw[p + "_states"][3, idx].astype(int)
        f = state % 4
        fell = f < raw[p + "_states"][2, idx] % 4
        trait = raw["trait"][idx]
        require((state < 8).all(), "Advanced in queue")
        effect = marginal(
            SCENARIOS[svc],
            get("report")[idx].astype(int),
            fell,
            state // 4,
            truth[trait, state],
            truth[trait, 8 + f, 0],
        ).sum(axis=1)
        signed = np.zeros(len(old))
        signed[idx] = effect * np.where(chosen[idx], 1.0, -1.0)
        for j, (m, g) in enumerate(
            zip((chosen & ~old).reshape(n, -1).sum(1), signed.reshape(n, -1).sum(1))
        ):
            yield dict(
                policy=p, rep=rep, vector=vector, month=18, window=j, moved=m, exact=g
            )


def compare(df, archive):
    keys = [
        "source",
        "block",
        "service",
        "vector",
        "rep",
        "month",
        "policy",
        "window",
        "moved",
    ]
    old = archive[(archive.month == 18) & archive.vector.isin(df.vector.unique())]
    z = df.merge(old, on=keys, validate="one_to_one")
    require(len(old) == len(df) == len(z), "Terminal assignment mismatch")
    z = z[(z.block >= 2) & (z.moved > 0)].copy()
    groups = ["service", "policy", "vector"]
    summary = []
    for name in ("corrected", "rep1", "rep2", "matched", "local"):
        f = z["cw_" + name]
        z["forecast"] = f
        z["absolute_error"] = (f - z.exact).abs()
        z["wrong_sign"] = (f > 0) != (z.exact > 0)
        z["unfavorable"] = z.exact <= 0
        summary.append(
            z.groupby(groups)
            .agg(
                windows=("exact", "size"),
                moved=("moved", "sum"),
                forecast=("forecast", "sum"),
                exact=("exact", "sum"),
                mae=("absolute_error", "mean"),
                wrong_sign=("wrong_sign", "sum"),
                unfavorable=("unfavorable", "sum"),
            )
            .reset_index()
            .assign(score=name)
        )
    return pd.concat(summary, ignore_index=True)
