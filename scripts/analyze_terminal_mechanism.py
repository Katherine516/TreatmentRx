"""Post-run descriptive analysis; never fits or selects a treatment policy."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from treatmentrx.feedback.terminal_mechanism import verify
from treatmentrx.feedback.terminal_study import atomic_json, estimate, source_identity


def analyze(root):
    root = Path(root)
    plan = json.loads((root/"locked_plan.json").read_text())
    if plan["source"] != source_identity():
        raise ValueError("Use the matching frozen source")
    summaries = {phase: verify(root/phase) for phase in ("mechanism", "development", "independent")}
    if not all(s["numerical_pass"] for s in summaries.values()):
        raise ValueError("All scheduled phases must qualify before final analysis")
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != sha for p, sha in plan["prior_hashes"].items()):
        raise ValueError("Previous study changed")
    worlds, verified_audits = {}, 0
    for path in sorted((root/"independent/workers").glob("*.json")):
        row = json.loads(path.read_text())
        payload = (root/"independent"/row["audit_file"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != row["audit_sha256"]:
            raise ValueError("Audit hash mismatch")
        audit = json.loads(gzip.decompress(payload))
        candidate_names = audit["candidates"]
        selected = candidate_names.index(audit["selected"])
        oof_gain = sum(scores[selected]-scores[0] for scores in audit["patient_scores"])/len(audit["patient_scores"])
        observed_gain = row["differences"]["nested_selector"]["mean"]
        single = row["values"]["selected_single"]["mean"]
        candidate_gains = {name: row["values"][name]["mean"]-single for name in candidate_names}
        # The maximum uses the assessment outcomes: descriptive only, never an
        # independently assessed oracle selector or a deployable procedure.
        candidate_maximum = max(candidate_gains.values())
        record = dict(replicate=row["replicate"], selected=audit["selected"],
                      unpenalized_selected=audit["unpenalized_selected"],
                      selected_single_learner=audit["final_audit"]["global_fit"]["library"][
                          audit["final_audit"]["global_fit"]["selected"]["repeated_single"]]["name"],
                      oof_training_gain=oof_gain, independent_gain=observed_gain,
                      apparent_score_gap=oof_gain-observed_gain,
                      assessment_maximum_candidate_gain=candidate_maximum,
                      assessment_maximum_minus_selected=candidate_maximum-observed_gain,
                      candidate_gains=candidate_gains)
        worlds.setdefault(row["world"], []).append(record)
        verified_audits += 1
    output = {}
    for world, rows in worlds.items():
        names = rows[0]["candidate_gains"]
        output[world] = dict(
            datasets=len(rows),
            selected_single_counts={name: sum(r["selected_single_learner"] == name for r in rows)
                                    for name in sorted({r["selected_single_learner"] for r in rows})},
            unpenalized_counts={name: sum(r["unpenalized_selected"] == name for r in rows) for name in names},
            wins=sum(r["independent_gain"] > 1e-12 for r in rows),
            losses=sum(r["independent_gain"] < -1e-12 for r in rows),
            ties=sum(abs(r["independent_gain"]) <= 1e-12 for r in rows),
            worst_gain=min(r["independent_gain"] for r in rows),
            summaries={metric: estimate([r[metric] for r in rows]) for metric in (
                "oof_training_gain", "independent_gain", "apparent_score_gap",
                "assessment_maximum_candidate_gain", "assessment_maximum_minus_selected")},
            rows=rows)
    return dict(source_sha256=source_identity()["sha256"], prior_hashes_unchanged=True,
                verified_independent_audits=verified_audits, groups=output,
                exploratory=True, clinical_release=False,
                note="Apparent score gap mixes selection optimism, smaller-fold training effects and finite simulation error. Assessment maxima use evaluation outcomes, are upward biased, and are not independently validated policy-selection performance.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    atomic_json(Path(args.output), analyze(args.root))
