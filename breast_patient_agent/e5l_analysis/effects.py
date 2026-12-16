"""Cohort-first estimation. Recovery is an evaluator-only baseline variable."""

from __future__ import annotations

from functools import lru_cache
from itertools import permutations

import numpy as np
from e5k.experiment import TEST
from scipy.stats import t

from .audit import GROUPS, VISITS

POPULATIONS = ("all", "slow", "other", "gap")
OUTCOMES = ("advanced", "persistent", "any_request", "request", "value")
DIRECTION = ("advanced", "persistent", "any_request", "request")
AGE = ("age_sum", "local_age_sum")


@lru_cache(None)
def critical(n):
    return float(t.ppf(0.975, n - 1))


def estimate(matrix):
    """Paired futures form the columns, independent cohorts form the rows."""
    y = np.asarray(matrix, dtype=float)
    if y.ndim != 2 or min(y.shape) < 2 or not np.isfinite(y).all():
        raise ValueError("Invalid replicate matrix")
    x = y.mean(axis=1)
    avg = float(x.mean())
    se = float(x.std(ddof=1) / np.sqrt(len(x)))
    width = se * critical(len(x))
    w = float(y.var(axis=1, ddof=1).mean())
    return dict(
        n=len(x),
        estimate=avg,
        lower=avg - width,
        upper=avg + width,
        se=se,
        within_sd=w**0.5,
        between_sd=max(0.0, float(x.var(ddof=1)) - w / y.shape[1]) ** 0.5,
        positive=int((x > 1e-12).sum()),
        negative=int((x < -1e-12).sum()),
    )


def switches(start):
    return [start[:i] + "D" + start[i + 1 :] for i in range(3)]


def shapley(values, policy):
    """Average marginal insertion of each scheduled rule in the six orderings."""
    out = np.zeros((3, *np.shape(values["DDD"])))
    for order in permutations(range(3)):
        before = "DDD"
        for i in order:
            after = before[:i] + policy[i] + before[i + 1 :]
            out[i] += (values[after] - values[before]) / 6
            before = after
    if not np.allclose(
        out.sum(axis=0), values[policy] - values["DDD"], atol=1e-12, rtol=0
    ):
        raise ValueError("Decomposition does not reconcile")
    return out


class Cases:
    def __init__(self, blocks, arms):
        self.blocks = blocks
        self.arms = arms
        self.end = {}
        self.visit = {}
        self.marginal = {}
        slow = np.array([r["slow"] for r in blocks])[:, None, None, None]
        for a in arms:
            rows = [[d["arms"][a] for d in b["draws"]] for b in blocks]
            first = rows[0][0]

            def extract(part):
                names = list(part(first))
                arr = np.array(
                    [[[*part(item).values()] for item in row] for row in rows]
                )
                return {k: arr[:, :, i] for i, k in enumerate(names)}

            summary = extract(lambda x: x["summary"])
            self.marginal[a] = {
                g: extract(lambda x: x["groups"][g]) for g in first["groups"]
            }
            summary["request"] = np.full_like(summary["value"], 0.5)
            self.end[a, "all"] = summary
            for g, key in GROUPS.items():
                self.end[a, g] = self.marginal[a][key]
            self.end[a, "gap"] = {
                k: self.end[a, "slow"][k] - self.end[a, "other"][k] for k in OUTCOMES
            }
            keys = list(first["visits"]["6"]["slow"])

            def cube(g):
                return np.array(
                    [
                        [
                            [list(item["visits"][m][g].values()) for m in VISITS]
                            for item in row
                        ]
                        for row in rows
                    ],
                    float,
                )

            s, o = cube("slow"), cube("other")
            for g, arr in (
                ("slow", s / slow),
                ("other", o / (TEST - slow)),
                ("all", (s + o) / TEST),
            ):
                z = {k: arr[:, :, :, j] for j, k in enumerate(keys)}
                z.update(
                    request_per_eligible=z["request"] / z["eligible"],
                    completion_per_request=z["complete"] / z["request"],
                    mean_age=z["age_sum"] / z["request"],
                    mean_local_age=z["local_age_sum"] / z["local"],
                    scheduling=z["request"] - z["local"],
                    first_scheduling=z["first"] - z["local_first"],
                )
                if not np.allclose(
                    z["first"].sum(axis=2),
                    self.end[a, g]["any_request"],
                    rtol=0,
                    atol=1e-12,
                ):
                    raise ValueError("First requests do not reconcile")
                self.visit[a, g] = z
            self.visit[a, "gap"] = {
                k: self.visit[a, "slow"][k] - self.visit[a, "other"][k] for k in z
            }

    def differences(self, a, b, g):
        return {k: v - self.end[b, g][k] for k, v in self.end[a, g].items()}

    def flow_difference(self, a, b, g):
        x, y = self.visit[a, g], self.visit[b, g]
        result = {k: x[k] - y[k] for k in x if k not in AGE}
        result["incoming"] = x["local"] - y["local"]
        result["first_incoming"] = x["local_first"] - y["local_first"]
        if g != "gap":
            eligibility = (
                result["eligible"]
                * (x["request_per_eligible"] + y["request_per_eligible"])
                / 2
            )
            selection = (
                result["request_per_eligible"] * (x["eligible"] + y["eligible"]) / 2
            )
            if not np.allclose(
                eligibility + selection, result["request"], rtol=0, atol=1e-12
            ):
                raise ArithmeticError("Conditional decomposition")
            result.update(eligibility_part=eligibility, selection_part=selection)
        return result
