"""Paired development blocks. Only the evaluator forms latent groups."""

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
from e5d.policy import AccessQueue
from e5d.experiment import partitions, evaluate
from .policy import HistoryQueue
from .forecast import forecast

SEED, BLOCKS, TRAIN, TEST = 91212000, 20, 1000, 10000
BUDGET = 0.5
ARMS = ("D", "J", "A", "Z", "K", "T")


def first_events(path):
    below = path.states[1:] % 4 < path.states[0] % 4
    pairs = below[1:] & below[:-1]
    ever = np.maximum.accumulate(pairs, axis=0)
    initial = np.vstack((pairs[0], pairs[1:] & ~ever[:-1]))
    return {f"first_{m}": float(x.mean()) for m, x in zip((12, 18, 24), initial)}


def block(i, n=TRAIN, assessment=TEST):
    seed = SEED + 1000 * i
    logs = training(Population(seed, n), "S3").view
    planner = Planner(logs)
    kernel = transitions(logs, planner.model)
    rates = continuation(logs, BUDGET)
    pop = Population(seed + 1, assessment)
    masks = partitions(pop)
    counts = quotas(assessment, BUDGET)
    scenarios = {}
    for name, service in SCENARIOS.items():
        windows = 10 if name == "rolling" else 1
        q = backward(kernel, rates, service)
        function = function_forecast(kernel, rates, service)
        data = {}
        risk = forecast(kernel, rates, service)
        for arm in ARMS:
            tail = (pop.tie, counts, windows)
            if arm == "D":
                queue = Queue(planner, q, arm, *tail)
            elif arm == "J":
                queue = JointQueue(planner, q, function, *tail)
            elif arm in ("Z", "T"):
                queue = HistoryQueue(arm, planner, q, function, risk, *tail)
            else:
                queue = AccessQueue(arm, planner, q, function, *tail)
            path = simulate(pop, queue, "G", service, counts)
            if request_counts(path) != counts:
                raise ArithmeticError("Unmatched visit counts")
            if arm == "D":
                reference = path
                if windows == 1:
                    np.testing.assert_array_equal(
                        path.states, simulate(pop, planner, "D", service, counts).states
                    )
            if arm in ("K", "A", "Z", "T"):
                np.testing.assert_array_equal(
                    queue.prior,
                    np.logical_or.reduce([e["request"] for e in path.events]),
                )
            item = evaluate(path, reference, pop, service, masks)
            item.update(first_events(path))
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
