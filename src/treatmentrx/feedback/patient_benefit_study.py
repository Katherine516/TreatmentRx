"""Prespecified development screen for the opt-in synthetic benefit profile.

Writes a protocol before generating data, retains failures, and never releases
clinical recommendations. The small defaults are execution diagnostics, not a
powered coverage assessment. Simulator references enter feedback only.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist, mean, stdev

from treatmentrx.estimation.patient_benefit import (
    ACTION_SUPPORT_FLOOR, MIN_ACTION_COUNT, OBSERVATION_FLOOR,
    aligned_average, learn_policy, patient_bootstrap, select_model,
)
from treatmentrx.feedback.patient_benefit_reference import evaluate_reference
from treatmentrx.patient_benefit import BenefitState, BenefitTarget, fingerprint
from treatmentrx.simulation.patient_benefit import cohort, generate_complete, observe


PROBES = (
    ("moderate_seronegative", BenefitState((4.5, 25., 0., 0., 85., 28.))),
    ("active_seropositive", BenefitState((6., 42., 1., 1., 70., 40.))),
    ("lower_renal_function", BenefitState((5.5, 30., 0., 1., 46., 44.))),
)


@dataclass(frozen=True)
class StudyConfig:
    training_n: int = 1000
    selection_n: int = 240
    policy_n: int = 1000
    replications: int = 2
    bootstrap_replications: int = 19
    reference_draws: int = 4096
    seed: int = 620000

    def __post_init__(self):
        for name in ("training_n", "selection_n", "policy_n", "replications", "bootstrap_replications", "reference_draws"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 2:
                raise ValueError(f"{name} must be an integer of at least two")
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError("Nonnegative integer seed required")
        if self.replications >= 1000:
            raise ValueError("This seed partition supports fewer than 1000 outer replications")


def interval_diagnostic(point, bootstrap_values, reference, family_size, complete):
    """Keep numerical reference error distinct from estimated sampling error."""
    if not complete or len(bootstrap_values) < 2:
        return {"available": False, "reason": "incomplete_bootstrap", "se": None}
    se = stdev(bootstrap_values)
    if not math.isfinite(se) or se <= 0:
        return {"available": False, "reason": "degenerate_bootstrap", "se": None}
    critical = NormalDist().inv_cdf(1-.05/(2*family_size))
    lower, upper = point-critical*se, point+critical*se
    ref_lower, ref_upper = reference["mean"]-critical*reference["mc_se"], reference["mean"]+critical*reference["mc_se"]
    classification = ("reference_band_contained" if lower <= ref_lower and ref_upper <= upper else
                      "reference_band_disjoint" if ref_upper < lower or upper < ref_lower else
                      "reference_boundary_ambiguous")
    return {"available": True, "se": se, "lower": lower, "upper": upper,
            "contains_mc_mean": lower <= reference["mean"] <= upper,
            "reference_mc_band": [ref_lower, ref_upper], "reference_band_classification": classification,
            "scope": "experimental_normal_bootstrap_band_not_validated_95_percent_coverage"}


def observed_summary(data):
    visits = [v for p in data for v in p.visits]
    return {"patients": len(data), "observed_visits": len(visits),
            "clinical_events": dict(Counter(e for v in visits for e in v.events)),
            "followup": dict(Counter(v.followup for v in visits)),
            "counts_by_stage_action": {str(j): dict(Counter(v.action for v in visits if v.stage == j)) for j in range(3)}}


def score_fit(selected, models, bootstrap, bootstrap_info, references):
    rows = []
    for label, state in PROBES:
        for stage in range(3):
            ref = references[(label, stage)]
            predictions = {name: model.values(state, stage) for name, model in models.items()}
            predictions["selected"] = selected.values(state, stage)
            predictions["equal_aligned"] = aligned_average(tuple(models.values()), (1., 1.), state, stage)
            boot_values = [b.values(state, stage) for b in bootstrap]
            for pair in ref["pairs"]:
                a, b = pair["arm"], pair["comparator"]
                contrasts = {name: value[a]-value[b] for name, value in predictions.items()}
                reference = pair["patient_benefit"]
                rows.append({"profile": label, "stage": stage, "arm": a, "comparator": b,
                             "target_fingerprint": ref["target_fingerprint"],
                             "estimates": contrasts, "reference": reference,
                             "interval": interval_diagnostic(contrasts["selected"], [v[a]-v[b] for v in boot_values],
                                                             reference, len(ref["pairs"]), bootstrap_info["valid_for_interval_diagnostic"])})
    return rows


def summarize_fits(fits):
    result = []
    for assignment in ("randomized", "observational"):
        for loss in (0., .25):
            planned = [f for f in fits if f["assignment"] == assignment and f["loss_level"] == loss]
            successful = [f for f in planned if f["status"] == "fit_completed"]
            rows = [r for f in successful for r in f["contrasts"]]
            eligible = [r for r in rows if r["interval"]["available"]]
            # Families are within a profile/stage. They share fits; neither the
            # pair count nor the reference draw count is an independent n.
            families = []
            for fit in successful:
                for label, _ in PROBES:
                    for stage in range(3):
                        family = [r for r in fit["contrasts"] if r["profile"] == label and r["stage"] == stage]
                        available = all(r["interval"]["available"] for r in family)
                        families.append({"available": available,
                                         "contains_all_mc_means": all(r["interval"].get("contains_mc_mean", False) for r in family) if available else None})
            summary = {"assignment": assignment, "loss_level": loss,
                       "planned_fits": len(planned), "completed_point_fits": len(successful),
                       "failed_point_fits": len(planned)-len(successful),
                       "fits_with_complete_bootstrap": sum(f["bootstrap"]["valid_for_interval_diagnostic"] for f in successful),
                       "bootstrap_requested": sum(f["bootstrap"]["requested"] for f in successful),
                       "bootstrap_completed": sum(f["bootstrap"]["completed"] for f in successful),
                       "contrast_evaluations": len(rows), "intervals_available": len(eligible),
                       "reference_mean_containment_rate": mean(r["interval"]["contains_mc_mean"] for r in eligible) if eligible else None,
                       "reference_band_classifications": dict(Counter(r["interval"]["reference_band_classification"] for r in eligible)),
                       "families_planned": len(planned)*len(PROBES)*3,
                       "families_available": sum(f["available"] for f in families),
                       "family_containment_rate": mean(f["contains_all_mc_means"] for f in families if f["available"]) if any(f["available"] for f in families) else None,
                       "scope": "conditional_on_successful_fits_and_complete_bootstraps_not_release_evidence",
                       "selection_counts": dict(Counter(f["selection"]["selected"] for f in successful)),
                       "by_stage": []}
            for stage in range(3):
                stage_rows = [r for r in rows if r["stage"] == stage]
                metrics = {}
                for name in ("linear", "nonlinear", "equal_aligned", "selected"):
                    groups = {}
                    for row in stage_rows:
                        key = (row["profile"], row["arm"], row["comparator"])
                        groups.setdefault(key, []).append(row)
                    biases = [mean(r["estimates"][name]-r["reference"]["mean"] for r in group) for group in groups.values()]
                    spreads = [stdev(r["estimates"][name] for r in group) for group in groups.values() if len(group) > 1]
                    errors = [r["estimates"][name]-r["reference"]["mean"] for r in stage_rows]
                    metrics[name] = {"rmse_against_mc_mean": math.sqrt(mean(e*e for e in errors)) if errors else None,
                                     "profile_contrast_bias_rms": math.sqrt(mean(b*b for b in biases)) if biases else None,
                                     "empirical_fit_sd_rms": math.sqrt(mean(s*s for s in spreads)) if spreads else None}
                summary["by_stage"].append({"stage": stage, "point_metrics": metrics})
            result.append(summary)
    return result


def source_manifest():
    root = Path(__file__).resolve().parents[3]
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((root / "src/treatmentrx").rglob("*.py"))}


def run_study(output, config=StudyConfig()):
    output = Path(output)
    protocol_path = output.with_suffix(".protocol.json")
    progress_path = output.with_suffix(".progress.jsonl")
    if any(p.exists() for p in (output, protocol_path, progress_path)):
        raise ValueError("Study output already exists; use a new run name without overwriting evidence")
    output.parent.mkdir(parents=True, exist_ok=True)
    protocol = {"created_utc": datetime.now(timezone.utc).isoformat(), "config": asdict(config),
                "purpose": "development_execution_and_target_alignment_not_confirmatory_coverage",
                "source_sha256": source_manifest(),
                "assignment_scenarios": ["randomized", "observational"], "paired_loss_levels": [0., .25],
                "policy_seed": config.seed, "policy_assignment": "randomized", "policy_loss_level": .25,
                "training_seed_formula": "seed + 1000 + 10 * (assignment_index * replications + replicate)",
                "selection_seed_offset_from_training": 1, "bootstrap_seed_offset_from_training": 2,
                "reference_seed_formula": "seed + 100000 + 10 * profile_index + stage",
                "observation_seed_offset": 700000,
                "target": "total_remaining_patient_utility_three_stages_under_one_frozen_feasible_policy",
                "horizon_days": None, "policy_scope": "independent_myopic_anchor_not_optimal_DTR",
                "probes": [{"name": label, "state": asdict(state)} for label, state in PROBES],
                "models": ["linear_14_terms", "nonlinear_18_terms"],
                "selection": "independent_stage_zero_action_pair_sequential_pseudo_target_loss",
                "action_count_floor": MIN_ACTION_COUNT, "raw_assignment_floor": ACTION_SUPPORT_FLOOR,
                "estimated_observation_floor": OBSERVATION_FLOOR,
                "interval": "normal_patient_bootstrap_with_reselection_Bonferroni_within_profile_stage",
                "clinical_release": False, "recommended_action": None}
    protocol["fingerprint"] = fingerprint(protocol)
    with protocol_path.open("x") as stream:
        json.dump(protocol, stream, indent=2, allow_nan=False)
    report = {"protocol_fingerprint": protocol["fingerprint"], "config": asdict(config),
              "clinical_release": False, "recommended_action": None, "status": "development_only", "fits": []}
    try:
        policy = learn_policy(cohort(config.policy_n, config.seed, .25, "randomized"))
        target = BenefitTarget(policy.fingerprint)
        report["target"], report["policy"] = asdict(target), asdict(policy)
        references = {}
        for loss in (0., .25):
            references[loss] = {}
            for i, (label, state) in enumerate(PROBES):
                for stage in range(3):
                    references[loss][(label, stage)] = evaluate_reference(state, stage, policy, target,
                        config.reference_draws, config.seed+100000+10*i+stage, loss)
        report["references"] = [{"loss_level": loss, "profile": label, **ref}
                                for loss, refs in references.items() for (label, _), ref in refs.items()]
        report["primary_reference_invariant_to_observation"] = all(
            references[0.][key]["action_values"] == references[.25][key]["action_values"] for key in references[0.])
        if not report["primary_reference_invariant_to_observation"]:
            raise ArithmeticError("Observation process changed the patient-benefit reference")
        for ai, assignment in enumerate(("randomized", "observational")):
            for rep in range(config.replications):
                seed = config.seed+1000+10*(ai*config.replications+rep)
                full_train = generate_complete(config.training_n, seed, assignment)
                full_select = generate_complete(config.selection_n, seed+1, assignment)
                for loss in (0., .25):
                    record = {"assignment": assignment, "replicate": rep, "loss_level": loss,
                              "training_seed": seed, "selection_seed": seed+1, "bootstrap_seed": seed+2}
                    train, valid = observe(full_train, seed+700000, loss), observe(full_select, seed+700001, loss)
                    record["training_summary"], record["selection_summary"] = observed_summary(train), observed_summary(valid)
                    try:
                        selected, models, info = select_model(train, valid, policy)
                        bootstrap, boot_info = patient_bootstrap(train, valid, policy, config.bootstrap_replications, seed+2)
                        record.update(status="fit_completed", selection=info, bootstrap=boot_info,
                                      observation_diagnostics=selected.observation.diagnostics,
                                      contrasts=score_fit(selected, models, bootstrap, boot_info, references[loss]))
                    except (ValueError, ArithmeticError) as exc:
                        record.update(status="fit_failed", error=str(exc))
                    report["fits"].append(record)
                    with progress_path.open("a") as stream:
                        stream.write(json.dumps(record, allow_nan=False)+"\n")
                    print(f"{assignment} replicate={rep} loss={loss}: {record['status']}", flush=True)
        report["summary"] = summarize_fits(report["fits"])
    except (ValueError, ArithmeticError) as exc:
        report.update(status="study_failed", error=str(exc))
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="artifacts/patient_benefit_development.json")
    for name, default in asdict(StudyConfig()).items():
        parser.add_argument("--"+name.replace("_", "-"), type=int, default=default)
    args = vars(parser.parse_args())
    output = args.pop("output")
    report = run_study(output, StudyConfig(**args))
    print(json.dumps({"status": report["status"], "output": output, "clinical_release": False}))
    if report["status"] == "study_failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
