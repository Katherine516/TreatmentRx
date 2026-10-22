"""Recheck saved selections and report descriptive score/refit mechanisms.

No test-based winner is selected. Cross-world pooling below is an equal-world
simulation summary, not a patient-population effect or a confirmation test.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_mechanism import CANDIDATES
from treatmentrx.estimation.terminal_selection import select_repeated
from treatmentrx.feedback.terminal_selection import RULES, verify, verify_preservation
from treatmentrx.feedback.terminal_study import atomic_json, estimate, source_identity


def errors(values):
    return dict(estimate=estimate(values), mean_absolute=None if not values else statistics.mean(abs(v) for v in values),
                rmse=None if not values else math.sqrt(statistics.mean(v*v for v in values)))


def audit_record(directory, row):
    np = backend()
    audit = json.loads(gzip.decompress((directory/row["audit_file"]).read_bytes()))
    scores = np.asarray(audit["patient_scores"])
    fresh = np.asarray(audit["fresh_audit_scores"])
    chosen, selection = select_repeated(scores)
    assert selection == audit["selection"]
    assert {k: CANDIDATES[v] for k, v in chosen.items()} == audit["selected"]
    assert len(set(audit["patient_ids"])) == len(audit["patient_ids"])
    assert not set(audit["patient_ids"]) & set(audit["score_audit_ids"])
    for repeat in range(scores.shape[0]):
        seen = []
        folds = [f for f in audit["folds"] if f["repeat"] == repeat]
        rollout = [f for f in audit["frozen_fold_records"] if f["repeat"] == repeat]
        assert abs(sum(f["weight"] for f in rollout)-1.) < 1e-12
        for fold in folds:
            assert not set(fold["training_ids"]) & set(fold["validation_ids"])
            seen.extend(fold["validation_ids"])
        assert sorted(seen) == sorted(audit["patient_ids"])
        for j, name in enumerate(CANDIDATES):
            saved = row["repeats"][repeat]["absolute"][name]
            assert abs(saved["score"]-float(scores[repeat, :, j].mean())) < 1e-10
            assert abs(saved["audit_score"]-float(fresh[repeat, :, j].mean())) < 1e-10
            assert abs(saved["fold_value"]-sum(f["weight"]*f["values"][name]["mean"] for f in rollout)) < 1e-10
    for rule, j in chosen.items():
        value = row["selectors"][rule]
        expected = row["repeats"][0] if rule == "original" else row["candidates"]
        assert value["selected"] == CANDIDATES[j]
        assert value["decomposition"] == {scale: expected[scale][CANDIDATES[j]] for scale in ("absolute", "contrast")}
        assert abs(value["gain"]["mean"]-expected["contrast"][CANDIDATES[j]]["refit_value"]) < 1e-10
    for block in [row["candidates"]]+row["repeats"]:
        for scale in ("absolute", "contrast"):
            for value in block[scale].values():
                assert abs(value["total_gap"]-value["score_error"]+value["refit_shift"]) < 1e-10


def analyze(root):
    root = Path(root)
    output = dict(preserved_files=verify_preservation(root), phases={}, clinical_release=False,
                  cross_world_pooling="equal-world descriptive summary, not a population estimand")
    plan = json.loads((root/"locked_plan.json").read_text())
    assert source_identity() == plan["source"]
    for phase in ("diagnostic", "independent"):
        directory = root/phase
        if not (directory/"checksums.json").exists():
            continue
        summary = verify(directory)
        rows = [json.loads(p.read_text()) for p in sorted((directory/"workers").glob("*.json"))]
        good = [r for r in rows if r["status"] == "completed"]
        for row in good:
            audit_record(directory, row)
        result = dict(expected=summary["expected"], attempted=summary["attempted"], failed=summary["failed"],
                      audits_checked=len(good), numerical_pass=summary["numerical_pass"], selectors={})
        for rule in RULES:
            selected = [r["selectors"][rule] for r in good]
            switched = [r for r in selected if r["switched"]]
            result["selectors"][rule] = dict(
                gain=estimate([r["gain"]["mean"] for r in selected]),
                switches=len(switched), harmful_point=sum(r["harmful_switch_point"] for r in selected),
                harmful_resolved=sum(r["harmful_switch_resolved"] for r in selected),
                changed_from_original=sum(r["selectors"][rule]["selected"] != r["selectors"]["original"]["selected"] for r in good),
                selected_errors={scale: {m: errors([r["decomposition"][scale][m] for r in selected])
                    for m in ("score_error", "audit_error", "refit_shift", "score_minus_audit")}
                    for scale in ("absolute", "contrast")},
                switched_errors={m: errors([r["decomposition"]["contrast"][m] for r in switched])
                    for m in ("score_error", "audit_error", "refit_shift", "score_minus_audit")})
        result["fixed_candidate_errors"] = {c: {m: errors([r["candidates"]["contrast"][c][m] for r in good])
            for m in ("score_error", "audit_error", "refit_shift")} for c in CANDIDATES}
        result["first_partition_candidate_errors"] = {c: {m: errors([r["repeats"][0]["contrast"][c][m] for r in good])
            for m in ("score_error", "audit_error", "refit_shift")} for c in CANDIDATES}
        result["versus_original"] = {}
        for rule in RULES:
            gains = [r["selectors"][rule]["versus_original"]["mean"] for r in good]
            result["versus_original"][rule] = dict(estimate=estimate(gains),
                wins=sum(v > 1e-12 for v in gains), losses=sum(v < -1e-12 for v in gains),
                ties=sum(abs(v) <= 1e-12 for v in gains))
        if phase == "diagnostic":
            result["same_cohort_seed_changes"] = {c: errors([r["same_cohort_seed_shift"][c]["mean"] for r in good]) for c in CANDIDATES}
        output["phases"][phase] = result
    output["analysis_script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    atomic_json(root/"analysis.json", output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    result = analyze(args.root)
    print(json.dumps(result, indent=2))
