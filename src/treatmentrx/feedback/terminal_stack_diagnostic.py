"""Matched-policy score error and refit shifts; opt-in development diagnosis."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

from treatmentrx.estimation import terminal_stack as stack
from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.feedback.terminal_headroom import tree_data, outcomes
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_revision import generate, target_for, values, Oracle, exact_value

VERSION = "terminal-stack-diagnostic-v1"
CONFIG = dict(worlds=["shared", "delayed", "complementary", "stage_specialists"],
              replicates=2, n=1000, repeats=2, folds=5, draws=512,
              assessment_n=8000, profiles_n=512, boundary=.05, mcse_budget=.002)
METHODS = ("stack_11", "single")
ROLES = ("train", "fit", "folds", "weights", "assessment", "profiles")
ROOT = Path(__file__).resolve().parents[3]
PROTOCOL_NAME = "TERMINAL_STACK_DIAGNOSTIC_PROTOCOL_20261023.md"


def seed(phase, world, replicate, role):
    if phase not in ("fixture", "development") or world not in CONFIG["worlds"] or role not in ROLES:
        raise ValueError("Invalid diagnostic seed namespace")
    if type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid replicate")
    return int.from_bytes(hashlib.sha256(f"{VERSION}/{phase}/{world}/{replicate}/{role}".encode()).digest()[:8], "big")


def decomposition(score, fold, full):
    """All arrays refer to the same method or paired method contrast."""
    score_error, refit_shift, reported_gap = score-fold, full-fold, score-full
    if not math.isclose(reported_gap, score_error-refit_shift, abs_tol=1e-12, rel_tol=1e-12):
        raise ValueError("Decomposition does not reconstruct")
    return dict(cv_score=score, fold_value=fold, full_value=full,
                score_error=score_error, refit_shift=refit_shift, score_minus_full=reported_gap)


def combined(models, names, spec):
    return lib.CombinedPolicy(tuple(models[names[c]] for c in spec["columns"]),
                              (spec["weights"],)*4, spec["rule"])


def policy_paths(tree, models, names, selected):
    np = backend()
    data = tree_data(tree, models, names)
    # Both selected methods use the full Stack bank (the single is a vertex).
    weights = np.asarray([selected[m]["weights"] for m in METHODS])
    result = outcomes(data, [weights]*4, "stack", list(range(len(names))))
    return result


def profile_flips(cohort, target, full, folded, boundary):
    np = backend()
    result = {}
    for t in range(4):
        hs = [p.histories[t] for p in cohort]
        contrasts = np.asarray([values(target, h, t)[1]-values(target, h, t)[0] for h in hs])
        near = abs(contrasts) <= boundary
        result[str(t)] = {}
        for method in METHODS:
            action = np.asarray(full[method].choose(hs, t))
            flips = np.stack([np.asarray(f[method].choose(hs, t)) != action for f in folded])
            row = {}
            for label, mask in (("all", np.ones(len(hs), dtype=bool)), ("near", near), ("outside", ~near)):
                denominator = int(mask.sum())*len(folded)
                count = int(flips[:, mask].sum())
                row[label] = dict(flips=count, denominator=denominator,
                                  rate=count/denominator if denominator else None)
            result[str(t)][method] = row
    return result


def run_dataset(phase, world, replicate, config, raw_path=None):
    np = backend()
    start = time.monotonic()
    seeds = {r: seed(phase, world, replicate, r) for r in ROLES}
    target = target_for(world)
    cohort = generate(config["n"], seeds["train"], target)
    trace = {}
    fitted = stack.fit_stack(cohort, target, seeds["fit"] % 2**31, seeds["folds"], seeds["weights"],
                             repeats=config["repeats"], folds=config["folds"], draws=config["draws"], trace=trace)
    if fitted.audit["failures"] or tuple(fitted.names) != tuple(lib.NAMES):
        raise ValueError("Diagnostic requires the complete prespecified library; no silent substitution")
    tree = particle_tree(target, config["assessment_n"], seeds["assessment"])
    full_paths = policy_paths(tree, fitted.models, fitted.names, fitted.selected)
    full_policies = {m: fitted.policy(m) for m in METHODS}
    direct = {m: bool(np.array_equal(tree_outcomes(tree, full_policies[m]), full_paths[:, j]))
              for j, m in enumerate(METHODS)}
    fold_paths, fold_policies, provenance, support = [], [], [], []
    total_weight = 0.
    for (r, f, held), (train, heldout, models) in zip(trace["splits"], trace["fits"]):
        ids = set(p.patient_id for p in train)
        if ids & set(p.patient_id for p in heldout):
            raise ValueError("Patient overlap in retained fit")
        weight = len(held)/(len(cohort)*config["repeats"])
        total_weight += weight
        fold_paths.append(policy_paths(tree, models, fitted.names, fitted.selected)*weight)
        policies = {m: combined(models, fitted.names, fitted.selected[m]) for m in METHODS}
        fold_policies.append(policies)
        # Check both implementations on the first retained fold, in addition to full fits.
        if r == 0 and f == 0:
            for j, m in enumerate(METHODS):
                direct["fold_"+m] = bool(np.allclose(tree_outcomes(tree, policies[m]),
                                                     fold_paths[-1][:, j]/weight, atol=1e-12, rtol=0))
        provenance.append(dict(repeat=r, fold=f, heldout_indices=held,
                               train_ids_sha256=digest(sorted(ids)), mixture_weight=weight))
        for m in METHODS:
            w = trace["paths"][r, held, trace["chosen"][m]]
            support.append(dict(repeat=r, fold=f, method=m, heldout_n=len(held),
                                complete_matches=int((w > 0).sum()),
                                ess=float(w.sum()**2/(w @ w)) if (w @ w) else 0.,
                                max_weight=float(w.max())))
    if not math.isclose(total_weight, 1., abs_tol=1e-12):
        raise ValueError("Fold mixture weights must sum to one")
    folded_paths = np.sum(fold_paths, axis=0)
    score = {m: float(trace["scores"].mean(axis=0)[:, trace["chosen"][m]].mean()) for m in METHODS}
    by_method = {}
    for j, m in enumerate(METHODS):
        if not math.isclose(score[m], fitted.selected[m]["cv_score"], abs_tol=1e-12):
            raise ValueError("Retained scores do not reproduce selection")
        by_method[m] = decomposition(score[m], float(folded_paths[:, j].mean()), float(full_paths[:, j].mean()))
        by_method[m]["assessment"] = dict(fold=estimate(folded_paths[:, j].tolist()),
                                          full=estimate(full_paths[:, j].tolist()),
                                          refit=estimate((full_paths[:, j]-folded_paths[:, j]).tolist()))
    fold_gain, full_gain = folded_paths[:, 0]-folded_paths[:, 1], full_paths[:, 0]-full_paths[:, 1]
    relative = decomposition(score["stack_11"]-score["single"], float(fold_gain.mean()), float(full_gain.mean()))
    relative["assessment"] = dict(fold=estimate(fold_gain.tolist()), full=estimate(full_gain.tolist()),
                                   refit=estimate((full_gain-fold_gain).tolist()))
    precision = all(v["mcse"] <= config["mcse_budget"] for v in relative["assessment"].values())
    profiles = profile_flips(generate(config["profiles_n"], seeds["profiles"], target), target,
                             full_policies, fold_policies, config["boundary"])
    oracle = estimate(tree_outcomes(tree, Oracle(target)).tolist())
    z = (oracle["mean"]-exact_value(target))/oracle["mcse"]
    numerical = dict(direct_equals_vectorized=direct, oracle_z=z,
                     original_three_mcse_pass=abs(z) <= 3, six_mcse_pass=abs(z) <= 6,
                     passed=all(direct.values()) and abs(z) <= 6)
    arrays = dict(scores=trace["scores"], paths=trace["paths"], full_outcomes=full_paths,
                  fold_mixture_outcomes=folded_paths,
                  weighted_fold_outcomes=np.asarray(fold_paths))
    if raw_path is not None:
        np.savez_compressed(raw_path, **arrays)
    return dict(world=world, replicate=replicate, phase=phase, status="completed", config_sha256=digest(config),
                seeds=seeds, methods=by_method, relative_gain=relative, precision_pass=precision,
                numerical=numerical, profiles=profiles, support=support, provenance=provenance,
                selected=fitted.selected, selected_indices={m:int(trace["chosen"][m]) for m in METHODS},
                learning_audit=fitted.audit, banks=[dict(b, weights=b["weights"].tolist()) for b in trace["banks"]],
                raw_sha256=hashlib.sha256(Path(raw_path).read_bytes()).hexdigest() if raw_path else None,
                elapsed_seconds=time.monotonic()-start, clinical_release=False, confirmation=False)


def task(args):
    phase, world, replicate, config, raw = args
    try:
        return run_dataset(phase, world, replicate, config, raw)
    except Exception as error:
        return dict(world=world, replicate=replicate, phase=phase, config_sha256=digest(config), status="failed",
                    error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(), clinical_release=False)


def summarize(records, config):
    expected = {(w, r) for w in config["worlds"] for r in range(config["replicates"])}
    keys = [(r["world"], r["replicate"]) for r in records]
    if len(set(keys)) != len(keys) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
        raise ValueError("Duplicate, foreign or mismatched diagnostic record")
    groups = {}
    for w in config["worlds"]:
        rows = [r for r in records if r["world"] == w and r["status"] == "completed"]
        g = dict(expected=config["replicates"], completed=len(rows))
        if rows:
            g["relative_gain"] = {k: estimate([r["relative_gain"][k] for r in rows]) for k in
                                  ("cv_score", "fold_value", "full_value", "score_error", "refit_shift", "score_minus_full")}
            g["mean_absolute_score_error"] = sum(abs(r["relative_gain"]["score_error"]) for r in rows)/len(rows)
            g["mean_absolute_refit_shift"] = sum(abs(r["relative_gain"]["refit_shift"]) for r in rows)/len(rows)
            g["stack_refit_shift"] = estimate([r["methods"]["stack_11"]["refit_shift"] for r in rows])
        groups[w] = g
    good = [r for r in records if r["status"] == "completed"]
    complete = set(keys) == expected and len(good) == len(records)
    numerical = complete and all(r["numerical"]["passed"] for r in good)
    precise = complete and all(r["precision_pass"] for r in good)
    flips = {}
    for label in ("near", "outside"):
        count = sum(r["profiles"][str(t)]["stack_11"][label]["flips"] for r in good for t in range(4))
        denominator = sum(r["profiles"][str(t)]["stack_11"][label]["denominator"] for r in good for t in range(4))
        flips[label] = dict(flips=count, denominator=denominator, rate=count/denominator if denominator else None)
    predictions = None
    if complete:
        predictions = dict(P1_score_error_dominates_three_worlds=sum(g["mean_absolute_score_error"] > g["mean_absolute_refit_shift"] for g in groups.values()) >= 3,
                           P2_refit_improves_stack_three_worlds=sum(g["stack_refit_shift"]["mean"] > 0 for g in groups.values()) >= 3,
                           P3_more_flips_near_boundary=(flips["near"]["rate"] > flips["outside"]["rate"]
                                                       if all(flips[k]["rate"] is not None for k in flips) else None))
    return dict(version=VERSION, config=config, groups=groups, attempted=len(records), expected=len(expected),
                failed=len(records)-len(good), complete=complete, numerical_pass=numerical, precision_pass=precise,
                status="completed_development_diagnostic" if numerical and precise else "inconclusive",
                predictions=predictions, pooled_stack_flips=flips, clinical_release=False, confirmation=False)


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def artifact_hashes(root):
    """Stream bytes: preserve all existing artifact files, not only summaries."""
    result = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            result[str(p.resolve())] = file_hash(p)
    return result


def execute_snapshot(output, jobs):
    output = Path(output)
    manifest = json.loads((output/"protocol.json").read_text())
    if source_identity() != manifest["source"] or digest((ROOT/"docs"/PROTOCOL_NAME).read_text()) != manifest["protocol_digest"]:
        raise ValueError("Archived source or protocol differs from launch manifest")
    if any((output/"records").iterdir()) or any((output/"raw").iterdir()) or (output/"summary.json").exists():
        raise FileExistsError("Diagnostic already started; never overwrite or replace seeds")
    config = manifest["config"]
    tasks = [("development", w, r, config, str(output/"raw"/f"{w}_{r:03d}.npz"))
             for w in config["worlds"] for r in range(config["replicates"])]
    records = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for record in pool.map(task, tasks):
            atomic_json(output/"records"/f"{record['world']}_{record['replicate']:03d}.json", record)
            records.append(record)
            print(f"{record['world']}/{record['replicate']}: {record['status']} ({record.get('elapsed_seconds',0):.0f}s)", flush=True)
    atomic_json(output/"summary.json", summarize(records, config))


def launch(output, jobs=4):
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError("New diagnostic output root required; no overwrite or reseeding")
    preserved = artifact_hashes(ROOT/"artifacts")
    output.mkdir(parents=True)
    for name in ("records", "raw", "snapshot"):
        (output/name).mkdir()
    snapshot = output/"snapshot"
    for p in sorted((ROOT/"src").rglob("*.py")) + [ROOT/"pyproject.toml", ROOT/"docs"/PROTOCOL_NAME,
                                                       ROOT/"docs"/"TERMINAL_ENSEMBLE_PROTOCOL_20261017.md"]:
        dest = snapshot/p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
    atomic_json(output/"preserved_before.json", preserved)
    atomic_json(output/"protocol.json", dict(version=VERSION, config=CONFIG, source=source_identity(),
                                              protocol_digest=digest((ROOT/"docs"/PROTOCOL_NAME).read_text()),
                                              environment=environment(), clinical_release=False))
    env = dict(os.environ, PYTHONPATH=str(snapshot/"src"), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    result = subprocess.run([sys.executable, "-m", "treatmentrx.feedback.terminal_stack_diagnostic",
                             "--output-dir", str(output), "--jobs", str(jobs), "--execute-snapshot"], env=env, cwd=snapshot)
    changed = [name for name, h in preserved.items() if not Path(name).is_file() or file_hash(name) != h]
    atomic_json(output/"preservation.json", dict(checked=len(preserved), changed=changed, passed=not changed))
    if changed or result.returncode:
        raise RuntimeError("Diagnostic execution or historical artifact preservation failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--execute-snapshot", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Positive worker count required")
    (execute_snapshot if args.execute_snapshot else launch)(args.output_dir, args.jobs)


if __name__ == "__main__":
    main()
