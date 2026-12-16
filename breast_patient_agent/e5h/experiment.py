"""Whole-patient optimization, paired simulation and evaluator-only outcomes."""

from __future__ import annotations

import numpy as np
from e5.experiment import request_counts
from e5.patient import simulate
from e5.policy import quotas
from e5b.experiment import SCENARIOS
from e5b.forecast import backward
from e5b.queue import Queue
from e5c.policy import function_forecast
from e5d.experiment import partitions, evaluate
from e5d.policy import AccessQueue
from e5e.experiment import first_events
from e5e.forecast import forecast
from e5f.policy import SearchQueue
from e5f.experiment import prepare, recovery
from .policy import SharedStart
from .continuation import diagnose
from e5g.experiment import repeated

SEED, BLOCKS, TRAIN, TEST = 121212000, 20, 1000, 10000
BUDGET = 0.5
ARMS = ("D", "K", "F", "E", "H")


def block(i, n=TRAIN, assessment=TEST):
    seed = SEED + 1000 * i
    planner, kernel, rates, pop = prepare(seed, n, assessment)
    masks = partitions(pop)
    counts = quotas(assessment, BUDGET)
    scenarios = {}
    for name, service in SCENARIOS.items():
        windows = 10 if name == "rolling" else 1
        q = backward(kernel, rates, service)
        function = function_forecast(kernel, rates, service)
        risk = forecast(kernel, rates, service)
        data = {}
        first = None
        for arm in ARMS:
            tail = (pop.tie, counts, windows)
            if arm == "D":
                queue = Queue(planner, q, arm, *tail)
            elif arm in ("E", "H"):
                queue = SharedStart(arm, first, planner, q, function, risk, *tail)
            elif arm == "K":
                queue = AccessQueue(arm, planner, q, function, *tail)
            else:
                queue = SearchQueue(arm, planner, q, function, risk, *tail)
            path = simulate(pop, queue, "G", service, counts)
            if request_counts(path) != counts:
                raise ArithmeticError("Visit counts")
            if arm == "D":
                reference = path
            if arm != "D":
                np.testing.assert_array_equal(
                    queue.prior,
                    np.logical_or.reduce([e["request"] for e in path.events]),
                )
            if arm == "F":
                first = (path.events[1]["request"].copy(), queue.audit[0])
                states = path.states[:3].copy()
            if arm in ("E", "H"):
                np.testing.assert_array_equal(path.states[:3], states)
                np.testing.assert_array_equal(path.events[1]["request"], first[0])
            item = evaluate(path, reference, pop, service, masks)
            if arm in ("F", "E", "H"):
                item["continuation"] = diagnose(
                    pop, planner, q, rates, service, counts, windows, path
                )
            item.update(first_events(path), repeated=repeated(path), **recovery(path))
            item["queues"] = queue.audit
            data[arm] = item
        scenarios[name] = data
    return dict(
        block=i,
        training_seed=seed,
        assessment_seed=seed + 1,
        train=n,
        assessment=assessment,
        scenarios=scenarios,
    )
