"""Do learned stacking weights beat every single learner? The learned-weight study.

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md`. Each dataset learns
Stack-11's weights by repeated cross-validation on observed data alone. Only after
every fit and selection is complete does simulator truth enter: all policies are
valued on the same assessment particles, and a simulator-chosen Stack-11 on
separate selection particles measures what weight learning loses.

The historical primary comparator is the learner with the highest observed mean
in each world. This is not automatically the hardest paired t-test: paired
variances differ. Historical tests are preserved, not reinterpreted as a proof
against every learner. Overall study integrity is reported separately below.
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
from treatmentrx.estimation import terminal_stack as stack
from treatmentrx.estimation.inference import regularized_incomplete_beta
from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.feedback import terminal_headroom as screen
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, generate, target_for

VERSION = "terminal-stack-learning-v1"
PHASES = ("fixture", "study")
ROLES = ("train", "fit", "folds", "weights", "selection", "assessment")
GO_WORLDS = ("nonlinear", "complementary", "stage_specialists", "region_specialists")
NO_HARM_WORLDS = ("shared", "delayed", "near_ties", "stage_varying")
STUDY = dict(worlds=list(WORLDS), replicates=210, n=1000, selection_n=8000, assessment_n=8000,
             draws=lib.DIRICHLET_DRAWS, repeats=stack.REPEATS, folds=stack.FOLDS, margin=.01, alpha=.05,
             max_failure_rate=.01, loss_margins=[.02, .05])
ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = ROOT / "docs" / "TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md"
# Sizing inputs pinned by the protocol, relative to the repository root.
SIZING_INPUTS = {
    "artifacts/terminal-headroom-v1/summary.json": "a0f420fd3796bb0b91192696ac9d19e8962f6b1ab2401587a11d783fabe2b432",
    "artifacts/terminal_revision_20261017/study/independent/summary.json": "bb44282c0f058eb1c1367fc47e61718cce2f0b6884adc3338c5dc6ba7cb96119",
    "artifacts/terminal_confirmation_20261017/summary.json": "23a8bf8e5dbb0a718af87d5890f2024a8ef4f2fd870bb8042148ef8aa10c7cfb",
}
PROTOCOL_SIZES = dict(nonlinear=90, complementary=31, stage_specialists=203, region_specialists=53,
                      shared=43, delayed=113, near_ties=18, stage_varying=26)
# Planning assumptions, fixed by the protocol: learned weights vary at least twice
# as much as simulator-chosen ones, and realize half the screen's headroom.
INFLATION, REALIZED, POWER = 2.0, .5, .90
ORIGINAL_SEVEN = ("q_stage_X", "q_shared_X", "q_stage_Y", "q_shared_Y", "q_pooled_Y", "q_nonlinear", "q_forest")


def seed(phase, world, replicate, role):
    if phase not in PHASES or world not in WORLDS or role not in ROLES or type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid learned-weight study seed namespace")
    key = f"{VERSION}/{phase}/{world}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def plan_sizes(root=ROOT, replicates=STUDY["replicates"], margin=STUDY["margin"], alpha=STUDY["alpha"]):
    """Reproduce the protocol's sizing table from the pinned summaries."""
    root = Path(root)
    loaded = {}
    for path, expected in SIZING_INPUTS.items():
        data = (root / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Sizing input changed: {path}")
        loaded[path] = json.loads(data)
    headroom, revision, original = (loaded[p] for p in SIZING_INPUTS)
    tests = len(GO_WORLDS) + len(NO_HARM_WORLDS)
    z_alpha = NormalDist().inv_cdf(1 - alpha/tests)
    z = z_alpha + NormalDist().inv_cdf(POWER)
    rows, joint = {}, 1.
    for world in GO_WORLDS + NO_HARM_WORLDS:
        h = headroom["groups"][world]["families"]["stack_11"]["headroom"]
        learned = [revision["groups"][f"{world}/N1000"]["differences"][m]["sd"] for m in ("repeated_vote", "regularized_vote")]
        if world in original["worlds"]:
            values = original["worlds"][world]["values"]
            best = max(ORIGINAL_SEVEN, key=lambda name: values[name]["mean"])
            learned.append(original["worlds"][world]["ensemble_differences"][best]["sd"])
        sigma = max(INFLATION*h["sd"], max(learned))
        effect = REALIZED*h["mean"] if world in GO_WORLDS else margin
        power = NormalDist().cdf(math.sqrt(replicates)*effect/sigma - z_alpha)
        joint *= power
        rows[world] = dict(screen_headroom=h["mean"], screen_sd=h["sd"], learned_sd=max(learned), sigma=sigma,
                           effect=effect, n=math.ceil((z*sigma/effect)**2), power=power)
    return dict(rows=rows, z=z, required=max(r["n"] for r in rows.values()), replicates=replicates, joint_power=joint)


def check_sizing(root=ROOT):
    plan = plan_sizes(root)
    if {w: r["n"] for w, r in plan["rows"].items()} != PROTOCOL_SIZES or plan["required"] > STUDY["replicates"]:
        raise ValueError("Sizing no longer reproduces the protocol's table")
    return plan


def t_upper_tail(t, nu):
    """P(T > t) for Student's t with nu degrees of freedom, from the exact CDF."""
    tail = .5*regularized_incomplete_beta(nu/2, .5, nu/(nu + t*t))
    return tail if t >= 0 else 1 - tail


def one_sided_p(values, null=0.):
    """P-value for H0 mean <= null against H1 mean > null, paired t with n-1 df."""
    n = len(values)
    if n < 2:
        return 1.
    mean, sd = statistics.mean(values), statistics.stdev(values)
    if sd == 0:
        return 0. if mean > null else 1.
    return t_upper_tail((mean - null)/(sd/math.sqrt(n)), n - 1)


def holm(pvalues, alpha):
    """Holm's step-down procedure; returns which hypotheses are rejected."""
    order = sorted(pvalues, key=lambda k: (pvalues[k], k))
    rejected = {k: False for k in pvalues}
    for j, k in enumerate(order):
        if pvalues[k] > alpha/(len(order) - j):
            break
        rejected[k] = True
    return rejected


def hypothesis(differences, world, attempted, config):
    """One world's prespecified test. Too many failures means it cannot be rejected."""
    failed = attempted - len(differences)
    rate = failed/attempted if attempted else 1.
    null = 0. if world in GO_WORLDS else -config["margin"]
    p = 1. if rate > config["max_failure_rate"] else one_sided_p(differences, null)
    return dict(kind="superiority" if world in GO_WORLDS else "non_inferiority", null=null, p=p,
                failure_rate=rate, failure_rule_triggered=rate > config["max_failure_rate"])


def run_dataset(phase, world, replicate, config):
    np = backend()
    start = time.monotonic()
    seeds = {role: seed(phase, world, replicate, role) for role in ROLES}
    timings = {}

    def lap(label):
        timings[label] = time.monotonic() - start - sum(timings.values())

    target = target_for(world)
    cohort = generate(config["n"], seeds["train"], target)
    fit = stack.fit_stack(cohort, target, seeds["fit"] % 2**31, seeds["folds"], seeds["weights"],
                          repeats=config["repeats"], folds=config["folds"], draws=config["draws"])
    lap("learning")
    # Simulator truth enters only now; nothing is refitted or reselected below.
    selection = particle_tree(target, config["selection_n"], seeds["selection"])
    assessment = particle_tree(target, config["assessment_n"], seeds["assessment"])
    names = list(fit.names)
    sel, ass = screen.tree_data(selection, fit.models, names), screen.tree_data(assessment, fit.models, names)
    columns = list(range(len(names)))
    lap("predictions")

    def value(rule, weights, cols=columns):
        return screen.outcomes(ass, [np.asarray([weights])]*4, rule, cols)[:, 0]
    eye = np.eye(len(names))
    learner_paths = {name: value("stack", eye[i]) for i, name in enumerate(names)}
    policy_paths = {name: value(s["rule"], s["weights"], s["columns"]) for name, s in fit.selected.items()}
    bank = lib.weight_bank(len(names), seeds["weights"] + len(names), config["draws"])
    best_sim = screen._best(screen.outcomes(sel, [bank]*4, "stack", columns))
    best_single_sim = screen._best(screen.outcomes(sel, [eye]*4, "stack", columns))
    reference = dict(simulator_stack_11=float(value("stack", bank[best_sim]).mean()),
                     simulator_best_single=float(value("stack", eye[best_single_sim]).mean()),
                     simulator_best_single_learner=names[best_single_sim])
    lap("evaluation")
    optimal = exact_value(target)
    oracle = estimate(tree_outcomes(assessment, Oracle(target)).tolist())
    direct = {name: bool(np.array_equal(tree_outcomes(assessment, fit.models[name]), learner_paths[name])) for name in names}
    direct["stack_11"] = bool(np.array_equal(tree_outcomes(assessment, fit.policy("stack_11")), policy_paths["stack_11"]))
    reference_ok = abs(oracle["mean"] - optimal) <= 3*oracle["mcse"] + 1e-12
    lap("checks")
    selected = {}
    for name, s in fit.selected.items():
        w = np.asarray(s["weights"])
        member = [names[c] for c in s["columns"]]
        selected[name] = dict(s, learners=member, weights=dict(zip(member, s["weights"])),
                              is_vertex=bool((w == 1).sum() == 1), concentration=screen._concentration(w),
                              assessment_value=float(policy_paths[name].mean()))
    return dict(world=world, replicate=replicate, phase=phase, config_sha256=digest(config), status="completed",
                seeds=seeds, learners=names, learner_failures=fit.audit["failures"],
                learner_values={name: float(v.mean()) for name, v in learner_paths.items()},
                policy_values={name: float(v.mean()) for name, v in policy_paths.items()},
                selected=selected, reference=reference, exact_optimal_value=optimal,
                learning_audit={k: v for k, v in fit.audit.items() if k != "folds"},
                fold_provenance_sha256=hashlib.sha256(json.dumps(fit.audit["folds"]).encode()).hexdigest(),
                numerical=dict(oracle_tree_value=oracle, reference_check=reference_ok,
                               direct_equals_vectorized=direct, passed=reference_ok and all(direct.values())),
                timings=timings, elapsed_seconds=time.monotonic() - start, deployable=False, clinical_release=False)


def _task(args):
    phase, world, replicate, config = args
    try:
        return run_dataset(phase, world, replicate, config)
    except Exception as error:  # Failures stay in the denominator.
        return dict(world=world, replicate=replicate, phase=phase, config_sha256=digest(config), status="failed",
                    error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(), clinical_release=False)


def _paired(ok, a, b):
    return [a(r) - b(r) for r in ok]


def summarize(records, config, screen_headroom=None):
    expected = {(w, r) for w in config["worlds"] for r in range(config["replicates"])}
    keys = [(r["world"], r["replicate"]) for r in records]
    if len(keys) != len(set(keys)) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
        raise ValueError("Duplicate, foreign or configuration-mismatched record")
    groups, pvalues = {}, {}
    for world in config["worlds"]:
        rows = [r for r in records if r["world"] == world]
        ok = [r for r in rows if r["status"] == "completed"]
        group = dict(attempted=len(rows), completed=len(ok),
                     failures=[r["error"] for r in rows if r["status"] != "completed"])
        learners = sorted({name for r in ok for name in r["learner_values"]})
        common = [n for n in learners if all(n in r["learner_values"] for r in ok)]
        best = max(common, key=lambda n: (statistics.mean(r["learner_values"][n] for r in ok), n)) if ok and common else None
        group["best_fixed_learner"] = best
        if best is not None:
            primary = _paired(ok, lambda r: r["policy_values"]["stack_11"], lambda r: r["learner_values"][best])
            one_se = _paired(ok, lambda r: r["policy_values"]["stack_11_one_se"], lambda r: r["learner_values"][best])
        else:
            primary, one_se = [], []
        if world in GO_WORLDS + NO_HARM_WORLDS:
            group["hypothesis"] = hypothesis(primary, world, len(rows), config)
            pvalues[world] = group["hypothesis"]["p"]
        group["primary_difference"] = estimate(primary)
        group["versus"] = {name: estimate(_paired(ok, lambda r: r["policy_values"]["stack_11"],
                                                  lambda r, n=name: r["policy_values"][n]))
                           for name in stack.POLICIES if name != "stack_11" and ok and all(name in r["policy_values"] for r in ok)}
        group["versus_learners"] = {name: estimate(_paired(ok, lambda r: r["policy_values"]["stack_11"],
                                                           lambda r, n=name: r["learner_values"][n])) for name in common}
        for label, diffs in (("stack_11", primary), ("stack_11_one_se", one_se)):
            group.setdefault("loss_tail", {})[label] = dict(
                {f"below_-{m:g}": (sum(d < -m for d in diffs)/len(diffs) if diffs else None) for m in config["loss_margins"]},
                worst=min(diffs) if diffs else None)
        group["one_se_difference"] = estimate(one_se)
        group["learning_loss"] = estimate(_paired(ok, lambda r: r["reference"]["simulator_stack_11"],
                                                  lambda r: r["policy_values"]["stack_11"]))
        gain = estimate(_paired(ok, lambda r: r["policy_values"]["stack_11"], lambda r: r["reference"]["simulator_best_single"]))
        group["gain_over_simulator_best_single"] = gain
        h = (screen_headroom or {}).get(world)
        group["realized_fraction_of_screen_headroom"] = gain["mean"]/h if h and gain["mean"] is not None and h > .005 else None
        group["oracle_regret"] = {name: estimate([r["exact_optimal_value"] - r["policy_values"][name] for r in ok])
                                  for name in stack.POLICIES if ok and all(name in r["policy_values"] for r in ok)}
        group["selection_optimism"] = estimate([r["selected"]["stack_11"]["cv_score"] - r["selected"]["stack_11"]["assessment_value"] for r in ok])
        group["weights"] = dict(
            vertex_share=sum(r["selected"]["stack_11"]["is_vertex"] for r in ok)/len(ok) if ok else None,
            mean_active=statistics.mean(r["selected"]["stack_11"]["concentration"]["active"] for r in ok) if ok else None,
            mean_weight={n: statistics.mean(r["selected"]["stack_11"]["weights"].get(n, 0.) for r in ok) for n in common})
        group["learner_failures"] = {name: sum(name in r["learner_failures"] for r in ok) for name in lib.NAMES}
        group["numerical_pass"] = bool(ok) and all(r.get("numerical", {}).get("passed") is True for r in ok)
        groups[world] = group
    rejected = holm(pvalues, config["alpha"]) if pvalues else {}
    for world, flag in rejected.items():
        groups[world]["hypothesis"]["rejected"] = flag
    all_records_present = set(keys) == expected
    complete = all_records_present and all(r["status"] == "completed" for r in records)
    all_tested = set(pvalues) == set(GO_WORLDS + NO_HARM_WORLDS)
    statistical_pass = all_tested and all(rejected.values())
    numerical_pass = all_records_present and all(g["numerical_pass"] for g in groups.values())
    # Do not let a dropped comparator silently make a claim against the original
    # library easier. Actual fit failures remain recorded under the old policy.
    comparator_changes = any(
        set(r["learner_values"]) != set(other["learner_values"])
        for w in config["worlds"]
        for rows in [[r for r in records if r["world"] == w and r["status"] == "completed"]]
        for r in rows for other in rows[:1]
    ) or any(r.get("learner_failures") for r in records if r["status"] == "completed")
    blockers = []
    if not all_records_present:
        blockers.append("planned records missing")
    if any(g["hypothesis"]["failure_rule_triggered"] for g in groups.values() if "hypothesis" in g):
        blockers.append("dataset failure rate exceeds the prespecified tolerance")
    if not numerical_pass:
        blockers.append("numerical checks missing or failed; documented review required")
    if comparator_changes:
        blockers.append("learner library changed or a learner failed; comparator review required")
    if not all_tested:
        blockers.append("not all prespecified hypotheses evaluated")
    integrity_pass = not blockers
    overall_status = ("inconclusive" if not integrity_pass else
                      "passed" if statistical_pass else "failed")
    elapsed = [r["elapsed_seconds"] for r in records if r["status"] == "completed"]
    return dict(version=VERSION, config=config, groups=groups, holm=rejected,
                reporting_version="study-status-v2",
                statistical_gate=dict(passed=statistical_pass, hypotheses=len(pvalues),
                                      rejected=sum(rejected.values())),
                integrity=dict(passed=integrity_pass, blockers=blockers,
                               all_records_present=all_records_present,
                               missing_records=len(expected - set(keys)),
                               comparator_review_required=bool(comparator_changes)),
                overall_status=overall_status,
                gate=dict(passed=overall_status == "passed", hypotheses=len(pvalues),
                          rejected=sum(rejected.values())),
                predictions=predictions(groups), attempted=len(keys), expected=len(expected),
                failed=sum(r["status"] != "completed" for r in records), complete=complete,
                numerical_pass=numerical_pass,
                runtime=dict(mean_dataset_seconds=statistics.mean(elapsed) if elapsed else None,
                             max_dataset_seconds=max(elapsed) if elapsed else None),
                deployable=False, clinical_release=False)


def predictions(groups):
    """The protocol's predictions Q1-Q5, evaluated mechanically. None means not evaluable."""
    names = ("Q1_stack_beats_learned_vote_where_room", "Q2_half_the_headroom_realized_in_two",
             "Q3_rare_large_losses_where_no_room", "Q4_one_se_safer_but_smaller",
             "Q5_selected_cv_score_is_optimistic")
    if set(groups) != set(WORLDS) or not all(g["completed"] for g in groups.values()):
        return {name: None for name in names}

    def tail(world, label):
        return groups[world]["loss_tail"][label]["below_-0.02"]
    realized = [groups[w]["realized_fraction_of_screen_headroom"] for w in GO_WORLDS]
    return {
        names[0]: all(groups[w]["versus"]["vote_11"]["mean"] > 0 for w in GO_WORLDS),
        names[1]: (sum(r >= .5 for r in realized) >= 2) if all(r is not None for r in realized) else None,
        names[2]: all(tail(w, "stack_11") < .10 for w in NO_HARM_WORLDS),
        names[3]: (all(tail(w, "stack_11_one_se") < tail(w, "stack_11") for w in NO_HARM_WORLDS)
                   and all(groups[w]["one_se_difference"]["mean"] < groups[w]["primary_difference"]["mean"] for w in GO_WORLDS)),
        names[4]: all(groups[w]["selection_optimism"]["mean"] > 0 for w in WORLDS),
    }


def tasks(phase, config):
    return [(phase, world, r, config) for world in config["worlds"] for r in range(config["replicates"])]


def run(output, phase, config, jobs=1, resume=False, inputs_root=ROOT):
    output = Path(output)
    if output.exists() and not resume:
        raise FileExistsError(f"{output} exists; completed studies are immutable")
    plan = check_sizing(inputs_root)
    protocol = dict(version=VERSION, phase=phase, config=config, source=source_identity()["sha256"],
                    protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                    sizing_inputs=SIZING_INPUTS, sizing={w: r["n"] for w, r in plan["rows"].items()},
                    policies=list(stack.POLICIES), learners=list(lib.NAMES), deployable=False)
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
    parser.add_argument("--phase", choices=PHASES, default="study")
    parser.add_argument("--replicates", type=int, help="fixture runs only; the study's count is fixed")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--inputs-root", default=str(ROOT),
                        help="repository holding the pinned sizing inputs (artifacts are not in worktrees)")
    args = parser.parse_args(argv)
    if args.phase == "study" and args.replicates not in (None, STUDY["replicates"]):
        parser.error("The study's configuration is fixed by the protocol")
    if args.jobs < 1 or (args.replicates is not None and args.replicates < 1):
        parser.error("Positive jobs and replicates required")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    config = dict(STUDY, replicates=args.replicates or STUDY["replicates"])
    summary = run(args.output_dir, args.phase, config, args.jobs, args.resume, args.inputs_root)
    print(json.dumps(dict(gate=summary["gate"], statistical_gate=summary["statistical_gate"],
                          overall_status=summary["overall_status"], integrity=summary["integrity"],
                          holm=summary["holm"], predictions=summary["predictions"],
                          runtime=summary["runtime"]), indent=2))


if __name__ == "__main__":
    main()
