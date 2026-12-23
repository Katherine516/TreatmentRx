"""Exploratory always-offer action comparison. No confidence gate or deployment."""
from __future__ import annotations

from agent_loop import learners
from selection_timing.snapshots import atomic
from . import stack
from .cohort import simple_policy, simulate, summarize, trajectories
from .timing import OUTPUT


def block(world, i, n=1000, assessment=8000):
    seed = 12612000 + 1000*i
    logged = simulate(world, seed, n)
    native = learners.fit_agent(trajectories(logged, f"bridge-{world}-{i}")).combination

    def four(record, stage):
        return [learners.greedy(native, o) == "intensified"
                for o in record.observations(stage, "independent")]

    data = logged["record"], logged["endpoint"], logged["p"], seed+10
    policies, audit = stack.fit(*data)
    history, history_audit = stack.fit(*data, persona=False)
    policies.update(four=four, history=history["ls11"])
    ref = simulate(world, seed+1, assessment, simple_policy)
    results = {"simple": summarize(ref, ref)}
    for name, policy in policies.items():
        results[name] = summarize(simulate(world, seed+1, assessment, policy), ref)
    return dict(world=world, training_seed=seed, assessment_seed=seed+1, n=n,
                assessment=assessment, arms=results, audit=audit, history_audit=history_audit,
                four_weights=dict(native.weights))


if __name__ == "__main__":
    blocks = []
    for i in range(3):
        for world in ("S1", "S3"):
            result = block(world, i)
            blocks.append(result)
            atomic(OUTPUT / f"bridge-{world}-{i}.json", result)
            print(world, i, {k: round(row["gain"], 6) for k, row in result["arms"].items()}, flush=True)
    atomic(OUTPUT / "bridge.json", blocks)
