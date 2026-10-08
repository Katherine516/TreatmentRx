"""Paired development ablation of assignment stabilization and continuation.

The baseline remains unchanged. Development choice, independent probability
audit, training, model selection, and simulator references have separate roles.
This small study cannot establish calibrated clinical treatment-effect bands.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path

from treatmentrx.estimation.benefit_assignment import CANDIDATES, audit_assignment, select_assignment
from treatmentrx.estimation.benefit_continuation import bootstrap_variants, fit_variants
from treatmentrx.estimation.patient_benefit import learn_policy
from treatmentrx.feedback.patient_benefit_reference import evaluate_reference
from treatmentrx.feedback.patient_benefit_study import PROBES, observed_summary, score_fit, source_manifest, summarize_fits
from treatmentrx.patient_benefit import BenefitTarget, fingerprint
from treatmentrx.simulation.patient_benefit import cohort, generate_complete, observe


METHODS = ("baseline", "stable_assignment", "augmented_continuation")


@dataclass(frozen=True)
class StabilityConfig:
    training_n: int = 1000
    selection_n: int = 240
    policy_n: int = 1000
    assignment_development_n: int = 1200
    assignment_audit_n: int = 600
    replications: int = 2
    bootstrap_replications: int = 9
    reference_draws: int = 4096
    seed: int = 840000

    def __post_init__(self):
        if any(type(v) is not int or v < 2 for k, v in asdict(self).items() if k != "seed"):
            raise ValueError("Study sizes must be integers of at least two")
        if self.assignment_development_n < 300 or self.replications >= 1000 or type(self.seed) is not int or self.seed < 0:
            raise ValueError("Invalid development size, replications or seed")


def study_summary(fits):
    summary = {}
    for name in METHODS:
        records = [r for r in fits if r["method"] == name]
        summary[name] = summarize_fits(records)
        for cell in summary[name]:
            scenario = [r for r in records if r["assignment"] == cell["assignment"] and r["loss_level"] == cell["loss_level"]]
            # Bootstraps are attempted for every method/dataset, including
            # failed original fits, so their failure rate is not conditioned
            # on a successful original point estimate.
            cell["all_attempted_bootstrap_draws"] = sum(r["bootstrap"]["requested"] for r in scenario)
            cell["all_completed_bootstrap_draws"] = sum(r["bootstrap"]["completed"] for r in scenario)
    return summary


def run(output, config=StabilityConfig()):
    output = Path(output)
    protocol_path, progress_path = output.with_suffix(".protocol.json"), output.with_suffix(".progress.jsonl")
    if any(p.exists() for p in (output, protocol_path, progress_path)):
        raise ValueError("Existing study evidence cannot be overwritten")
    output.parent.mkdir(parents=True, exist_ok=True)
    protocol = {"created_utc": datetime.now(timezone.utc).isoformat(), "config": asdict(config),
        "purpose": "development_ablation_not_confirmatory_validation", "source_sha256": source_manifest(),
        "methods": METHODS, "assignment_candidates": [asdict(s) for s in CANDIDATES],
        "assignment_selection": "three_patient_folds_minimum_observed_action_log_loss",
        "assignment_audit": "independent_descriptive_scores_and_fixed_reliability_bins_no_retuning",
        "continuation": "two_original_patient_folds_augmented_missing_next_state_value",
        "bridge": {"terms": 32, "ridge": 4.}, "raw_support_floor": .025, "observation_floor": .05,
        "clinical_world": "unchanged_patient_benefit_synthetic_v1", "horizon_stages": 3, "horizon_days": None,
        "policy_seed": config.seed, "assignment_development_seeds": [config.seed+100, config.seed+110],
        "assignment_audit_seeds": [config.seed+101, config.seed+111],
        "data_seed_formula": "seed+1000+10*(assignment_index*replications+replicate)",
        "selection_seed_offset": 1, "bootstrap_seed_offset": 2, "observation_seed_offset": 700000,
        "reference_seed_formula": "seed+100000+10*profile_index+stage",
        "paired_loss_levels": [0., .25], "probes": [{"name": n, "state": asdict(s)} for n, s in PROBES],
        "interval": "experimental_normal_patient_bootstrap_15_pair_Bonferroni_per_profile_stage",
        "bootstrap_conditioning": "frozen_policy_and_independently_selected_assignment_specification",
        "failure_policy": "retain_all_attempts_no_intervals_after_any_failed_requested_resample",
        "clinical_release": False, "recommended_action": None}
    protocol["fingerprint"] = fingerprint(protocol)
    with protocol_path.open("x") as stream:
        json.dump(protocol, stream, indent=2, allow_nan=False)
    report = {"protocol_fingerprint": protocol["fingerprint"], "config": asdict(config),
              "status": "development_only", "clinical_release": False, "recommended_action": None, "fits": [], "assignment_development": []}
    try:
        policy = learn_policy(cohort(config.policy_n, config.seed, .25, "randomized"))
        target = BenefitTarget(policy.fingerprint)
        report["target"], report["policy"] = asdict(target), asdict(policy)
        specifications = {}
        for ai, mechanism in enumerate(("randomized", "observational")):
            seed = config.seed+100+10*ai
            development = cohort(config.assignment_development_n, seed, .25, mechanism)
            audit = cohort(config.assignment_audit_n, seed+1, .25, mechanism)
            frozen, selection = select_assignment(development)
            specifications[mechanism] = frozen
            audit_report = audit_assignment(development, audit, frozen)
            report["assignment_development"].append({"assignment": mechanism, "frozen": asdict(frozen),
                                                     "selection": selection, "audit": audit_report})
            print(f"{mechanism} assignment frozen: {asdict(frozen.specification)}", flush=True)
        references = {(label, stage): evaluate_reference(state, stage, policy, target, config.reference_draws,
                      config.seed+100000+10*i+stage, 0.) for i, (label, state) in enumerate(PROBES) for stage in range(3)}
        # The clinical process/target are unchanged across loss scenarios. Only
        # primary patient-benefit references are used here, not retention value.
        report["references"] = [{"profile": label, **ref} for (label, _), ref in references.items()]
        for ai, mechanism in enumerate(("randomized", "observational")):
            for rep in range(config.replications):
                seed = config.seed+1000+10*(ai*config.replications+rep)
                complete_train = generate_complete(config.training_n, seed, mechanism)
                complete_valid = generate_complete(config.selection_n, seed+1, mechanism)
                for loss in (0., .25):
                    train = observe(complete_train, seed+700000, loss)
                    valid = observe(complete_valid, seed+700001, loss)
                    original = fit_variants(train, valid, policy, specifications[mechanism])
                    boot, boot_info = bootstrap_variants(train, valid, policy, specifications[mechanism], config.bootstrap_replications, seed+2)
                    for name in METHODS:
                        result = original[name]
                        record = {"method": name, "assignment": mechanism, "replicate": rep, "loss_level": loss,
                                  "training_seed": seed, "selection_seed": seed+1, "bootstrap_seed": seed+2,
                                  "status": result["status"], "bootstrap": boot_info[name],
                                  "training_summary": observed_summary(train), "selection_summary": observed_summary(valid)}
                        if result["status"] == "fit_completed":
                            record.update(selection=result["selection"],
                                          observation_diagnostics=result["selected"].observation.diagnostics,
                                          contrasts=score_fit(result["selected"], result["models"], boot[name], boot_info[name], references))
                            if name == "augmented_continuation":
                                record["crossfit_diagnostics"] = result["selected"].diagnostics
                        else:
                            record["error"] = result["error"]
                        report["fits"].append(record)
                        with progress_path.open("a") as stream:
                            stream.write(json.dumps(record, allow_nan=False)+"\n")
                    print(f"{mechanism} replicate={rep} loss={loss}: "+", ".join(f"{n}={original[n]['status']}, bootstrap {boot_info[n]['completed']}/{config.bootstrap_replications}" for n in METHODS), flush=True)
        report["summary"] = study_summary(report["fits"])
    except (ValueError, ArithmeticError) as exc:
        report.update(status="study_failed", error=str(exc))
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="artifacts/benefit_stability_development.json")
    for name, default in asdict(StabilityConfig()).items():
        parser.add_argument("--"+name.replace("_", "-"), type=int, default=default)
    args = vars(parser.parse_args())
    output = args.pop("output")
    report = run(output, StabilityConfig(**args))
    print(json.dumps({"status": report["status"], "output": output, "clinical_release": False}))
    if report["status"] == "study_failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
