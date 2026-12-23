"""Write-once breast-focus engineering screen and historical-integrity audit.

Prepare pins completed studies before work. Run uses only the frozen fictional
design, never real cohort inputs. Failed replicates are retained, not rerun.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import shutil
import statistics
import sys

REPO = Path(__file__).resolve().parents[1]
HISTORICAL = (
    "terminal_confirmation_20261017", "terminal_revision_20261017",
    "terminal_mechanism_20261018", "terminal_selection_20261018",
    "terminal_stability_precision_20261019", "terminal_crossfit_roles_20261019",
    "terminal_crossfit_planning_guard_20261019", "terminal_stage_fold_20261020",
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def inventory(roots):
    return {str(p.relative_to(REPO)): sha(p) for root in roots
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def prepare(root):
    roots = [REPO/"artifacts"/name for name in HISTORICAL]
    if any(not path.is_dir() for path in roots):
        raise ValueError("A completed evaluation directory is missing")
    root.mkdir(parents=True, exist_ok=False)
    files = inventory(roots)
    write(root/"preservation_before.json", dict(roots=[str(p.relative_to(REPO)) for p in roots], files=files))
    print(f"Pinned {len(files)} historical files across {len(roots)} roots")


def verify_prior(root):
    saved = json.loads((root/"preservation_before.json").read_text())
    if inventory([REPO/p for p in saved["roots"]]) != saved["files"]:
        raise ValueError("Completed historical evaluations changed")
    return len(saved["files"])


def summary(values):
    n = len(values)
    return dict(n=n, mean=statistics.mean(values) if n else None,
                mcse=statistics.stdev(values)/math.sqrt(n) if n > 1 else None)


def replicate(config, world, rep):
    from treatmentrx.simulation.population.streams import canonical_seed
    from treatmentrx.simulation.breast_pilot import generate, exact_value, oracle_policy, mean_utility, STATES
    from treatmentrx.estimation.breast_pilot import LIBRARY, fit, select, vote, scores
    seed = canonical_seed(config["version"], config["phase"], world, rep, "cohort")
    cohort = generate(world, config["n"], seed)
    n, k, _ = config["split"]
    train, selection, audit = cohort[:n], cohort[n:n+k], cohort[n+k:]
    if any(set(r.patient_id for r in a) & set(r.patient_id for r in b)
           for a, b in ((train, selection), (train, audit), (selection, audit))):
        raise ValueError("Patient partition overlap")
    models = tuple(fit(train, name) for name in LIBRARY)
    chosen, weights, selection_info = select(models, selection, models[-1])
    policies = {m.name: m.actions for m in models}
    policies.update(selected_single=models[chosen].actions, weighted_vote=vote(models, weights))
    policies.update({f"fixed_{a}": (a,)*4 for a in range(3)})
    audit_scores = {method: {name: scores(audit, actions, models[-1], method) for name, actions in policies.items()}
                    for method in ("aipw", "ipw")}
    # No reselection and no audit patients enter the separately marked refit.
    refitted = tuple(fit(train+selection, name) for name in LIBRARY)
    refit_policies = dict(selected_single=refitted[chosen].actions,
                          weighted_vote=vote(refitted, weights))
    # Truth is first queried after all data-driven decisions and refits freeze.
    values = {name: exact_value(world, actions) for name, actions in policies.items()}
    optimum = exact_value(world, oracle_policy(world))
    if any(value > optimum + 1e-12 for value in values.values()):
        raise ValueError("Policy exceeds exact optimal value")
    true_gain = values["weighted_vote"] - values["selected_single"]
    diagnostics = {}
    for method, bank in audit_scores.items():
        paired = [a-b for a, b in zip(bank["weighted_vote"][0], bank["selected_single"][0])]
        estimate = summary(paired)
        diagnostics[method] = dict(contrast=estimate, contrast_error=estimate["mean"]-true_gain,
                                  support={name: results[1] for name, results in bank.items()},
                                  policy_value_errors={name: statistics.mean(data[0])-values[name]
                                                       for name, data in bank.items()})
    refit_gain = exact_value(world, refit_policies["weighted_vote"]) - exact_value(world, refit_policies["selected_single"])
    support = {role: [{"state": list(s), "action": a,
                      "patients": sum(r.state == s and r.action == a for r in rows),
                      "observed": sum(r.state == s and r.action == a and r.utility is not None for r in rows)}
                     for s in STATES for a in range(3)]
               for role, rows in (("train", train), ("selection", selection), ("audit", audit))}
    return dict(world=world, replicate=rep, seed=seed, status="completed",
                values=values, oracle=optimum, regret={name: optimum-v for name, v in values.items()},
                frozen_gain=true_gain, refit_gain=refit_gain, refit_shift=refit_gain-true_gain,
                selection=selection_info, selected_single=LIBRARY[chosen], weights=weights,
                policies=policies, refit_policies=refit_policies, audit=diagnostics,
                selection_contrast_error=selection_info["selected_score"]-selection_info["single_scores"][chosen]-true_gain,
                subgroup_gains=[dict(state=s, gain=mean_utility(world, s, policies["weighted_vote"][i])-
                                      mean_utility(world, s, policies["selected_single"][i])) for i, s in enumerate(STATES)],
                support=support, source_population="invented_joint_distribution",
                partition_hashes={role: hashlib.sha256(json.dumps([r.patient_id for r in rows]).encode()).hexdigest()
                                  for role, rows in (("train", train), ("selection", selection), ("audit", audit))},
                raw_audit_terms={method: {name: list(data[0]) for name, data in bank.items()}
                                 for method, bank in audit_scores.items()},
                clinical_release=False)


def run(root):
    verify_prior(root)
    config = json.loads((REPO/"examples/breast_pilot_study_v1.json").read_text())
    if config["phase"] != "development_only" or config["confirmation_authorized"] or config["clinical_release"] or \
            config["split"] != [600, 200, 200] or config["n"] != 1000 or config["replicates"] != 20:
        raise ValueError("This runner only executes the prespecified development fixture")
    from treatmentrx.simulation.breast_pilot import WORLDS, TARGET
    if tuple(config["worlds"]) != WORLDS or config["target"] != TARGET:
        raise ValueError("Unknown world list or incompatible target")
    source_files = sorted((REPO/"src/treatmentrx").rglob("*.py"))
    source_files += [Path(__file__).resolve(), REPO/"examples/breast_pilot_study_v1.json",
                     REPO/"examples/breast_focus_protocol_v1.json",
                     REPO/"docs/BREAST_FOCUS_PROTOCOL_20261020.md"]
    source = {str(p.relative_to(REPO)): sha(p) for p in source_files}
    write(root/"run_plan.json", dict(config=config, source=source, python=sys.version))
    for p in source_files:
        dest = root/"source"/p.relative_to(REPO)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dest)
    records = []
    (root/"records").mkdir(exist_ok=False)
    for world in config["worlds"]:
        for rep in range(config["replicates"]):
            try:
                record = replicate(config, world, rep)
            except Exception as error:
                record = dict(world=world, replicate=rep, status="failed", error=repr(error), clinical_release=False)
            write(root/"records"/f"{world}_{rep:03d}.json", record)
            records.append(record)
        print(world, Counter(r["status"] for r in records if r["world"] == world), flush=True)
    if {str(p.relative_to(REPO)): sha(p) for p in source_files} != source:
        raise ValueError("Source changed during study")
    results = {}
    for world in config["worlds"]:
        rows = [r for r in records if r["world"] == world and r["status"] == "completed"]
        results[world] = dict(planned=config["replicates"], completed=len(rows), failed=config["replicates"]-len(rows),
                             frozen_gain=summary([r["frozen_gain"] for r in rows]),
                             refit_gain=summary([r["refit_gain"] for r in rows]),
                             harmful_switches=sum(r["frozen_gain"] < -1e-12 for r in rows),
                             nonzero_switches=sum(abs(r["frozen_gain"]) > 1e-12 for r in rows),
                             scorer_rmse={method: math.sqrt(statistics.mean(r["audit"][method]["contrast_error"]**2 for r in rows)) if rows else None
                                          for method in ("aipw", "ipw")},
                             mean_absolute_refit_shift=statistics.mean(abs(r["refit_shift"]) for r in rows) if rows else None)
    write(root/"summary.json", dict(worlds=results, planned=len(records), failed=sum(r["status"] == "failed" for r in records),
                                   historical_files_unchanged=verify_prior(root), clinical_release=False,
                                   confirmation_authorized=False, source_unchanged=True,
                                   interpretation="Development engineering fixture; no breast efficacy or superiority claim"))
    write(root/"study_checksums.json", inventory([root/"records", root/"source"]))


def verify(root):
    prior = verify_prior(root)
    saved = json.loads((root/"study_checksums.json").read_text())
    if inventory([root/"records", root/"source"]) != saved:
        raise ValueError("Study records or frozen source changed")
    print(f"Verified study checksums and {prior} unchanged historical files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "run", "verify"))
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    if root.parent != REPO/"artifacts" or root.name in HISTORICAL:
        raise ValueError("Use a new project artifacts subdirectory")
    {"prepare": prepare, "run": run, "verify": verify}[args.mode](root)


if __name__ == "__main__":
    main()
