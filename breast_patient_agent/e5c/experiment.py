"""E5c development, paired with D and the unchanged E5b P."""

from __future__ import annotations

import numpy as np

from e4.simulation import simulate as training
from e5.experiment import request_counts, summarize
from e5.patient import Population, simulate
from e5.policy import Planner, quotas
from e5b.experiment import SCENARIOS
from e5b.forecast import backward, continuation, transitions
from e5b.queue import Queue
from .policy import JointQueue, function_forecast

SEED, BLOCKS, TRAIN, TEST = 71212000, 20, 1000, 10000
BUDGET = 0.5


def block(i, n=TRAIN, assessment=TEST):
    seed = SEED + 1000 * i
    logs = training(Population(seed, n), "S3").view
    planner = Planner(logs)
    kernel = transitions(logs, planner.model)
    rates = continuation(logs, BUDGET)
    pop = Population(seed + 1, assessment)
    counts = quotas(assessment, BUDGET)
    scenarios = {}
    for name, service in SCENARIOS.items():
        windows = 10 if name == "rolling" else 1
        q = backward(kernel, rates, service)
        function = function_forecast(kernel, rates, service)
        data = {}
        for arm in ("D", "P", "J"):
            head = (planner, q)
            tail = (pop.tie, counts, windows)
            queue = (
                JointQueue(*head, function, *tail)
                if arm == "J"
                else Queue(*head, arm, *tail)
            )
            path = simulate(pop, queue, "G", service, counts)
            if request_counts(path) != counts:
                raise ArithmeticError("Unmatched visit counts")
            if arm == "D":
                reference = path
                if windows == 1:
                    np.testing.assert_array_equal(
                        path.states, simulate(pop, planner, "D", service, counts).states
                    )
            item = summarize(path, reference, pop, service)
            item.pop("class_gain_sum")
            f = path.states[-1] % 4
            diff = f - reference.states[-1] % 4
            item.update(
                lower=float(np.mean(diff < 0)),
                higher=float(np.mean(diff > 0)),
                declined=float(np.mean(f < pop.initial % 4)),
                function_pairs=np.bincount(
                    4 * (reference.states[-1] % 4) + f, minlength=16
                ).tolist(),
                queues=queue.audit,
            )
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
