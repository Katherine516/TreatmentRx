"""Prospective stage-score diagnostics and paired three/five-fold development."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import cProfile
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import pstats
import shutil
import time
import traceback

from treatmentrx.estimation.terminal_crossfit import NAMES, fit_crossfit, select_scores
from treatmentrx.estimation.terminal_ensemble import LIBRARY, backend
from treatmentrx.estimation.terminal_precision import precision_scores
from treatmentrx.feedback.terminal_precision import paired, preservation
from treatmentrx.feedback.terminal_revision import particle_tree
from treatmentrx.feedback.terminal_stage_reference import (
    OutcomeCache, conditional_bank, dr_terms, term_summary, confirmation_requirements,
)
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, source_identity
from treatmentrx.simulation.terminal_revision import Oracle, exact_value, generate, target_for

VERSION = "terminal-stage-fold-v1"
PROTOCOL = "docs/TERMINAL_STAGE_FOLD_PROTOCOL_20261020.md"
WORLDS = ("shared", "stage_specialists")
ROLES = ("train", "fit", "evaluation", "conditional")


def seed(phase, world, replicate, role):
    if (phase not in ("fixture", "development") or world not in WORLDS
            or type(replicate) is not int or replicate < 0 or role not in ROLES):
        raise ValueError("Invalid stage-fold identity")
    return int.from_bytes(hashlib.sha256(
        f"{VERSION}/{phase}/{world}/{replicate}/{role}".encode()).digest()[:8], "big")


def configuration(phase):
    if phase not in ("fixture", "development"):
        raise ValueError("Unknown phase")
    fixture = phase == "fixture"
    return dict(phase=phase, worlds=list(WORLDS[:1] if fixture else WORLDS),
        replicates=1 if fixture else 2, n=600 if fixture else 1000,
        repeats=1 if fixture else 2, random_draws=0 if fixture else 32,
        evaluation_n=1024 if fixture else 16384, conditional_n=4 if fixture else 8,
        conditional_draws=128 if fixture else 512, outer_folds=[3, 5])


def trace_arrays(trace):
    np = backend()
    return np.asarray([t["q"] for t in trace]), np.asarray([t["actions"] for t in trace])


def conditional_audit(heldout, target, policies, q, actions, config, conditional_seed):
    """Small fixed history audit; never feeds a score or a selector."""
    np = backend()
    indices = np.linspace(0, len(heldout)-1, config["conditional_n"], dtype=int)
    profiles = tuple(heldout[i] for i in indices)
    batches, raw = [], []
    for b in range(2):
        stages = [conditional_bank(target, policies, [p.histories[t] for p in profiles],
                    t, config["conditional_draws"], conditional_seed+b*10000019+t*104729)
                  for t in range(4)]
        samples = np.stack(stages)
        batches.append(samples.mean(axis=-1))
        # Propagate paired integration error through the complete DR identity.
        control_draws = np.stack([dr_terms(profiles, samples[..., d], actions[:, indices])[0].sum(axis=0)
                                  for d in range(config["conditional_draws"])])
        contrast_draws = (control_draws-control_draws[:, :, :1]).mean(axis=1)
        raw.append(dict(q_mean=samples.mean(axis=-1).tolist(),
            q_mcse=(samples.std(axis=-1, ddof=1)/config["conditional_draws"]**.5).tolist(),
            control_contrast_draws=contrast_draws.tolist()))
    truth = np.mean(batches, axis=0)
    fitted_terms, weights = dr_terms(profiles, q[:, indices], actions[:, indices])
    control_terms, _ = dr_terms(profiles, truth, actions[:, indices])
    terminal = conditional_bank(target, policies, [p.histories[3] for p in heldout], 3, 2,
                                conditional_seed)[..., 0]
    return dict(indices=indices.tolist(), patient_ids=[p.patient_id for p in profiles],
        fitted_q=q[:, indices].tolist(), actions=actions[:, indices].tolist(),
        fitted_terms=fitted_terms.tolist(), control_terms=control_terms.tolist(),
        augmentation_terms=(fitted_terms-control_terms).tolist(), weights=weights.tolist(),
        batches=raw, terminal_error=(q[3]-terminal).tolist(),
        terminal_exact=True, optimal_continuation_used=False,
        population_variance_claim=False)


def conditional_metrics(audit):
    np = backend()
    fitted = np.asarray(audit["fitted_q"])
    truth = np.mean([b["q_mean"] for b in audit["batches"]], axis=0)
    se = np.sqrt(sum(np.asarray(b["q_mcse"])**2 for b in audit["batches"]))/2
    error = fitted-truth
    output = []
    for t in range(4):
        different = np.asarray(audit["actions"])[t] != np.asarray(audit["actions"])[t, :, :1]
        output.append(dict(stage=t, rmse=float(np.sqrt(np.mean(error[t]**2))),
            max_two_mcse=float(2*se[t].max()),
            disagreement_cells=int(different.sum()),
            disagreement_rmse=float(np.sqrt(np.mean(error[t][different]**2))) if different.any() else None))
    control = np.asarray(audit["control_terms"]).sum(axis=0)
    augmentation = np.asarray(audit["augmentation_terms"]).sum(axis=0)
    controls = []
    for j in range(1, control.shape[1]):
        draws = [np.asarray(b["control_contrast_draws"])[:, j] for b in audit["batches"]]
        controls.append(dict(candidate=NAMES[j], control=paired(control[:, j]-control[:, 0]),
            augmentation=paired(augmentation[:, j]-augmentation[:, 0]),
            integration_mcse=float(sum(d.var(ddof=1)/len(d) for d in draws)**.5/2),
            independent_batch_difference=float(draws[0].mean()-draws[1].mean())))
    return dict(stages=output, sampled_profile_controls=controls,
        terminal_full_heldout_rmse=float(np.sqrt(np.mean(np.asarray(audit["terminal_error"])**2))),
        precision_warning=any(s["max_two_mcse"] > .05 for s in output),
        diagnostic_profile_n=len(audit["indices"]))


def design_metrics(audit, full, oracle, oracle_exact, repeats):
    np = backend()
    n = len(audit["fit"]["patient_ids"])
    mixture = np.zeros((repeats, len(full), len(NAMES)))
    terms = np.zeros((repeats, 5, n, len(NAMES)))
    actions = np.zeros((repeats, 4, n, len(NAMES)), dtype=int)
    weights = np.zeros_like(actions, dtype=float)
    fold_changes = []
    for f, y, trace in zip(audit["fit"]["folds"], audit["fold_outcomes"], audit["traces"]):
        vi, r = f["validation_indices"], f["repeat"]
        y = np.asarray(y)
        mixture[r] += y*len(vi)/n
        terms[r][:, vi] = np.asarray(trace["terms"])
        actions[r][:, vi] = np.asarray(trace["actions"])
        weights[r][:, vi] = np.asarray(trace["weights"])
        fold_changes.append({name: paired(full[:, j]-y[:, j]) for j, name in enumerate(NAMES)})
    reference = mixture.mean(axis=0)
    truth = reference-reference[:, :1]
    full_delta = full-full[:, :1]
    scores, selection = {}, {}
    widths = [2*paired(full_delta[:, j])["mcse"] for j in range(len(NAMES))]
    for method, values in audit["fit"]["patient_scores"].items():
        values = np.asarray(values)
        selected, selection_audit = select_scores(values)
        if (selected != audit["fit"]["selected"][method]
                or selection_audit != audit["fit"]["selections"][method]):
            raise ValueError("Selection reconstruction differs")
        delta = (values-values[:, :, :1]).mean(axis=0)
        scores[method] = {name: dict(score=float(delta[:, j].mean()),
            fold_value=float(truth[:, j].mean()),
            score_error=float(delta[:, j].mean()-truth[:, j].mean()),
            refit_shift=paired(full_delta[:, j]-truth[:, j]),
            empirical_se=paired(delta[:, j])["mcse"]) for j, name in enumerate(NAMES)}
        selection[method] = {rule: dict(candidate=NAMES[j], gain=paired(full_delta[:, j]))
                             for rule, j in selected.items()}
    stage = []
    for r in range(repeats):
        expected = np.asarray(audit["fit"]["patient_scores"]["spline"])[r]
        if not np.allclose(terms[r].sum(axis=0), expected, rtol=0, atol=1e-10):
            raise ValueError("Stage contributions do not reconstruct scores")
        stage.append(term_summary(terms[r], actions[r], weights[r]))
    oracle_error = paired(oracle-oracle_exact)
    all_y = [full]+[np.asarray(y) for y in audit["fold_outcomes"]]
    oracle_pass = abs(oracle_error["mean"]) <= 6*oracle_error["mcse"]+1e-12
    for y in all_y:
        for j in range(len(NAMES)):
            gap = paired(y[:, j]-oracle)
            oracle_pass &= gap["mean"] <= 6*gap["mcse"]+1e-12
            widths.append(2*paired(y[:, j]-y[:, 0])["mcse"])
            widths.append(2*paired(full[:, j]-y[:, j])["mcse"])
    widths.extend(2*paired(full_delta[:, j]-truth[:, j])["mcse"] for j in range(len(NAMES)))
    return dict(scores=scores, selection=selection, stages=stage,
        fold_changes=fold_changes, conditional=conditional_metrics(audit["conditional"]),
        numerical=dict(oracle_pass=bool(oracle_pass), max_paired_half_width=max(widths),
                       pass_gate=bool(oracle_pass and max(widths) <= .03)))


def reconstruct(audit, config):
    np = backend()
    full, oracle = np.asarray(audit["full_outcomes"]), np.asarray(audit["oracle_outcomes"])
    metrics = {k: design_metrics(a, full, oracle, audit["oracle_exact"], config["repeats"])
               for k, a in audit["designs"].items()}
    individual = np.asarray(audit["individual_outcomes"])
    if individual.shape != (len(LIBRARY), len(full)) or not np.isfinite(individual).all():
        raise ValueError("Missing or nonfinite individual reference")
    individual_pass = all(paired(y-oracle)["mean"] <= 6*paired(y-oracle)["mcse"]+1e-12
                          for y in individual)
    metrics["individuals"] = {s.name: paired(individual[j]-full[:, 0]) for j, s in enumerate(LIBRARY)}
    metrics["full_gains"] = {name: paired(full[:, j]-full[:, 0]) for j, name in enumerate(NAMES)}
    metrics["numerical_pass"] = individual_pass and all(metrics[str(k)]["numerical"]["pass_gate"]
                                                       for k in config["outer_folds"])
    return metrics


def task(config, world, replicate):
    start = time.monotonic()
    seeds = {r: seed(config["phase"], world, replicate, r) for r in ROLES}
    identity = dict(world=world, replicate=replicate, config_sha256=digest(config), seeds=seeds)
    try:
        np = backend()
        target = target_for(world)
        cohort = generate(config["n"], seeds["train"], target)
        fitted, timing = {}, {}
        # Both designs are frozen before any feedback-only truth is queried.
        for k in config["outer_folds"]:
            tick = time.monotonic()
            fitted[k] = fit_crossfit(cohort, target, seeds["fit"], config["repeats"], k,
                                    config["random_draws"])
            timing[f"fit_K{k}"] = time.monotonic()-tick
        first = fitted[config["outer_folds"][0]]
        if any(f.audit["full"] != first.audit["full"] for f in fitted.values()):
            raise ValueError("Same-cohort full refits differ between designs")
        tick = time.monotonic()
        cache = OutcomeCache(particle_tree(target, config["evaluation_n"], seeds["evaluation"]))
        full = np.column_stack([cache.evaluate(p) for p in first.full.policies])
        individuals = [cache.evaluate(p).tolist() for p in first.full.individuals]
        oracle = cache.evaluate(Oracle(target))
        timing["shared_reference"] = time.monotonic()-tick
        designs = {}
        for k, fit in fitted.items():
            tick = time.monotonic()
            folded = [np.column_stack([cache.evaluate(p) for p in f.fit.policies]).tolist()
                      for f in fit.folds]
            timing[f"fold_reference_K{k}"] = time.monotonic()-tick
            tick = time.monotonic()
            traces, probe = [], None
            for f in fit.folds:
                vi = set(f.validation_indices)
                train = tuple(p for i, p in enumerate(cohort) if i not in vi)
                heldout = tuple(cohort[i] for i in f.validation_indices)
                scores, _, trace = precision_scores(train, heldout, target, f.fit.policies,
                                                    "spline", return_trace=True)
                if not np.array_equal(scores, fit.scores["spline"][f.repeat, list(f.validation_indices)]):
                    raise ValueError("Instrumentation changed score arithmetic")
                q, actions = trace_arrays(trace)
                terms, weights = dr_terms(heldout, q, actions)
                traces.append(dict(terms=terms.tolist(), weights=weights.tolist(), actions=actions.tolist(),
                    training_n=len(train),
                    training_action_counts=[[sum(p.actions[t] == a for p in train) for a in (0, 1)]
                                            for t in range(4)]))
                if probe is None:
                    probe = conditional_audit(heldout, target, f.fit.policies, q, actions, config,
                                              seeds["conditional"])
            timing[f"stage_diagnostics_K{k}"] = time.monotonic()-tick
            designs[str(k)] = dict(fit=fit.audit, fold_outcomes=folded, traces=traces, conditional=probe)
        audit = dict(designs=designs, full_outcomes=full.tolist(), individual_outcomes=individuals,
            oracle_outcomes=oracle.tolist(), oracle_exact=exact_value(target),
            cache=dict(hits=cache.hits, misses=cache.misses), full_fit_audits_identical=True)
        row = dict(identity, status="ok", metrics=reconstruct(audit, config), timing=timing,
                   elapsed_seconds=time.monotonic()-start)
        audit["record_sha256"] = digest(row)
        return row, audit
    except Exception as error:
        return dict(identity, status="failed", error=repr(error), traceback=traceback.format_exc(),
                    elapsed_seconds=time.monotonic()-start), None


def summarize(records, config):
    np = backend()
    expected = {(w, r) for w in config["worlds"] for r in range(config["replicates"])}
    keys = [(r["world"], r["replicate"]) for r in records]
    if (len(keys) != len(set(keys)) or not set(keys) <= expected or
            any(r["config_sha256"] != digest(config) for r in records)):
        raise ValueError("Duplicate, foreign or changed-config records")
    good = [r for r in records if r["status"] == "ok"]
    groups = {}
    for w in config["worlds"]:
        rows = [r for r in good if r["world"] == w]
        group = dict(successful=len(rows), expected=config["replicates"], designs={})
        for k in config["outer_folds"]:
            group["designs"][str(k)] = {name: dict(
                spline_score_rmse=float(np.sqrt(np.mean([
                    r["metrics"][str(k)]["scores"]["spline"][name]["score_error"]**2 for r in rows]))) if rows else None,
                mean_signed_refit_shift=float(np.mean([
                    r["metrics"][str(k)]["scores"]["spline"][name]["refit_shift"]["mean"] for r in rows])) if rows else None,
                mean_absolute_refit_shift=float(np.mean([
                    abs(r["metrics"][str(k)]["scores"]["spline"][name]["refit_shift"]["mean"]) for r in rows])) if rows else None)
                for name in NAMES[1:]}
            group["designs"][str(k)]["primary_switches"] = sum(
                r["metrics"][str(k)]["selection"]["spline"]["consensus"]["candidate"] != NAMES[0] for r in rows)
            group["designs"][str(k)]["primary_gains"] = [
                r["metrics"][str(k)]["selection"]["spline"]["consensus"]["gain"]["mean"] for r in rows]
        groups[w] = group
    return dict(expected=len(expected), attempted=len(records), successful=len(good),
        failed=len(records)-len(good), groups=groups,
        numerical_pass=len(good) == len(expected) and all(r["metrics"]["numerical_pass"] for r in good),
        conditional_precision_warnings=sum(r["metrics"][str(k)]["conditional"]["precision_warning"]
                                          for r in good for k in config["outer_folds"]),
        planning=confirmation_requirements(), confirmation=False, clinical_release=False)


def check_source(root, plan):
    repo = Path(__file__).resolve().parents[3]
    if (source_identity() != plan["source"] or environment() != plan["environment"] or
            hashlib.sha256((repo/PROTOCOL).read_bytes()).hexdigest() != plan["protocol_sha256"]):
        raise ValueError("Frozen source/protocol/environment changed")
    preservation(root)


def initialize(root):
    root = Path(root)
    if (root/"plan.json").exists():
        raise ValueError("Plan already frozen")
    preservation(root)
    repo = Path(__file__).resolve().parents[3]
    source = source_identity()
    plan = dict(version=VERSION, source=source, environment=environment(),
        protocol_sha256=hashlib.sha256((repo/PROTOCOL).read_bytes()).hexdigest(),
        config=configuration("development"))
    for name in list(source["files"])+[PROTOCOL]:
        dest = root/"source"/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo/name, dest)
    atomic_json(root/"plan.json", plan)
    return plan


def save_result(folder, row, audit):
    for name in ("records", "audits"):
        (folder/name).mkdir(parents=True, exist_ok=True)
    stem = f'{row["world"]}_{row["replicate"]}'
    if (folder/"records"/f"{stem}.json").exists():
        raise ValueError("Completed record is immutable")
    if audit is not None:
        with gzip.open(folder/"audits"/f"{stem}.json.gz", "wt") as handle:
            json.dump(audit, handle, sort_keys=True, allow_nan=False)
    atomic_json(folder/"records"/f"{stem}.json", row)


def verify(root, plan):
    np = backend()
    folder, config = Path(root)/"development", plan["config"]
    actual = {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in folder.rglob("*") if p.is_file() and p.name != "checksums.json"}
    if actual != json.loads((folder/"checksums.json").read_text()):
        raise ValueError("Artifact inventory changed")
    records = [json.loads(p.read_text()) for p in sorted((folder/"records").glob("*.json"))]
    for row in records:
        if row["status"] != "ok":
            continue
        with gzip.open(folder/"audits"/f'{row["world"]}_{row["replicate"]}.json.gz', "rt") as handle:
            audit = json.load(handle)
        if digest(row) != audit["record_sha256"] or reconstruct(audit, config) != row["metrics"]:
            raise ValueError("Raw audit mismatch")
        for k, design in audit["designs"].items():
            fit = design["fit"]
            ids = fit["patient_ids"]
            if len(ids) != config["n"] or len(ids) != len(set(ids)):
                raise ValueError("Invalid cohort inventory")
            if len(fit["folds"]) != int(k)*config["repeats"] or len(design["traces"]) != len(fit["folds"]):
                raise ValueError("Incomplete outer folds")
            seen = {r: [] for r in range(config["repeats"])}
            for f, trace in zip(fit["folds"], design["traces"]):
                ti, vi = set(f["training_ids"]), set(f["validation_ids"])
                if ti & vi or ti | vi != set(ids) or [ids[i] for i in f["validation_indices"]] != f["validation_ids"]:
                    raise ValueError("Patient provenance mismatch")
                if trace["training_n"] != len(ti):
                    raise ValueError("Training-size audit mismatch")
                seen[f["repeat"]].extend(f["validation_indices"])
                if not np.isfinite(np.asarray(trace["terms"])).all():
                    raise ValueError("Nonfinite contributions")
            if any(sorted(v) != list(range(len(ids))) for v in seen.values()):
                raise ValueError("Patients not scored once per repeat")
    result = summarize(records, config)
    if result != json.loads((folder/"summary.json").read_text()):
        raise ValueError("Summary reconstruction mismatch")
    return result


def profile_fixture(root):
    root = Path(root)
    folder = root/"fixture"
    folder.mkdir()
    profiler = cProfile.Profile()
    row, audit = profiler.runcall(task, configuration("fixture"), "shared", 0)
    save_result(folder, row, audit)
    profiler.dump_stats(str(folder/"workflow.prof"))
    stream = io.StringIO()
    pstats.Stats(profiler, stream=stream).sort_stats("cumulative").print_stats(50)
    (folder/"profile.txt").write_text(stream.getvalue())
    atomic_json(folder/"source.json", source_identity())
    return row


def run(root, jobs):
    root = Path(root)
    plan = json.loads((root/"plan.json").read_text())
    check_source(root, plan)
    fixture = json.loads((root/"fixture/records/shared_0.json").read_text())
    if fixture["status"] != "ok":
        raise ValueError("Successful separate fixture required")
    if json.loads((root/"fixture/source.json").read_text()) != plan["source"]:
        raise ValueError("Fixture did not exercise frozen source")
    folder = root/"development"
    if (folder/"checksums.json").exists():
        return verify(root, plan)
    folder.mkdir(exist_ok=True)
    lock = folder/"running.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        config = plan["config"]
        todo = [(w, r) for w in config["worlds"] for r in range(config["replicates"])
                if not (folder/"records"/f"{w}_{r}.json").exists()]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(task, config, w, r): (w, r) for w, r in todo}
            for future in as_completed(futures):
                w, r = futures[future]
                try:
                    row, audit = future.result()
                except Exception as error:
                    row, audit = dict(world=w, replicate=r, status="failed", error=repr(error),
                                      config_sha256=digest(config)), None
                save_result(folder, row, audit)
                print(w, r, row["status"], row.get("elapsed_seconds"), flush=True)
        records = [json.loads(p.read_text()) for p in sorted((folder/"records").glob("*.json"))]
        atomic_json(folder/"summary.json", summarize(records, config))
        check_source(root, plan)
    finally:
        lock.unlink()
    atomic_json(folder/"checksums.json", {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*") if p.is_file() and p.name != "checksums.json"})
    return verify(root, plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--phase", choices=("fixture", "init", "run", "verify"), required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Positive worker count required")
    if args.phase == "fixture":
        result = profile_fixture(args.root)
    elif args.phase == "init":
        result = initialize(args.root)
    elif args.phase == "run":
        result = run(args.root, args.jobs)
    else:
        plan = json.loads((args.root/"plan.json").read_text())
        check_source(args.root, plan)
        result = verify(args.root, plan)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
