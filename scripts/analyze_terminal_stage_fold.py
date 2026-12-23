"""Reconstruct the new development screen; never write into completed studies."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_crossfit import NAMES
from treatmentrx.feedback import terminal_stage_fold as study
from treatmentrx.feedback.terminal_study import atomic_json
from treatmentrx.feedback.terminal_precision import paired


def terminal_control(design):
    """Exact last-stage nuisance substitution, leaving earlier fitted Q unchanged.

Its effect on DR is (W2-W3)*(Qhat3-Qtrue3)(H3,d3). On matched
paths the observed and chosen actions coincide; unmatched paths have W3=0.
This uses all rows of the diagnostic first fold, not the eight-profile probe.
"""
    np = backend()
    trace = design["traces"][0]
    actions, weights = np.asarray(trace["actions"]), np.asarray(trace["weights"])
    error = np.asarray(design["conditional"]["terminal_error"])
    chosen_error = np.take_along_axis(error, actions[3, ..., None], axis=2)[..., 0]
    removed = (weights[2]-weights[3])*chosen_error
    score = np.asarray(trace["terms"]).sum(axis=0)
    controlled = score-removed
    reference = np.asarray(design["fold_outcomes"][0])
    return {name: dict(
        original=paired(score[:, j]-score[:, 0]),
        exact_terminal_control=paired(controlled[:, j]-controlled[:, 0]),
        removed_augmentation=paired(removed[:, j]-removed[:, 0]),
        original_error=float((score[:, j]-score[:, 0]).mean()-(reference[:, j]-reference[:, 0]).mean()),
        controlled_error=float((controlled[:, j]-controlled[:, 0]).mean()-(reference[:, j]-reference[:, 0]).mean()),
        patient_n=len(score), stage=3, integration_error=0.,
        future_policy_unchanged=True)
        for j, name in enumerate(NAMES[1:], 1)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    if (root/"analysis.json").exists():
        raise ValueError("Analysis already saved; do not overwrite completed results")
    plan = json.loads((root/"plan.json").read_text())
    study.check_source(root, plan)
    summary = study.verify(root, plan)
    np = backend()
    rows = [json.loads(p.read_text()) for p in sorted((root/"development/records").glob("*.json"))]
    analysis = []
    for row in rows:
        if row["status"] != "ok":
            continue
        with gzip.open(root/"development/audits"/f'{row["world"]}_{row["replicate"]}.json.gz', "rt") as handle:
            audit = json.load(handle)
        entry = dict(world=row["world"], replicate=row["replicate"],
                     timing=row["timing"], cache=audit["cache"], designs={})
        for k, design in audit["designs"].items():
            n, repeats = len(design["fit"]["patient_ids"]), plan["config"]["repeats"]
            terms = np.zeros((repeats, 5, n, len(NAMES)))
            actions = np.zeros((repeats, 4, n, len(NAMES)), dtype=int)
            for fold, trace in zip(design["fit"]["folds"], design["traces"]):
                terms[fold["repeat"]][:, fold["validation_indices"]] = trace["terms"]
                actions[fold["repeat"]][:, fold["validation_indices"]] = trace["actions"]
            delta = (terms-terms[:, :, :, :1]).mean(axis=0)
            entry["designs"][k] = {}
            for j, name in enumerate(NAMES[1:], 1):
                d = delta[:, :, j]
                score = row["metrics"][k]["scores"]["spline"][name]
                disagreements = actions[:, :, :, j] != actions[:, :, :, 0]
                first = np.where(disagreements.any(axis=1), disagreements.argmax(axis=1), 4)
                raw_delta = terms[:, :, :, j]-terms[:, :, :, 0]
                groups = {str(t) if t < 4 else "none": dict(
                    repeated_rows=int((first == t).sum()),
                    term_contributions=(raw_delta*(first == t)[:, None, :]).mean(axis=(0, 2)).tolist())
                    for t in range(5)}
                if not np.allclose(np.sum([g["term_contributions"] for g in groups.values()], axis=0),
                                   d.mean(axis=1), rtol=0, atol=1e-12):
                    raise ValueError("First-disagreement partition does not reconstruct terms")
                entry["designs"][k][name] = dict(
                    term_means=d.mean(axis=1).tolist(),
                    baseline_prediction_minus_F=float(d[0].mean()-score["fold_value"]),
                    covariance_of_patient_mean=(np.cov(d, ddof=1)/n).tolist(),
                    diagonal_variances=(d.var(axis=1, ddof=1)/n).tolist(),
                    total_variance=float(d.sum(axis=0).var(ddof=1)/n),
                    score_error=score["score_error"],
                    first_disagreement_along_recorded_histories=groups,
                    grouping_rows_are_not_independent_patients=True,
                    reconstruction_error=float(d[0].mean()-score["fold_value"]+d[1:].mean(axis=1).sum()-score["score_error"]))
            entry["designs"][k]["exact_terminal_control"] = terminal_control(design)
        analysis.append(entry)
    result = dict(summary=summary, datasets=analysis,
                  interpretation="Development diagnosis only; four independent cohorts, no confirmation")
    atomic_json(root/"analysis.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
