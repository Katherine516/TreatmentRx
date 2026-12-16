"""Paired development blocks. Only the evaluator forms latent groups."""

from __future__ import annotations

import numpy as np

from e4.simulation import simulate as training
from e5.experiment import GROUPS, request_counts, summarize
from e5.patient import Population, simulate
from e5.policy import Planner, quotas
from e5b.experiment import SCENARIOS
from e5b.forecast import backward, continuation, transitions
from e5b.queue import Queue
from e5c.policy import JointQueue, function_forecast
from followup.worlds import TRAIT_CELLS
from .policy import AccessQueue, strata

SEED, BLOCKS, TRAIN, TEST = 81212000, 20, 1000, 10000
BUDGET = 0.5
ARMS = ("D", "J", "A", "K")
OBSERVED = tuple(f"{g}={i}" for g in GROUPS[:3] for i in range(2))
MARGINAL = tuple(f"{g}={i}" for g in GROUPS for i in range(2))
CELLS = tuple(f"cell={i:03b}" for i in range(8))
MONTHS = (6, 12, 18, 24)


def partitions(pop):
    hidden = np.array(
        [(t.susceptibility == "high", t.recovery == "slow") for t in TRAIT_CELLS]
    )[pop.trait]
    columns = np.column_stack((pop.persona[:, :3], hidden))
    masks = {f"{g}={i}": x == i for g, x in zip(GROUPS, columns.T) for i in range(2)}
    cell = strata(pop.persona[:, :3])
    masks.update({label: cell == i for i, label in enumerate(CELLS)})
    if any(not m.any() for m in masks.values()):
        raise ValueError("Empty prespecified group")
    return masks


def trajectory(path, reference):
    levels = path.states % 4
    below = levels[1:] < levels[0]
    falls = levels[1:] < levels[:-1]
    measures = {
        f"{key}_{m}": x
        for m, f, b, d in zip(MONTHS, levels[1:], below, falls)
        for key, x in (("level", f), ("below", b), ("fall", d))
    }
    measures["persistent"] = (below[1:] & below[:-1]).any(axis=0)
    measures["worse_D"] = levels[-1] < reference.states[-1] % 4
    measures["better_D"] = levels[-1] > reference.states[-1] % 4
    return measures


def evaluate(path, reference, pop, service, masks):
    data = summarize(path, reference, pop, service)
    data.pop("class_gain_sum")
    data.pop("groups")
    measures = trajectory(path, reference)
    data.update({k: float(x.mean()) for k, x in measures.items()})
    requests = np.sum([e["request"] for e in path.events], axis=0)
    outcomes = path.outcomes()
    outcomes.update(
        request=requests,
        any_request=requests > 0,
        persistent=measures["persistent"],
        below_24=measures["below_24"],
    )
    data["groups"] = {
        key: dict(
            n=int(mask.sum()), **{k: float(x[mask].mean()) for k, x in outcomes.items()}
        )
        for key, mask in masks.items()
    }
    return data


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
        for arm in ARMS:
            tail = (pop.tie, counts, windows)
            if arm == "D":
                queue = Queue(planner, q, arm, *tail)
            elif arm == "J":
                queue = JointQueue(planner, q, function, *tail)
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
            if arm in ("K", "A"):
                np.testing.assert_array_equal(
                    queue.prior,
                    np.logical_or.reduce([e["request"] for e in path.events]),
                )
            item = evaluate(path, reference, pop, service, masks)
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
