"""Finish the authorized synthetic study in order, without clinical promotion.

Use the frozen study worktree as cwd and PYTHONPATH. Waits for a separately
running pilot and verified tests, verifies its records, sizes and runs an
independent study. This is a one-shot local process, not a recurring automation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import time

from treatmentrx.feedback.terminal_study import (
    atomic_json, confirmation_plan, environment, run, source_identity, summarize,
)


def verify_study(directory):
    directory = Path(directory)
    checksums = json.loads((directory / "checksums.json").read_text())
    expected = {"manifest.json", "summary.json"} | {
        str(p.relative_to(directory)) for p in (directory / "workers").glob("*.json")}
    if set(checksums) != expected:
        raise ValueError("Incomplete/extra entries in study checksum manifest")
    for name, checksum in checksums.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch: {name}")
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["source"] != source_identity() or manifest["environment"] != environment():
        raise ValueError("Study source/environment differs from the frozen execution context")
    saved = json.loads((directory / "summary.json").read_text())
    records = [json.loads(p.read_text()) for p in sorted((directory / "workers").glob("*.json"))]
    if summarize(records, manifest["config"]) != saved:
        raise ValueError("Independent re-summarization disagrees with saved results")
    return saved


def report(summary, desired_mcse=None):
    lines = ["# Independent terminal-policy evaluation", "",
             "Research only; no clinical promotion or automatic superiority claim.", "",
             f"Attempted: {summary['attempted']}; expected: {summary['expected']}; failed: {summary['failed']}.",
             f"Numerical checks passed: {summary['numerical_pass']}.", "",
             "| World | Ensemble value | Difference vs selected single (MCSE) | Difference vs equal vote (MCSE) |",
             "| --- | ---: | ---: | ---: |"]
    for world, result in summary["worlds"].items():
        if not result["completed"]:
            lines.append(f"| {world} | unavailable | unavailable | unavailable |")
            continue
        single = result["ensemble_differences"]["selected_single"]
        equal = result["ensemble_differences"]["equal_vote"]
        def format_difference(s):
            se = "unavailable" if s["mcse"] is None else f"{s['mcse']:.4f}"
            return f"{s['mean']:+.4f} ({se})"
        lines.append(f"| {world} | {result['values']['ensemble']['mean']:.4f} | "
                     f"{format_difference(single)} | {format_difference(equal)} |")
    if desired_mcse is not None:
        precision = precision_result(summary, desired_mcse)
        lines += ["", f"Requested maximum paired MCSE: {desired_mcse}; achieved: {precision['max_mcse']}; "
                  f"all eligible comparisons meet target: {precision['passed']}."]
    lines += ["", "MCSE describes simulation precision across independent training datasets, not a patient-level interval.",
              "Full JSON contains comparisons with every learner, fixed policies and the oracle, plus failures and weights.",
              "A numerically valid experiment may find no ensemble advantage. Do not convert simulation success into clinical authorization.",
              "Real-data feasibility remains unreviewed and no real cohort has been supplied.", ""]
    return "\n".join(lines)


def precision_result(summary, desired_mcse):
    values = [stats["mcse"] for result in summary["worlds"].values()
              for name, stats in result["ensemble_differences"].items()
              if name != "oracle" and not name.startswith("fixed_")]
    valid = bool(values) and all(value is not None for value in values)
    maximum = max(values) if valid else None
    return dict(max_mcse=maximum, target=desired_mcse,
                passed=bool(summary["all_complete"] and valid and maximum <= desired_mcse))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", required=True)
    parser.add_argument("--confirmation", required=True)
    parser.add_argument("--validation", required=True)
    parser.add_argument("--status-dir", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--mcse", type=float, default=.02)
    parser.add_argument("--max-replicates", type=int, default=2000)
    args = parser.parse_args()
    status_dir = Path(args.status_dir)
    status_dir.mkdir(parents=True, exist_ok=True)
    lock = status_dir / "followthrough.lock"
    with lock.open("x"):
        pass
    provenance = dict(helper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      frozen_source_sha256=source_identity()["sha256"], clinical_release=False)
    def status(phase, **details):
        atomic_json(status_dir / "pipeline_status.json", dict(provenance, phase=phase, **details))
    try:
        status("waiting_for_pilot_and_validation")
        # Check at most once per 30 seconds; no repeated fitting or seed reuse.
        for _ in range(1440):
            if (Path(args.pilot) / "checksums.json").exists() and Path(args.validation).exists():
                break
            time.sleep(30)
        else:
            raise RuntimeError("Pilot/validation did not finish within 12 hours")
        validation = json.loads(Path(args.validation).read_text())
        if validation.get("passed") is not True or validation.get("source_sha256") != provenance["frozen_source_sha256"]:
            raise ValueError("Validation did not pass for this frozen source")
        pilot = verify_study(args.pilot)
        plan = confirmation_plan(pilot, args.mcse)
        count = sum(plan["config"]["replicates_by_world"].values())
        if count > args.max_replicates:
            status("sizing_requires_review", required_replicates=count, maximum=args.max_replicates, plan=plan)
            return
        # The user's request authorizes implementation and independent synthetic
        # evaluation. This records an execution review, never professor/IRB approval.
        plan.update(approved_for_execution=True,
                    execution_review="Complete pilot, checksums, re-summarization, source/environment, tests and local workload cap verified; user authorized implementation in order")
        plan_path = status_dir / "confirmation_plan.json"
        if plan_path.exists() and json.loads(plan_path.read_text()) != plan:
            raise ValueError("Refusing to replace a different frozen confirmation plan")
        atomic_json(plan_path, plan)
        status("independent_evaluation_running", required_replicates=count, confirmation_dir=args.confirmation)
        run(args.confirmation, plan["config"], args.jobs, plan)
        confirmed = verify_study(args.confirmation)
        (status_dir / "INDEPENDENT_RESULTS.md").write_text(report(confirmed, args.mcse))
        status("completed" if confirmed["numerical_pass"] else "evaluation_failed",
               attempted=confirmed["attempted"], failures=confirmed["failed"],
               numerical_pass=confirmed["numerical_pass"], confirmation_dir=args.confirmation,
               precision=precision_result(confirmed, args.mcse),
               superiority_claim=False, real_data_status="blocked: no cohort or clinical/scientific review")
    except Exception as error:
        status("blocked", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        lock.unlink()


if __name__ == "__main__":
    main()
