"""Durable, paired terminal-policy experiments; no serving or promotion hooks.

Run as a module. Failed datasets remain in denominators. Source and environment
hashes are checked on resume; confirmation is a distinct, explicitly sized plan.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import hashlib
from importlib import metadata
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time
import traceback

from treatmentrx.simulation.terminal_benefit import (
    Target, WORLDS, Oracle, History, exact_optimal_value, generate, rollout, stream_seed,
)
from treatmentrx.estimation.terminal_ensemble import LIBRARY, FixedPolicy, VotePolicy, fit_ensemble, example

VERSION = "terminal-ensemble-study-v1"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def source_identity():
    root = Path(__file__).resolve().parents[3]
    files = sorted((root / "src" / "treatmentrx").rglob("*.py"))
    extras = [root / "pyproject.toml", root / "docs" / "TERMINAL_ENSEMBLE_PROTOCOL_20261017.md"]
    hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files + extras}
    return dict(sha256=digest(hashes), files=hashes)


def environment():
    return dict(python=sys.version, packages={p: metadata.version(p) for p in
                ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")})


def atomic_json(path, value):
    path = Path(path)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    temp.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def estimate(values):
    n = len(values)
    if not n:
        return dict(n=0, mean=None, sd=None, mcse=None)
    sd = statistics.stdev(values) if n > 1 else None
    return dict(n=n, mean=statistics.mean(values), sd=sd, mcse=sd/math.sqrt(n) if sd is not None else None)


def task(config, world, replicate):
    start = time.monotonic()
    identity = dict(world=world, replicate=replicate, phase=config["phase"], n=config["n"],
                    config_sha256=digest(config))
    seeds = {role: stream_seed(config["phase"], world, replicate, role)
             for role in ("train", "evaluation", "folds", "search", "forest")}
    try:
        target = Target(world, config["actions"])
        cohort = generate(config["n"], seeds["train"], target)
        fit = fit_ensemble(cohort, target, seeds["folds"], seeds["search"], seeds["forest"],
                           folds=config["folds"], random_draws=config["random_draws"])
        policies = {m.spec.name: m for m in fit.models}
        policies.update(ensemble=fit.policy, selected_single=fit.best_single,
                        equal_vote=VotePolicy(fit.models, (1/len(fit.models),)*len(fit.models), target),
                        oracle=Oracle(target))
        policies.update({f"fixed_{a}": FixedPolicy(a, target) for a in range(target.n_actions)})
        outcomes = rollout(policies, target, config["evaluation_n"], seeds["evaluation"])
        values = {name: estimate(v) for name, v in outcomes.items()}
        differences = {name: estimate([a-b for a, b in zip(outcomes["ensemble"], v)])
                       for name, v in outcomes.items() if name != "ensemble"}
        regrets = {name: estimate([a-b for a, b in zip(outcomes["oracle"], v)])
                   for name, v in outcomes.items() if name != "oracle"}
        exact = exact_optimal_value(target)
        oracle_error = values["oracle"]["mean"] - exact
        # Six-SE numerical screen; not a test of clinical effectiveness.
        reference_ok = abs(oracle_error) <= 6*values["oracle"]["mcse"] + 1e-12
        dominance_ok = all(v["mean"] >= -6*v["mcse"] - 1e-12 for v in regrets.values())
        return dict(identity, status="completed", seeds=seeds, elapsed_seconds=time.monotonic()-start,
                    values=values, ensemble_differences=differences, oracle_regrets=regrets,
                    exact_optimal_value=exact, reference_error=oracle_error,
                    reference_check=reference_ok, oracle_dominance_check=dominance_ok,
                    learning_audit=fit.audit,
                    illustrative_patient=example(fit, History(0., .5, -.5, 1, 0)),
                    clinical_release=False)
    except Exception as error:
        return dict(identity, status="failed", seeds=seeds, elapsed_seconds=time.monotonic()-start,
                    error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(),
                    clinical_release=False)


def summarize(records, config):
    worlds = {}
    expected = sum(config["replicates_by_world"].values())
    all_keys = {(w, r) for w, count in config["replicates_by_world"].items() for r in range(count)}
    keys = [(r["world"], r["replicate"]) for r in records]
    if len(keys) != len(set(keys)) or any(k not in all_keys for k in keys):
        raise ValueError("Duplicate or out-of-plan dataset records")
    if any(r.get("config_sha256") != digest(config) for r in records):
        raise ValueError("Result configuration does not match the locked plan")
    for world, expected_world in config["replicates_by_world"].items():
        rows = [r for r in records if r["world"] == world]
        good = [r for r in rows if r["status"] == "completed"]
        errors = [dict(replicate=r["replicate"], error=r.get("error")) for r in rows if r["status"] != "completed"]
        names = list(good[0]["values"]) if good else []
        differences = {name: estimate([r["ensemble_differences"][name]["mean"] for r in good])
                       for name in names if name != "ensemble"}
        for name, stats in differences.items():
            stats["positive_datasets"] = sum(r["ensemble_differences"][name]["mean"] > 0 for r in good)
            stats["attempted_denominator"] = len(rows)
            stats["worst_dataset_difference"] = min(r["ensemble_differences"][name]["mean"] for r in good)
        weights = {s.name: estimate([r["learning_audit"]["selected_weights"][i] for r in good])
                   for i, s in enumerate(LIBRARY)}
        worlds[world] = dict(expected=expected_world, attempted=len(rows), completed=len(good), failures=errors,
                             values={name: estimate([r["values"][name]["mean"] for r in good]) for name in names},
                             ensemble_differences=differences, weights=weights,
                             numerical_pass=bool(good) and all(r["reference_check"] and r["oracle_dominance_check"] for r in good),
                             runtime_seconds=sum(r["elapsed_seconds"] for r in rows),
                             complete_case_results_only=bool(errors) or len(rows) != expected_world)
    all_complete = len(records) == expected and all(r["status"] == "completed" for r in records)
    numerical_pass = all_complete and all(w["numerical_pass"] for w in worlds.values())
    return dict(version=VERSION, config=config, worlds=worlds, expected=expected,
                attempted=len(records), failed=sum(r["status"] != "completed" for r in records),
                all_complete=all_complete, numerical_pass=numerical_pass,
                status="completed" if all_complete else "incomplete_or_failed",
                confirmation=config["phase"] == "confirmation", clinical_release=False,
                superiority_claim=False,
                inference_note="Across-dataset MCSE includes finite rollout noise; no individual CI or post-selection OOF CI")


def confirmation_plan(summary, desired_mcse=.02):
    if (summary["config"]["phase"] != "pilot" or not summary["numerical_pass"] or
            not math.isfinite(desired_mcse) or desired_mcse <= 0):
        raise ValueError("A complete numerically qualified pilot and positive MCSE are required")
    counts = {}
    for world, result in summary["worlds"].items():
        if result["completed"] < 20:
            raise ValueError("At least 20 pilot replicates per world required for sizing")
        variances = [s["sd"]**2 for name, s in result["ensemble_differences"].items()
                     if name not in ("oracle",) and not name.startswith("fixed_")]
        counts[world] = max(40, math.ceil(max(variances) / desired_mcse**2))
    config = dict(summary["config"], phase="confirmation", replicates_by_world=counts)
    return dict(config=config, pilot_summary_sha256=digest(summary), desired_mcse=desired_mcse,
                source_sha256=source_identity()["sha256"], approved_for_execution=False,
                note="Sizing is for Monte Carlo precision, not a superiority power calculation; review before execution")


def run(output, config, jobs=1, confirmation=None):
    if config["phase"] == "confirmation":
        if (not confirmation or confirmation.get("approved_for_execution") is not True or
                confirmation.get("config") != config or
                confirmation.get("source_sha256") != source_identity()["sha256"]):
            raise ValueError("Confirmation requires an explicitly approved, source-matched sized plan")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest = dict(version=VERSION, config=config, source=source_identity(), environment=environment(),
                    confirmation_plan=confirmation, clinical_release=False)
    path = output / "manifest.json"
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise ValueError("Refusing resume with changed source/configuration/environment")
    else:
        if any(output.iterdir()):
            raise ValueError("A new study requires an empty output directory")
        atomic_json(path, manifest)
    workers = output / "workers"
    workers.mkdir(exist_ok=True)
    lock = output / "run.lock"
    # A crash leaves a visible lock; inspect the recorded PID before removing it.
    with lock.open("x") as handle:
        handle.write(str(os.getpid()))
    try:
        tasks = [(w, r) for w, count in config["replicates_by_world"].items() for r in range(count)
                 if not (workers / f"{w}_{r:04d}.json").exists()]
        with ProcessPoolExecutor(max_workers=jobs) as executor:
            futures = {executor.submit(task, config, w, r): (w, r) for w, r in tasks}
            for future in as_completed(futures):
                w, r = futures[future]
                try:
                    record = future.result()
                except Exception as error:
                    record = dict(world=w, replicate=r, status="failed", config_sha256=digest(config),
                                  elapsed_seconds=0., error=f"worker failure: {error}")
                atomic_json(workers / f"{w}_{r:04d}.json", record)
                print(f"{w}/{r}: {record['status']}", flush=True)
        if source_identity() != manifest["source"]:
            raise ValueError("Source changed during execution; results cannot be qualified")
        records = [json.loads(p.read_text()) for p in sorted(workers.glob("*.json"))]
        summary = summarize(records, config)
        atomic_json(output / "summary.json", summary)
        checksums = {str(p.relative_to(output)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in [path, output / "summary.json"] + sorted(workers.glob("*.json"))}
        atomic_json(output / "checksums.json", checksums)
        return summary
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--phase", choices=("fixture", "pilot", "sensitivity", "confirmation"), default="fixture")
    parser.add_argument("--worlds", nargs="+", choices=WORLDS, default=list(WORLDS))
    parser.add_argument("--n", type=int, default=1000)
    parser.add_argument("--evaluation-n", type=int, default=4000)
    parser.add_argument("--replicates", type=int, default=20)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--actions", type=int, choices=(2, 3), default=2)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--confirmation-plan")
    parser.add_argument("--size-from")
    parser.add_argument("--mcse", type=float, default=.02)
    args = parser.parse_args()
    if args.size_from:
        plan = confirmation_plan(json.loads(Path(args.size_from).read_text()), args.mcse)
        destination = Path(args.output_dir)
        if destination.exists():
            raise ValueError("Refusing to overwrite an existing confirmation plan")
        atomic_json(destination, plan)
        return
    confirmation = json.loads(Path(args.confirmation_plan).read_text()) if args.confirmation_plan else None
    config = (confirmation["config"] if confirmation else
              dict(phase=args.phase, worlds=args.worlds, n=args.n, evaluation_n=args.evaluation_n,
                   folds=args.folds, actions=args.actions, random_draws=32,
                   replicates_by_world={w: args.replicates for w in args.worlds}))
    if (args.jobs < 1 or config["n"] < 100 or config["evaluation_n"] < 100 or
            any(n < 1 for n in config["replicates_by_world"].values()) or len(set(args.worlds)) != len(args.worlds)):
        raise ValueError("Invalid study sizes")
    summary = run(args.output_dir, config, args.jobs, confirmation)
    print(json.dumps({k: summary[k] for k in ("status", "attempted", "failed", "numerical_pass", "clinical_release")}))


if __name__ == "__main__":
    main()
