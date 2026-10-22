"""Read-only exploratory action-complementarity audit of saved revision fits.

Histories are regenerated from recorded synthetic seeds, not refitted. Oracle
continuation costs at randomized histories are diagnostics, not complete-policy
values. This analysis never chooses model weights or consumes new training data.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import statistics

from treatmentrx.feedback.terminal_study import source_identity
from treatmentrx.simulation.terminal_revision import generate, target_for, values


def analyze(directory):
    directory = Path(directory)
    manifest = json.loads((directory/"manifest.json").read_text())
    if manifest["source"] != source_identity():
        raise ValueError("Use the matching frozen source to regenerate histories")
    records = []
    for path in sorted((directory/"workers").glob("*.json")):
        record = json.loads(path.read_text())
        if record["status"] != "completed":
            continue
        payload = (directory/record["audit_file"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != record["audit_sha256"]:
            raise ValueError("Patient audit checksum mismatch")
        audit = json.loads(gzip.decompress(payload))["global_fit"]
        target = target_for(record["world"])
        cohort = generate(record["n"], record["seeds"]["train"], target)
        if audit["patient_ids"] != [p.patient_id for p in cohort]:
            raise ValueError("Regenerated patient ordering differs from saved scores")
        names = [s["name"] for s in audit["library"]]
        reference = names.index("q_nonlinear")
        groups = {}
        for t in range(4):
            for region in ("negative_x", "positive_x"):
                totals = dict(count=0, everyone_wrong=0, recoverable_nonlinear_errors=0,
                              nonlinear_error=0, recoverable_cost=0., regrets=[0.]*len(names))
                for predictions in audit["proposals"]:
                    for i, patient in enumerate(cohort):
                        h = patient.histories[t]
                        if (h.x < 0) != (region == "negative_x"):
                            continue
                        truth = values(target, h, t)
                        best = max(truth)
                        costs = [best-truth[a] for a in predictions[i][t]]
                        recoverable = costs[reference] > 1e-12 and min(costs) <= 1e-12
                        totals["count"] += 1
                        totals["everyone_wrong"] += int(min(costs) > 1e-12)
                        totals["nonlinear_error"] += int(costs[reference] > 1e-12)
                        totals["recoverable_nonlinear_errors"] += int(recoverable)
                        totals["recoverable_cost"] += costs[reference] if recoverable else 0.
                        totals["regrets"] = [a+b for a, b in zip(totals["regrets"], costs)]
                count = totals.pop("count")
                groups[f"stage{t}/{region}"] = dict(
                    histories_per_repeat=count/len(audit["proposals"]),
                    rates={k: v/count for k, v in totals.items() if k != "regrets"},
                    learner_conditional_regret=dict(zip(names, [v/count for v in totals["regrets"]])))
        records.append(dict(world=record["world"], n=record["n"], replicate=record["replicate"], groups=groups))
    output = {}
    for world, n in sorted({(r["world"], r["n"]) for r in records}):
        rows = [r for r in records if (r["world"], r["n"]) == (world, n)]
        output[f"{world}/N{n}"] = dict(
            datasets=len(rows),
            groups={g: dict(rates={k: statistics.mean(r["groups"][g]["rates"][k] for r in rows)
                                  for k in rows[0]["groups"][g]["rates"]},
                            learner_conditional_regret={k: statistics.mean(r["groups"][g]["learner_conditional_regret"][k] for r in rows)
                                                        for k in rows[0]["groups"][g]["learner_conditional_regret"]})
                    for g in rows[0]["groups"]})
    return dict(exploratory=True, source_sha256=manifest["source"]["sha256"],
                note="OOF action costs under optimal continuation at randomized histories; not full-policy value or a deployable oracle selector. Repeats are averaged, not independent patients.",
                results=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    args = parser.parse_args()
    print(json.dumps(analyze(args.directory), indent=2))
