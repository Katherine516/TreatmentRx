"""Evaluator-only first events, reassessment paths and paired prior strata."""

import numpy as np

MONTHS = (6, 12, 18, 24)
PERIOD = (
    "onset",
    "wait_event",
    "after_change",
    "other_event",
    "after_switch",
    "changed_order",
    "switched",
    "requests",
    "intensity",
)
TRAJECTORY = tuple(f"{k}_{m}" for m in MONTHS for k in PERIOD)
STRATA = ("all", "prior", "none")


def progression(path):
    advanced = path.states // 4 == 2
    if advanced[0].any() or (advanced[:-1] & ~advanced[1:]).any():
        raise ValueError("Expected nonadvanced start and absorbing progression")
    result = {}
    for t, m in enumerate(MONTHS):
        e = path.events[t]
        onset = advanced[t + 1] & ~advanced[t]
        wait = e["during_wait"]
        if (wait & ~onset).any():
            raise ArithmeticError("Wait event outside onset")
        changed = e["order_change"] & ~wait
        switch = (
            (e["intensified"] != path.events[t - 1]["intensified"])
            & ~advanced[t]
            & ~wait
            if t
            else np.zeros_like(wait)
        )
        measures = dict(
            onset=onset,
            wait_event=wait,
            after_change=onset & changed,
            other_event=onset & ~wait & ~changed,
            after_switch=onset & switch,
            changed_order=changed,
            switched=switch,
            requests=e["request"],
            intensity=e["intensified"],
        )
        result.update({f"{k}_{m}": float(v.mean()) for k, v in measures.items()})
    return result


def pair(t, left, right):
    """Compare matched paths with identical choices up to the start of visit t."""
    np.testing.assert_array_equal(left.states[: t + 1], right.states[: t + 1])
    for j in range(t):
        for key in ("request", "intensified", "during_wait"):
            np.testing.assert_array_equal(left.events[j][key], right.events[j][key])
    np.testing.assert_array_equal(
        left.events[t]["eligible"], right.events[t]["eligible"]
    )
    prior = np.logical_or.reduce([e["request"] for e in left.events[:t]])
    groups = {"all": np.ones_like(prior)}
    if t > 1:
        groups.update(prior=prior, none=~prior)

    def endpoints(path):
        low = path.states[1:] % 4 < path.states[0] % 4
        return dict(
            advanced=(path.states[-1] // 4 == 2).astype(int),
            persistent=(low[1:] & low[:-1]).any(0).astype(int),
        )

    lhs, rhs = endpoints(left), endpoints(right)
    choices = left.events[t]["request"] & ~right.events[t]["request"]
    return dict(
        strata={
            name: dict(
                n=int(mask.sum()),
                swaps=int(choices[mask].sum()),
                **{k: int((lhs[k] - rhs[k])[mask].sum()) for k in lhs},
            )
            for name, mask in groups.items()
        },
        different_orders=[
            int((a["intensified"] != b["intensified"]).sum())
            for a, b in zip(left.events[t:], right.events[t:])
        ],
        different_requests=[
            int((a["request"] & ~b["request"]).sum())
            for a, b in zip(left.events[t:], right.events[t:])
        ],
    )
