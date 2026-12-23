"""Frozen, resumable stability/precision screen, separate from completed studies."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import time
import traceback

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_precision import (
    FIT_SEED_STRIDE, SCORE_METHODS, fit_stabilized, precision_scores,
)
from treatmentrx.estimation.terminal_revision import fit_global, stable_winner
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, generate, target_for

VERSION = "terminal-stability-precision-v1"
PROTOCOL = "docs/TERMINAL_STABILITY_PRECISION_PROTOCOL_20261019.md"
NAMES = ("selected_single", "rich", "aggregate")


def seed(phase, world, replicate, role):
    if (phase not in ("fixture", "diagnostic", "independent") or world not in WORLDS or
            type(replicate) is not int or replicate < 0 or
            role not in ("train", "composition", "fit", "evaluation")):
        raise ValueError("Invalid precision-study identity")
    return int.from_bytes(hashlib.sha256(f"{VERSION}/{phase}/{world}/{replicate}/{role}".encode()).digest()[:8], "big")


def preservation(root):
    saved = json.loads((Path(root)/"preservation_before.json").read_text())
    current = {str(p.resolve()) for r in saved["roots"] for p in Path(r).rglob("*") if p.is_file()}
    if current != set(saved["files"]):
        raise ValueError("Completed study inventory changed")
    for name, sha in saved["files"].items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != sha:
            raise ValueError(f"Completed study changed: {name}")
    return len(current)


def paired(values):
    np = backend()
    return dict(mean=float(np.mean(values)), mcse=float(np.std(values, ddof=1)/np.sqrt(len(values))))


def task(config, world, replicate):
    start = time.monotonic()
    identity = dict(world=world, replicate=replicate, phase=config["phase"], config_sha256=digest(config))
    seeds = {r: seed(config["phase"], world, replicate, r) for r in ("train", "composition", "fit", "evaluation")}
    try:
        np = backend()
        target = target_for(world)
        cohort = list(generate(1000, seeds["train"], target))
        random.Random(seeds["composition"]).shuffle(cohort)
        cohort = tuple(cohort)
        fits, policies, audits, score_records = {}, {}, {}, {}
        for n in config["sizes"]:
            train = cohort[:n]
            global_fit = fit_global(train, target, seeds["fit"], folds=3, repeats=1)
            anchor = global_fit.models[global_fit.audit["selected"]["repeated_single"]]
            groups = tuple(fit_stabilized(train, target, seeds["fit"]+40001+g*3*FIT_SEED_STRIDE)
                           for g in range(2))
            fits[n] = groups
            bank = dict(selected_single=anchor)
            for g, group in enumerate(groups):
                bank[f"rich_{g}"] = group.components[0].policy
                bank[f"aggregate_{g}"] = group.policy
            policies[n] = bank
            audits[str(n)] = dict(global_fit=global_fit.audit, groups=[g.audit for g in groups])
        train, heldout = cohort[:667], cohort[667:]
        menu = [policies[667]["selected_single"], policies[667]["rich_0"], policies[667]["aggregate_0"]]
        for method in SCORE_METHODS:
            scores, paths = precision_scores(train, heldout, target, menu, method)
            selected, audit = stable_winner(scores, 0)
            score_records[method] = dict(scores=scores.tolist(), matched_paths=(paths > 0).sum(axis=0).tolist(),
                                         selected=NAMES[selected], selection=audit)
        # Truth is evaluated only after all fits and observed-data choices freeze.
        tree = particle_tree(target, config["evaluation_n"], seeds["evaluation"])
        outcomes = {n: {name: tree_outcomes(tree, p) for name, p in bank.items()} for n, bank in policies.items()}
        oracle = tree_outcomes(tree, Oracle(target))
        oracle_check = paired(oracle-exact_value(target))
        oracle_pass = abs(oracle_check["mean"]) <= 6*oracle_check["mcse"]+1e-12
        values, stability, shifts, comparisons, precision = {}, {}, {}, {}, {}
        widths = []
        for n, bank in outcomes.items():
            values[str(n)] = {name: paired(y) for name, y in bank.items()}
            stability[str(n)] = {}
            comparisons[str(n)] = {}
            for name in ("rich", "aggregate"):
                diff = paired(bank[name+"_1"]-bank[name+"_0"])
                stability[str(n)][name] = diff
                widths.append(2*diff["mcse"])
            for name in ("rich_0", "aggregate_0"):
                diff = paired(bank[name]-bank["selected_single"])
                comparisons[str(n)][name] = diff
                widths.append(2*diff["mcse"])
            gain = paired(bank["aggregate_0"]-bank["rich_0"])
            comparisons[str(n)]["aggregation_gain"] = gain
            widths.append(2*gain["mcse"])
            for y in bank.values():
                d = paired(y-oracle)
                oracle_pass &= d["mean"] <= 6*d["mcse"]+1e-12
            if n != 667:
                shifts[str(n)] = {name: paired(bank[name+"_0"]-outcomes[667][name+"_0"])
                                  for name in ("rich", "aggregate")}
                widths.extend(2*d["mcse"] for d in shifts[str(n)].values())
        reference = np.column_stack([outcomes[667]["selected_single"], outcomes[667]["rich_0"], outcomes[667]["aggregate_0"]])
        final = np.column_stack([outcomes[1000]["selected_single"], outcomes[1000]["rich_0"], outcomes[1000]["aggregate_0"]])
        for method, record in score_records.items():
            sc = np.asarray(record["scores"])
            delta, truth = sc-sc[:, :1], reference-reference[:, :1]
            precision[method] = {}
            for j, name in enumerate(NAMES):
                precision[method][name] = dict(score=float(sc[:, j].mean()),
                    value=float(reference[:, j].mean()), absolute_error=float(sc[:, j].mean()-reference[:, j].mean()),
                    contrast_error=float(delta[:, j].mean()-truth[:, j].mean()),
                    contrast_se=paired(delta[:, j])["mcse"], contrast_reference_mcse=paired(truth[:, j])["mcse"])
                widths.append(2*paired(truth[:, j])["mcse"])
            j = NAMES.index(record["selected"])
            gain = paired(final[:, j]-final[:, 0])
            widths.append(2*gain["mcse"])
            precision[method]["selection"] = dict(candidate=record["selected"], **gain,
                negative_gain=gain["mean"] < -1e-12, below_two_mcse=gain["mean"] < -2*gain["mcse"],
                score_error=float(delta[:, j].mean()-truth[:, j].mean()),
                refit_shift=float((final[:, j]-final[:, 0]-truth[:, j]).mean()))
        numerical = dict(oracle=oracle_check, oracle_pass=bool(oracle_pass),
                         max_paired_half_width=max(widths), pass_gate=bool(oracle_pass and max(widths) <= .03))
        result = dict(identity, status="ok", seeds=seeds, values=values, stability=stability,
                      shifts=shifts, comparisons=comparisons, precision=precision,
                      numerical=numerical, elapsed_seconds=time.monotonic()-start)
        audit = dict(fits=audits, scores=score_records, training_ids=[p.patient_id for p in train],
                     score_ids=[p.patient_id for p in heldout], results_sha256=digest(result),
                     rollout_outcomes={str(n): {name: y.tolist() for name, y in bank.items()}
                                       for n, bank in outcomes.items()}, oracle_outcomes=oracle.tolist())
        return result, audit
    except Exception as error:
        return dict(identity, status="failed", seeds=seeds, error=repr(error), traceback=traceback.format_exc(),
                    elapsed_seconds=time.monotonic()-start), None


def summarize(records, config):
    keys = [(r["world"], r["replicate"]) for r in records]
    allowed = {(w, i) for w in WORLDS for i in range(config["replicates"])}
    if (len(set(keys)) != len(keys) or not set(keys) <= allowed or
            any(r["config_sha256"] != digest(config) for r in records)):
        raise ValueError("Duplicate, foreign or incompatible records")
    good = [r for r in records if r["status"] == "ok"]
    def metrics(rows):
        np = backend()
        out = {}
        for kind in ("rich", "aggregate"):
            out[kind] = dict(
                seed_abs_change=estimate([abs(r["stability"]["1000"][kind]["mean"]) for r in rows]),
                size_abs_change=estimate([abs(r["shifts"]["1000"][kind]["mean"]) for r in rows]),
                gain_vs_single=estimate([r["comparisons"]["1000"][kind+"_0"]["mean"] for r in rows]))
        out["scores"] = {}
        for method in SCORE_METHODS:
            items = {}
            for kind in NAMES[1:]:
                errors = [r["precision"][method][kind]["contrast_error"] for r in rows]
                items[kind] = dict(error=estimate(errors), mae=float(np.mean(np.abs(errors))) if errors else None,
                                   rmse=float(np.sqrt(np.mean(np.square(errors)))) if errors else None,
                                   se=estimate([r["precision"][method][kind]["contrast_se"] for r in rows]))
            items["selection_gain"] = estimate([r["precision"][method]["selection"]["mean"] for r in rows])
            items["negative_selections"] = sum(r["precision"][method]["selection"]["negative_gain"] for r in rows)
            items["switches"] = sum(r["precision"][method]["selection"]["candidate"] != "selected_single" for r in rows)
            out["scores"][method] = items
        return out
    return dict(expected=len(allowed), attempted=len(records), successful=len(good), failed=len(records)-len(good),
                numerical_pass=len(good) == len(allowed) and all(r["numerical"]["pass_gate"] for r in good),
                pooled=metrics(good), worlds={w: metrics([r for r in good if r["world"] == w]) for w in WORLDS},
                pooled_is_equal_world_only_when_complete=True, clinical_release=False)


def verify_phase(root, phase, plan):
    folder = Path(root)/phase
    hashes = json.loads((folder/"checksums.json").read_text())
    inventory = {str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file() and p.name != "checksums.json"}
    if inventory != set(hashes):
        raise ValueError("Phase inventory mismatch")
    for name, sha in hashes.items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != sha:
            raise ValueError(f"Phase checksum mismatch: {name}")
    records = [json.loads(p.read_text()) for p in sorted((folder/"records").glob("*.json"))]
    if summarize(records, plan["phases"][phase]) != json.loads((folder/"summary.json").read_text()):
        raise ValueError("Phase summary mismatch")
    for row in records:
        if row["status"] == "ok":
            with gzip.open(folder/"audits"/f'{row["world"]}_{row["replicate"]}.json.gz', "rt") as handle:
                audit = json.load(handle)
            if audit["results_sha256"] != digest(row) or set(audit["training_ids"]) & set(audit["score_ids"]):
                raise ValueError("Audit provenance mismatch")
            np = backend()
            outcome = audit["rollout_outcomes"]
            for n, bank in outcome.items():
                for name, values in bank.items():
                    if paired(values) != row["values"][n][name]:
                        raise ValueError("Rollout value reconstruction mismatch")
                for kind in ("rich", "aggregate"):
                    if paired(np.asarray(bank[kind+"_1"])-bank[kind+"_0"]) != row["stability"][n][kind]:
                        raise ValueError("Seed contrast reconstruction mismatch")
                    if n != "667" and paired(np.asarray(bank[kind+"_0"])-outcome["667"][kind+"_0"]) != row["shifts"][n][kind]:
                        raise ValueError("Size contrast reconstruction mismatch")
            for method, record in audit["scores"].items():
                scores = np.asarray(record["scores"])
                j, selection = stable_winner(scores, 0)
                if selection != record["selection"] or NAMES[j] != record["selected"]:
                    raise ValueError("Score selection reconstruction mismatch")
                for k, name in enumerate(NAMES):
                    if abs(scores[:, k].mean()-row["precision"][method][name]["score"]) > 1e-12:
                        raise ValueError("Score reconstruction mismatch")
                    key = "selected_single" if k == 0 else name+"_0"
                    truth = np.asarray(outcome["667"][key])-outcome["667"]["selected_single"]
                    error = float((scores[:, k]-scores[:, 0]).mean()-truth.mean())
                    if abs(error-row["precision"][method][name]["contrast_error"]) > 1e-12:
                        raise ValueError("Score error reconstruction mismatch")
                key = "selected_single" if j == 0 else NAMES[j]+"_0"
                gain = paired(np.asarray(outcome["1000"][key])-outcome["1000"]["selected_single"])
                if any(gain[k] != row["precision"][method]["selection"][k] for k in gain):
                    raise ValueError("Selected full-refit value reconstruction mismatch")
    return json.loads((folder/"summary.json").read_text())


def initialize(root):
    root = Path(root)
    if (root/"plan.json").exists():
        raise ValueError("Plan already frozen")
    preservation(root)
    repo = Path(__file__).resolve().parents[3]
    source = source_identity()
    extra = {PROTOCOL: hashlib.sha256((repo/PROTOCOL).read_bytes()).hexdigest()}
    for name in list(source["files"])+list(extra):
        dest = root/"source"/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo/name, dest)
    plan = dict(version=VERSION, source=source, extra=extra, environment=environment(),
                phases={p: dict(phase=p, replicates=r, sizes=sizes, evaluation_n=16384)
                        for p, r, sizes in (("diagnostic", 1, [667, 800, 1000]),
                                             ("independent", 2, [667, 1000]))})
    atomic_json(root/"plan.json", plan)
    return plan


def run(root, phase, jobs):
    root = Path(root)
    plan = json.loads((root/"plan.json").read_text())
    repo = Path(__file__).resolve().parents[3]
    if (plan["source"] != source_identity() or plan["environment"] != environment() or
            any(hashlib.sha256((repo/name).read_bytes()).hexdigest() != sha for name, sha in plan["extra"].items())):
        raise ValueError("Frozen source/environment/protocol changed")
    preservation(root)
    if phase == "independent" and not verify_phase(root, "diagnostic", plan)["numerical_pass"]:
        raise ValueError("Diagnostic gate is closed")
    folder = root/phase
    if (folder/"checksums.json").exists():
        return verify_phase(root, phase, plan)
    folder.mkdir(exist_ok=True)
    lock = folder/"running.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(fd)
    try:
        for name in ("records", "audits"):
            (folder/name).mkdir(exist_ok=True)
        config = plan["phases"][phase]
        todo = [(w, i) for w in WORLDS for i in range(config["replicates"])
                if not (folder/"records"/f"{w}_{i}.json").exists()]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(task, config, w, i): (w, i) for w, i in todo}
            for future in as_completed(futures):
                w, i = futures[future]
                row, audit = future.result()
                if audit is not None:
                    path = folder/"audits"/f"{w}_{i}.json.gz"
                    with gzip.open(path, "wt") as handle:
                        json.dump(audit, handle, sort_keys=True, allow_nan=False)
                atomic_json(folder/"records"/f"{w}_{i}.json", row)
                print(f'{phase} {w}/{i}: {row["status"]} ({row["elapsed_seconds"]:.1f}s)', flush=True)
        records = [json.loads(p.read_text()) for p in sorted((folder/"records").glob("*.json"))]
        summary = summarize(records, config)
        atomic_json(folder/"summary.json", summary)
        if source_identity() != plan["source"]:
            raise ValueError("Source changed during evaluation")
    finally:
        lock.unlink()
    atomic_json(folder/"checksums.json", {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "checksums.json"})
    verify_phase(root, phase, plan)
    preservation(root)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--phase", choices=("init", "diagnostic", "independent", "verify"), required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Positive worker count required")
    if args.phase == "init":
        plan = initialize(args.root)
        print("Frozen source:", plan["source"]["sha256"])
    elif args.phase == "verify":
        plan = json.loads((args.root/"plan.json").read_text())
        for p in plan["phases"]:
            print(p, verify_phase(args.root, p, plan)["successful"])
        print("Preserved files:", preservation(args.root))
    else:
        result = run(args.root, args.phase, args.jobs)
        print(json.dumps({k: result[k] for k in ("expected", "successful", "failed", "numerical_pass")}))


if __name__ == "__main__":
    main()
