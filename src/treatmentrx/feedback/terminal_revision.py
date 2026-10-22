"""Versioned diagnostic/revision experiments, isolated from the frozen v1 study."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import random
import statistics
import time
import traceback

from treatmentrx.estimation.terminal_ensemble import backend, FixedPolicy
from treatmentrx.estimation.terminal_revision import fit_global, fit_backward, choices
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_benefit import initial_history
from treatmentrx.simulation.terminal_revision import (
    WORLDS, VERSION, seed, target_for, generate, transition, Oracle, exact_value, values,
)


def particle_tree(target, n, seed_value):
    """All binary action paths with paired stochastic draws, not mean transitions."""
    if type(n) is not int or n < 2:
        raise ValueError("At least two particles required")
    rng = random.Random(seed_value)
    levels = [[initial_history(rng) for _ in range(n)]]
    uniforms = [[rng.random() for _ in range(n)] for _ in range(4)]
    noises = [[rng.gauss(0, .5) for _ in range(n)] for _ in range(4)]
    for t in range(4):
        width = 2**t
        levels.append([transition(target, h, t, a, uniforms[t][i//width], noises[t][i//width])
                       for i, h in enumerate(levels[-1]) for a in (0, 1)])
    return levels


def tree_outcomes(tree, policy):
    np = backend()
    n = len(tree[0])
    paths = np.zeros(n, dtype=int)
    for t in range(4):
        hs = [tree[t][i*2**t+int(p)] for i, p in enumerate(paths)]
        actions = np.asarray(policy.choose(hs, t))
        if actions.shape != (n,) or not np.isin(actions, (0, 1)).all():
            raise ValueError("Invalid policy actions")
        paths = paths*2+actions.astype(int)
    return np.asarray([tree[4][i*16+int(p)].biomarker for i, p in enumerate(paths)])


def bank_outcomes(tree, fit):
    """Predict each base model once per tree level, not once per weight vector."""
    np = backend()
    from itertools import product
    k, n, c = len(fit.models), len(tree[0]), len(fit.bank)
    cube = np.asarray(list(product((0, 1), repeat=k)))
    weights = [p.weights for p in fit.bank]
    lookup = choices(cube, weights, [p.tie for p in fit.bank])
    paths = np.zeros((n, c), dtype=int)
    powers = 2**np.arange(k-1, -1, -1)
    for t in range(4):
        signatures = np.column_stack([m.choose(tree[t], t) for m in fit.models]) @ powers
        indices = np.arange(n)[:, None]*2**t + paths
        actions = lookup[signatures[indices], np.arange(c)[None]]
        paths = 2*paths+actions
    endpoints = np.asarray([h.biomarker for h in tree[4]])
    return endpoints[np.arange(n)[:, None]*16+paths]


def policy_profiles(cohort, policies, target):
    """Common-history disagreement and optimal-continuation opportunity costs.

These profiles follow randomized histories, not each learned policy's occupancy;
the cost below is not a substitute for complete-policy value differences.
"""
    np = backend()
    output = {}
    for t in range(4):
        hs = [p.histories[t] for p in cohort]
        truth = np.asarray([values(target, h, t) for h in hs])
        actions = {name: np.asarray(p.choose(hs, t)) for name, p in policies.items()}
        baseline = actions["selected_single"]
        output[str(t)] = {name: dict(disagreement=float((a != baseline).mean()),
                                    optimal_continuation_regret=float((truth.max(axis=1)-truth[np.arange(len(hs)), a]).mean()))
                          for name, a in actions.items()}
    return output


def task(config, world, n, replicate):
    start = time.monotonic()
    identity = dict(world=world, n=n, replicate=replicate, phase=config["phase"], config_sha256=digest(config))
    seeds = {role: seed(config["phase"], world, n, replicate, role)
             for role in ("train", "fit", "backward", "headroom", "evaluation", "profiles")}
    try:
        timings = {}
        target = target_for(world)
        cohort = generate(n, seeds["train"], target)
        fit = fit_global(cohort, target, seeds["fit"], config["folds"], config["repeats"], config["random_draws"])
        timings["global_fit"] = time.monotonic()-start
        # P1 is evaluated first. No chosen oracle candidate can feed any learner.
        headroom = bank_outcomes(particle_tree(target, config["headroom_n"], seeds["headroom"]), fit)
        headroom_means = headroom.mean(axis=0)
        legacy_candidates = sorted(set(fit.legacy_map))
        legacy_best = max(legacy_candidates, key=lambda i: headroom_means[i])
        best_bank, best_base = int(headroom_means.argmax()), int(headroom_means[:len(fit.models)].argmax())
        del headroom
        timings["headroom"] = time.monotonic()-start-sum(timings.values())
        policies, backward_audits = dict(fit.policies), {}
        for mode in ("vote", "contrast"):
            policies["backward_"+mode], backward_audits[mode] = fit_backward(
                cohort, target, seeds["backward"], mode, config["random_draws"])
        timings["backward_fits"] = time.monotonic()-start-sum(timings.values())
        tree = particle_tree(target, config["evaluation_n"], seeds["evaluation"])
        bank_values = bank_outcomes(tree, fit)
        indices = fit.audit["selected"]
        results = {m.spec.name: bank_values[:, i] for i, m in enumerate(fit.models)}
        results.update({name: bank_values[:, i] for name, i in indices.items()})
        results["equal_vote"] = bank_values[:, fit.legacy_map[len(fit.models)]]
        for name in ("backward_vote", "backward_contrast"):
            results[name] = tree_outcomes(tree, policies[name])
        results.update(oracle=tree_outcomes(tree, Oracle(target)),
                       fixed_0=tree_outcomes(tree, FixedPolicy(0, target)),
                       fixed_1=tree_outcomes(tree, FixedPolicy(1, target)),
                       diagnostic_legacy_best=bank_values[:, legacy_best],
                       diagnostic_bank_best=bank_values[:, best_bank],
                       diagnostic_base_best=bank_values[:, best_base])
        summaries = {name: estimate(v.tolist()) for name, v in results.items()}
        differences = {name: estimate((v-results["selected_single"]).tolist()) for name, v in results.items()}
        primary_vs = {name: estimate((results["regularized_vote"]-v).tolist()) for name, v in results.items()}
        regrets = {name: estimate((results["oracle"]-v).tolist()) for name, v in results.items()}
        error = summaries["oracle"]["mean"]-exact_value(target)
        numerical = (abs(error) <= 6*summaries["oracle"]["mcse"]+1e-12 and
                     all(v["mean"] >= -6*v["mcse"]-1e-12 for v in regrets.values()))
        diagnostic = dict(selection_n=config["headroom_n"], evaluation_n=config["evaluation_n"],
                          selection_values=headroom_means.tolist(),
                          independent_values=bank_values.mean(axis=0).tolist(),
                          legacy_best=legacy_best, bank_best=best_bank, base_best=best_base,
                          representation_gain=estimate((bank_values[:, legacy_best]-bank_values[:, best_base]).tolist()),
                          optimization_gap=estimate((bank_values[:, legacy_best]-results["legacy_vote"]).tolist()),
                          exact_upper_bound=False, deployable=False)
        profiles = policy_profiles(generate(256, seeds["profiles"], target), policies, target)
        timings["independent_evaluation_and_profiles"] = time.monotonic()-start-sum(timings.values())
        return dict(identity, status="completed", seeds=seeds, elapsed_seconds=time.monotonic()-start,
                    numerical_pass=bool(numerical), reference_error=error,
                    values=summaries, differences=differences, primary_differences=primary_vs,
                    oracle_regrets=regrets, headroom=diagnostic, profiles=profiles,
                    selected=indices, timings=timings, clinical_release=False,
                    audit=dict(global_fit=fit.audit, backward=backward_audits))
    except Exception as error:
        return dict(identity, status="failed", seeds=seeds, elapsed_seconds=time.monotonic()-start,
                    error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(), clinical_release=False)


def summarize(records, config):
    expected = {(w, n, r) for w in config["worlds"] for n in config["sizes"] for r in range(config["replicates"])}
    keys = [(r["world"], r["n"], r["replicate"]) for r in records]
    if len(keys) != len(set(keys)) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
        raise ValueError("Duplicate/foreign/configuration-mismatched revision worker")
    groups = {}
    for w in config["worlds"]:
        for n in config["sizes"]:
            rows = [r for r in records if r["world"] == w and r["n"] == n]
            good = [r for r in rows if r["status"] == "completed"]
            key = f"{w}/N{n}"
            group = dict(expected=config["replicates"], attempted=len(rows), completed=len(good),
                         failures=[dict(replicate=r["replicate"], error=r.get("error")) for r in rows if r["status"] != "completed"])
            if good:
                for field in ("values", "differences", "primary_differences", "oracle_regrets"):
                    group[field] = {method: estimate([r[field][method]["mean"] for r in good]) for method in good[0][field]}
                group["headroom"] = {field: estimate([r["headroom"][field]["mean"] for r in good])
                                     for field in ("representation_gain", "optimization_gap")}
                group["changes"] = {name: dict(wins=sum(r["differences"][name]["mean"] > 1e-12 for r in good),
                                               losses=sum(r["differences"][name]["mean"] < -1e-12 for r in good),
                                               identical=sum(r["differences"][name]["sd"] == 0 and r["differences"][name]["mean"] == 0 for r in good))
                                    for name in ("legacy_vote", "regularized_vote", "backward_vote", "backward_contrast")}
                group["numerical_pass"] = all(r["numerical_pass"] for r in good)
            groups[key] = group
    complete = len(keys) == len(expected) and all(r["status"] == "completed" for r in records)
    return dict(version=VERSION, config=config, groups=groups, attempted=len(keys), expected=len(expected),
                failed=sum(r["status"] != "completed" for r in records), complete=complete,
                numerical_pass=complete and all(r["numerical_pass"] for r in records),
                clinical_release=False, superiority_claim=False)


def power_requirements(summary, delta=.01):
    """Illustrative paired normal-approximation design, not retrospective power."""
    if delta <= 0 or not summary["complete"] or not summary["numerical_pass"]:
        raise ValueError("A complete qualified study and positive target required")
    z = statistics.NormalDist().inv_cdf(1-.05/(2*len(summary["config"]["worlds"])))
    power_z = statistics.NormalDist().inv_cdf(.8)
    return dict(delta=delta, clinical_mcid=False, power=.8, family_alpha=.05,
                note="Approximate planning; small-screen SD estimates are uncertain; no automatic extension",
                required={key: (None if g["differences"]["regularized_vote"]["sd"] is None else
                                max(20, math.ceil(((z+power_z)*g["differences"]["regularized_vote"]["sd"]/delta)**2)))
                          for key, g in summary["groups"].items()})


def verify(directory):
    directory = Path(directory)
    hashes = json.loads((directory/"checksums.json").read_text())
    expected = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file() and p.name != "checksums.json"}
    if set(hashes) != expected:
        raise ValueError("Incomplete or additional study files")
    for name, checksum in hashes.items():
        if hashlib.sha256((directory/name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch: {name}")
    manifest = json.loads((directory/"manifest.json").read_text())
    rows = [json.loads(p.read_text()) for p in sorted((directory/"workers").glob("*.json"))]
    actual = summarize(rows, manifest["config"])
    if actual != json.loads((directory/"summary.json").read_text()):
        raise ValueError("Re-summarization mismatch")
    return actual


def run(directory, config, jobs=2, approved_plan=None):
    if config.get("phase") == "independent":
        if (not approved_plan or approved_plan.get("config") != config or
                approved_plan.get("source_sha256") != source_identity()["sha256"] or
                approved_plan.get("approved") is not True):
            raise ValueError("Independent revision evaluation requires a frozen, approved plan")
    directory = Path(directory)
    manifest = dict(version=VERSION, config=config, source=source_identity(), environment=environment(),
                    protocol_sha256=hashlib.sha256((Path(__file__).resolve().parents[3]/"docs/TERMINAL_ENSEMBLE_REVISION_PROTOCOL_20261017.md").read_bytes()).hexdigest(),
                    approved_plan=approved_plan, clinical_release=False)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory/"manifest.json"
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise ValueError("Refusing resume under changed source/config/environment/protocol")
    elif any(directory.iterdir()):
        raise ValueError("New revision study requires an empty directory")
    else:
        atomic_json(path, manifest)
    for name in ("workers", "audits"):
        (directory/name).mkdir(exist_ok=True)
    lock = directory/"run.lock"
    with lock.open("x") as handle:
        handle.write(str(os.getpid()))
    try:
        tasks = [(w, n, r) for w in config["worlds"] for n in config["sizes"] for r in range(config["replicates"])
                 if not (directory/"workers"/f"{w}_{n}_{r:04d}.json").exists()]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(task, config, *key): key for key in tasks}
            for future in as_completed(futures):
                w, n, r = futures[future]
                try:
                    row = future.result()
                except Exception as error:
                    row = dict(world=w, n=n, replicate=r, phase=config["phase"], config_sha256=digest(config),
                               status="failed", error=f"worker: {error}", clinical_release=False)
                if "audit" in row:
                    name = f"audits/{w}_{n}_{r:04d}.json.gz"
                    payload = gzip.compress(json.dumps(row.pop("audit"), allow_nan=False).encode(), mtime=0)
                    temp = directory/(name+".tmp")
                    temp.write_bytes(payload)
                    temp.replace(directory/name)
                    row["audit_file"], row["audit_sha256"] = name, hashlib.sha256(payload).hexdigest()
                atomic_json(directory/"workers"/f"{w}_{n}_{r:04d}.json", row)
                print(f"{config['phase']} {w}/{n}/{r}: {row['status']}", flush=True)
        if source_identity() != manifest["source"]:
            raise ValueError("Source changed during revision execution")
        rows = [json.loads(p.read_text()) for p in sorted((directory/"workers").glob("*.json"))]
        result = summarize(rows, config)
        atomic_json(directory/"summary.json", result)
        if result["numerical_pass"]:
            atomic_json(directory/"power_requirements.json", power_requirements(result))
        hashes = {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in directory.rglob("*") if p.is_file() and p.name not in ("run.lock", "checksums.json")}
        atomic_json(directory/"checksums.json", hashes)
    finally:
        lock.unlink()
    return verify(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--phase", choices=("fixture", "development", "sensitivity", "independent"), default="development")
    parser.add_argument("--worlds", nargs="+", choices=WORLDS, default=list(WORLDS))
    parser.add_argument("--sizes", nargs="+", type=int, default=[1000])
    parser.add_argument("--replicates", type=int, default=4)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--headroom-n", type=int, default=8000)
    parser.add_argument("--evaluation-n", type=int, default=4000)
    parser.add_argument("--random-draws", type=int, default=32)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    config = {k: v for k, v in vars(args).items() if k not in ("output", "jobs")}
    if args.replicates < 1 or min(args.sizes) < 200 or args.jobs < 1:
        parser.error("Positive replicates/jobs and N >= 200 required")
    run(args.output, config, args.jobs)


if __name__ == "__main__":
    main()
