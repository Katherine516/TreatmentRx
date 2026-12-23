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
from e5d.experiment import evaluate, partitions
from e5e.experiment import first_events
from e5e.forecast import forecast
from e5f.experiment import prepare, recovery
from e5g.experiment import repeated
from e5i.policy import Schedule
from e5i.progression import pair, progression

from .policy import Midpoint

ARMS = ("D", "HHH", "KKK", "KHH", "JHH")
EDGES = ((1, "JHH", "HHH"), (1, "JHH", "KHH"), (1, "KHH", "HHH"))
SEED, BLOCKS, TRAIN, TEST = 141212000, 20, 1000, 10000
BUDGET = 0.5


def block(i, n=TRAIN, assessment=TEST):
    seed = SEED + 1000 * i
    planner, kernel, rates, pop = prepare(seed, n, assessment)
    masks = partitions(pop)
    counts = quotas(assessment, BUDGET)
    scenarios = {}
    comparisons = {}
    for name, service in SCENARIOS.items():
        windows = 10 if name == "rolling" else 1
        q = backward(kernel, rates, service)
        function = function_forecast(kernel, rates, service)
        risk = forecast(kernel, rates, service)
        data = {}
        cache = {}
        paths = {}
        for arm in ARMS:
            tail = (pop.tie, counts, windows)
            if arm == "D":
                queue = Queue(planner, q, arm, *tail)
            elif arm == "JHH":
                queue = Midpoint(planner, q, function, risk, *tail)
            else:
                queue = Schedule(arm, cache, planner, q, function, risk, *tail)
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
            if arm == "JHH":
                for code, windows_used in queue.benchmarks.items():
                    if windows_used != data[code]["queues"][0]:
                        raise ArithmeticError("Different initial benchmark")
            item = evaluate(path, reference, pop, service, masks)
            paths[arm] = path
            if arm != "D" and arm[1] == "H":
                item["grid"] = queue.grid
            item.update(progression(path))
            item.update(first_events(path), repeated=repeated(path), **recovery(path))
            item["queues"] = queue.audit
            data[arm] = item
        comparisons[name] = {
            a + "-" + b: pair(t, paths[a], paths[b]) for t, a, b in EDGES
        }
        scenarios[name] = data
    return dict(
        block=i,
        training_seed=seed,
        assessment_seed=seed + 1,
        train=n,
        assessment=assessment,
        scenarios=scenarios,
        comparisons=comparisons,
    )
