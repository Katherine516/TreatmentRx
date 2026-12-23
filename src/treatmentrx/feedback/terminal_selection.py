"""Matched score/refit decomposition and a separately frozen selection screen."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import json
from pathlib import Path
import os
import time
import traceback

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_mechanism import CANDIDATES, procedure_scores
from treatmentrx.estimation.terminal_selection import fit_selection
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, generate, target_for

VERSION = "terminal-selection-v1"
PROTOCOL = "TERMINAL_SELECTION_PROTOCOL_20261018.md"
RULES = ("original", "repeated", "conservative", "consensus")
METRICS = ("score", "fold_value", "refit_value", "audit_score", "score_error",
           "audit_error", "refit_shift", "total_gap", "score_minus_audit")


def seed(phase, world, n, replicate, role):
    if (phase not in ("fixture", "diagnostic", "independent") or world not in WORLDS
            or type(n) is not int or n < 300 or type(replicate) is not int or replicate < 0
            or role not in ("train", "fit", "score_audit", "evaluation")):
        raise ValueError("Invalid selection study seed namespace")
    key = f"{VERSION}/{phase}/{world}/{n}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def decompose(scores, fold_outcomes, full_outcomes, audit_scores):
    """Columns refer to the same candidates; rollout rows are paired patients."""
    np = backend()
    s, f, r, a = [np.asarray(v, dtype=float) for v in
                  (scores, fold_outcomes, full_outcomes, audit_scores)]
    if (any(v.ndim != 2 or v.shape[0] < 2 or v.shape[1] != len(CANDIDATES)
            or not np.isfinite(v).all() for v in (s, f, r, a)) or f.shape != r.shape):
        raise ValueError("Finite matched candidate score/outcome matrices required")
    result = {}
    for contrast in (False, True):
        ss, ff, rr, aa = [v-v[:, :1] if contrast else v for v in (s, f, r, a)]
        records = {}
        for j, name in enumerate(CANDIDATES):
            sm, fm, rm, am = [float(v[:, j].mean()) for v in (ss, ff, rr, aa)]
            error, shift, gap = sm-fm, rm-fm, sm-rm
            residual = gap-(error-shift)
            if abs(residual) > 1e-10:
                raise ValueError("Decomposition identity failed")
            records[name] = dict(score=sm, fold_value=fm, refit_value=rm, audit_score=am,
                score_error=error, audit_error=am-fm, refit_shift=shift, total_gap=gap,
                score_minus_audit=sm-am, identity_residual=residual,
                fold_rollout_mcse=estimate(ff[:, j].tolist())["mcse"],
                refit_rollout_mcse=estimate(rr[:, j].tolist())["mcse"],
                shift_rollout_mcse=estimate((rr[:, j]-ff[:, j]).tolist())["mcse"])
        result["contrast" if contrast else "absolute"] = records
    return result


def evaluate_fit(fit, target, audit_cohort, evaluation_n, evaluation_seed):
    """Truth is available only here, after all choices and refits are frozen."""
    np = backend()
    repeats, n, count = fit.scores.shape
    if len(audit_cohort) != n or {p.patient_id for p in audit_cohort} & set(fit.audit["patient_ids"]):
        raise ValueError("An independent equal-size audit cohort is required")
    tree = particle_tree(target, evaluation_n, evaluation_seed)
    full = np.column_stack([tree_outcomes(tree, fit.full_fit.policies[name]) for name in CANDIDATES])
    frozen = np.zeros((repeats, evaluation_n, count))
    fresh_scores = np.zeros_like(fit.scores)
    seen = np.zeros((repeats, n), dtype=int)
    fold_records = []
    for fold in fit.folds:
        indices = list(fold.validation_indices)
        weight = len(indices)/n
        policies = [fold.fit.policies[name] for name in CANDIDATES]
        values = np.column_stack([tree_outcomes(tree, p) for p in policies])
        frozen[fold.repeat] += weight*values
        heldout = tuple(audit_cohort[i] for i in indices)
        fresh_scores[fold.repeat, indices], paths = procedure_scores(fold.train, heldout, target, policies)
        seen[fold.repeat, indices] += 1
        fold_records.append(dict(repeat=fold.repeat, fold=fold.fold, weight=weight,
            values={name: estimate(values[:, j].tolist()) for j, name in enumerate(CANDIDATES)},
            score_audit_ids=[p.patient_id for p in heldout],
            matched_audit_paths=(paths > 0).sum(axis=0).tolist()))
    if not (seen == 1).all():
        raise ValueError("Every audit patient must be assigned exactly once per repeat")
    decompositions = [decompose(fit.scores[i], frozen[i], full, fresh_scores[i]) for i in range(repeats)]
    averaged = decompose(fit.scores.mean(axis=0), frozen.mean(axis=0), full, fresh_scores.mean(axis=0))
    oracle = tree_outcomes(tree, Oracle(target))
    oracle_estimate = estimate(oracle.tolist())
    error = oracle_estimate["mean"]-exact_value(target)
    regrets = {name: estimate((oracle-full[:, j]).tolist()) for j, name in enumerate(CANDIDATES)}
    numerical = (abs(error) <= 6*oracle_estimate["mcse"]+1e-12 and
                 all(v["mean"] >= -6*v["mcse"]-1e-12 for v in regrets.values()))
    selectors = {}
    for name, j in fit.selected.items():
        d = decompositions[0] if name == "original" else averaged
        gain = estimate((full[:, j]-full[:, 0]).tolist())
        selectors[name] = dict(selected=CANDIDATES[j], gain=gain,
            versus_original=estimate((full[:, j]-full[:, fit.selected["original"]]).tolist()),
            value=estimate(full[:, j].tolist()), switched=j != 0,
            harmful_switch_point=j != 0 and gain["mean"] < -1e-12,
            harmful_switch_resolved=j != 0 and gain["mean"] < -2*gain["mcse"]-1e-12,
            decomposition={scale: d[scale][CANDIDATES[j]] for scale in ("absolute", "contrast")})
    second = None
    if fit.second_full_fit is not None:
        second = {name: estimate((tree_outcomes(tree, fit.second_full_fit.policies[name])-full[:, j]).tolist())
                  for j, name in enumerate(CANDIDATES)}
    audit = dict(fit.audit, score_audit_ids=[p.patient_id for p in audit_cohort],
                 fresh_audit_scores=fresh_scores.tolist(), frozen_fold_records=fold_records,
                 mixture_is_not_stagewise_voting=True)
    return dict(selectors=selectors, candidates=averaged, repeats=decompositions,
                same_cohort_seed_shift=second, oracle=oracle_estimate, oracle_regrets=regrets,
                oracle_reference_error=error, numerical_pass=bool(numerical), audit=audit)


def task(config, world, replicate):
    start = time.monotonic()
    identity = dict(phase=config["phase"], world=world, replicate=replicate, config_sha256=digest(config))
    seeds = {r: seed(config["phase"], world, config["n"], replicate, r)
             for r in ("train", "fit", "score_audit", "evaluation")}
    try:
        target = target_for(world)
        cohort = generate(config["n"], seeds["train"], target)
        fit = fit_selection(cohort, target, seeds["fit"], repeats=config["repeats"],
            outer_folds=config["outer_folds"], inner_folds=config["inner_folds"],
            random_draws=config["random_draws"], second_refit=config["phase"] == "diagnostic")
        result = evaluate_fit(fit, target, generate(config["n"], seeds["score_audit"], target),
                              config["evaluation_n"], seeds["evaluation"])
        return dict(identity, seeds=seeds, status="completed", clinical_release=False,
                    elapsed_seconds=time.monotonic()-start, **result)
    except Exception as error:
        return dict(identity, seeds=seeds, status="failed", error=f"{type(error).__name__}: {error}",
                    traceback=traceback.format_exc(), elapsed_seconds=time.monotonic()-start,
                    clinical_release=False)


def summarize(rows, config):
    keys = [(r["world"], r["replicate"]) for r in rows]
    expected = {(w, i) for w in config["worlds"] for i in range(config["replicates"])}
    if (len(set(keys)) != len(keys) or not set(keys) <= expected
            or any(r["config_sha256"] != digest(config) for r in rows)):
        raise ValueError("Duplicate, foreign or mismatched records")
    groups = {}
    for world in config["worlds"]:
        records = [r for r in rows if r["world"] == world]
        good = [r for r in records if r["status"] == "completed"]
        group = dict(expected=config["replicates"], attempted=len(records), completed=len(good),
                     failed=len(records)-len(good))
        if good:
            group["selectors"] = {}
            for name in RULES:
                selected = [r["selectors"][name] for r in good]
                group["selectors"][name] = dict(
                    gain=estimate([r["gain"]["mean"] for r in selected]),
                    versus_original=estimate([r["versus_original"]["mean"] for r in selected]),
                    switches=sum(r["switched"] for r in selected),
                    harmful_switch_point=sum(r["harmful_switch_point"] for r in selected),
                    harmful_switch_resolved=sum(r["harmful_switch_resolved"] for r in selected),
                    choices={c: sum(r["selected"] == c for r in selected) for c in CANDIDATES},
                    contrast={m: estimate([r["decomposition"]["contrast"][m] for r in selected]) for m in METRICS})
            group["candidates"] = {c: {m: estimate([r["candidates"]["contrast"][c][m] for r in good])
                                         for m in METRICS} for c in CANDIDATES}
        groups[world] = group
    complete = len(keys) == len(expected) and all(r["status"] == "completed" for r in rows)
    return dict(version=VERSION, config=config, expected=len(expected), attempted=len(rows),
                failed=sum(r["status"] != "completed" for r in rows), complete=complete,
                numerical_pass=complete and all(r["numerical_pass"] for r in rows), groups=groups,
                clinical_release=False, superiority_claim=False)


def verify(directory):
    directory = Path(directory)
    hashes = json.loads((directory/"checksums.json").read_text())
    actual = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file() and p.name != "checksums.json"}
    if actual != set(hashes) or any(hashlib.sha256((directory/p).read_bytes()).hexdigest() != h for p, h in hashes.items()):
        raise ValueError("Study inventory/checksum mismatch")
    config = json.loads((directory/"manifest.json").read_text())["config"]
    rows = [json.loads(p.read_text()) for p in sorted((directory/"workers").glob("*.json"))]
    for row in rows:
        if row["status"] == "completed":
            if hashlib.sha256((directory/row["audit_file"]).read_bytes()).hexdigest() != row["audit_sha256"]:
                raise ValueError("Audit digest mismatch")
    result = summarize(rows, config)
    if result != json.loads((directory/"summary.json").read_text()):
        raise ValueError("Re-summarization mismatch")
    return result


def verify_preservation(root):
    pins = json.loads((Path(root)/"preservation_before.json").read_text())
    if not pins or any(not Path(p).is_file() or hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in pins.items()):
        raise ValueError("A preserved artifact changed or disappeared")
    return len(pins)


def run(directory, config, jobs, plan):
    source = source_identity()
    if plan.get("source") != source or config not in plan.get("configs", []):
        raise ValueError("Matching frozen plan required")
    directory = Path(directory)
    if config["phase"] == "independent" and not verify(directory.parent/"diagnostic")["numerical_pass"]:
        raise ValueError("Qualified diagnostic phase required")
    directory.mkdir(parents=True, exist_ok=True)
    manifest = dict(version=VERSION, config=config, source=source, environment=environment(),
                    plan_sha256=digest(plan), protocol_sha256=plan["protocol_sha256"])
    if (directory/"manifest.json").exists():
        if json.loads((directory/"manifest.json").read_text()) != manifest:
            raise ValueError("Changed source/environment/protocol/configuration")
    elif any(directory.iterdir()):
        raise ValueError("New phase requires empty output directory")
    else:
        atomic_json(directory/"manifest.json", manifest)
    lock = directory/"run.lock"
    with lock.open("x") as handle:
        handle.write(str(os.getpid()))
    try:
        for sub in ("workers", "audits"):
            (directory/sub).mkdir(exist_ok=True)
        keys = [(w, i) for w in config["worlds"] for i in range(config["replicates"])
                if not (directory/"workers"/f"{w}_{i:04d}.json").exists()]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(task, config, *key): key for key in keys}
            for future in as_completed(futures):
                world, replicate = futures[future]
                try:
                    row = future.result()
                except Exception as error:
                    row = dict(phase=config["phase"], world=world, replicate=replicate,
                        config_sha256=digest(config), status="failed", error=f"worker: {error}")
                if "audit" in row:
                    name = f"audits/{world}_{replicate:04d}.json.gz"
                    payload = gzip.compress(json.dumps(row.pop("audit"), allow_nan=False).encode(), mtime=0)
                    temporary = directory/(name+".tmp")
                    temporary.write_bytes(payload)
                    temporary.replace(directory/name)
                    row["audit_file"], row["audit_sha256"] = name, hashlib.sha256(payload).hexdigest()
                atomic_json(directory/"workers"/f"{world}_{replicate:04d}.json", row)
                print(f"{config['phase']} {world}/{replicate}: {row['status']}", flush=True)
        if source_identity() != source:
            raise ValueError("Source changed during execution")
        rows = [json.loads(p.read_text()) for p in sorted((directory/"workers").glob("*.json"))]
        atomic_json(directory/"summary.json", summarize(rows, config))
        atomic_json(directory/"checksums.json", {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob("*") if p.is_file() and p.name not in ("checksums.json", "run.lock")})
    finally:
        lock.unlink()
    return verify(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--phase", choices=("diagnostic", "independent"), required=True)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Positive worker count required")
    root = Path(args.output)
    verify_preservation(root)
    base = dict(n=1000, worlds=list(WORLDS), evaluation_n=6000,
                outer_folds=3, inner_folds=3, random_draws=32)
    configs = [dict(base, phase="diagnostic", repeats=1, replicates=2),
               dict(base, phase="independent", repeats=2, replicates=3)]
    protocol = Path(__file__).resolve().parents[3]/"docs"/PROTOCOL
    plan = dict(version=VERSION, source=source_identity(), environment=environment(), configs=configs,
                protocol_sha256=hashlib.sha256(protocol.read_bytes()).hexdigest(), primary="consensus",
                preservation_sha256=hashlib.sha256((root/"preservation_before.json").read_bytes()).hexdigest(),
                clinical_release=False)
    path = root/"locked_plan.json"
    if path.exists():
        if json.loads(path.read_text()) != plan:
            raise ValueError("Locked execution plan changed")
    else:
        if args.phase != "diagnostic":
            raise ValueError("Diagnostic must run first")
        atomic_json(path, plan)
    config = next(c for c in configs if c["phase"] == args.phase)
    directory = root/args.phase
    result = verify(directory) if (directory/"checksums.json").exists() else run(directory, config, args.jobs, plan)
    print(json.dumps(dict(phase=args.phase, complete=result["complete"], failed=result["failed"],
                         numerical_pass=result["numerical_pass"], preserved_files=verify_preservation(root))), flush=True)
    if not result["numerical_pass"]:
        raise SystemExit("Phase did not qualify; subsequent execution blocked")


if __name__ == "__main__":
    main()
