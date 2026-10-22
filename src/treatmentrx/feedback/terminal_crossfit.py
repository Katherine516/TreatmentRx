"""Fresh repeated-crossfit/persistent-role screen; no edits to prior studies."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import time
import traceback

from treatmentrx.estimation.terminal_crossfit import NAMES, METHODS, fit_crossfit, select_scores
from treatmentrx.estimation.terminal_ensemble import LIBRARY, backend
from treatmentrx.estimation.terminal_revision import stable_winner
from treatmentrx.feedback.terminal_precision import paired, preservation
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, generate, target_for

VERSION = "terminal-crossfit-persistent-roles-v1"
PROTOCOL = "docs/TERMINAL_CROSSFIT_ROLES_PROTOCOL_20261019.md"
ROLES = ("train", "fit", "evaluation", "profiles")


def seed(phase, world, replicate, role):
    if (phase not in ("fixture", "screen") or world not in WORLDS or
            type(replicate) is not int or replicate < 0 or role not in ROLES):
        raise ValueError("Invalid crossfit study identity")
    key = f"{VERSION}/{phase}/{world}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def role_map(component):
    result = {}
    for stage in component["stages"]:
        for name, ids in (("core", stage["outcome_fit_ids"]), ("anchor", stage["anchor_ids"]),
                          (f'stage_{stage["stage"]}', stage["validation_ids"])):
            for patient in ids:
                if patient in result and result[patient] != name:
                    raise ValueError("Overlapping internal roles")
                result[patient] = name
    return result


def reconstruct(audit):
    """All headline contrasts and selections are rebuilt from saved raw arrays."""
    np = backend()
    fitted = audit["fit"]
    n = len(fitted["patient_ids"])
    repeat_n = len(next(iter(fitted["patient_scores"].values())))
    if (repeat_n not in (1, 2) or len(fitted["folds"]) != 3*repeat_n or
            len(audit["fold_outcomes"]) != len(fitted["folds"])):
        raise ValueError("Incomplete repeated-fold reference")
    full = np.asarray(audit["full_outcomes"])
    fold_y = [np.asarray(y) for y in audit["fold_outcomes"]]
    if (full.ndim != 2 or full.shape[1] != len(NAMES) or len(full) < 2 or
            any(y.shape != full.shape or not np.isfinite(y).all() for y in [full]+fold_y)):
        raise ValueError("Invalid complete-policy reference arrays")
    mixtures = np.zeros((repeat_n, len(full), len(NAMES)))
    for f, y in zip(fitted["folds"], fold_y):
        mixtures[f["repeat"]] += y*len(f["validation_indices"])/n
    reference = mixtures.mean(axis=0)
    full_contrast = full-full[:, :1]
    fold_contrast = reference-reference[:, :1]
    size = full-fold_y[0]
    metrics = dict(values={name: paired(full[:, j]) for j, name in enumerate(NAMES)},
        full_gain={name: paired(full_contrast[:, j]) for j, name in enumerate(NAMES)},
        individuals={s.name: paired(np.asarray(audit["individual_outcomes"])[j]-full[:, 0])
                     for j, s in enumerate(LIBRARY)},
        refit_shift={name: paired(full_contrast[:, j]-fold_contrast[:, j]) for j, name in enumerate(NAMES)},
        size_change={name: paired(size[:, j]) for j, name in enumerate(NAMES)},
        action_flips={}, role_changes={}, precision={}, selection={})
    for j, name in enumerate(NAMES):
        before = np.asarray(audit["profile_actions"]["fold0"])[j]
        after = np.asarray(audit["profile_actions"]["full"])[j]
        metrics["action_flips"][name] = (before != after).mean(axis=1).tolist()
    for name in NAMES[1:]:
        changed = []
        for small, large in zip(fitted["folds"][0]["fit"][name]["components"], fitted["full"][name]["components"]):
            a, b = role_map(small), role_map(large)
            if not set(a) <= set(b):
                raise ValueError("Small-fit patients absent from full fit")
            changed.append(sum(b[k] != v for k, v in a.items())/len(a))
        metrics["role_changes"][name] = changed
    widths = [2*paired(full_contrast[:, j])["mcse"] for j in range(len(NAMES))]
    widths += [2*paired(size[:, j])["mcse"] for j in range(len(NAMES))]
    widths += [2*paired(full_contrast[:, j]-fold_contrast[:, j])["mcse"] for j in range(len(NAMES))]
    for method in METHODS:
        scores = np.asarray(fitted["patient_scores"][method])
        selected, selection = select_scores(scores)
        if selected != fitted["selected"][method] or selection != fitted["selections"][method]:
            raise ValueError("Selection audit mismatch")
        vi = fitted["folds"][0]["validation_indices"]
        subsets = dict(one_fold=(scores[0, vi], fold_y[0]), one_repeat=(scores[0], mixtures[0]),
                       repeated=(scores.mean(axis=0), reference))
        metrics["precision"][method] = {}
        for subset, (s, f) in subsets.items():
            delta, truth = s-s[:, :1], f-f[:, :1]
            metrics["precision"][method][subset] = {
                name: dict(score=float(delta[:, j].mean()), value=float(truth[:, j].mean()),
                           error=float(delta[:, j].mean()-truth[:, j].mean()),
                           empirical_se=paired(delta[:, j])["mcse"], patient_n=len(s))
                for j, name in enumerate(NAMES)}
            widths.extend(2*paired(truth[:, j])["mcse"] for j in range(len(NAMES)))
        selected["one_fold"], _ = stable_winner(scores[0, vi], 0)
        metrics["selection"][method] = {}
        for rule, j in selected.items():
            subset = rule if rule in subsets else "repeated"
            sc = metrics["precision"][method][subset][NAMES[j]]
            gain = paired(full_contrast[:, j])
            metrics["selection"][method][rule] = dict(candidate=NAMES[j], **gain,
                score_error=sc["error"], refit_shift=gain["mean"]-sc["value"],
                negative_gain=gain["mean"] < -1e-12, below_two_mcse=gain["mean"] < -2*gain["mcse"])
    oracle = np.asarray(audit["oracle_outcomes"])
    oracle_check = paired(oracle-audit["oracle_exact"])
    oracle_pass = abs(oracle_check["mean"]) <= 6*oracle_check["mcse"]+1e-12
    all_y = [full] + fold_y + [np.asarray(audit["individual_outcomes"]).T]
    for y in all_y:
        for j in range(y.shape[1]):
            gap = paired(y[:, j]-oracle)
            oracle_pass &= gap["mean"] <= 6*gap["mcse"]+1e-12
    metrics["numerical"] = dict(oracle=oracle_check, oracle_pass=bool(oracle_pass),
        max_paired_half_width=max(widths), pass_gate=bool(oracle_pass and max(widths) <= .03))
    return metrics


def task(config, world, replicate):
    start = time.monotonic()
    seeds = {r: seed(config["phase"], world, replicate, r) for r in ROLES}
    identity = dict(world=world, replicate=replicate, config_sha256=digest(config), seeds=seeds)
    try:
        target = target_for(world)
        cohort = generate(config["n"], seeds["train"], target)
        fit = fit_crossfit(cohort, target, seeds["fit"], repeats=config["repeats"],
                           outer_folds=3, random_draws=config["random_draws"])
        fit_seconds = time.monotonic()-start
        # Nothing below this line can change the fitted policies or selections.
        tree = particle_tree(target, config["evaluation_n"], seeds["evaluation"])
        full = backend().column_stack([tree_outcomes(tree, p) for p in fit.full.policies])
        folded = [backend().column_stack([tree_outcomes(tree, p) for p in f.fit.policies]) for f in fit.folds]
        individuals = [tree_outcomes(tree, p).tolist() for p in fit.full.individuals]
        profiles = generate(config["profile_n"], seeds["profiles"], target)
        profile_actions = {name: [[p.choose([row.histories[t] for row in profiles], t).tolist()
                                  for t in range(4)] for p in menu.policies]
                           for name, menu in (("fold0", fit.folds[0].fit), ("full", fit.full))}
        audit = dict(fit=fit.audit, full_outcomes=full.tolist(), fold_outcomes=[y.tolist() for y in folded],
                     individual_outcomes=individuals, profile_actions=profile_actions,
                     profile_ids=[p.patient_id for p in profiles],
                     oracle_outcomes=tree_outcomes(tree, Oracle(target)).tolist(), oracle_exact=exact_value(target))
        row = dict(identity, status="ok", metrics=reconstruct(audit), fit_seconds=fit_seconds,
                   elapsed_seconds=time.monotonic()-start)
        audit["results_sha256"] = digest(row)
        return row, audit
    except Exception as error:
        return dict(identity, status="failed", error=repr(error), traceback=traceback.format_exc(),
                    elapsed_seconds=time.monotonic()-start), None


def stratified(records, getter):
    """Fixed equal-world estimand, MCSE from within-world independent replicates."""
    np = backend()
    groups = [[float(getter(r)) for r in records if r["world"] == w] for w in WORLDS]
    complete = all(groups)
    return dict(mean=float(np.mean([np.mean(g) for g in groups])) if complete else None,
        mcse=float(np.sqrt(sum(np.var(g, ddof=1)/len(g) for g in groups))/len(WORLDS))
        if all(len(g) >= 2 for g in groups) else None, counts=[len(g) for g in groups])


def precision_sizing(records, half_width, sd_multiplier=1.):
    """Approximate equal-world replication need, not a patient sample-size rule.

Normal-approximation precision only: not power for superiority, simultaneous
coverage, or a loss-rate guarantee. Two-replicate variance is very uncertain.
"""
    np = backend()
    if not math.isfinite(half_width) or half_width <= 0 or not math.isfinite(sd_multiplier) or sd_multiplier < 1:
        raise ValueError("Positive half-width and SD multiplier >= 1 required")
    groups = [[r["metrics"]["selection"]["spline"]["consensus"]["mean"]
               for r in records if r["world"] == w and r["status"] == "ok"] for w in WORLDS]
    if any(len(g) < 2 for g in groups):
        return dict(available=False, reason="At least two successful replicates per world required")
    variance_sum = sum(float(np.var(g, ddof=1)) for g in groups)
    if variance_sum <= 1e-15:
        # An all-anchor pilot has exactly zero gains by construction. It does
        # not establish zero sampling variance or justify a tiny confirmation.
        return dict(available=False, reason="Degenerate within-world pilot variance; more independent pilot evidence required",
                    observed_primary_switches=sum(r["metrics"]["selection"]["spline"]["consensus"].get("candidate", NAMES[0]) != NAMES[0]
                        for r in records if r["status"] == "ok"), superiority_power=False)
    per_world = max(2, math.ceil(1.96**2*sd_multiplier**2*variance_sum
                               /(len(WORLDS)**2*half_width**2)))
    return dict(available=True, half_width=half_width, sd_multiplier=sd_multiplier,
                replicates_per_world=per_world, total=per_world*len(WORLDS),
                conditional_on_pilot_variances=True, superiority_power=False)


def summarize(records, config):
    np = backend()
    allowed = {(w, i) for w in WORLDS for i in range(config["replicates"])}
    keys = [(r["world"], r["replicate"]) for r in records]
    if (len(keys) != len(set(keys)) or not set(keys) <= allowed or
            any(r["config_sha256"] != digest(config) for r in records)):
        raise ValueError("Duplicate, foreign or incompatible records")
    good = [r for r in records if r["status"] == "ok"]
    def metric(getter):
        return stratified(good, lambda r: getter(r["metrics"]))
    candidates = {}
    for name in NAMES:
        candidates[name] = dict(gain=metric(lambda m: m["full_gain"][name]["mean"]),
            signed_size_change=metric(lambda m: m["size_change"][name]["mean"]),
            absolute_size_change=metric(lambda m: abs(m["size_change"][name]["mean"])),
            negative_size_magnitude=metric(lambda m: max(0., -m["size_change"][name]["mean"])),
            negative_size_count=sum(r["metrics"]["size_change"][name]["mean"] < 0 for r in good),
            action_flip=metric(lambda m: np.mean(m["action_flips"][name])))
    scores, selections = {}, {}
    for method in METHODS:
        scores[method], selections[method] = {}, {}
        for subset in ("one_fold", "one_repeat", "repeated"):
            scores[method][subset] = {}
            for name in NAMES[1:]:
                mse = metric(lambda m: m["precision"][method][subset][name]["error"]**2)
                scores[method][subset][name] = dict(mse=mse, rmse=math.sqrt(mse["mean"]) if mse["mean"] is not None else None,
                    empirical_se=metric(lambda m: m["precision"][method][subset][name]["empirical_se"]))
        for rule in ("one_fold", "one_repeat", "repeated", "consensus"):
            selections[method][rule] = dict(gain=metric(lambda m: m["selection"][method][rule]["mean"]),
                switches=sum(r["metrics"]["selection"][method][rule]["candidate"] != NAMES[0] for r in good),
                negatives=sum(r["metrics"]["selection"][method][rule]["negative_gain"] for r in good))
    return dict(expected=len(allowed), attempted=len(records), successful=len(good), failed=len(records)-len(good),
        numerical_pass=len(good) == len(allowed) and all(r["metrics"]["numerical"]["pass_gate"] for r in good),
        candidates=candidates, scores=scores, selection=selections,
        role_change={name: metric(lambda m: np.mean(m["role_changes"][name])) for name in NAMES[1:]},
        individual_gains={s.name: metric(lambda m: m["individuals"][s.name]["mean"]) for s in LIBRARY},
        precision_sizing=[precision_sizing(records, h, multiplier)
                          for h in (.01, .02, .03) for multiplier in (1., 1.5, 2.)],
        clinical_release=False, confirmation=False)


def check_source(root, plan):
    repo = Path(__file__).resolve().parents[3]
    if (source_identity() != plan["source"] or environment() != plan["environment"] or
            hashlib.sha256((repo/PROTOCOL).read_bytes()).hexdigest() != plan["protocol_sha256"]):
        raise ValueError("Frozen source, protocol or environment changed")
    preservation(root)


def initialize(root):
    root = Path(root)
    if (root/"plan.json").exists():
        raise ValueError("Plan already frozen")
    preservation(root)
    repo = Path(__file__).resolve().parents[3]
    source = source_identity()
    for name in list(source["files"]) + [PROTOCOL]:
        dest = root/"source"/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo/name, dest)
    plan = dict(version=VERSION, source=source, environment=environment(),
        protocol_sha256=hashlib.sha256((repo/PROTOCOL).read_bytes()).hexdigest(),
        config=dict(phase="screen", replicates=2, n=1000, repeats=2, random_draws=32,
                    evaluation_n=16384, profile_n=512))
    atomic_json(root/"plan.json", plan)
    return plan


def verify(root, plan):
    folder = Path(root)/"screen"
    hashes = json.loads((folder/"checksums.json").read_text())
    files = {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in folder.rglob("*") if p.is_file() and p.name != "checksums.json"}
    if hashes != files:
        raise ValueError("Screen inventory/checksum mismatch")
    records = [json.loads(p.read_text()) for p in sorted((folder/"records").glob("*.json"))]
    summary = summarize(records, plan["config"])
    if summary != json.loads((folder/"summary.json").read_text()):
        raise ValueError("Summary reconstruction mismatch")
    for row in records:
        if row["status"] != "ok":
            continue
        with gzip.open(folder/"audits"/f'{row["world"]}_{row["replicate"]}.json.gz', "rt") as handle:
            audit = json.load(handle)
        if digest(row) != audit["results_sha256"] or reconstruct(audit) != row["metrics"]:
            raise ValueError("Raw numerical reconstruction mismatch")
        fitted = audit["fit"]
        ids = fitted["patient_ids"]
        by_repeat = {}
        if len(set(ids)) != len(ids) or set(ids) & set(audit["profile_ids"]):
            raise ValueError("Invalid cohort/profile provenance")
        for fold in fitted["folds"]:
            train, validation = set(fold["training_ids"]), set(fold["validation_ids"])
            if train & validation or train | validation != set(ids):
                raise ValueError("Outer training/validation provenance mismatch")
            if [ids[i] for i in fold["validation_indices"]] != fold["validation_ids"]:
                raise ValueError("Patient score row mapping mismatch")
            by_repeat.setdefault(fold["repeat"], []).extend(fold["validation_indices"])
            for name in NAMES[1:]:
                for component in fold["fit"][name]["components"]:
                    if set(role_map(component)) != train:
                        raise ValueError("Backward fit outside outer training patients")
        if (set(by_repeat) != set(range(plan["config"]["repeats"])) or
                any(sorted(indices) != list(range(len(ids))) for indices in by_repeat.values())):
            raise ValueError("Patients not scored exactly once per repeat")
        if any(row["metrics"]["role_changes"]["persistent"]):
            raise ValueError("Persistent patient role changed")
    return summary


def run(root, jobs=4):
    root = Path(root)
    plan = json.loads((root/"plan.json").read_text())
    check_source(root, plan)
    folder = root/"screen"
    if (folder/"checksums.json").exists():
        return verify(root, plan)
    folder.mkdir(exist_ok=True)
    lock = folder/"running.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        for name in ("records", "audits"):
            (folder/name).mkdir(exist_ok=True)
        config = plan["config"]
        todo = [(w, i) for w in WORLDS for i in range(config["replicates"])
                if not (folder/"records"/f"{w}_{i}.json").exists()]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(task, config, w, i): (w, i) for w, i in todo}
            for future in as_completed(futures):
                w, i = futures[future]
                try:
                    row, audit = future.result()
                except Exception as error:
                    row, audit = dict(world=w, replicate=i, status="failed", config_sha256=digest(config),
                                      error=repr(error), elapsed_seconds=None), None
                if audit is not None:
                    with gzip.open(folder/"audits"/f"{w}_{i}.json.gz", "wt") as handle:
                        json.dump(audit, handle, sort_keys=True, allow_nan=False)
                atomic_json(folder/"records"/f"{w}_{i}.json", row)
                print(w, i, row["status"], row["elapsed_seconds"], flush=True)
        records = [json.loads(p.read_text()) for p in sorted((folder/"records").glob("*.json"))]
        atomic_json(folder/"summary.json", summarize(records, config))
        check_source(root, plan)
    finally:
        lock.unlink()
    atomic_json(folder/"checksums.json", {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "checksums.json"})
    return verify(root, plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--phase", choices=("init", "screen", "verify"), required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Positive worker count required")
    if args.phase == "init":
        print(initialize(args.root)["source"]["sha256"])
    elif args.phase == "verify":
        plan = json.loads((args.root/"plan.json").read_text())
        check_source(args.root, plan)
        print(json.dumps(verify(args.root, plan), indent=2))
    else:
        print(json.dumps(run(args.root, args.jobs), indent=2))


if __name__ == "__main__":
    main()
