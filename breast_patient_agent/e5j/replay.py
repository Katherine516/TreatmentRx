"""Reconstruct E5i initial queues and gate the midpoint on two service models."""

from __future__ import annotations

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from selection_timing.snapshots import SUB, ROOT, atomic, digest, sha
from e5.patient import simulate
from e5.policy import quotas
from e5b.forecast import backward
from e5c.policy import EPS, function_forecast
from e5e.forecast import forecast
from e5i.experiment import SEED, BLOCKS, TRAIN, TEST, BUDGET, SCENARIOS, prepare
from .policy import Midpoint, ReplayComplete, LEVELS, MID

SERVICES = ("base", "rolling")
PROTOCOL = SUB / "docs/STUDY_E5J_DEVELOPMENT_PROTOCOL_20261213.md"


def identity():
    previous = json.loads((SUB / "docs/e5i/audit.json").read_text())
    for path, h in previous["launch"]["inputs"]["sources"].items():
        if sha(ROOT / path) != h:
            raise ValueError("Changed E5i input " + path)
    return {
        str(p.relative_to(ROOT)): sha(p)
        for p in (
            PROTOCOL,
            SUB / "e5j/policy.py",
            SUB / "e5j/replay.py",
            SUB / "docs/e5i/audit.json",
        )
    }


def replay(job):
    i, archive = job
    old = json.loads((SUB / "docs/e5i/audit.json").read_text())
    key = f"e5i-{i:02d}.json"
    src = archive / "blocks" / key
    if sha(src) != old["completed"]["records"][key]:
        raise ValueError("Changed block")
    raw = json.loads(src.read_text())
    block = raw["result"]
    seed = SEED + 1000 * i
    if (
        raw["identity"] != old["launch"]["identity"]
        or digest(block) != raw["checksum"]
        or (block["block"], block["training_seed"], block["assessment_seed"])
        != (i, seed, seed + 1)
    ):
        raise ValueError("E5i mismatch")
    planner, kernel, rates, pop = prepare(seed, TRAIN, TEST)
    counts = quotas(TEST, BUDGET)
    rows = []
    for name in SERVICES:
        svc = SCENARIOS[name]
        q = Midpoint(
            planner,
            backward(kernel, rates, svc),
            function_forecast(kernel, rates, svc),
            forecast(kernel, rates, svc),
            pop.tie,
            counts,
            10 if name == "rolling" else 1,
            replay=True,
        )
        try:
            simulate(pop, q, "G", svc, counts)
        except ReplayComplete:
            pass
        else:
            raise ArithmeticError("Replay did not stop")
        for code, windows in q.benchmarks.items():
            if windows != block["scenarios"][name][code]["queues"][0]:
                raise ValueError(f"Mismatch in {i} {name} {code}")
        rows.extend(dict(block=i, service=name, **r) for r in q.records)
    return rows


def summarize(rows):
    active = [r for r in rows if r["gap"] > EPS]
    changed = [r for r in rows if r["swaps"]]
    gap = sum(r["gap"] for r in rows)
    reduction = sum(r["reduction"] - r["h_reduction"] for r in rows)
    counts = {
        k: sum(r["outcome"] == k for r in rows)
        for k in ("retained", "feasible", "lp_blocked", "integer_blocked", "unresolved")
    }
    if sum(counts.values()) != len(rows) or len(changed) != counts["feasible"]:
        raise ValueError("Unclassified search")
    return dict(
        groups=len(rows),
        positive=len(active),
        slots=sum(r["quota"] for r in rows),
        **counts,
        met=counts["retained"] + counts["feasible"],
        covered_slots=sum(
            r["quota"] for r in rows if r["outcome"] in ("feasible", "retained")
        ),
        swaps=sum(r["swaps"] for r in rows),
        changed_blocks=len(
            {r["block"] for r in changed if r["reduction"] > r["h_reduction"] + EPS}
        ),
        gap=gap,
        increment=reduction,
        share=reduction / gap if gap > EPS else 0.0,
        net_change=sum(r["net"] - r["h_net"] for r in rows),
        prevention_change=sum(r["prevention"] - r["h_prevention"] for r in rows),
    )


def gate(summary):
    return all(
        summary[name]["changed_blocks"] >= 10 and summary[name]["share"] >= 0.10
        for name in SERVICES
    )


def summarize_all(rows):
    return [
        dict(
            service=name,
            alpha=a,
            **summarize([r for r in rows if r["service"] == name and r["alpha"] == a]),
        )
        for name in SERVICES
        for a in LEVELS
    ]


def run(archive, out, jobs):
    inputs = identity()
    old = json.loads((SUB / "docs/e5i/audit.json").read_text())
    for part in ("launch", "completed"):
        if json.loads((archive / (part + ".json")).read_text()) != old[part]:
            raise ValueError("Wrong E5i manifest")
    if out.exists():
        raise FileExistsError(out)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        rows = []
        for i, batch in enumerate(
            pool.map(replay, [(i, archive) for i in range(BLOCKS)])
        ):
            rows.extend(batch)
            print(i + 1, len(rows), flush=True)
    summary = summarize_all(rows)
    midpoint = {r["service"]: r for r in summary if r["alpha"] == MID}
    if inputs != identity():
        raise ValueError("Inputs changed during replay")
    out.mkdir(parents=True)
    hashes = {}
    for file, data in [("replay.csv", rows), ("feasibility.csv", summary)]:
        with (out / file).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(data)
        hashes[file] = sha(out / file)
    decision = dict(
        inputs=inputs, hashes=hashes, midpoint=midpoint, proceed=gate(midpoint)
    )
    atomic(out / "decision.json", decision)
    print(midpoint, decision["proceed"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=7)
    a = p.parse_args()
    run(a.archive, a.out, a.jobs)
