"""Study F isolated choice scenarios. Refusal of escalation keeps standard care."""
from __future__ import annotations

import numpy as np

from selection_timing.snapshots import atomic
from .cohort import simple_policy, simulate, summarize
from .timing import OUTPUT

MODES = ("F0", "F1", "F2", "F3")


def receipt(mode):
    if mode not in MODES:
        raise ValueError(mode)

    def decide(order, previous, fell, preference, uniform):
        probability = np.full(len(order), 1. if mode == "F0" else .9)
        if mode in ("F2", "F3"):
            # A function fall after escalation is a burden signal, not causal attribution.
            probability -= .3 * ((previous == 1) & fell)
        if mode == "F3":
            probability += np.where(preference < .5, -.1, .1)
        return order * (uniform < probability)
    return decide


def flows(run):
    visits = []
    prior = np.zeros_like(run["events"][0]["order"])
    for t, e in enumerate(run["events"]):
        advice, order, received = e["advice"], e["order"], e["received"]
        refused = (order == 1) & (received == 0)
        if (received > order).any() or (e["accepted"] & (order != advice)).any():
            raise ArithmeticError("Inconsistent order flow")
        f = run["record"].function
        burden = (prior == 1) & (f[t] < f[max(0, t - 1)])
        visits.append(dict(month=6*t, offered=int((advice >= 0).sum()),
                           advised_intensified=int((advice == 1).sum()),
                           clinician_accepted=int(e["accepted"].sum()),
                           ordered_intensified=int(order.sum()), received_intensified=int(received.sum()),
                           declined_intensification=int(refused.sum()),
                           declined_repeat=int((refused & (prior == 1)).sum()),
                           repeat_after_fall=int((burden & (order == 1)).sum()),
                           declined_after_fall=int((burden & refused).sum())))
        prior = received
    return visits


def experiment(n=100000, seed=12613000):
    results = {}
    for name, policy in (("usual", None), ("simple", simple_policy)):
        original = simulate("S1", seed, n, policy)
        arms = {}
        for mode in MODES:
            run = simulate("S1", seed, n, policy, choice=receipt(mode))
            if mode == "F0":
                for field in ("value", "advanced", "function", "endpoint", "p"):
                    np.testing.assert_array_equal(original[field], run[field])
                for field in ("disease", "function", "orders"):
                    np.testing.assert_array_equal(getattr(original["record"], field), getattr(run["record"], field))
                for a, b in zip(original["events"], run["events"]):
                    for key in a:
                        np.testing.assert_array_equal(a[key], b[key])
            arms[mode] = dict(**summarize(run, original), visits=flows(run))
        results[name] = arms
    return dict(n=n, seed=seed, policies=results)


if __name__ == "__main__":
    result = experiment()
    atomic(OUTPUT / "choice.json", result)
    for policy, arms in result["policies"].items():
        print(policy, {m: round(a["value"], 6) for m, a in arms.items()})
