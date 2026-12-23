"""Does the ensemble decide better than any single algorithm? The two-part gate.

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_LOSS_STACK_PROTOCOL_20261116.md`. Each dataset fits the unchanged
learned Stack-11 (`terminal_stack.fit_stack`) and, from the same fold fits, LS-11
(`terminal_loss_stack.fit_loss_stack`). Only after every fit is complete does
simulator truth enter: all policies are valued along their exact action paths
on one shared assessment tree, so every comparison is paired.

**The gate, approved 2026-12-07, after the first Stack-11 study and before any
study data here.** Part 1: averaged equally over the eight worlds, the method
beats each of the eleven fixed learners. Part 2: against the CV-chosen learner
it is better in each GO world and less than 0.01 worse in each no-harm world.
Every test is one-sided at 0.05 and all must pass. That is an intersection-union
test, so no multiplicity correction is needed for the gate: wrongly passing it
requires wrongly rejecting a true null, which has probability at most 0.05.
Stack-11 is tested first and LS-11 only if Stack-11 passes, so testing two
methods does not inflate that error either.

Launching needs a manifest naming the frozen source, protocol and configuration,
and an explicit --launch flag, so freezing and launching are separate acts.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import NormalDist
import statistics
import time
import traceback

from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation import terminal_loss_stack as ls
from treatmentrx.estimation import terminal_stack as stack
from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.feedback import terminal_headroom as screen
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_stack import GO_WORLDS, NO_HARM_WORLDS, hypothesis, t_upper_tail
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, generate, target_for

VERSION = "terminal-loss-stack-v1"
PHASES = ("fixture", "study")
ROLES = ("train", "fit", "folds", "weights", "inner", "assessment")
ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = ROOT / "docs" / "TERMINAL_LOSS_STACK_PROTOCOL_20261116.md"
MANIFEST = ROOT / "docs" / "results" / "terminal_loss_stack_manifest.json"
SIZING_INPUTS = {
    "artifacts/terminal-stack-learning-v1/summary.json": "2d55ea1f08a0b9cc8bfe07e8014fd3296d68770d5864525582eb14b127c39634",
    "artifacts/terminal-headroom-v1/summary.json": "a0f420fd3796bb0b91192696ac9d19e8962f6b1ab2401587a11d783fabe2b432",
}
PROTOCOL_SIZES = dict(nonlinear=396, complementary=100, stage_specialists=253, region_specialists=100,
                      shared=100, delayed=146, near_ties=100, stage_varying=100)
# Sizing assumptions fixed by the protocol.
SD_INFLATION, GO_FRACTION, JOINT_POWER, FLOOR, POWER_GRID = 1.25, .5, .90, 100, 1000
STUDY = dict(worlds=list(WORLDS), replicates=dict(PROTOCOL_SIZES), n=1000, assessment_n=8000,
             draws=lib.DIRICHLET_DRAWS, repeats=stack.REPEATS, folds=stack.FOLDS, inner_folds=ls.INNER_FOLDS,
             passes=ls.PASSES, lambdas=["inf" if math.isinf(v) else v for v in ls.LAMBDAS],
             margin=.01, alpha=.05, max_failure_rate=.01, loss_margins=[.02, .05],
             reference_flag_mcse=3., reference_fail_mcse=5., reference_flag_rate=.0027,
             reference_flag_quantile=.999)
STACK, LOSS, COMPARATOR = "stack_11", "loss_stack_11", "single"
METHODS = (STACK, LOSS)  # the prespecified testing order


def seed(phase, world, replicate, role):
    if phase not in PHASES or world not in WORLDS or role not in ROLES or type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid loss-stack study seed namespace")
    key = f"{VERSION}/{phase}/{world}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def lambdas(config):
    return tuple(math.inf if v == "inf" else float(v) for v in config["lambdas"])


def _safe(value):
    """JSON without NaN: an infinite penalty multiplier is written as "inf"."""
    if isinstance(value, float):
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"
        if math.isnan(value):
            raise ValueError("NaN in a study record")
        return value
    if isinstance(value, dict):
        return {k: _safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v) for v in value]
    return value


def _load(root):
    loaded = {}
    for path, expected in SIZING_INPUTS.items():
        data = (Path(root) / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Sizing input changed: {path}")
        loaded[path] = json.loads(data)
    return loaded


def plan_sizes(root=ROOT, alpha=STUDY["alpha"], margin=STUDY["margin"]):
    """Reproduce the protocol's sizing table from the pinned completed study.

    Sized for Part 2, which is the binding part. Each test uses the full alpha
    because all must pass.
    R_w is the smallest count giving every world at least a common per-test
    power π, floored at 100, where π is the smallest value on a 0.001 grid
    whose eight independent tests reach a joint power of 0.90.
    """
    learned, headroom = (_load(root)[p] for p in SIZING_INPUTS)
    z_alpha = NormalDist().inv_cdf(1 - alpha)
    base = {}
    for world in GO_WORLDS + NO_HARM_WORLDS:
        d = learned["groups"][world]["versus"][COMPARATOR]
        sigma = SD_INFLATION*d["sd"]
        effect = GO_FRACTION*d["mean"] if world in GO_WORLDS else margin + min(0., d["mean"])
        if effect <= 0:
            raise ValueError(f"Non-positive planning effect in {world}")
        base[world] = dict(completed_mean=d["mean"], completed_sd=d["sd"], sigma=sigma, effect=effect,
                           n_at_90=math.ceil(((z_alpha + NormalDist().inv_cdf(JOINT_POWER))*sigma/effect)**2),
                           screen_headroom=headroom["groups"][world]["families"]["stack_11"]["headroom"]["mean"])

    def power(world, r):
        b = base[world]
        return NormalDist().cdf(math.sqrt(r)*b["effect"]/b["sigma"] - z_alpha)
    for k in range(int(JOINT_POWER*POWER_GRID), POWER_GRID):
        target = k/POWER_GRID
        sizes = {w: max(FLOOR, math.ceil(((z_alpha + NormalDist().inv_cdf(target))*b["sigma"]/b["effect"])**2))
                 for w, b in base.items()}
        joint = math.prod(power(w, r) for w, r in sizes.items())
        if joint >= JOINT_POWER:
            break
    else:
        raise ValueError("No per-test power on the grid reaches the joint target")
    rows = {w: dict(b, replicates=sizes[w], power=power(w, sizes[w])) for w, b in base.items()}
    return dict(rows=rows, per_test_power=target, joint_power=joint, z_alpha=z_alpha,
                total=sum(sizes.values()), sizes=sizes)


def check_sizing(root=ROOT):
    plan = plan_sizes(root)
    if plan["sizes"] != PROTOCOL_SIZES or STUDY["replicates"] != PROTOCOL_SIZES:
        raise ValueError("Sizing no longer reproduces the protocol's table")
    return plan


def binomial_quantile(trials, probability, level):
    """Smallest k with P(Binomial(trials, probability) <= k) >= level."""
    if type(trials) is not int or trials < 0 or not 0 < probability < 1 or not 0 < level < 1:
        raise ValueError("Invalid binomial quantile")
    pmf = (1 - probability)**trials
    cdf, k = pmf, 0
    while cdf < level and k < trials:
        pmf *= (trials - k)/(k + 1)*probability/(1 - probability)
        k += 1
        cdf += pmf
    return k


def reference_disposition(z_scores, config):
    """The prespecified rule for the oracle particle check, declared before any run.

    About 0.27% of checks exceed 3 MCSE by chance, so a flag alone is not a
    failure: integrity fails only beyond 5 MCSE or when the count beyond 3 MCSE
    exceeds the 99.9th percentile of Binomial(D, 0.0027).
    """
    flags = sum(abs(z) > config["reference_flag_mcse"] for z in z_scores)
    extreme = sum(abs(z) > config["reference_fail_mcse"] for z in z_scores)
    allowed = binomial_quantile(len(z_scores), config["reference_flag_rate"], config["reference_flag_quantile"]) \
        if z_scores else 0
    return dict(checks=len(z_scores), flags=flags, extreme=extreme, allowed_flags=allowed,
                passed=bool(z_scores) and extreme == 0 and flags <= allowed)


def stratified_p(by_world):
    """One-sided p-value for H0: the equal-weight mean over worlds is <= 0.

    Worlds are independent strata with their own counts and variances, so the
    standard error is stratified and the degrees of freedom are Welch's.
    """
    groups = list(by_world)
    if not groups or any(len(v) < 2 for v in groups):
        return dict(mean=None, se=None, df=None, p=1.)
    mean = statistics.mean(statistics.mean(v) for v in groups)
    parts = [statistics.variance(v)/len(v) for v in groups]
    total = sum(parts)
    if total == 0:
        return dict(mean=mean, se=0., df=None, p=0. if mean > 0 else 1.)
    se = math.sqrt(total)/len(groups)
    df = total**2/sum(a*a/(len(v) - 1) for a, v in zip(parts, groups))
    return dict(mean=mean, se=se, df=df, p=t_upper_tail(mean/se, df))


def method_gate(method, completed, config):
    """Both parts for one method. `completed` maps each world to its completed records.

    A world over the failure tolerance cannot support either part, and a
    learner missing from any dataset cannot be claimed beaten.
    """
    alpha, planned = config["alpha"], config["replicates"]
    worlds = GO_WORLDS + NO_HARM_WORLDS
    if set(completed) != set(worlds):
        return dict(evaluated=False, passed=False, part1={}, part2={})
    part2 = {w: hypothesis([r["policy_values"][method] - r["policy_values"][COMPARATOR] for r in completed[w]],
                           w, planned[w], config) for w in worlds}
    blocked = any(t["failure_rule_triggered"] for t in part2.values())
    part1 = {}
    for name in lib.NAMES:
        missing = any(name not in r["learner_values"] for w in worlds for r in completed[w])
        test = dict(mean=None, se=None, df=None, p=1.) if missing else stratified_p(
            [r["policy_values"][method] - r["learner_values"][name] for r in completed[w]] for w in worlds)
        part1[name] = dict(test, p=1. if blocked else test["p"], missing=missing)
    for test in list(part1.values()) + list(part2.values()):
        test["rejected"] = test["p"] <= alpha
    ok1, ok2 = (all(t["rejected"] for t in part.values()) for part in (part1, part2))
    return dict(evaluated=True, passed=ok1 and ok2, part1_passed=ok1, part2_passed=ok2, part1=part1, part2=part2)


def run_dataset(phase, world, replicate, config):
    np = backend()
    start = time.monotonic()
    seeds = {role: seed(phase, world, replicate, role) for role in ROLES}
    timings = {}

    def lap(label):
        timings[label] = time.monotonic() - start - sum(timings.values())

    target = target_for(world)
    cohort = generate(config["n"], seeds["train"], target)
    trace = {}
    fit = stack.fit_stack(cohort, target, seeds["fit"] % 2**31, seeds["folds"], seeds["weights"],
                          repeats=config["repeats"], folds=config["folds"], draws=config["draws"], trace=trace)
    lap("stack_learning")
    loss = ls.fit_loss_stack(cohort, target, fit, trace, seeds["inner"], lambdas(config), config["passes"],
                             config["inner_folds"])
    del trace
    lap("loss_fit")
    # Simulator truth enters only now; nothing is refitted or reselected below.
    assessment = particle_tree(target, config["assessment_n"], seeds["assessment"])
    names = list(fit.names)
    ass = screen.tree_data(assessment, fit.models, names)
    columns = list(range(len(names)))
    lap("predictions")

    def value(rule, weights, cols=columns):
        return screen.outcomes(ass, [np.asarray([weights])]*4, rule, cols)[:, 0]
    eye = np.eye(len(names))
    learner_paths = {name: value("stack", eye[i]) for i, name in enumerate(names)}
    specs = dict(fit.selected, **loss.selected)
    policy_paths = {name: value(s["rule"], s["weights"], s["columns"]) for name, s in specs.items()}
    lap("evaluation")
    optimal = exact_value(target)
    oracle = estimate(tree_outcomes(assessment, Oracle(target)).tolist())
    z = (oracle["mean"] - optimal)/oracle["mcse"] if oracle["mcse"] else (0. if oracle["mean"] == optimal else math.inf)
    direct = {name: bool(np.array_equal(tree_outcomes(assessment, fit.models[name]), learner_paths[name])) for name in names}
    for name, source in ((STACK, fit), (LOSS, loss)):
        direct[name] = bool(np.array_equal(tree_outcomes(assessment, source.policy(name)), policy_paths[name]))
    lap("checks")
    selected = {}
    for name, s in specs.items():
        w = np.asarray(s["weights"], dtype=float)
        member = [names[c] for c in s["columns"]]
        selected[name] = dict(s, learners=member, weights=dict(zip(member, w.tolist())),
                              max_weight=float(w.max()), near_single=bool(w.max() >= ls.NEAR_SINGLE),
                              active=int((w > ls.ACTIVE).sum()), assessment_value=float(policy_paths[name].mean()))
    record = dict(world=world, replicate=replicate, phase=phase, config_sha256=digest(config), status="completed",
                  seeds=seeds, learners=names, learner_failures=fit.audit["failures"],
                  learner_values={name: float(v.mean()) for name, v in learner_paths.items()},
                  policy_values={name: float(v.mean()) for name, v in policy_paths.items()},
                  selected=selected, exact_optimal_value=optimal,
                  stack_audit={k: v for k, v in fit.audit.items() if k != "folds"},
                  loss_audit=loss.audit,
                  fold_provenance_sha256=hashlib.sha256(json.dumps(fit.audit["folds"]).encode()).hexdigest(),
                  numerical=dict(oracle_tree_value=oracle, reference_z=z,
                                 reference_check=abs(z) <= config["reference_flag_mcse"],
                                 direct_equals_vectorized=direct, direct_passed=all(direct.values())),
                  timings=timings, elapsed_seconds=time.monotonic() - start, deployable=False, clinical_release=False)
    return _safe(record)


def _task(args):
    phase, world, replicate, config = args
    try:
        return run_dataset(phase, world, replicate, config)
    except Exception as error:  # Failures stay in the denominator.
        return dict(world=world, replicate=replicate, phase=phase, config_sha256=digest(config), status="failed",
                    error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(), clinical_release=False)


def _paired(ok, a, b):
    return [a(r) - b(r) for r in ok]


def _tail(diffs, margins):
    return dict({f"below_-{m:g}": (sum(d < -m for d in diffs)/len(diffs) if diffs else None) for m in margins},
                worst=min(diffs) if diffs else None)


def _share(values):
    values = list(values)
    return sum(values)/len(values) if values else None


def summarize(records, config, screen_headroom=None):
    expected = {(w, r) for w in config["worlds"] for r in range(config["replicates"][w])}
    keys = [(r["world"], r["replicate"]) for r in records]
    if len(keys) != len(set(keys)) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
        raise ValueError("Duplicate, foreign or configuration-mismatched record")
    policy = lambda name: (lambda r: r["policy_values"][name])  # noqa: E731
    groups, completed, z_scores = {}, {}, []
    for world in config["worlds"]:
        rows = [r for r in records if r["world"] == world]
        ok = [r for r in rows if r["status"] == "completed"]
        completed[world] = ok
        z_scores += [r["numerical"]["reference_z"] for r in ok]
        group = dict(attempted=len(rows), planned=config["replicates"][world], completed=len(ok),
                     failures=[r["error"] for r in rows if r["status"] != "completed"])
        learners = sorted({name for r in ok for name in r["learner_values"]})
        common = [n for n in learners if all(n in r["learner_values"] for r in ok)]
        best = max(common, key=lambda n: (statistics.mean(r["learner_values"][n] for r in ok), n)) if ok and common else None
        group["hindsight_best_learner"] = best
        versus_single = {n: _paired(ok, policy(n), policy(COMPARATOR)) for n in METHODS + ("nnls_11",)}
        group["difference_from_cv_single"] = {n: estimate(d) for n, d in versus_single.items()}
        group["loss_tail"] = {n: _tail(d, config["loss_margins"]) for n, d in versus_single.items()}
        others = [n for n in stack.POLICIES + ls.POLICIES if n != LOSS]
        group["loss_stack_versus"] = {n: estimate(_paired(ok, policy(LOSS), policy(n))) for n in others
                                      if ok and all(n in r["policy_values"] for r in ok)}
        group["versus_learners"] = {m: {n: estimate(_paired(ok, policy(m), lambda r, n=n: r["learner_values"][n]))
                                        for n in common} for m in METHODS}
        group["versus_hindsight_best"] = {m: group["versus_learners"][m][best] for m in METHODS} if best else {}
        h = (screen_headroom or {}).get(world)
        group["realized_fraction_of_screen_headroom"] = {
            m: d["mean"]/h for m, d in group["versus_hindsight_best"].items() if world in GO_WORLDS and h and h > .005}
        group["oracle_regret"] = {n: estimate([r["exact_optimal_value"] - r["policy_values"][n] for r in ok])
                                  for n in stack.POLICIES + ls.POLICIES if ok and all(n in r["policy_values"] for r in ok)}
        group["weights"] = {
            n: dict(near_single_share=_share(r["selected"][n]["near_single"] for r in ok),
                    mean_active=statistics.mean(r["selected"][n]["active"] for r in ok) if ok else None,
                    mean_weight={m: statistics.mean(r["selected"][n]["weights"].get(m, 0.) for r in ok) for m in common})
            for n in METHODS + ("nnls_11",) if ok}
        chosen = [r["selected"][LOSS]["lambda0"] for r in ok]
        group["lambda0"] = dict(positive_share=_share(v == "inf" or v > 0 for v in chosen),
                                counts={v: list(map(str, chosen)).count(v) for v in sorted(set(map(str, chosen)))},
                                mean_last_change=statistics.mean(r["loss_audit"]["loss_stack_last_change"] for r in ok)
                                if ok and all(r["loss_audit"]["loss_stack_last_change"] is not None for r in ok) else None,
                                fallbacks=sum(r["loss_audit"]["fallbacks"] for r in ok))
        group["loss_single_learners"] = {n: sum(r["selected"]["loss_single"]["learner"] == n for r in ok) for n in common}
        group["learner_failures"] = {name: sum(name in r["learner_failures"] for r in ok) for name in lib.NAMES}
        group["direct_pass"] = bool(ok) and all(r["numerical"]["direct_passed"] is True for r in ok)
        groups[world] = group
    gates = {m: method_gate(m, completed, config) for m in METHODS}
    all_records_present = set(keys) == expected
    reference = reference_disposition(z_scores, config)
    learner_failed = any(r.get("learner_failures") for r in records if r["status"] == "completed")
    blockers = []
    if not all_records_present:
        blockers.append("planned records missing")
    if any(t["failure_rule_triggered"] for t in gates[STACK]["part2"].values()):
        blockers.append("dataset failure rate exceeds the prespecified tolerance")
    if not all(g["direct_pass"] for g in groups.values()):
        blockers.append("vectorized evaluation differs from direct evaluation")
    if not reference["passed"]:
        blockers.append("oracle particle checks exceed the prespecified disposition")
    if learner_failed:
        blockers.append("a learner failed; comparator review required")
    if not gates[STACK]["evaluated"]:
        blockers.append("not all prespecified hypotheses evaluated")
    integrity_pass = not blockers

    def status(method):
        return "inconclusive" if not integrity_pass else "passed" if gates[method]["passed"] else "failed"
    # Fixed order: a Stack-11 gate that does not pass leaves LS-11 descriptive.
    verdict = {STACK: status(STACK)}
    verdict[LOSS] = status(LOSS) if verdict[STACK] == "passed" else "not_tested"
    elapsed = [r["elapsed_seconds"] for r in records if r["status"] == "completed"]
    return _safe(dict(version=VERSION, config=config, groups=groups, gates=gates, verdict=verdict,
                      integrity=dict(passed=integrity_pass, blockers=blockers, all_records_present=all_records_present,
                                     missing_records=len(expected - set(keys)), reference=reference),
                      overall_status=verdict[STACK], predictions=predictions(groups), attempted=len(keys),
                      expected=len(expected), failed=sum(r["status"] != "completed" for r in records),
                      runtime=dict(mean_dataset_seconds=statistics.mean(elapsed) if elapsed else None,
                                   max_dataset_seconds=max(elapsed) if elapsed else None),
                      deployable=False, clinical_release=False))


def predictions(groups):
    """The protocol's predictions L1-L5, evaluated mechanically. None means not evaluable."""
    names = ("L1_smaller_loss_tail_where_no_room", "L2_no_worse_than_learned_stack_where_no_room",
             "L3_half_the_learned_gain_where_room", "L4_less_often_near_a_single_learner",
             "L5_penalty_chosen_and_it_helps_the_tail")
    if set(groups) != set(WORLDS) or not all(g["completed"] for g in groups.values()):
        return {name: None for name in names}

    def tail(world, label):
        return groups[world]["loss_tail"][label]["below_-0.02"]

    def near(world, label):
        return groups[world]["weights"][label]["near_single_share"]
    return {
        names[0]: sum(tail(w, LOSS) < tail(w, STACK) for w in NO_HARM_WORLDS) >= 3,
        names[1]: sum(groups[w]["loss_stack_versus"][STACK]["mean"] >= 0 for w in NO_HARM_WORLDS) >= 3,
        names[2]: all(groups[w]["difference_from_cv_single"][LOSS]["mean"]
                      >= .5*groups[w]["difference_from_cv_single"][STACK]["mean"] for w in GO_WORLDS),
        names[3]: all(near(w, LOSS) < near(w, STACK) for w in WORLDS),
        names[4]: (all(groups[w]["lambda0"]["positive_share"] > .5 for w in WORLDS)
                   and sum(tail(w, LOSS) <= tail(w, "nnls_11") for w in NO_HARM_WORLDS) >= 3),
    }


def identity():
    """What freezing pins: every source file, the protocol text and the study configuration."""
    return dict(version=VERSION, source_sha256=source_identity()["sha256"],
                protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(), config_sha256=digest(STUDY))


def check_launch(config, manifest=MANIFEST, launch=False):
    """Refuse the study unless it is frozen, unchanged since, and explicitly launched."""
    manifest = Path(manifest)
    if not manifest.exists():
        raise PermissionError("The study is not frozen: no manifest exists")
    frozen = json.loads(manifest.read_text())
    if {k: frozen.get(k) for k in identity()} != identity() or digest(config) != frozen["config_sha256"]:
        raise ValueError("Source, protocol or configuration differs from the manifest; "
                         "run from a worktree at the frozen commit")
    if not launch:
        raise PermissionError("The study is frozen, not launched; pass --launch after an explicit go-ahead")


def tasks(phase, config):
    return [(phase, world, r, config) for world in config["worlds"] for r in range(config["replicates"][world])]


def run(output, phase, config, jobs=1, resume=False, inputs_root=ROOT, launch=False, manifest=MANIFEST):
    output = Path(output)
    if phase == "study":
        check_launch(config, manifest, launch)
    if output.exists() and not resume:
        raise FileExistsError(f"{output} exists; completed studies are immutable")
    plan = check_sizing(inputs_root)
    protocol = dict(version=VERSION, phase=phase, config=config, source=source_identity()["sha256"],
                    protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                    sizing_inputs=SIZING_INPUTS, sizing=plan["sizes"],
                    policies=list(stack.POLICIES + ls.POLICIES), learners=list(lib.NAMES), deployable=False)
    records_dir = output / "records"
    if resume:
        if json.loads((output / "protocol.json").read_text()) != protocol:
            raise ValueError("Source, configuration or protocol changed; start a new output directory")
    else:
        records_dir.mkdir(parents=True)
        atomic_json(output / "protocol.json", protocol)
        atomic_json(output / "environment.json", environment())
    todo = [(args, records_dir / f"{args[1]}_{args[2]:03d}.json") for args in tasks(phase, config)]
    todo = [(args, path) for args, path in todo if not path.exists()]
    started = time.monotonic()
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (args, path), record in zip(todo, pool.map(_task, [a for a, _ in todo])):
            atomic_json(path, record)
            status = record["status"] if record["status"] == "completed" else "failed " + record["error"]
            print(f"{args[1]} {args[2]}: {status} ({record.get('elapsed_seconds', 0):.0f}s)", flush=True)
    records = [json.loads(p.read_text()) for p in sorted(records_dir.glob("*.json"))]
    summary = summarize(records, config, {w: r["screen_headroom"] for w, r in plan["rows"].items()})
    summary["runtime"].update(jobs=jobs, wall_seconds=time.monotonic() - started)
    atomic_json(output / "summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--phase", choices=PHASES, default="fixture")
    parser.add_argument("--replicates", type=int, help="fixture runs only, per world; the study's counts are fixed")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--launch", action="store_true", help="start the frozen study; needs an explicit go-ahead")
    parser.add_argument("--inputs-root", default=str(ROOT),
                        help="repository holding the pinned sizing inputs (artifacts are not in worktrees)")
    args = parser.parse_args(argv)
    if args.phase == "study" and args.replicates is not None:
        parser.error("The study's configuration is fixed by the protocol")
    if args.jobs < 1 or (args.replicates is not None and args.replicates < 1):
        parser.error("Positive jobs and replicates required")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    config = dict(STUDY)
    if args.phase == "fixture":
        config["replicates"] = {w: args.replicates or 1 for w in STUDY["worlds"]}
    summary = run(args.output_dir, args.phase, config, args.jobs, args.resume, args.inputs_root, args.launch)
    print(json.dumps(dict(verdict=summary["verdict"], integrity=summary["integrity"],
                          predictions=summary["predictions"], runtime=summary["runtime"]), indent=2))


if __name__ == "__main__":
    main()
