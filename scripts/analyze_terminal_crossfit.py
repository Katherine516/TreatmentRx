"""Reconstruct the frozen screen and write derived paired comparisons only."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from treatmentrx.estimation.terminal_crossfit import NAMES, METHODS
from treatmentrx.estimation.terminal_ensemble import LIBRARY, backend
from treatmentrx.feedback.terminal_crossfit import check_source, stratified, verify
from treatmentrx.feedback.terminal_study import atomic_json
from treatmentrx.simulation.terminal_revision import WORLDS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    plan = json.loads((root/"plan.json").read_text())
    check_source(root, plan)
    summary = verify(root, plan)
    rows = [json.loads(p.read_text()) for p in sorted((root/"screen/records").glob("*.json"))]
    good = [r for r in rows if r["status"] == "ok"]
    np = backend()
    def paired(getter):
        return stratified(good, lambda r: getter(r["metrics"]))
    contrasts = dict(
        persistent_minus_shuffled_value=paired(lambda m: m["full_gain"]["persistent"]["mean"]-m["full_gain"]["shuffled"]["mean"]),
        absolute_size_reduction=paired(lambda m: abs(m["size_change"]["shuffled"]["mean"])-abs(m["size_change"]["persistent"]["mean"])),
        negative_size_magnitude_reduction=paired(lambda m: max(0., -m["size_change"]["shuffled"]["mean"])-max(0., -m["size_change"]["persistent"]["mean"])),
        action_flip_reduction=paired(lambda m: np.mean(m["action_flips"]["shuffled"])-np.mean(m["action_flips"]["persistent"])),
        primary_minus_legacy_consensus=paired(lambda m: m["selection"]["spline"]["consensus"]["mean"]-m["selection"]["legacy"]["consensus"]["mean"]),
        primary_minus_spline_one_fold=paired(lambda m: m["selection"]["spline"]["consensus"]["mean"]-m["selection"]["spline"]["one_fold"]["mean"]))
    score_changes = {}
    for method in METHODS:
        score_changes[method] = {name: {
            subset: paired(lambda m: m["precision"][method]["one_fold"][name]["error"]**2-
                           m["precision"][method][subset][name]["error"]**2)
            for subset in ("one_repeat", "repeated")} for name in NAMES[1:]}
    worlds = {}
    for w in WORLDS:
        subset = [r for r in good if r["world"] == w]
        worlds[w] = dict(n=len(subset), candidates={name: float(np.mean([r["metrics"]["full_gain"][name]["mean"] for r in subset]))
            if subset else None for name in NAMES},
            primary_gain=float(np.mean([r["metrics"]["selection"]["spline"]["consensus"]["mean"] for r in subset])) if subset else None,
            selections=[dict(replicate=r["replicate"], **r["metrics"]["selection"]["spline"]["consensus"]) for r in subset])
    primary_vs_individuals = {s.name: paired(lambda m: m["selection"]["spline"]["consensus"]["mean"]-m["individuals"][s.name]["mean"])
                              for s in LIBRARY}
    result = dict(summary=summary, paired_comparisons=contrasts, score_mse_reductions=score_changes,
        worlds=worlds, primary_vs_individuals=primary_vs_individuals,
        failures=[r for r in rows if r["status"] != "ok"],
        max_reference_half_width=max((r["metrics"]["numerical"]["max_paired_half_width"] for r in good), default=None),
        elapsed_fit_seconds=[r.get("fit_seconds") for r in rows],
        elapsed_total_seconds=[r["elapsed_seconds"] for r in rows],
        analysis_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_sha256=plan["source"]["sha256"], inference_valid=False, clinical_release=False)
    atomic_json(root/"analysis.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
