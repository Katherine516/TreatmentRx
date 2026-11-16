"""Recover only an interrupted, unsaved audit phase in a separate output root.

Use the original study's archived source on PYTHONPATH. Completed assessments
and all historical artifacts remain untouched. This is operational recovery,
not a new statistical protocol, a replacement cohort, or permission to retry a
recorded failed audit. The exact original seeds and frozen fits are reused.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import shutil

from treatmentrx.feedback import terminal_score_audit as audit


def validate_origin(origin):
    origin = Path(origin).resolve()
    manifest = json.loads((origin/"protocol.json").read_text())
    if audit.source_identity() != manifest["source"] or audit.environment() != manifest["environment"]:
        raise ValueError("Original archived source and pinned environment required")
    if audit.digest((origin/"snapshot/docs"/audit.PROTOCOL).read_text()) != manifest["protocol_digest"]:
        raise ValueError("Original frozen protocol differs")
    if (origin/"summary.json").exists() or list((origin/"cohorts").glob("*/audit*")):
        raise ValueError("Never recover over a completed, failed or partially saved audit")
    config = manifest["config"]
    expected = {f"{w}_{r:03d}" for w in config["worlds"] for r in range(config["replicates"])}
    if {p.name for p in (origin/"cohorts").iterdir()} != expected:
        raise ValueError("Incomplete or unexpected precision cohort inventory")
    records = []
    for name in sorted(expected):
        folder = origin/"cohorts"/name
        p = json.loads((folder/"precision.json").read_text())
        if p["status"] != "completed":
            raise ValueError("Never replace a failed precision task")
        for filename, key in (("frozen.pkl.gz", "checkpoint_sha256"),
                              ("cv.npz", "cv_sha256"), ("assessment.npz", "assessment_sha256")):
            if audit.file_hash(folder/filename) != p[key]:
                raise ValueError("Original precision artifact checksum differs")
        records.append(p)
    phase = audit.summarize(records, [], config)
    if phase != json.loads((origin/"precision_summary.json").read_text()):
        raise ValueError("Original precision summary does not reconstruct")
    before = json.loads((origin/"preserved_before.json").read_text())
    if any(not Path(p).is_file() or audit.file_hash(p) != h for p, h in before.items()):
        raise ValueError("Pre-study historical artifact changed")
    return manifest, records


def recover(origin, destination, jobs=4):
    origin, out = Path(origin).resolve(), Path(destination).resolve()
    if out.exists() or out.parent != origin.parent or not 1 <= jobs <= 4:
        raise ValueError("New sibling output root and one to four workers required")
    manifest, precision = validate_origin(origin)
    before = audit.artifact_hashes(origin.parent)
    out.mkdir()
    shutil.copytree(origin/"snapshot", out/"snapshot", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(origin/"protocol.json", out/"protocol.json")
    shutil.copy2(origin/"precision_summary.json", out/"precision_summary.json")
    shutil.copy2(__file__, out/"recovery_runner.py")
    audit.atomic_json(out/"preserved_before.json", before)
    audit.atomic_json(out/"recovery.json", dict(
        date="2026-10-25", original_root=str(origin), original_protocol_sha256=audit.file_hash(origin/"protocol.json"),
        reason="Conversation/process interruption after all precision results, before any audit result was saved",
        planned_audit_records=len(precision), prior_saved_audit_records=0,
        prior_missing_audit_records=len(precision), prior_started_tasks="unknown",
        interruption_excluded_from_statistical_failure_count=True,
        no_outcome_based_retry=True, no_refitting=True, same_seeds=True,
        note="Operational interruption retained here; zero saved scientific failures were replaced."))
    config = manifest["config"]
    tasks = []
    for p in precision:
        name = f"{p['world']}_{p['replicate']:03d}"
        folder = out/"cohorts"/name
        folder.mkdir(parents=True)
        for filename in ("precision.json", "frozen.pkl.gz", "cv.npz", "assessment.npz"):
            shutil.copy2(origin/"cohorts"/name/filename, folder/filename)
            if audit.file_hash(folder/filename) != audit.file_hash(origin/"cohorts"/name/filename):
                raise ValueError("Recovery copy differs from immutable original")
        tasks.append(("development", p["world"], p["replicate"], config, str(folder)))
    print("Eight completed assessments preserved; recovering only unsaved fixed-policy audits", flush=True)
    try:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            records = list(pool.map(audit.audit_task, tasks))
        audit.atomic_json(out/"summary.json", audit.summarize(precision, records, config))
    finally:
        after = audit.artifact_hashes(origin.parent)
        changed = [p for p, h in before.items() if after.get(p) != h]
        added = [p for p in after.keys()-before.keys() if out not in Path(p).parents]
        audit.atomic_json(out/"preservation.json", dict(checked=len(before), changed=changed,
                                                       added_outside=added, passed=not changed and not added))
        if changed or added:
            raise RuntimeError("Historical artifact preservation failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("destination")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    recover(args.origin, args.destination, args.jobs)
