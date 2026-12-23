"""Prospective precision and fixed-policy scoring diagnosis, never serving.

Policies, selection indices and FQE coefficients freeze before assessment. Audit
patients never enter any fit. Local checkpoints are trusted research artifacts,
not an import format: pickle loading is restricted to this run's hashed files.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import pickle
import shutil
import subprocess
import sys
import time
import traceback

from treatmentrx.estimation import terminal_stack as stack
from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation.terminal_ensemble import backend, _nuisance_design, _operator
from treatmentrx.simulation.terminal_benefit import validate_cohort
from treatmentrx.simulation.terminal_revision import generate, target_for, Oracle, exact_value
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_headroom import tree_data, outcomes
from treatmentrx.feedback.terminal_stack_diagnostic import artifact_hashes, file_hash, decomposition
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, source_identity

VERSION = "terminal-score-audit-v1"
PROTOCOL = "TERMINAL_SCORE_AUDIT_PROTOCOL_20261023.md"
ROOT = Path(__file__).resolve().parents[3]
CONFIG = dict(worlds=["shared", "delayed", "complementary", "stage_specialists"],
              replicates=2, n=1000, repeats=2, folds=5, draws=512,
              assessment_n=32000, chunk_n=2000, audit_n=8000, audit_blocks=8,
              mcse_budget=.002)
ROLES = ("train", "fit", "folds", "weights", "assessment", "audit")


def seed(phase, world, replicate, role, index=0):
    if (phase not in ("fixture", "development") or world not in CONFIG["worlds"]
            or role not in ROLES or type(replicate) is not int or replicate < 0
            or type(index) is not int or index < 0):
        raise ValueError("Invalid audit seed identity")
    key = f"{VERSION}/{phase}/{world}/{replicate}/{role}/{index}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def estimate(values):
    np = backend()
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or len(x) < 2 or not np.isfinite(x).all():
        raise ValueError("At least two finite independent values required")
    sd = float(x.std(ddof=1))
    return dict(n=len(x), mean=float(x.mean()), sd=sd, mcse=sd/math.sqrt(len(x)))


def fit_fqe(train, target, actions):
    """The existing FQE arithmetic, split from evaluation so it can be frozen."""
    np = backend()
    validate_cohort(train, target)
    count = actions[0].shape[1]
    pseudo = np.repeat(np.asarray([p.endpoint for p in train])[:, None], count, axis=1)
    betas = [None]*4
    for t in reversed(range(4)):
        hs = [p.histories[t] for p in train]
        actual = [p.actions[t] for p in train]
        betas[t] = _operator(_nuisance_design(hs, target, actual), 1.) @ pseudo
        q = np.stack([_nuisance_design(hs, target, [a]*len(train)) @ betas[t]
                      for a in (0, 1)], axis=2)
        pseudo = np.take_along_axis(q, actions[t][:, :, None], axis=2)[:, :, 0]
    return dict(betas=tuple(betas), training_ids=frozenset(p.patient_id for p in train))


def fixed_scores(cohort, target, actions, nuisance, panel):
    """Evaluate once-fitted FQE; retain the forward expansion of sequential DR."""
    np = backend()
    validate_cohort(cohort, target)
    if nuisance["training_ids"] & {p.patient_id for p in cohort}:
        raise ValueError("Nuisance-training/audit overlap")
    n, count = len(cohort), actions[0].shape[1]
    chosen, actual, ratios = [], [], []
    for t in range(4):
        hs = [p.histories[t] for p in cohort]
        a = np.asarray([p.actions[t] for p in cohort])
        q = np.stack([_nuisance_design(hs, target, [v]*n) @ nuisance["betas"][t]
                      for v in (0, 1)], axis=2)
        chosen.append(np.take_along_axis(q, actions[t][:, :, None], axis=2)[:, :, 0])
        actual.append(np.take_along_axis(q, np.broadcast_to(a[:, None, None], (n, count, 1)), axis=2)[:, :, 0])
        ratios.append((actions[t] == a[:, None])/np.asarray([p.probabilities[t] for p in cohort])[:, None])
    endpoint = np.repeat(np.asarray([p.endpoint for p in cohort])[:, None], count, axis=1)
    dr = endpoint.copy()
    for t in reversed(range(4)):
        dr = chosen[t] + ratios[t]*(dr-actual[t])
    path = np.ones((n, count))
    parts = [chosen[0][:, panel]]
    for t in range(4):
        path *= ratios[t]
        future = chosen[t+1] if t < 3 else endpoint
        parts.append((path*(future-actual[t]))[:, panel])
    components = np.stack(parts, axis=2)
    if not np.isfinite(dr).all() or not np.allclose(components.sum(axis=2), dr[:, panel], atol=1e-10, rtol=0):
        raise ValueError("Nonfinite scores or failed DR decomposition")
    return dr, path[:, panel], components


def bank_actions(models, names, cohort, bank):
    return stack.candidate_actions(models, names, cohort, [bank])


def summary_error(scores, assessed):
    score, truth = estimate(scores), estimate(assessed)
    se = math.hypot(score["mcse"], truth["mcse"])
    error = score["mean"]-truth["mean"]
    return dict(score=score, assessment=truth, error=error, combined_se=se,
                standardized_error=error/se if se else None)


def noise_pairs(scores, vertices, blocks):
    """Independent selection/test block pairs; no policy or nuisance refitting."""
    np = backend()
    if blocks < 2 or blocks % 2 or len(scores) % blocks:
        raise ValueError("Even, equally sized disjoint audit blocks required")
    rows = np.asarray(scores).reshape(blocks, len(scores)//blocks, -1).mean(axis=1)
    result = {}
    for label, bank in (("full", np.arange(scores.shape[1])), ("reduced", np.arange(vertices+1))):
        pairs = []
        for b in range(0, blocks, 2):
            winner = int(bank[rows[b, bank].argmax()])
            single = int(rows[b, :vertices].argmax())
            selected = float(rows[b, winner]-rows[b, single])
            tested = float(rows[b+1, winner]-rows[b+1, single])
            pairs.append(dict(selection_block=b, test_block=b+1, winner=winner, single=single,
                              selected_gain=selected, test_gain=tested, optimism=selected-tested))
        result[label] = dict(pairs=pairs, mean_optimism=sum(p["optimism"] for p in pairs)/len(pairs),
                             mean_test_gain=sum(p["test_gain"] for p in pairs)/len(pairs))
    return result


def precision_task(args):
    phase, world, replicate, config, directory = args
    out = Path(directory)
    out.mkdir()
    identity = dict(world=world, replicate=replicate, config_sha256=digest(config))
    started = time.monotonic()
    try:
        np = backend()
        seeds = {r: seed(phase, world, replicate, r) for r in ROLES}
        target = target_for(world)
        cohort = generate(config["n"], seeds["train"], target)
        trace = {}
        fitted = stack.fit_stack(cohort, target, seeds["fit"] % 2**31, seeds["folds"], seeds["weights"],
                                 repeats=config["repeats"], folds=config["folds"], draws=config["draws"], trace=trace)
        if fitted.audit["failures"] or fitted.names != lib.NAMES:
            raise ValueError("Complete prespecified learner library required")
        bank = trace["banks"][0]
        k = len(fitted.names)
        selected = trace["chosen"]["stack_11"]
        single = trace["chosen"]["single"]
        panel = list(range(k+1)) + [selected]
        frozen, provenance = [], []
        for (r, f, held), (train, heldout, models) in zip(trace["splits"], trace["fits"]):
            nuisance = fit_fqe(train, target, bank_actions(models, fitted.names, train, bank))
            scores, _, _ = fixed_scores(heldout, target, bank_actions(models, fitted.names, heldout, bank), nuisance, panel)
            if not np.allclose(scores, trace["scores"][r, held, :len(bank["weights"])], atol=1e-10, rtol=0):
                raise ValueError("Frozen nuisance does not reconstruct original CV scores")
            weight = len(held)/(len(cohort)*config["repeats"])
            frozen.append(dict(models=models, nuisance=nuisance, weight=weight))
            provenance.append(dict(repeat=r, fold=f, heldout_indices=held, weight=weight,
                                   train_ids_sha256=digest(sorted(nuisance["training_ids"]))))
        if not math.isclose(sum(f["weight"] for f in frozen), 1., abs_tol=1e-12):
            raise ValueError("Invalid fold mixture")
        payload = dict(frozen=frozen, full=fitted, target=target, bank=bank, panel=panel,
                       single=single, train_ids=frozenset(p.patient_id for p in cohort))
        # This is only our own newly created local data. No external model loading.
        with gzip.open(out/"frozen.pkl.gz", "wb") as handle:
            pickle.dump(payload, handle, protocol=4)
        checkpoint_hash = file_hash(out/"frozen.pkl.gz")
        cv = trace["scores"][:, :, :len(bank["weights"])]
        np.savez_compressed(out/"cv.npz", scores=cv, paths=trace["paths"][:, :, :len(bank["weights"])])
        cv_means = cv.mean(axis=(0, 1))
        del trace
        print(f"{world}/{replicate}: policies and nuisances frozen", flush=True)
        full_chunks, fold_chunks, oracle_chunks = [], [], []
        checks = []
        chunk_seeds = []
        for index, start in enumerate(range(0, config["assessment_n"], config["chunk_n"])):
            chunk_seed = seed(phase, world, replicate, "assessment", index)
            chunk_seeds.append(chunk_seed)
            tree = particle_tree(target, min(config["chunk_n"], config["assessment_n"]-start), chunk_seed)
            weights = bank["weights"][panel]
            full = outcomes(tree_data(tree, fitted.models, fitted.names), [weights]*4, "stack", bank["columns"])
            folded = np.zeros_like(full)
            for j, fold in enumerate(frozen):
                values = outcomes(tree_data(tree, fold["models"], fitted.names), [weights]*4, "stack", bank["columns"])
                folded += fold["weight"]*values
                if index == 0 and j == 0:
                    policy = lib.CombinedPolicy(tuple(fold["models"][n] for n in fitted.names),
                                                (weights[-1],)*4, "stack")
                    checks.append(bool(np.array_equal(values[:, -1], tree_outcomes(tree, policy))))
            if index == 0:
                checks.append(bool(np.array_equal(full[:, -1], tree_outcomes(tree, fitted.policy("stack_11")))))
                checks.append(bool(np.array_equal(full[:, single], tree_outcomes(tree, fitted.policy("single")))))
            full_chunks.append(full)
            fold_chunks.append(folded)
            oracle_chunks.append(tree_outcomes(tree, Oracle(target)))
        full, folded, oracle = np.concatenate(full_chunks), np.concatenate(fold_chunks), np.concatenate(oracle_chunks)
        np.savez_compressed(out/"assessment.npz", full=full, folded=folded, oracle=oracle)
        gains = dict(fold=folded[:, -1]-folded[:, single], full=full[:, -1]-full[:, single])
        gains["refit"] = gains["full"]-gains["fold"]
        assessed = {key: estimate(value) for key, value in gains.items()}
        oracle_est = estimate(oracle)
        z = (oracle_est["mean"]-exact_value(target))/oracle_est["mcse"]
        record = dict(identity, status="completed", seeds=seeds, chunk_seeds=chunk_seeds,
                      names=list(fitted.names), panel_indices=panel, selected=selected, single=single,
                      cv_means=cv_means.tolist(), learning_audit=fitted.audit, provenance=provenance,
                      checkpoint_sha256=checkpoint_hash,
                      cv_sha256=file_hash(out/"cv.npz"), assessment_sha256=file_hash(out/"assessment.npz"),
                      relative=decomposition(float(cv_means[selected]-cv_means[single]),
                                             assessed["fold"]["mean"], assessed["full"]["mean"]),
                      assessment=assessed, numerical=dict(direct_checks=checks, oracle_z=z,
                          original_three_mcse_pass=abs(z) <= 3, passed=all(checks) and abs(z) <= 6),
                      precision_pass=all(v["mcse"] <= config["mcse_budget"] for v in assessed.values()),
                      elapsed_seconds=time.monotonic()-started)
    except Exception as error:
        record = dict(identity, status="failed", error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc())
    atomic_json(out/"precision.json", record)
    print(f"{world}/{replicate}: precision {record['status']}, budget={record.get('precision_pass')}", flush=True)
    return record


def audit_task(args):
    phase, world, replicate, config, directory = args
    out = Path(directory)
    identity = dict(world=world, replicate=replicate, config_sha256=digest(config))
    started = time.monotonic()
    try:
        np = backend()
        prior = json.loads((out/"precision.json").read_text())
        if prior["status"] != "completed":
            raise ValueError("Precision task failed; no valid frozen checkpoint")
        for name, key in (("frozen.pkl.gz", "checkpoint_sha256"), ("assessment.npz", "assessment_sha256")):
            if file_hash(out/name) != prior[key]:
                raise ValueError("Frozen checkpoint or assessment checksum differs")
        with gzip.open(out/"frozen.pkl.gz", "rb") as handle:
            frozen = pickle.load(handle)
        fitted, target, bank = frozen["full"], frozen["target"], frozen["bank"]
        panel, single = frozen["panel"], frozen["single"]
        cohort = generate(config["audit_n"], seed(phase, world, replicate, "audit"), target)
        if frozen["train_ids"] & {p.patient_id for p in cohort}:
            raise ValueError("Audit intersects original training or selection patients")
        scores = np.zeros((len(cohort), len(bank["weights"])))
        components = np.zeros((len(cohort), len(panel), 5))
        support = []
        for j, fold in enumerate(frozen["frozen"]):
            action = bank_actions(fold["models"], fitted.names, cohort, bank)
            sc, path, part = fixed_scores(cohort, target, action, fold["nuisance"], panel)
            scores += fold["weight"]*sc
            components += fold["weight"]*part
            support.append(dict(fold=j, matches=(path > 0).sum(axis=0).tolist(),
                                ess=np.divide(path.sum(axis=0)**2, (path*path).sum(axis=0),
                                              out=np.zeros(len(panel)), where=(path*path).sum(axis=0)>0).tolist()))
        if not np.allclose(components.sum(axis=2), scores[:, panel], atol=1e-10, rtol=0):
            raise ValueError("Fold-averaged score decomposition failed")
        with np.load(out/"assessment.npz") as raw:
            truth = raw["folded"]
        delta = components[:, -1]-components[:, single]
        covariance = np.cov(delta, rowvar=False, ddof=1)
        if not math.isclose(float(covariance.sum()), float(delta.sum(axis=1).var(ddof=1)), abs_tol=1e-10):
            raise ValueError("Paired component covariance fails to reconstruct score variance")
        relative = summary_error(scores[:, panel[-1]]-scores[:, single], truth[:, -1]-truth[:, single])
        labels = list(fitted.names)+["equal_stack", "selected_stack"]
        panel_results = {name: dict(dr=summary_error(scores[:, panel[j]], truth[:, j]),
                                   plugin=summary_error(components[:, j, 0], truth[:, j]),
                                   augmentation=estimate(components[:, j, 1:].sum(axis=1)))
                         for j, name in enumerate(labels)}
        np.savez_compressed(out/"audit.npz", scores=scores, components=components)
        record = dict(identity, status="completed", relative=relative, panel=panel_results,
                      component_labels=["plugin", "stage_0", "stage_1", "stage_2", "stage_3"],
                      paired_component_means=delta.mean(axis=0).tolist(),
                      paired_component_covariance=covariance.tolist(),
                      paired_total_variance=float(covariance.sum()),
                      required_audit_n_at_002=math.ceil(relative["score"]["sd"]**2/.002**2),
                      noise=noise_pairs(scores, len(fitted.names), config["audit_blocks"]),
                      support=support, audit_sha256=file_hash(out/"audit.npz"),
                      checkpoint_unchanged=file_hash(out/"frozen.pkl.gz") == prior["checkpoint_sha256"],
                      elapsed_seconds=time.monotonic()-started)
    except Exception as error:
        record = dict(identity, status="failed", error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc())
    atomic_json(out/"audit.json", record)
    print(f"{world}/{replicate}: fixed-policy audit {record['status']}", flush=True)
    return record


def summarize(precision, audits, config):
    expected = {(w, r) for w in config["worlds"] for r in range(config["replicates"])}
    for records in (precision, audits):
        keys = [(r["world"], r["replicate"]) for r in records]
        if len(keys) != len(set(keys)) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
            raise ValueError("Duplicate, foreign or mismatched records")
    p = {(r["world"], r["replicate"]): r for r in precision if r["status"] == "completed"}
    a = {(r["world"], r["replicate"]): r for r in audits if r["status"] == "completed"}
    precision_complete = set(p) == expected
    complete = precision_complete and set(a) == expected
    assessment_numerical = precision_complete and all(r["numerical"]["passed"] for r in p.values())
    numerical = complete and assessment_numerical and all(r["checkpoint_unchanged"] for r in a.values())
    precise = precision_complete and all(r["precision_pass"] for r in p.values())
    groups = {}
    for w in config["worlds"]:
        keys = sorted(k for k in p.keys() & a.keys() if k[0] == w)
        g = dict(completed=len(keys), expected=config["replicates"])
        if keys:
            avg = lambda v: sum(v)/len(keys)
            g.update(mean_absolute_cv_error=avg([abs(p[k]["relative"]["score_error"]) for k in keys]),
                     mean_absolute_audit_error=avg([abs(a[k]["relative"]["error"]) for k in keys]),
                     mean_cv_gain=avg([p[k]["relative"]["cv_score"] for k in keys]),
                     mean_assessed_fold_gain=avg([p[k]["relative"]["fold_value"] for k in keys]),
                     mean_audit_gain=avg([a[k]["relative"]["score"]["mean"] for k in keys]),
                     mean_full_refit_gain=avg([p[k]["relative"]["full_value"] for k in keys]),
                     mean_full_bank_optimism=avg([a[k]["noise"]["full"]["mean_optimism"] for k in keys]),
                     mean_reduced_bank_optimism=avg([a[k]["noise"]["reduced"]["mean_optimism"] for k in keys]))
        groups[w] = g
    predictions = None
    if complete:
        predictions = dict(P1_all_assessment_budgets=precise,
                           P2_independent_error_smaller_three_worlds=sum(g["mean_absolute_audit_error"] < g["mean_absolute_cv_error"] for g in groups.values()) >= 3,
                           P3_full_bank_more_optimistic_three_worlds=sum(g["mean_full_bank_optimism"] > g["mean_reduced_bank_optimism"] for g in groups.values()) >= 3)
    return dict(version=VERSION, config=config, expected=len(expected), precision_completed=len(p),
                precision_attempted=len(precision), precision_failed=len(precision)-len(p),
                audit_attempted=len(audits), audit_failed=len(audits)-len(a),
                precision_complete=precision_complete, assessment_numerical_pass=assessment_numerical,
                audit_completed=len(a), complete=complete, numerical_pass=numerical, precision_pass=precise,
                status="qualified_development_diagnostic" if numerical and precise else "inconclusive",
                groups=groups, predictions=predictions, clinical_release=False, confirmation=False)


def execute(output, jobs):
    out = Path(output)
    manifest = json.loads((out/"protocol.json").read_text())
    if source_identity() != manifest["source"] or digest((ROOT/"docs"/PROTOCOL).read_text()) != manifest["protocol_digest"]:
        raise ValueError("Archived source/protocol mismatch")
    if any((out/"cohorts").iterdir()):
        raise FileExistsError("Study already started; never overwrite or replace cohorts")
    config = manifest["config"]
    tasks = [("development", w, r, config, str(out/"cohorts"/f"{w}_{r:03d}"))
             for w in config["worlds"] for r in range(config["replicates"])]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        precision = list(pool.map(precision_task, tasks))
    atomic_json(out/"precision_summary.json", summarize(precision, [], config))
    print("All precision tasks finished; beginning fixed-policy audits with no refitting", flush=True)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        audits = list(pool.map(audit_task, tasks))
    atomic_json(out/"summary.json", summarize(precision, audits, config))


def launch(output, jobs=4):
    out = Path(output).resolve()
    if out.exists():
        raise FileExistsError("New output root required")
    before = artifact_hashes(ROOT/"artifacts")
    out.mkdir(parents=True)
    (out/"cohorts").mkdir()
    snapshot = out/"snapshot"
    for p in sorted((ROOT/"src").rglob("*.py")) + [ROOT/"pyproject.toml", ROOT/"docs"/PROTOCOL,
                                                       ROOT/"docs"/"TERMINAL_ENSEMBLE_PROTOCOL_20261017.md"]:
        dest = snapshot/p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
    atomic_json(out/"preserved_before.json", before)
    atomic_json(out/"protocol.json", dict(version=VERSION, config=CONFIG, source=source_identity(),
                                         protocol_digest=digest((ROOT/"docs"/PROTOCOL).read_text()), environment=environment()))
    env = dict(os.environ, PYTHONPATH=str(snapshot/"src"), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    result = subprocess.run([sys.executable, "-m", "treatmentrx.feedback.terminal_score_audit",
                             "--output-dir", str(out), "--jobs", str(jobs), "--execute-snapshot"], cwd=snapshot, env=env)
    after = artifact_hashes(ROOT/"artifacts")
    changed = [p for p, h in before.items() if after.get(p) != h]
    added = [p for p in after.keys()-before.keys() if out not in Path(p).parents]
    atomic_json(out/"preservation.json", dict(checked=len(before), changed=changed, added_outside=added,
                                             passed=not changed and not added))
    if changed or added or result.returncode:
        raise RuntimeError("Execution or historical artifact preservation failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--execute-snapshot", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 4:
        raise ValueError("Use one to four workers")
    (execute if args.execute_snapshot else launch)(args.output_dir, args.jobs)


if __name__ == "__main__":
    main()
