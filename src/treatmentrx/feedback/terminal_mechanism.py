"""Frozen, resumable mechanism and nested-policy experiments with fresh seeds."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import time
import traceback

from treatmentrx.estimation.terminal_ensemble import LIBRARY, backend, fit_learner
from treatmentrx.estimation.terminal_mechanism import (
    NONLINEAR, fit_backward_variant, fit_frozen_suffix, fit_nested, split_roles,
)
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, generate, increment, target_for, transition

VERSION = "terminal-mechanism-v1"
PROTOCOL = "TERMINAL_MECHANISM_PROTOCOL_20261018.md"


def seed(phase, world, n, replicate, role):
    if (phase not in ("fixture", "mechanism", "development", "independent") or world not in WORLDS
            or type(n) is not int or n < 200 or type(replicate) is not int or replicate < 0
            or role not in ("train", "fit", "profiles", "reference", "evaluation")):
        raise ValueError("Invalid mechanism seed namespace")
    key = f"{VERSION}/{phase}/{world}/{n}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def conditional_reference(policy, target, history, stage, draws, seed_value):
    """Forced initial action followed by the supplied frozen learned policy.

Innovations remain in every history and influence future actions. Subtracting
their known zero-mean sum only reduces Monte Carlo variance of the final mean.
"""
    np = backend()
    history.validate(target)
    if policy.target != target or type(stage) is not int or stage not in range(4) or type(draws) is not int or draws < 2:
        raise ValueError("Invalid conditional reference")
    if stage == 3:
        q = [history.biomarker+increment(target, history, stage, a) for a in (0, 1)]
        return dict(values=q, mcse=[0., 0.], contrast=q[1]-q[0], contrast_mcse=0., draws=0, exact=True)
    rng = np.random.default_rng(seed_value)
    uniforms = rng.random((4-stage, draws))
    noises = rng.normal(0., .5, (4-stage, draws))
    outputs = []
    for first in (0, 1):
        histories = [history]*draws
        for t in range(stage, 4):
            actions = [first]*draws if t == stage else policy.choose(histories, t)
            if len(actions) != draws or not np.isin(actions, (0, 1)).all():
                raise ValueError("Invalid reference policy action")
            histories = [transition(target, h, t, int(a), float(u), float(e))
                         for h, a, u, e in zip(histories, actions, uniforms[t-stage], noises[t-stage])]
        outputs.append(np.asarray([h.biomarker for h in histories])-noises.sum(axis=0))
    q = np.asarray(outputs)
    contrast = q[1]-q[0]
    return dict(values=q.mean(axis=1).tolist(), mcse=(q.std(axis=1, ddof=1)/math.sqrt(draws)).tolist(),
                contrast=float(contrast.mean()), contrast_mcse=float(contrast.std(ddof=1)/math.sqrt(draws)),
                draws=draws, exact=False, innovations_retained_in_histories=True)


def conditional_diagnostic(core, target, policy, profiles, draws, reference_seed, tolerance):
    models = {m: fit_frozen_suffix(core, target, policy, m) for m in ("legacy", "rich")}
    records = []
    for t in range(4):
        for i, patient in enumerate(profiles):
            h = patient.histories[t]
            reference = conditional_reference(policy, target, h, t, draws, reference_seed+1009*t+i)
            predictions = {m: model[t].values([h], t)[0].tolist() for m, model in models.items()}
            records.append(dict(stage=t, patient_id=patient.patient_id, history=h.__dict__,
                                reference=reference, predictions=predictions))
    summary = {}
    for t in range(4):
        rows = [r for r in records if r["stage"] == t]
        summary[str(t)] = {}
        for m in models:
            errors = [r["predictions"][m][a]-r["reference"]["values"][a] for r in rows for a in (0, 1)]
            contrasts = [(r["predictions"][m][1]-r["predictions"][m][0])-r["reference"]["contrast"] for r in rows]
            summary[str(t)][m] = dict(rmse=math.sqrt(statistics.mean(e*e for e in errors)),
                                      contrast_rmse=math.sqrt(statistics.mean(e*e for e in contrasts)))
    maximum = max(v for row in records for v in row["reference"]["mcse"])
    return dict(records=records, stages=summary, maximum_reference_mcse=maximum,
                reference_precision_pass=maximum <= tolerance, tolerance=tolerance,
                target="B24 under the same frozen learned legacy contrast suffix",
                optimal_continuation_reference=False)


def evaluate(policies, target, n, seed_value):
    tree = particle_tree(target, n, seed_value)
    cache, outcomes = {}, {}
    for name, policy in policies.items():
        if id(policy) not in cache:
            cache[id(policy)] = tree_outcomes(tree, policy)
        outcomes[name] = cache[id(policy)]
    outcomes["oracle"] = tree_outcomes(tree, Oracle(target))
    values = {k: estimate(v.tolist()) for k, v in outcomes.items()}
    baseline = "full_q_nonlinear" if "full_q_nonlinear" in outcomes else "selected_single"
    differences = {k: estimate((v-outcomes[baseline]).tolist()) for k, v in outcomes.items()}
    regrets = {k: estimate((outcomes["oracle"]-v).tolist()) for k, v in outcomes.items()}
    error = values["oracle"]["mean"]-exact_value(target)
    numerical = (abs(error) <= 6*values["oracle"]["mcse"]+1e-12 and
                 all(v["mean"] >= -6*v["mcse"]-1e-12 for v in regrets.values()))
    return dict(values=values, differences=differences, oracle_regrets=regrets,
                baseline=baseline, numerical_pass=bool(numerical), reference_error=error)


def task(config, world, replicate):
    start = time.monotonic()
    identity = dict(phase=config["phase"], world=world, replicate=replicate, config_sha256=digest(config))
    seeds = {r: seed(config["phase"], world, config["n"], replicate, r)
             for r in ("train", "fit", "profiles", "reference", "evaluation")}
    try:
        target = target_for(world)
        cohort = generate(config["n"], seeds["train"], target)
        if config["kind"] == "mechanism":
            core, _ = split_roles(cohort, seeds["fit"])
            policies = {f"{size}_{s.name}": fit_learner(data, s, target, seeds["fit"]+i)
                        for size, data in (("full", cohort), ("core", core)) for i, s in enumerate(LIBRARY)}
            variants = {"backward_legacy": fit_backward_variant(cohort, target, seeds["fit"]),
                        "backward_rich": fit_backward_variant(cohort, target, seeds["fit"], nuisance="rich"),
                        "fixed_single": fit_backward_variant(cohort, target, seeds["fit"], fixed_index=NONLINEAR)}
            policies.update({name: fit.policy for name, fit in variants.items()})
            diagnostic = conditional_diagnostic(core, target, variants["backward_legacy"].policy,
                          generate(2, seeds["profiles"], target), config["reference_draws"],
                          seeds["reference"], config["reference_tolerance"])
            result = evaluate(policies, target, config["evaluation_n"], seeds["evaluation"])
            # The fixed-single control must reproduce the same-core base rule.
            control = result["values"]["fixed_single"] == result["values"]["core_q_nonlinear"]
            result.update(conditional=diagnostic, fixed_single_control_pass=control,
                          numerical_pass=result["numerical_pass"] and control and diagnostic["reference_precision_pass"],
                          audit={name: fit.audit for name, fit in variants.items()})
        else:
            fit = fit_nested(cohort, target, seeds["fit"], config["outer_folds"], config["inner_folds"], config["random_draws"])
            policies = dict(fit.full_fit.policies, nested_selector=fit.policy,
                            unpenalized_selector=fit.unpenalized_policy)
            result = evaluate(policies, target, config["evaluation_n"], seeds["evaluation"])
            result.update(selected=fit.audit["selected"], unpenalized_selected=fit.audit["unpenalized_selected"], audit=fit.audit)
        return dict(identity, status="completed", seeds=seeds, elapsed_seconds=time.monotonic()-start,
                    clinical_release=False, **result)
    except Exception as error:
        return dict(identity, status="failed", seeds=seeds, error=f"{type(error).__name__}: {error}",
                    traceback=traceback.format_exc(), elapsed_seconds=time.monotonic()-start, clinical_release=False)


def summarize(records, config):
    keys = [(r["world"], r["replicate"]) for r in records]
    expected = {(w, i) for w in config["worlds"] for i in range(config["replicates"])}
    if len(set(keys)) != len(keys) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
        raise ValueError("Duplicate, foreign or configuration-mismatched record")
    groups = {}
    for world in config["worlds"]:
        rows = [r for r in records if r["world"] == world]
        good = [r for r in rows if r["status"] == "completed"]
        g = dict(expected=config["replicates"], attempted=len(rows), completed=len(good),
                 failures=[dict(replicate=r["replicate"], error=r["error"]) for r in rows if r["status"] != "completed"])
        if good:
            for field in ("values", "differences", "oracle_regrets"):
                g[field] = {m: estimate([r[field][m]["mean"] for r in good]) for m in good[0][field]}
            if config["kind"] == "mechanism":
                g["conditional"] = {str(t): {m: {metric: estimate([r["conditional"]["stages"][str(t)][m][metric] for r in good])
                                      for metric in ("rmse", "contrast_rmse")} for m in ("legacy", "rich")} for t in range(4)}
                g["maximum_reference_mcse"] = max(r["conditional"]["maximum_reference_mcse"] for r in good)
                comparisons = {"core_minus_full": ("core_q_nonlinear", "full_q_nonlinear"),
                               "legacy_minus_core": ("backward_legacy", "core_q_nonlinear"),
                               "rich_minus_legacy": ("backward_rich", "backward_legacy")}
            else:
                g["selected"] = {name: sum(r["selected"] == name for r in good) for name in good[0]["values"] if name not in ("oracle", "nested_selector", "unpenalized_selector")}
                comparisons = {"rotation_minus_rich": ("backward_rotated", "backward_rich"),
                               "selector_minus_global1": ("nested_selector", "global_1"),
                               "unpenalized_minus_primary": ("unpenalized_selector", "nested_selector")}
            g["paired"] = {name: estimate([r["values"][a]["mean"]-r["values"][b]["mean"] for r in good])
                           for name, (a, b) in comparisons.items()}
        groups[world] = g
    complete = len(keys) == len(expected) and all(r["status"] == "completed" for r in records)
    return dict(version=VERSION, config=config, groups=groups, expected=len(expected), attempted=len(keys),
                failed=sum(r["status"] != "completed" for r in records), complete=complete,
                numerical_pass=complete and all(r["numerical_pass"] for r in records),
                clinical_release=False, superiority_claim=False)


def planning(summary):
    if not summary["numerical_pass"] or summary["config"]["kind"] != "nested":
        raise ValueError("Complete qualified nested screen required")
    z = statistics.NormalDist().inv_cdf(1-.05/(2*len(summary["groups"])))
    required = {}
    for world, group in summary["groups"].items():
        sd = group["differences"]["nested_selector"]["sd"]
        required[world] = dict(observed_sd=sd, required=None if sd is None or sd == 0 else
                              max(20, math.ceil(((z+statistics.NormalDist().inv_cdf(.8))*sd/.01)**2)),
                              variance_unresolved=sd is None or sd == 0)
    return dict(delta=.01, clinical_mcid=False, family_alpha=.05, power=.8, required=required,
                automatic_extension=False, note="Future paired simulation planning; uncertain pilot variances, not participant sample size")


def verify(directory):
    directory = Path(directory)
    hashes = json.loads((directory/"checksums.json").read_text())
    actual = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file() and p.name != "checksums.json"}
    if actual != set(hashes) or any(hashlib.sha256((directory/p).read_bytes()).hexdigest() != h for p, h in hashes.items()):
        raise ValueError("Study inventory or checksum mismatch")
    config = json.loads((directory/"manifest.json").read_text())["config"]
    summary = summarize([json.loads(p.read_text()) for p in sorted((directory/"workers").glob("*.json"))], config)
    if summary != json.loads((directory/"summary.json").read_text()):
        raise ValueError("Re-summarization mismatch")
    return summary


def run(directory, config, jobs, approved_plan=None):
    source = source_identity()
    if config["phase"] == "independent" and (not approved_plan or approved_plan.get("source") != source or approved_plan.get("config") != config):
        raise ValueError("Independent phase requires a matching frozen execution plan")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[3]
    manifest = dict(version=VERSION, config=config, source=source, environment=environment(),
                    protocol_sha256=hashlib.sha256((root/"docs"/PROTOCOL).read_bytes()).hexdigest(),
                    approved_plan=approved_plan)
    mp = directory/"manifest.json"
    if mp.exists():
        if json.loads(mp.read_text()) != manifest:
            raise ValueError("Changed source/environment/protocol/configuration")
    elif any(directory.iterdir()):
        raise ValueError("New study requires an empty output directory")
    else:
        atomic_json(mp, manifest)
    for name in ("workers", "audits"):
        (directory/name).mkdir(exist_ok=True)
    lock = directory/"run.lock"
    with lock.open("x") as handle:
        handle.write(str(os.getpid()))
    try:
        tasks = [(w, i) for w in config["worlds"] for i in range(config["replicates"])
                 if not (directory/"workers"/f"{w}_{i:04d}.json").exists()]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(task, config, *key): key for key in tasks}
            for future in as_completed(futures):
                w, i = futures[future]
                try:
                    row = future.result()
                except Exception as error:
                    row = dict(phase=config["phase"], world=w, replicate=i, config_sha256=digest(config),
                               status="failed", error=f"worker: {error}", clinical_release=False)
                if "audit" in row:
                    name = f"audits/{w}_{i:04d}.json.gz"
                    payload = gzip.compress(json.dumps(row.pop("audit"), allow_nan=False).encode(), mtime=0)
                    temporary = directory/(name+".tmp")
                    temporary.write_bytes(payload)
                    temporary.replace(directory/name)
                    row["audit_file"], row["audit_sha256"] = name, hashlib.sha256(payload).hexdigest()
                atomic_json(directory/"workers"/f"{w}_{i:04d}.json", row)
                print(f"{config['phase']} {w}/{i}: {row['status']}", flush=True)
        if source_identity() != source:
            raise ValueError("Source changed during execution")
        rows = [json.loads(p.read_text()) for p in sorted((directory/"workers").glob("*.json"))]
        result = summarize(rows, config)
        atomic_json(directory/"summary.json", result)
        if result["numerical_pass"] and config["kind"] == "nested":
            atomic_json(directory/"planning.json", planning(result))
        atomic_json(directory/"checksums.json", {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in directory.rglob("*") if p.is_file() and p.name not in ("checksums.json", "run.lock")})
    finally:
        lock.unlink()
    return verify(directory)


def report(summary):
    kind = summary["config"]["kind"]
    names = ("core_q_nonlinear", "backward_legacy", "backward_rich") if kind == "mechanism" else (
            "global_1", "backward_rich", "backward_rotated", "nested_selector", "unpenalized_selector")
    lines = ["# Terminal mechanism study results", "", f"Phase: {summary['config']['phase']}; completed attempts {summary['attempted']}/{summary['expected']}; failures {summary['failed']}.",
             f"Numerical qualification: {summary['numerical_pass']}. Research only.", "",
             "Differences are relative to full-N q_nonlinear in the mechanism study and selected single in nested studies; parentheses are across-dataset MCSE.", "",
             "| World | "+" | ".join(names)+" |", "| --- | "+" | ".join(["---:"]*len(names))+" |"]
    for world, g in summary["groups"].items():
        if not g["completed"]:
            continue
        cells = []
        for name in names:
            v = g["differences"][name]
            se = "unavailable" if v["mcse"] is None else f"{v['mcse']:.4f}"
            cells.append(f"{v['mean']:+.4f} ({se})")
        lines.append("| "+" | ".join([world]+cells)+" |")
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--validation", required=True)
    parser.add_argument("--prior-root", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Positive worker count required")
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    source = source_identity()
    validation = json.loads(Path(args.validation).read_text())
    if validation.get("passed") is not True or validation.get("source_sha256") != source["sha256"]:
        raise ValueError("Passing tests for this frozen source required")
    prior = Path(args.prior_root)/"artifacts"
    pins = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for folder in (
            prior/"terminal_confirmation_20261017", prior/"terminal_revision_20261017/study/independent")
            for p in (folder/"manifest.json", folder/"summary.json", folder/"checksums.json")}
    base = dict(n=1000, worlds=list(WORLDS), evaluation_n=3000, reference_draws=4096,
                reference_tolerance=.03, outer_folds=3, inner_folds=3, random_draws=32)
    configs = [dict(base, phase="mechanism", kind="mechanism", replicates=4),
               dict(base, phase="development", kind="nested", replicates=2),
               dict(base, phase="independent", kind="nested", replicates=10)]
    plan = dict(source=source, configs=configs, prior_hashes=pins, primary="nested_selector", clinical_release=False)
    path = root/"locked_plan.json"
    if path.exists() and json.loads(path.read_text()) != plan:
        raise ValueError("Locked plan changed")
    atomic_json(path, plan)
    try:
        for config in configs:
            if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in pins.items()):
                raise ValueError("Prior completed evaluation changed")
            atomic_json(root/"status.json", dict(phase=config["phase"], state="running"))
            directory = root/config["phase"]
            approval = dict(config=config, source=source, primary="nested_selector", development_verified=True) if config["phase"] == "independent" else None
            result = verify(directory) if (directory/"checksums.json").exists() else run(directory, config, args.jobs, approval)
            (root/(config["phase"].upper()+"_RESULTS.md")).write_text(report(result))
            if not result["numerical_pass"]:
                raise ValueError(f"{config['phase']} did not qualify; subsequent phases not launched")
        atomic_json(root/"status.json", dict(phase="complete", state="completed", clinical_release=False))
    except Exception as error:
        atomic_json(root/"status.json", dict(phase="blocked", state="failed", error=f"{type(error).__name__}: {error}"))
        raise


if __name__ == "__main__":
    main()
