"""Does the ensemble still pass the two-part gate when treatment is not randomized?

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_CONFOUNDING_PROTOCOL_20261207.md`. Training cohorts are drawn
under severity-based assignment and the methods must estimate the probabilities.
Policies are valued on the randomized study's kind of assessment tree, because a
policy's value does not depend on how the training patients were treated.

Phases, in order:
    fixture      code check
    development  moderate scenario; method order, spread, and a check for no gain
    --freeze     sizes the gate and writes the manifest, or stops
    gate         the two-part gate, moderate scenario
    stress       randomized, poor overlap and hidden confounder; no pass/fail
    --report     the prespecified predictions, from the gate and stress records

**Why development does not supply the expected gain.** A gain of about 0.01 is
too small to estimate from a pilot: sizing on a 20-dataset pilot would have
stopped a study with unchanged true gains more often than not. The expected
gains come from the completed randomized study, and development supplies only
the spread under confounding.

The gate and stress phases need a matching manifest and --launch.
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

from treatmentrx.estimation import terminal_confounding as tc
from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.feedback import terminal_headroom as screen
from treatmentrx.feedback import terminal_loss_stack as randomized
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_stack import GO_WORLDS, NO_HARM_WORLDS
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_confounding import SCENARIOS, generate
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, target_for

VERSION = "terminal-confounding-v1"
ROOT = randomized.ROOT
PROTOCOL = ROOT / "docs" / "TERMINAL_CONFOUNDING_PROTOCOL_20261207.md"
MANIFEST = ROOT / "docs" / "results" / "terminal_confounding_manifest.json"
REFERENCE = "artifacts/terminal-loss-stack-v1/summary.json"
PHASES = ("fixture", "development", "gate", "stress")
LAUNCHED = ("gate", "stress")
ROLES = randomized.ROLES
MAIN, STRESS = "moderate", ("randomized", "poor_overlap", "hidden")
STACK, LOSS, COMPARATOR = randomized.STACK, randomized.LOSS, randomized.COMPARATOR
METHODS = randomized.METHODS
DEVELOPMENT, PAIRED = 40, 40
SD_INFLATION, GO_FRACTION, JOINT_POWER, FLOOR, TOTAL_CAP = 1.1, .5, .90, 100, 2500
BASE = {k: v for k, v in randomized.STUDY.items() if k not in ("replicates", "worlds")}


class StudyStopped(ValueError):
    """A prespecified stop: nothing launches and the project owner decides what is next."""


def configuration(phase, replicates=None, order=None, **changes):
    """`ablation` counts the first datasets per world refitted with 0.5 and with the true probabilities."""
    default = {"fixture": 1, "development": DEVELOPMENT, "stress": PAIRED}.get(phase)
    if phase == "gate" and (replicates is None or order is None):
        raise ValueError("The gate's sizes and method order come from the manifest")
    counts = replicates or {w: default for w in WORLDS}
    scenarios = {"stress": list(STRESS), "fixture": [MAIN] + list(STRESS)}.get(phase, [MAIN])
    return dict(BASE, worlds=list(WORLDS), scenarios=scenarios, replicates=dict(counts),
                order=list(order or METHODS), ablation={"gate": PAIRED, "fixture": 1}.get(phase, 0), **changes)


def seed(phase, world, replicate, role):
    """Stress datasets reuse the gate's seeds, so scenarios share their simulated patients."""
    if phase not in PHASES or world not in WORLDS or role not in ROLES or type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid confounding study seed namespace")
    key = f"{VERSION}/{'gate' if phase == 'stress' else phase}/{world}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def run_dataset(phase, scenario, world, replicate, config):
    np = backend()
    start = time.monotonic()
    seeds = {role: seed(phase, world, replicate, role) for role in ROLES}
    timings = {}

    def lap(label):
        timings[label] = time.monotonic() - start - sum(timings.values())
    target = target_for(world)
    draw = generate(config["n"], seeds["train"], target, scenario)
    shared = tc.fit_folds(draw.records, target, seeds["fit"] % 2**31, seeds["folds"], config["repeats"], config["folds"])

    def fit(assignment):
        return tc.fit_methods(shared, assignment, seeds["weights"], seeds["inner"], config["draws"],
                              randomized.lambdas(config), config["passes"], config["inner_folds"])
    fits = {"estimated": fit(tc.estimated)}
    if scenario == MAIN and replicate < config["ablation"]:
        # Labelled comparison only: what the old 0.5 assumption costs, and what estimation costs.
        table = {p.patient_id: e for p, e in zip(draw.records, draw.probability)}
        fits["half"] = fit(lambda records, target: tc.Known(.5))
        fits["true"] = fit(lambda records, target: tc.Known(table=table))
    lap("learning")
    # Simulator truth enters only now; nothing is refitted or reselected below.
    tree = particle_tree(target, config["assessment_n"], seeds["assessment"])
    main, treated = fits["estimated"]
    cache = {}

    def tree_data(models, names):
        """Learners shared between probability modes are predicted once."""
        parts = []
        for name in names:
            key = id(models[name])
            if key not in cache:
                cache[key] = screen.tree_data(tree, models, [name])
            parts.append(cache[key])
        return dict(parts[0], **{k: [np.concatenate([p[k][t] for p in parts], axis=1) for t in range(4)]
                                 for k in ("contrasts", "proposals")})

    def value(data, spec):
        return screen.outcomes(data, [np.asarray([spec["weights"]])]*4, spec["rule"], spec["columns"])[:, 0]
    values, learner_paths, paths = {}, {}, {}
    for mode, (f, _) in fits.items():
        data = tree_data(f.models, f.names)
        eye = np.eye(len(f.names))
        learners = {n: value(data, dict(weights=eye[i], rule="stack", columns=list(range(len(f.names)))))
                    for i, n in enumerate(f.names)}
        policies = {n: value(data, s) for n, s in f.selected.items()}
        values[mode] = dict(learners={n: float(v.mean()) for n, v in learners.items()},
                            policies={n: float(v.mean()) for n, v in policies.items()})
        if mode == "estimated":
            learner_paths, paths = learners, policies
    lap("evaluation")
    optimal = exact_value(target)
    oracle = estimate(tree_outcomes(tree, Oracle(target)).tolist())
    z = (oracle["mean"] - optimal)/oracle["mcse"] if oracle["mcse"] else (0. if oracle["mean"] == optimal else math.inf)
    direct = {n: bool(np.array_equal(tree_outcomes(tree, main.models[n]), learner_paths[n])) for n in main.names}
    direct.update({n: bool(np.array_equal(tree_outcomes(tree, main.policy(n)), paths[n])) for n in METHODS})
    lap("checks")
    truth = np.asarray(draw.probability)
    selected = {n: dict(s, weights=dict(zip((main.names[c] for c in s["columns"]), s["weights"])))
                for n, s in main.selected.items()}
    return randomized._safe(dict(
        world=world, scenario=scenario, replicate=replicate, phase=phase, config_sha256=digest(config),
        status="completed", seeds=seeds, learner_failures=main.audit["failures"],
        learner_values=values["estimated"]["learners"], policy_values=values["estimated"]["policies"],
        ablation={m: v for m, v in values.items() if m != "estimated"}, selected=selected,
        ablation_failures={m: f.audit["failures"] for m, (f, _) in fits.items() if m != "estimated" and f.audit["failures"]},
        # Observed outcomes are an unbiased estimate of usual care's value.
        usual_care_value=statistics.mean(p.endpoint for p in draw.records), exact_optimal_value=optimal,
        assignment=dict(clipped_share=main.audit["clipped_share"], rmse=float(np.sqrt(np.mean((treated - truth)**2))),
                        mean_error=float((treated - truth).mean()),
                        matching_patients=main.selected[STACK]["matching_patients"]),
        loss_fallbacks=main.audit["loss"]["fallbacks"],
        numerical=dict(oracle_tree_value=oracle, reference_z=z, direct_equals_vectorized=direct,
                       direct_passed=all(direct.values())),
        timings=timings, elapsed_seconds=time.monotonic() - start, deployable=False, clinical_release=False))


def _task(args):
    phase, scenario, world, replicate, config = args
    try:
        return run_dataset(phase, scenario, world, replicate, config)
    except Exception as error:  # Failures stay in the denominator.
        return dict(world=world, scenario=scenario, replicate=replicate, phase=phase, config_sha256=digest(config),
                    status="failed", error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(),
                    clinical_release=False)


def tasks(phase, config):
    return [(phase, s, w, r, config) for s in config["scenarios"] for w in config["worlds"]
            for r in range(config["replicates"][w])]


def _mean(values):
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else None


def summarize(records, config, phase):
    expected = {(s, w, r) for _, s, w, r, _ in tasks(phase, config)}
    keys = [(r["scenario"], r["world"], r["replicate"]) for r in records]
    if len(keys) != len(set(keys)) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
        raise ValueError("Duplicate, foreign or configuration-mismatched record")
    groups, z_scores, blockers = {}, [], []
    for s in config["scenarios"]:
        groups[s] = {}
        for w in config["worlds"]:
            planned = config["replicates"][w]
            ok = [r for r in records if (r["scenario"], r["world"], r["status"]) == (s, w, "completed")]
            z_scores += [r["numerical"]["reference_z"] for r in ok]
            if (planned - len(ok))/planned > config["max_failure_rate"]:
                blockers.append(f"{s}/{w}: dataset failure rate exceeds the prespecified tolerance")
            if not all(r["numerical"]["direct_passed"] is True for r in ok):
                blockers.append(f"{s}/{w}: vectorized evaluation differs from direct evaluation")
            if any(r["learner_failures"] for r in ok):
                blockers.append(f"{s}/{w}: a learner failed; comparator review required")
            group = dict(planned=planned, completed=len(ok),
                         failures=[r["error"] for r in records if (r["scenario"], r["world"]) == (s, w)
                                   and r["status"] != "completed"])
            if ok:
                diffs = {m: [r["policy_values"][m] - r["policy_values"][COMPARATOR] for r in ok] for m in METHODS}
                common = [n for n in lib.NAMES if all(n in r["learner_values"] for r in ok)]
                group.update(
                    difference_from_cv_single={m: estimate(d) for m, d in diffs.items()},
                    loss_tail={m: randomized._tail(d, config["loss_margins"]) for m, d in diffs.items()},
                    policy_values={n: statistics.mean(r["policy_values"][n] for r in ok) for n in ok[0]["policy_values"]},
                    learner_values={n: statistics.mean(r["learner_values"][n] for r in ok) for n in common},
                    usual_care_value=statistics.mean(r["usual_care_value"] for r in ok),
                    assignment={k: _mean(r["assignment"][k] for r in ok) for k in ok[0]["assignment"]},
                    loss_fallbacks=sum(r["loss_fallbacks"] for r in ok))
            groups[s][w] = group
    if set(keys) != expected:
        blockers.append("planned records missing")
    reference = randomized.reference_disposition(z_scores, config)
    if not reference["passed"]:
        blockers.append("oracle particle checks exceed the prespecified disposition")
    out = dict(version=VERSION, phase=phase, config=config, groups=groups, attempted=len(keys), expected=len(expected),
               failed=sum(r["status"] != "completed" for r in records),
               integrity=dict(passed=not blockers, blockers=blockers, reference=reference),
               mean_dataset_seconds=_mean(r.get("elapsed_seconds") for r in records), deployable=False,
               clinical_release=False)
    if phase == "gate":
        completed = {w: [r for r in records if r["world"] == w and r["status"] == "completed"] for w in config["worlds"]}
        gates = {m: randomized.method_gate(m, completed, config) for m in config["order"]}
        first, second = config["order"]

        def status(m):
            return "inconclusive" if blockers else "passed" if gates[m]["passed"] else "failed"
        out["gates"] = gates
        out["verdict"] = {first: status(first),
                          second: status(second) if status(first) == "passed" else "not_tested"}
    return randomized._safe(out)


# Sizing and freezing ---------------------------------------------------------
def required_sizes(effects, sds):
    """Smallest counts giving the eight Part 2 tests a joint power of 0.90, at least 100 each."""
    z = NormalDist()
    z_alpha = z.inv_cdf(1 - BASE["alpha"])
    ratio = {w: SD_INFLATION*sds[w]/effects[w] for w in effects}
    for k in range(int(1000*JOINT_POWER), 1000):
        sizes = {w: max(FLOOR, math.ceil(((z_alpha + z.inv_cdf(k/1000))*v)**2)) for w, v in ratio.items()}
        joint = math.prod(z.cdf(math.sqrt(n)/ratio[w] - z_alpha) if ratio[w] else 1. for w, n in sizes.items())
        if joint >= JOINT_POWER:
            return sizes, joint
    raise StudyStopped("No per-test power reaches the joint target")


def plan(development, reference):
    """Method order and gate sizes, or `StudyStopped`.

    Expected gains: the completed randomized study. Spread, order and the check
    for no gain: development, in the moderate scenario.
    """
    for label, summary in (("development", development), ("randomized study", reference)):
        if not summary["integrity"]["passed"] or summary["attempted"] != summary["expected"]:
            raise StudyStopped(f"The {label} is incomplete or failed its integrity checks")
    groups = development["groups"][MAIN]
    average = {m: statistics.mean(groups[w]["policy_values"][m] for w in WORLDS) for m in METHODS}
    order = sorted(METHODS, key=lambda m: (-average[m], METHODS.index(m)))
    first = order[0]
    no_gain = [w for w in GO_WORLDS if groups[w]["difference_from_cv_single"][first]["mean"] <= 0]
    if no_gain:
        raise StudyStopped(f"{first} shows no development gain in: {', '.join(no_gain)}")
    expected = {w: reference["groups"][w]["difference_from_cv_single"][first]["mean"] for w in WORLDS}
    effects = {w: GO_FRACTION*expected[w] if w in GO_WORLDS else BASE["margin"] + min(0., expected[w])
               for w in GO_WORLDS + NO_HARM_WORLDS}
    if min(effects.values()) <= 0:
        raise StudyStopped(f"{first} has no expected gain to plan on in: "
                           + ", ".join(w for w, e in effects.items() if e <= 0))
    sizes, joint = required_sizes(effects, {w: groups[w]["difference_from_cv_single"][first]["sd"] for w in effects})
    if sum(sizes.values()) > TOTAL_CAP:
        raise StudyStopped(f"The gate needs {sum(sizes.values())} datasets, more than the cap of {TOTAL_CAP}")
    return dict(order=order, development_average=average, effects=effects, joint_power=joint,
                replicates={w: sizes[w] for w in WORLDS}, total=sum(sizes.values()))


def identity():
    return dict(version=VERSION, source_sha256=source_identity()["sha256"],
                protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest())


def freeze(development_dir, inputs_root=ROOT, manifest=MANIFEST):
    """Write the manifest once. Refuses if the code changed after development ran."""
    manifest = Path(manifest)
    if manifest.exists():
        raise FileExistsError("The study is already frozen")
    development_dir, reference_path = Path(development_dir), Path(inputs_root) / REFERENCE
    development = json.loads((development_dir / "summary.json").read_text())
    reference = json.loads(reference_path.read_text())
    if development["phase"] != "development" or digest(development["config"]) != digest(configuration("development")):
        raise ValueError("Freezing needs the prespecified development run")
    if reference["version"] != randomized.VERSION or digest(reference["config"]) != digest(randomized.STUDY):
        raise ValueError("Expected gains must come from the completed randomized study")
    if json.loads((development_dir / "protocol.json").read_text())["source_sha256"] != identity()["source_sha256"]:
        raise ValueError("The source changed after development")
    planned = plan(development, reference)
    frozen = dict(identity(), plan=planned, launch_requires="explicit go-ahead; --launch from a worktree at the frozen commit",
                  config_sha256={"gate": digest(configuration("gate", planned["replicates"], planned["order"])),
                                 "stress": digest(configuration("stress"))},
                  inputs={"development": hashlib.sha256((development_dir / "summary.json").read_bytes()).hexdigest(),
                          "randomized_study": hashlib.sha256(reference_path.read_bytes()).hexdigest()})
    atomic_json(manifest, frozen)
    return frozen


def launch_configuration(phase, manifest=MANIFEST, launch=False):
    """The frozen configuration, refused unless everything matches and --launch is given."""
    manifest = Path(manifest)
    if not manifest.exists():
        raise PermissionError("The study is not frozen: no manifest exists")
    frozen = json.loads(manifest.read_text())
    config = configuration("gate", frozen["plan"]["replicates"], frozen["plan"]["order"]) if phase == "gate" \
        else configuration(phase)
    if {k: frozen.get(k) for k in identity()} != identity() or digest(config) != frozen["config_sha256"][phase]:
        raise ValueError("Source, protocol or configuration differs from the manifest; "
                         "run from a worktree at the frozen commit")
    if not launch:
        raise PermissionError("The study is frozen, not launched; pass --launch after an explicit go-ahead")
    return config


def run(output, phase, config=None, jobs=1, resume=False, launch=False, manifest=MANIFEST):
    output = Path(output)
    if phase in LAUNCHED:
        if config is not None:
            raise ValueError("The frozen configuration cannot be overridden")
        config = launch_configuration(phase, manifest, launch)
    config = config or configuration(phase)
    if output.exists() and not resume:
        raise FileExistsError(f"{output} exists; completed studies are immutable")
    header = dict(identity(), phase=phase, config=config, deployable=False)
    directory = output / "records"
    if resume:
        if json.loads((output / "protocol.json").read_text()) != header:
            raise ValueError("Source, configuration or protocol changed; start a new output directory")
    else:
        directory.mkdir(parents=True)
        atomic_json(output / "protocol.json", header)
        atomic_json(output / "environment.json", environment())
    todo = [(a, directory / f"{a[1]}_{a[2]}_{a[3]:04d}.json") for a in tasks(phase, config)]
    todo = [(a, path) for a, path in todo if not path.exists()]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (a, path), record in zip(todo, pool.map(_task, [a for a, _ in todo])):
            atomic_json(path, record)
            status = "completed" if record["status"] == "completed" else "failed " + record["error"]
            print(f"{a[1]} {a[2]} {a[3]}: {status} ({record.get('elapsed_seconds', 0):.0f}s)", flush=True)
    summary = summarize(load(output), config, phase)
    atomic_json(output / "summary.json", summary)
    return summary


def load(output):
    return [json.loads(p.read_text()) for p in sorted((Path(output) / "records").glob("*.json"))]


# Predictions -----------------------------------------------------------------
def report(gate_records, stress_records):
    """C1-C4 on the paired datasets, evaluated mechanically. A dataset missing anywhere is left out everywhere."""
    cells = {}
    for r in list(gate_records) + list(stress_records):
        if r["status"] == "completed" and r["replicate"] < PAIRED:
            cells.setdefault((r["world"], r["replicate"]), {})[r["scenario"]] = r
    paired = {w: [c for (world, _), c in sorted(cells.items()) if world == w and set(c) == set(SCENARIOS)
                  and set(c[MAIN]["ablation"]) == {"half", "true"}] for w in WORLDS}
    if not all(paired.values()):
        return dict(evaluable=False)

    def average(f):
        """Equal-weight mean over worlds, with its stratified standard error."""
        rows = [[f(c) for c in paired[w]] for w in WORLDS]
        test = randomized.stratified_p(rows)
        return dict(mean=statistics.mean(statistics.mean(v) for v in rows), se=test["se"])

    def lost(scenario, kind, name):
        return average(lambda c: c[MAIN][kind][name] - c[scenario][kind][name])

    def tail(scenario, method):
        return average(lambda c: float(c[scenario]["policy_values"][method]
                                       - c[scenario]["policy_values"][COMPARATOR] < -.02))
    learners = [n for n in lib.NAMES if all(n in c[s]["learner_values"] for w in WORLDS for c in paired[w] for s in SCENARIOS)]
    cost = {s: dict({n: lost(s, "policy_values", n) for n in METHODS + (COMPARATOR,)},
                    **{n: lost(s, "learner_values", n) for n in learners}) for s in STRESS}
    ablation = {mode: {m: average(lambda c, m=m, mode=mode: c[MAIN]["policy_values"][m] - c[MAIN]["ablation"][mode]["policies"][m])
                       for m in METHODS + (COMPARATOR,)} for mode in ("half", "true")}
    overlap = average(lambda c: c["poor_overlap"]["policy_values"][LOSS] - c["poor_overlap"]["policy_values"][STACK])
    tails = {s: {m: tail(s, m) for m in METHODS} for s in SCENARIOS}
    return dict(evaluable=True, datasets={w: len(v) for w, v in paired.items()},
                value_lost_against_moderate=cost, estimated_minus=ablation,
                loss_stack_minus_stack_under_poor_overlap=overlap, loss_tail=tails,
                predictions=dict(C1_adjustment_helps_stack=ablation["half"][STACK]["mean"] > 0,
                                 C2_loss_stack_better_under_poor_overlap=overlap["mean"] > 0,
                                 C3_poor_overlap_enlarges_the_stack_tail=(
                                     tails["poor_overlap"][STACK]["mean"] > tails["randomized"][STACK]["mean"]),
                                 C4_hidden_confounder_costs_everyone=all(v["mean"] > 0 for v in cost["hidden"].values())))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir")
    parser.add_argument("--phase", choices=PHASES, default="fixture")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--launch", action="store_true", help="start a frozen phase; needs an explicit go-ahead")
    parser.add_argument("--freeze", metavar="DEVELOPMENT_DIR", help="size the gate and write the manifest, then exit")
    parser.add_argument("--report", nargs=2, metavar=("GATE_DIR", "STRESS_DIR"), help="evaluate C1-C4, then exit")
    parser.add_argument("--inputs-root", default=str(ROOT), help="repository holding the randomized study's artifacts")
    args = parser.parse_args(argv)
    if args.freeze:
        print(json.dumps(freeze(args.freeze, args.inputs_root), indent=2))
        return
    if args.report:
        print(json.dumps(report(*(load(d) for d in args.report)), indent=2))
        return
    if not args.output_dir or args.jobs < 1:
        parser.error("--output-dir and a positive --jobs are required")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    summary = run(args.output_dir, args.phase, None, args.jobs, args.resume, args.launch)
    print(json.dumps({k: summary.get(k) for k in ("verdict", "integrity", "attempted", "failed", "mean_dataset_seconds")},
                     indent=2))


if __name__ == "__main__":
    main()
