"""E2. Exact matched-volume comparisons using development snapshots only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from selection_timing.evaluate import Experiment, read_fit
from selection_timing.snapshots import ROOT, atomic
from selection_timing.tree import Tree

PILOT = ROOT / "artifacts/selection-timing-e1-pilot-v1"
OUTPUT = ROOT / "artifacts/followup-v1"
TOL = 1e-8
BUDGETS = (.5, 1., 2.)


def priority(history):
    # Prespecified observable ordering. At entry there is no prior fall.
    if history[-1]["disease"] == "controlled":
        return 1
    fell = len(history) > 1 and history[-1]["function"] < history[-2]["function"]
    return 2 if fell else 0


def allocate(mass, ranks, target):
    """Spend a visit quota in rank order, randomizing within the boundary tie."""
    if target < 0 or target > mass.sum() + TOL:
        raise ValueError("Infeasible visit quota")
    probabilities = np.zeros(len(ranks))
    for rank in np.unique(ranks):
        subset = ranks == rank
        size = mass[subset].sum()
        if size > 0:
            probabilities[subset] = min(1., target / size)
            target = max(0., target - size)
    return probabilities


def matched(exp, ranks, quotas, support):
    # Forward calibration uses visit mass only, never the terminal scores.
    t = exp.t
    q = np.zeros_like(t.u)
    for stage, target in enumerate(quotas):
        p = t.u + exp.acceptance * q * (exp.leaders["S"] - t.u)
        mass = np.bincount(t.keys, t.mass * t.reach(p), minlength=len(q))
        mask = support & (t.stage == stage)
        q[mask] = allocate(mass[mask], ranks[mask], target)
    return q


def evaluate(tree, rows):
    exp = Experiment(tree, rows)
    all_keys = np.ones_like(exp.gate, dtype=bool)
    exp.add("U", "S", np.zeros_like(tree.u))
    exp.add("S-full", "S", all_keys)
    exp.add("LG", "L", exp.gate)
    quotas = exp.add("SG", "S", exp.gate)["stage_offers"]
    ranks = np.array([priority(o["history"]) for o in tree.base.observations])
    comparisons = [("native", quotas, all_keys), ("shared", quotas, exp.eligible)]
    comparisons.extend((str(b), [b / 4] * 4, all_keys) for b in BUDGETS)
    errors = []
    for label, target, support in comparisons:
        for arm, rank in (("rule", ranks), ("random", np.zeros_like(ranks))):
            q = matched(exp, rank, target, support)
            stat = exp.add(f"{arm}-{label}", "S", q)
            errors.append(float(np.max(np.abs(np.subtract(stat["stage_offers"], target)))))
    if max(errors) > TOL:
        raise ArithmeticError("Visit workload mismatch")
    return dict(arms=exp.results(), max_error=max(errors))


def run(pilot, output):
    hashes = json.loads((pilot / "fit_hashes.json").read_text())
    tree = Tree()
    blocks = []
    for i in range(20):
        label = f"e1-s1-v1-pilot-{i:02d}"
        meta, rows = read_fit(pilot, label)
        if meta["sha256"] != hashes[label]:
            raise ValueError("Corrupt pilot snapshot")
        result = evaluate(tree, rows)
        blocks.append(dict(label=label, sha256=meta["sha256"], **result))
        print(label, result["max_error"], flush=True)
    atomic(output / "timing.json", dict(blocks=blocks, tolerance=TOL, budgets=BUDGETS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=PILOT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    run(args.pilot, args.output)
