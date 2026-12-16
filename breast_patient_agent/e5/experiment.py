"""Paired E5 experiments with common cases and actual per-visit quota matches."""

from __future__ import annotations

import numpy as np

from e4.simulation import simulate as e4_simulate, simple
from followup.worlds import TRAIT_CELLS

from .patient import Population, simulate
from .policy import BUDGETS, RANKINGS, SERVICES, Planner, quotas

SEED = 51212000
BLOCKS = 20
TRAIN = 1000
TEST = 10000
COUNTS = (
    "eligible",
    "request",
    "complete",
    "incorrect",
    "failed",
    "wait",
    "extra",
    "during_wait",
    "updated",
    "order_change",
    "offer",
    "accepted",
    "intensified",
    "missing",
)
OUTCOMES = ("value", "advanced", "function", "controlled")
GROUPS = ("older", "comorbid", "fit", "susceptible", "slow_recovery")


def request_counts(path):
    return tuple(int(e["request"].sum()) for e in path.events[1:])


def summarize(path, reference, pop, service):
    outcomes = path.outcomes()
    base = reference.outcomes()
    n = len(pop.trait)
    result = {k: float(v.mean()) for k, v in outcomes.items()}
    delta = outcomes["value"] - base["value"]
    result.update(gain=float(delta.mean()), mcse=float(delta.std(ddof=1) / np.sqrt(n)))
    visits = [{k: int(e[k].sum()) for k in COUNTS} for e in path.events]
    for k in COUNTS:
        result[k] = sum(v[k] for v in visits) / n
    result["visits"] = visits
    result["any_request"] = float(
        np.logical_or.reduce([e["request"] for e in path.events]).mean()
    )
    result["net"] = (
        result["value"]
        - service.fee * result["request"]
        - 0.001 * result["extra"]
        - 0.0001 * result["wait"]
    )
    result["groups"] = {}
    traits = np.array(
        [[t.susceptibility == "high", t.recovery == "slow"] for t in TRAIT_CELLS]
    )[pop.trait]
    columns = np.column_stack((pop.persona[:, :3], traits))
    requests = sum(e["request"].astype(int) for e in path.events)
    for name, col in zip(GROUPS, columns.T):
        for flag in (0, 1):
            mask = col == flag
            result["groups"][f"{name}={flag}"] = dict(
                n=int(mask.sum()),
                request=float(requests[mask].mean()),
                **{
                    k: float((x[mask] - base[k][mask]).mean())
                    for k, x in outcomes.items()
                },
            )
    result["class_gain_sum"] = np.bincount(pop.classes, delta, minlength=256).tolist()
    return result


def block(i, n=TRAIN, assessment=TEST):
    seed = SEED + 1000 * i
    logs = e4_simulate(Population(seed, n), "S3")
    planner = Planner(logs.view)
    pop = Population(seed + 1, assessment)
    reference = simulate(pop, planner, "A", SERVICES["base"])
    np.testing.assert_array_equal(
        reference.states, e4_simulate(pop, "S3", simple).states
    )
    scenarios = {}
    for name, service in SERVICES.items():
        full = simulate(pop, planner, "B", service)
        if name == "instant":
            np.testing.assert_array_equal(
                full.states, e4_simulate(pop, "S3", simple, delay=0).states
            )
        data = dict(
            A=summarize(reference, reference, pop, service),
            B=summarize(full, reference, pop, service),
        )
        for budget in BUDGETS if name == "base" else (1.0,):
            counts = quotas(assessment, budget)
            for arm in RANKINGS:
                path = simulate(pop, planner, arm, service, counts)
                if request_counts(path) != counts:
                    raise ArithmeticError("Unmatched workload")
                data[f"{arm}-{budget}"] = summarize(path, reference, pop, service)
        # Allow abstaining from reassessment when estimated net gain is
        # nonpositive. Replay the realized counts with random prioritization.
        stop = simulate(
            pop, planner, "G", service, quotas(assessment, 1.0), positive=True
        )
        random = simulate(pop, planner, "C", service, request_counts(stop))
        if request_counts(random) != request_counts(stop):
            raise ArithmeticError("Unmatched adaptive control")
        data["G-stop"] = summarize(stop, reference, pop, service)
        data["C-stop"] = summarize(random, reference, pop, service)
        scenarios[name] = data
    return dict(
        block=i,
        training_seed=seed,
        assessment_seed=seed + 1,
        train=n,
        assessment=assessment,
        classes=np.bincount(pop.classes, minlength=256).tolist(),
        scenarios=scenarios,
    )
