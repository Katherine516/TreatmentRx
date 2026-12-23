"""Diagnose the original E5f base queues without changing subsequent histories."""

from __future__ import annotations

import json
from e5.patient import simulate
from e5.policy import quotas
from e5b.forecast import backward
from e5c.policy import function_forecast
from e5d.experiment import partitions, evaluate
from e5f.experiment import SEED as PREVIOUS, recovery
from e5e.experiment import first_events
from e5e.forecast import forecast
from selection_timing.snapshots import SUB, sha, digest
from .experiment import prepare, BUDGET, TEST, TRAIN, SCENARIOS
from .policy import ProtectedQueue


def replay(i, archive):
    key = f"e5f-{i:02d}.json"
    path = archive / "blocks" / key
    audit = json.loads((SUB / "docs/e5f/audit.json").read_text())
    if sha(path) != audit["completed"]["records"][key]:
        raise ValueError("Changed E5f block")
    record = json.loads(path.read_text())
    prior = record["result"]
    seed = PREVIOUS + 1000 * i
    if (
        record["identity"] != audit["launch"]["identity"]
        or digest(prior) != record["checksum"]
        or (prior["block"], prior["training_seed"], prior["assessment_seed"])
        != (i, seed, seed + 1)
    ):
        raise ValueError("E5f identity")
    planner, kernel, rates, pop = prepare(seed, TRAIN, TEST)
    service = SCENARIOS["base"]
    quota = quotas(TEST, BUDGET)
    queue = ProtectedQueue(
        "replay",
        planner,
        backward(kernel, rates, service),
        function_forecast(kernel, rates, service),
        forecast(kernel, rates, service),
        pop.tie,
        quota,
        1,
    )
    path = simulate(pop, queue, "G", service, quota)
    reference = simulate(pop, planner, "D", service, quota)
    item = evaluate(path, reference, pop, service, partitions(pop))
    item.update(first_events(path), **recovery(path), queues=queue.audit)
    if item != prior["scenarios"]["base"]["T"]:
        raise ValueError("E5f T replay mismatch")
    return dict(
        block=i,
        training_seed=seed,
        assessment_seed=seed + 1,
        matched=digest(item),
        cells=queue.diagnostics,
    )
