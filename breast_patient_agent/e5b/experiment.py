"""Paired E5b development blocks, isolated from the historical E5 results."""

from __future__ import annotations

import numpy as np

from e4.simulation import simulate as e4_simulate, simple
from e5.experiment import request_counts, summarize
from e5.patient import Population, simulate
from e5.policy import Planner, SERVICES, quotas
from .forecast import transitions, continuation, backward
from .queue import Queue

BLOCKS, TRAIN, TEST = 20, 1000, 10000
SEED = 61212000
BUDGETS = (0.5, 1.0)
ARMS = ("C", "D", "G", "V", "R", "P")
SCENARIOS = {**SERVICES, "rolling": SERVICES["base"]}


def block(i, n=TRAIN, assessment=TEST):
    seed = SEED + 1000 * i
    logs = e4_simulate(Population(seed, n), "S3").view
    planner = Planner(logs)
    kernel = transitions(logs, planner.model)
    rates = {str(b): continuation(logs, b) for b in BUDGETS}
    pop = Population(seed + 1, assessment)
    reference = simulate(pop, planner, "A", SERVICES["base"])
    np.testing.assert_array_equal(
        reference.states, e4_simulate(pop, "S3", simple).states
    )
    universal = simulate(pop, planner, "B", SERVICES["instant"])
    np.testing.assert_array_equal(
        universal.states, e4_simulate(pop, "S3", simple, delay=0).states
    )
    scenarios = {}
    for name, service in SCENARIOS.items():
        windows = 10 if name == "rolling" else 1
        data = dict(A=summarize(reference, reference, pop, service))
        for b in BUDGETS:
            counts = quotas(assessment, b)
            q = backward(kernel, rates[str(b)], service)
            for arm in ARMS:
                queue = Queue(planner, q, arm, pop.tie, counts, windows)
                path = simulate(pop, queue, "G", service, counts)
                if request_counts(path) != counts:
                    raise ArithmeticError("Unmatched workload")
                item = summarize(path, reference, pop, service)
                item["queues"] = queue.audit
                data[f"{arm}-{b}"] = item
        scenarios[name] = data
    return dict(
        block=i,
        training_seed=seed,
        assessment_seed=seed + 1,
        train=n,
        assessment=assessment,
        classes=np.bincount(pop.classes, minlength=256).tolist(),
        rates={k: v.tolist() for k, v in rates.items()},
        scenarios=scenarios,
    )
