"""Run the authorized, frozen revision screen in order; never touch v1 output.

Use a copied/frozen source tree as cwd and PYTHONPATH. This is a one-shot study,
not a monitoring automation. A failed numerical screen stops the remaining work.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from treatmentrx.feedback.terminal_revision import run, verify
from treatmentrx.feedback.terminal_study import atomic_json, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS


def markdown(summary):
    lines = ["# Terminal ensemble revision results", "", "Research only; no clinical release or automatic superiority claim.",
             f"Phase: {summary['config']['phase']}. Completed records: {summary['attempted']}/{summary['expected']}; failures: {summary['failed']}.",
             f"Complete numerical qualification: {summary['numerical_pass']}.", "",
             "Differences are relative to the v1-style OOF-selected single learner; parentheses contain across-dataset MCSE.", "",
             "| Scenario | N | Legacy vote | Regularized vote (primary) | Backward vote | Backward contrast |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for key, group in summary["groups"].items():
        if not group["completed"]:
            continue
        world, n = key.split("/N")
        cells = []
        for name in ("legacy_vote", "regularized_vote", "backward_vote", "backward_contrast"):
            v = group["differences"][name]
            se = "unavailable" if v["mcse"] is None else f"{v['mcse']:.4f}"
            cells.append(f"{v['mean']:+.4f} ({se})")
        lines.append("| " + " | ".join([world, n]+cells) + " |")
    lines += ["", "Headroom benchmarks use simulator information for diagnosis only and are evaluated on a separate sample.",
              "The full summary retains every base learner, repeated selected single, equal voting, oracle regret and failures.",
              "Small development/sensitivity screens are not efficacy claims. Independent precision and power planning must be reported separately.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--baseline-manifest", required=True)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    baseline = Path(args.baseline_manifest)
    pin = dict(path=str(baseline.resolve()), sha256=hashlib.sha256(baseline.read_bytes()).hexdigest())
    provenance = dict(source=source_identity(), baseline_manifest=pin,
                      script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    manifest_path = root/"pipeline_manifest.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != provenance:
        raise ValueError("Pipeline provenance changed")
    atomic_json(manifest_path, provenance)
    base = dict(worlds=list(WORLDS), sizes=[1000], folds=5, repeats=2,
                random_draws=32, headroom_n=8000, evaluation_n=4000)
    configs = [dict(base, phase="development", replicates=4),
               dict(base, phase="sensitivity", sizes=[500, 2000], replicates=2),
               dict(base, phase="independent", replicates=20)]
    plan_path = root/"locked_plan.json"
    plan = dict(configs=configs, primary="regularized_vote", clinical_release=False,
                authorization="User requested implementation and evaluation; no clinical/professor approval implied")
    if plan_path.exists() and json.loads(plan_path.read_text()) != plan:
        raise ValueError("Locked revision plan changed")
    atomic_json(plan_path, plan)
    try:
        for config in configs:
            if hashlib.sha256(baseline.read_bytes()).hexdigest() != pin["sha256"]:
                raise ValueError("Original independent evaluation manifest changed")
            directory = root/config["phase"]
            atomic_json(root/"status.json", dict(phase=config["phase"], state="running", clinical_release=False))
            approval = (dict(config=config, source_sha256=provenance["source"]["sha256"], approved=True,
                             development_verified=True, sensitivity_verified=True,
                             primary="regularized_vote", no_adaptive_method_selection=True)
                        if config["phase"] == "independent" else None)
            result = verify(directory) if (directory/"checksums.json").exists() else run(directory, config, args.jobs, approval)
            (root/(config["phase"].upper()+"_RESULTS.md")).write_text(markdown(result))
            if not result["numerical_pass"]:
                raise ValueError(f"{config['phase']} did not pass numerical qualification; no next-phase launch")
        atomic_json(root/"status.json", dict(phase="complete", state="completed", clinical_release=False,
                                             superiority_claim=False, source_sha256=provenance["source"]["sha256"]))
    except Exception as error:
        atomic_json(root/"status.json", dict(phase="blocked", state="failed", error=f"{type(error).__name__}: {error}", clinical_release=False))
        raise


if __name__ == "__main__":
    main()
