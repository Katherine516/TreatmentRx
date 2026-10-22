"""Reconstruct frozen screen results without refitting or choosing a test winner."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import re

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_precision import SCORE_METHODS
from treatmentrx.feedback.terminal_precision import preservation, verify_phase
from treatmentrx.feedback.terminal_study import atomic_json, estimate, source_identity


def stratified(rows, getter):
    """Fixed eight-world mean; MCSE uses within-world independent cohort draws."""
    np = backend()
    from treatmentrx.simulation.terminal_revision import WORLDS
    groups = {w: [float(getter(r)) for r in rows if r["world"] == w] for w in WORLDS}
    if any(not v for v in groups.values()):
        return dict(mean=None, mcse=None, reason="An entire world is missing")
    mean = float(np.mean([np.mean(v) for v in groups.values()]))
    se = (math.sqrt(sum(float(np.var(v, ddof=1))/len(v) for v in groups.values()))/len(groups)
          if all(len(v) > 1 for v in groups.values()) else None)
    return dict(mean=mean, mcse=se, per_world_n={w: len(v) for w, v in groups.items()})


def analyze(root):
    np = backend()
    root = Path(root)
    plan = json.loads((root/"plan.json").read_text())
    if source_identity() != plan["source"]:
        raise ValueError("Use the frozen source for analysis")
    result = dict(source_sha256=plan["source"]["sha256"], preserved_files=preservation(root),
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), phases={})
    for phase in plan["phases"]:
        summary = verify_phase(root, phase, plan)
        rows = [json.loads(p.read_text()) for p in sorted((root/phase/"records").glob("*.json"))]
        good = [r for r in rows if r["status"] == "ok"]
        extra = dict(successful=summary["successful"], failed=summary["failed"], numerical_pass=summary["numerical_pass"])
        extra["aggregation_gain"] = estimate([r["comparisons"]["1000"]["aggregation_gain"]["mean"] for r in good])
        extra["stratified_aggregation_gain"] = stratified(good, lambda r: r["comparisons"]["1000"]["aggregation_gain"]["mean"])
        extra["stratified_gain_vs_single"] = {kind: stratified(good, lambda r:
            r["comparisons"]["1000"][kind+"_0"]["mean"]) for kind in ("rich", "aggregate")}
        extra["directional_size_changes"] = {kind: dict(
            signed_change=stratified(good, lambda r: r["shifts"]["1000"][kind]["mean"]),
            mean_negative_change_magnitude=stratified(good, lambda r: max(0., -r["shifts"]["1000"][kind]["mean"])),
            negative_count=sum(r["shifts"]["1000"][kind]["mean"] < -1e-12 for r in good),
            below_two_rollout_mcse=sum(r["shifts"]["1000"][kind]["mean"] <
                                      -2*r["shifts"]["1000"][kind]["mcse"] for r in good))
            for kind in ("rich", "aggregate")}
        for metric, field in (("seed", "stability"), ("size", "shifts")):
            extra[metric+"_paired_absolute_change_reduction"] = estimate([
                abs(r[field]["1000"]["rich"]["mean"])-abs(r[field]["1000"]["aggregate"]["mean"]) for r in good])
            extra[metric+"_stratified_absolute_change_reduction"] = stratified(good, lambda r:
                abs(r[field]["1000"]["rich"]["mean"])-abs(r[field]["1000"]["aggregate"]["mean"]))
            # Sensitivity diagnostic: remove the known rollout-variance component
            # from squared seed/size differences, not from their absolute values.
            extra[metric+"_noise_adjusted_squared_change"] = {kind: stratified(good, lambda r:
                r[field]["1000"][kind]["mean"]**2-r[field]["1000"][kind]["mcse"]**2)
                for kind in ("rich", "aggregate")}
        extra["score_comparisons"] = {}
        for method in SCORE_METHODS[1:]:
            extra["score_comparisons"][method] = {}
            for candidate in ("rich", "aggregate"):
                old = np.asarray([r["precision"]["legacy"][candidate]["contrast_error"] for r in good])
                new = np.asarray([r["precision"][method][candidate]["contrast_error"] for r in good])
                extra["score_comparisons"][method][candidate] = dict(
                    squared_error_difference=estimate((new*new-old*old).tolist()),
                    absolute_error_difference=estimate((np.abs(new)-np.abs(old)).tolist()),
                    selection_value_difference=estimate([r["precision"][method]["selection"]["mean"]-
                                                        r["precision"]["legacy"]["selection"]["mean"] for r in good]))
        extra["matched_paths"] = {}
        for j, name in enumerate(("selected_single", "rich", "aggregate")):
            paths = []
            for r in good:
                with gzip.open(root/phase/"audits"/f'{r["world"]}_{r["replicate"]}.json.gz', "rt") as handle:
                    audit = json.load(handle)
                # Every scorer must retain exactly the same realized paths.
                counts = [a["matched_paths"] for a in audit["scores"].values()]
                if any(c != counts[0] for c in counts):
                    raise ValueError("Scoring changed policy path support")
                paths.append(counts[0][j])
            extra["matched_paths"][name] = dict(summary=estimate(paths), minimum=min(paths) if paths else None,
                                               maximum=max(paths) if paths else None)
        extra["maximum_reference_half_width"] = max((r["numerical"]["max_paired_half_width"] for r in good), default=None)
        result["phases"][phase] = extra
    log = root/"full_regression.log"
    if log.exists():
        text = log.read_text()
        match = re.search(r"Ran (\d+) tests in ([0-9.]+)s\s+OK\s*$", text)
        result["regression"] = dict(complete_and_passed=bool(match),
             tests=int(match[1]) if match else None, seconds=float(match[2]) if match else None,
             log_sha256=hashlib.sha256(log.read_bytes()).hexdigest())
    repo = Path(__file__).resolve().parents[1]
    pinned = json.loads((root/"test_sources.json").read_text())
    if any(hashlib.sha256((repo/name).read_bytes()).hexdigest() != sha for name, sha in pinned.items()):
        raise ValueError("Test sources changed during regression")
    result["test_sources_unchanged"] = len(pinned)
    result["clinical_release"] = False
    atomic_json(root/"analysis.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.root), indent=2))
