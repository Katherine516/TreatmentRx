"""Versioned reference-only repair; preserves all policies and reserved seeds."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from treatmentrx.feedback.terminal_mechanism import report, run, verify
from treatmentrx.feedback.terminal_study import atomic_json, source_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--amendment", required=True)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    old, root = Path(args.original), Path(args.output)
    original = verify(old/"mechanism")
    if not original["complete"] or original["failed"] or original["numerical_pass"]:
        raise ValueError("Expected a completed, reference-blocked initial phase")
    if any((old/p).exists() for p in ("development", "independent")):
        raise ValueError("Reserved later phases must remain unexposed")
    original_rows = {p.name: json.loads(p.read_text()) for p in (old/"mechanism/workers").glob("*.json")}
    if not all(r["fixed_single_control_pass"] and
               abs(r["reference_error"]) <= 6*r["values"]["oracle"]["mcse"]+1e-12 and
               all(v["mean"] >= -6*v["mcse"]-1e-12 for v in r["oracle_regrets"].values())
               for r in original_rows.values()):
        raise ValueError("A non-reference failure also needs investigation")
    plan = json.loads((old/"locked_plan.json").read_text())
    if plan["source"] != source_identity():
        raise ValueError("Learning source must remain unchanged")
    plan["configs"][0]["reference_draws"] = 16384
    plan["amendment"] = dict(version="reference-precision-v2", path=str(Path(args.amendment).resolve()),
                             sha256=hashlib.sha256(Path(args.amendment).read_bytes()).hexdigest(),
                             original_checksums_sha256=hashlib.sha256((old/"mechanism/checksums.json").read_bytes()).hexdigest(),
                             reused_mechanism_seeds=True, no_learning_change=True)
    root.mkdir(parents=True, exist_ok=True)
    path = root/"locked_plan.json"
    if path.exists() and json.loads(path.read_text()) != plan:
        raise ValueError("Amended execution plan changed")
    atomic_json(path, plan)
    try:
        for config in plan["configs"]:
            if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in plan["prior_hashes"].items()):
                raise ValueError("Prior completed study changed")
            atomic_json(root/"status.json", dict(phase=config["phase"], state="running"))
            approval = dict(config=config, source=plan["source"], primary=plan["primary"],
                            amendment=plan["amendment"], earlier_phases_verified=True)
            result = run(root/config["phase"], config, args.jobs, approval)
            (root/(config["phase"].upper()+"_RESULTS.md")).write_text(report(result))
            if not result["numerical_pass"]:
                raise ValueError("Numerical gate failed; later phases not launched")
            if config["phase"] == "mechanism":
                for name, before in original_rows.items():
                    after = json.loads((root/"mechanism/workers"/name).read_text())
                    for field in ("seeds", "values", "differences", "oracle_regrets", "audit_sha256"):
                        if after[field] != before[field]:
                            raise ValueError(f"Reference repair changed learned-policy result: {name}/{field}")
                atomic_json(root/"matched_repair.json", dict(passed=True, datasets=len(original_rows),
                            fields=["seeds", "values", "differences", "oracle_regrets", "audit_sha256"],
                            independent_replications_added=0))
        atomic_json(root/"status.json", dict(phase="complete", state="completed", clinical_release=False))
    except Exception as error:
        atomic_json(root/"status.json", dict(phase="blocked", state="failed", error=f"{type(error).__name__}: {error}"))
        raise


if __name__ == "__main__":
    main()
