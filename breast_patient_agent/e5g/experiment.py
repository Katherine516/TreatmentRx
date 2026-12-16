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
from e5e.policy import HistoryQueue
from e5f.policy import SearchQueue
from e5f.experiment import prepare, recovery
from .policy import ProtectedQueue, TimingQueue

SEED, BLOCKS, TRAIN, TEST = 111212000, 20, 1000, 10000
BUDGET = 0.5
ARMS = ("D", "K", "T", "R", "F", "E", "L", "P")


def repeated(path):
    levels = path.states % 4
    below = levels[1:] < levels[0]
    started = np.maximum.accumulate(below, axis=0)
    returned = np.maximum.accumulate(started & ~below, axis=0)
    return float((returned & below).any(axis=0).mean())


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
        prefixes = {}
        for arm in ARMS:
            tail = (pop.tie, counts, windows)
            if arm == "D":
                queue = Queue(planner, q, arm, *tail)
            elif arm in ("E", "L"):
                queue = TimingQueue(arm, planner, q, function, risk, *tail)
            elif arm == "P":
                queue = ProtectedQueue(arm, planner, q, function, risk, *tail)
            elif arm == "K":
                queue = AccessQueue(arm, planner, q, function, *tail)
            elif arm == "T":
                queue = HistoryQueue(arm, planner, q, function, risk, *tail)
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
            if arm in ("T", "F"):
                prefixes[arm] = (path.events[1]["request"], path.states[:3])
            if arm in ("E", "L"):
                requests, states = prefixes["F" if arm == "E" else "T"]
                np.testing.assert_array_equal(requests, path.events[1]["request"])
                np.testing.assert_array_equal(states, path.states[:3])
            item = evaluate(path, reference, pop, service, masks)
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
