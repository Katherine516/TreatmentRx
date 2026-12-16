"""Post hoc S1 order contrasts at the same starting state. No queue or fitting."""

from functools import lru_cache
import numpy as np
import pandas as pd
from patient_agents import sequential as seq
from patient_agents.world import TRAIT_CELLS
from selection_timing.snapshots import SUB

OUT = SUB / "docs/e5q"
ENDPOINTS = ("controlled", "advanced", "function", "benefit")


def endpoints(state):
    d, f = state
    return np.array([d == 0, d == 2, f, seq.benefit(state)], float)


@lru_cache(None)
def future(trait, state, fell, left, accept):
    if not left:
        return endpoints(state)
    d = state[0]
    usual = (0.35 if fell else 0.75) if d == 1 else 0.15
    p = 0 if d == 2 else accept * (d == 1) + (1 - accept) * usual
    return sum(
        w * fixed(trait, state, act, left, accept)[1]
        for act, w in zip(seq.ACTIONS, (1 - p, p))
        if w
    )


@lru_cache(None)
def fixed(trait, state, action, left, accept=0.90):
    if left not in range(1, 5) or (state[0] == 2 and action == "intensified"):
        raise ValueError("infeasible order")
    return sum(
        p
        * np.stack((endpoints(n), future(trait, n, n[1] < state[1], left - 1, accept)))
        for n, p in seq.transition("S1", trait, state, action)
    )


def natural(accept):
    return sum(
        weight * pr * future(trait, state, False, 4, accept)
        for cells in seq.groups(seq.World("S1")).values()
        for trait, c, weight in cells
        for state, pr in seq.initial_states(c).items()
    )


def contrasts():
    for d in (0, 1):
        for f in (2, 3):
            for trait in TRAIT_CELLS:
                for left in range(4, 0, -1):
                    actions = [fixed(trait, (d, f), a, left) for a in seq.ACTIONS]
                    for horizon, pair in zip(("next", "terminal"), zip(*actions)):
                        for metric, lo, hi in zip(ENDPOINTS, *pair):
                            yield dict(
                                disease=("controlled", "active")[d],
                                initial_function=f,
                                month=24 - 6 * left,
                                recovery=trait.recovery,
                                susceptibility=trait.susceptibility,
                                sensitivity=trait.sensitivity,
                                horizon=horizon,
                                metric=metric,
                                standard=lo,
                                intensified=hi,
                                delta=hi - lo,
                            )


if __name__ == "__main__":
    s, u = natural(0.9), natural(0)
    print("S-full, U", s, u)
    np.testing.assert_allclose(
        [s[-1], u[-1]], [0.63282538953595, 0.59897041891484], rtol=0, atol=1e-11
    )
    df = pd.DataFrame(contrasts())
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / "order_response.csv", index=False, float_format="%.12g")
    a = df.query("month==0 and initial_function==3 and disease=='active'")
    print(
        a.pivot(
            index=["recovery", "susceptibility", "sensitivity"],
            columns=["horizon", "metric"],
            values="delta",
        )
        .round(6)
        .to_string()
    )
