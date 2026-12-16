"""Whole-patient optimization, paired simulation and evaluator-only outcomes."""

from __future__ import annotations

import numpy as np
from e4.simulation import simulate as training
from e5.experiment import request_counts
from e5.patient import Population, simulate
from e5.policy import Planner, quotas
from e5b.experiment import SCENARIOS
from e5b.forecast import backward, continuation, transitions
from e5b.queue import Queue
from e5c.policy import JointQueue, function_forecast
from e5d.experiment import partitions, evaluate
from e5d.policy import AccessQueue
from e5e.experiment import first_events
from e5e.forecast import forecast
from e5e.policy import HistoryQueue
from .policy import SearchQueue

SEED, BLOCKS, TRAIN, TEST = 101212000, 20, 1000, 10000
BUDGET = 0.5
ARMS = ("D", "J", "K", "T", "R", "F")


def prepare(seed, n, assessment):
    logs = training(Population(seed, n), "S3").view
    planner = Planner(logs)
    kernel = transitions(logs, planner.model)
    rates = continuation(logs, BUDGET)
    return planner, kernel, rates, Population(seed + 1, assessment)


def recovery(path):
    """Visits below baseline need not be consecutive. Recovery can be temporary."""
    f = path.states % 4
    below = f[1:] < f[0]
    affected = below.any(axis=0)
    earlier = np.maximum.accumulate(below, axis=0)
    later_return = (earlier[:-1] & ~below[1:]).any(axis=0)
    advanced = path.states[1:] // 4 == 2
    both = affected & advanced.any(axis=0)
    d = below.argmax(axis=0)
    p = advanced.argmax(axis=0)
    return dict(
        low_visits=float(below.sum(axis=0).mean()),
        depth=float((f[0] - f.min(axis=0)).mean()),
        ever_low=float(affected.mean()),
        early_low=float(below[:-1].any(axis=0).mean()),
        returned=float(later_return.mean()),
        both=float(both.mean()),
        progress_first=float((both & (p < d)).mean()),
        same_visit=float((both & (p == d)).mean()),
        decline_first=float((both & (p > d)).mean()),
    )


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
        for arm in ARMS:
            tail = (pop.tie, counts, windows)
            if arm == "D":
                queue = Queue(planner, q, arm, *tail)
            elif arm == "J":
                queue = JointQueue(planner, q, function, *tail)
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
            if arm in ("K", "T", "R", "F"):
                np.testing.assert_array_equal(
                    queue.prior,
                    np.logical_or.reduce([e["request"] for e in path.events]),
                )
            item = evaluate(path, reference, pop, service, masks)
            item.update(first_events(path), **recovery(path))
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
