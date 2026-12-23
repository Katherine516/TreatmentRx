"""Evaluator-only paired diagnostic of month-18 continuation."""

from __future__ import annotations

import numpy as np
from e5.patient import simulate
from e5b.forecast import AGES
from e5b.queue import Queue


class OldestLast:
    def __init__(self, prior, oldest):
        self.prefix = prior
        self.oldest = oldest

    def scores(self, arm, view, t, wait, service):
        if t < 3:
            return self.prefix[t - 1].astype(float)
        return self.oldest.scores(arm, view, t, wait, service)


def summarize(path, service):
    levels = path.states % 4
    low = levels[1:] < levels[0]
    pairs = low[1:] & low[:-1]
    v = path.outcomes()
    cost = sum(
        e["request"] * service.fee + e["extra"] * 0.001 + e["wait"] * 0.0001
        for e in path.events
    )
    v.update(
        net=v["value"] - cost,
        persistent=pairs.any(0),
        first_12=pairs[0],
        first_18=pairs[1] & ~pairs[0],
        first_24=pairs[2] & ~pairs[:2].any(0),
    )
    first = path.events[1]["request"]
    return {
        name: dict(n=int(m.sum()), **{k: float(arr[m].mean()) for k, arr in v.items()})
        for name, m in (
            ("all", np.ones_like(first)),
            ("prior6", first),
            ("no_prior6", ~first),
        )
    }


def diagnose(pop, planner, q, rates, service, counts, windows, path):
    prefix = [e["request"] for e in path.events[1:3]]
    oldest = Queue(planner, q, "D", pop.tie, counts, windows)
    other = simulate(pop, OldestLast(prefix, oldest), "G", service, counts)
    np.testing.assert_array_equal(other.states[:4], path.states[:4])
    for t in (1, 2):
        np.testing.assert_array_equal(other.events[t]["request"], prefix[t - 1])
    event = path.events[3]
    d = other.events[3]["request"]
    actual = event["request"]
    eligible = event["eligible"]
    prior = prefix[0] | prefix[1]
    # A missing report and an observed 180-day report have distinct training rates.
    bins = np.where(
        event["missing"], len(AGES) - 1, np.searchsorted(AGES[:-1], event["age"])
    )
    if not np.array_equal(AGES[bins], event["age"]) or d.sum() != counts[2]:
        raise ArithmeticError("Continuation bins or coverage")
    groups = []
    for j, age in enumerate(AGES):
        for prev in (False, True):
            m = eligible & (bins == j) & (prior == prev)
            groups.append(
                dict(
                    age=int(age),
                    missing=j == len(AGES) - 1,
                    prior=prev,
                    eligible=int(m.sum()),
                    expected=float(m.sum() * rates[3, j]),
                    oldest=int((m & d).sum()),
                    actual=int((m & actual).sum()),
                    overlap=int((m & actual & d).sum()),
                )
            )
    return dict(
        T=summarize(path, service), D=summarize(other, service), allocation=groups
    )
