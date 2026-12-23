"""Can combining learners beat the best one? The headroom screen.

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_HEADROOM_PROTOCOL_20261021.md`. Each dataset fits eleven learners
on observed data alone. Then, and only here, simulator truth picks the best weight
vector of each combination family on selection particles, and that choice is
scored against the best single learner on separate assessment particles, so
selection optimism stays out of the estimate. Positive headroom says what a
family can represent. It is not a deployable rule: weights learned from data
may not reach it, and that is the next study's question.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import hashlib
import json
import os
from pathlib import Path
import statistics
import time
import traceback

from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.feedback.terminal_study import atomic_json, digest, environment, estimate, source_identity
from treatmentrx.simulation.terminal_revision import WORLDS, Oracle, exact_value, generate, target_for

VERSION = "terminal-headroom-v1"
PHASES = ("fixture", "screen")
ROLES = ("train", "fit", "weights", "selection", "assessment")
SCREEN = dict(worlds=list(WORLDS), replicates=20, n=1000, selection_n=8000, assessment_n=8000,
              draws=lib.DIRICHLET_DRAWS, passes=2, margin=.01, broad_worlds=3)
FAMILIES = ("vote_7", "vote_11", "stack_7", "stack_11", "stage_stack_11")
GLOBAL_FAMILIES = FAMILIES[:4]
ORIGINAL_WORLDS = WORLDS[:6]
# "Above half the margin" is the protocol's per-dataset count threshold, 0.005.
PROTOCOL = Path(__file__).resolve().parents[3] / "docs" / "TERMINAL_HEADROOM_PROTOCOL_20261021.md"
CHUNK = 64


def seed(phase, world, replicate, role):
    if phase not in PHASES or world not in WORLDS or role not in ROLES or type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid headroom-screen seed namespace")
    key = f"{VERSION}/{phase}/{world}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def tree_data(tree, models, names):
    """Every learner's contrast and choice at every node, computed once per tree."""
    np = backend()
    contrasts, proposals = [], []
    for t in range(4):
        values = [models[name].values(tree[t], t) for name in names]
        contrasts.append(np.column_stack([v[:, 1] - v[:, 0] for v in values]))
        proposals.append(np.column_stack([v.argmax(axis=1) for v in values]))
    return dict(contrasts=contrasts, proposals=proposals, n=len(tree[0]),
                endpoints=np.asarray([h.biomarker for h in tree[4]]))


def outcomes(data, stage_weights, rule, columns):
    """B24 per (particle, candidate); candidate c uses stage_weights[t][c] at stage t."""
    np = backend()
    n, count = data["n"], stage_weights[0].shape[0]
    source = data["contrasts"] if rule == "stack" else data["proposals"]
    combine = lib.stacked_actions if rule == "stack" else lib.voted_actions
    out = np.empty((n, count))
    for start in range(0, count, CHUNK):
        stop = min(start + CHUNK, count)
        paths = np.zeros((n, stop - start), dtype=np.int64)
        for t in range(4):
            decisions = combine(source[t][:, columns], stage_weights[t][start:stop])
            nodes = np.arange(n)[:, None]*2**t + paths
            paths = 2*paths + decisions[nodes, np.arange(stop - start)[None, :]]
        out[:, start:stop] = data["endpoints"][np.arange(n)[:, None]*16 + paths]
    return out


def _best(values):
    # Lowest index wins exact ties, and the bank lists single learners first.
    return int(values.mean(axis=0).argmax())


def _concentration(w):
    np = backend()
    w = np.asarray(w)
    positive = w[w > 0]
    return dict(active=int((w > .05).sum()), entropy=float(-(positive*np.log(positive)).sum()))


def _named(w, names):
    return {name: float(v) for name, v in zip(names, w)}


def diversity(data, columns):
    """Mean pairwise stage-0 action disagreement and contrast correlation."""
    np = backend()
    p, c = data["proposals"][0][:, columns], data["contrasts"][0][:, columns]
    pairs = list(combinations(range(len(columns)), 2))
    correlations = [float(np.corrcoef(c[:, i], c[:, j])[0, 1]) for i, j in pairs
                    if c[:, i].std() > 0 and c[:, j].std() > 0]
    return dict(action_disagreement=statistics.mean(float((p[:, i] != p[:, j]).mean()) for i, j in pairs) if pairs else None,
                contrast_correlation=statistics.mean(correlations) if correlations else None,
                pairs=len(pairs), correlation_pairs=len(correlations))


def run_dataset(phase, world, replicate, config):
    np = backend()
    start = time.monotonic()
    seeds = {role: seed(phase, world, replicate, role) for role in ROLES}
    timings = {}

    def lap(label):
        timings[label] = time.monotonic() - start - sum(timings.values())

    target = target_for(world)
    cohort = generate(config["n"], seeds["train"], target)
    models, learner_failures = lib.fit_library(cohort, target, seeds["fit"] % 2**31)
    names = [name for name in lib.NAMES if name in models]
    if not names:
        raise ValueError("Every learner failed to fit")
    lap("fit")
    # Simulator truth enters from here on; no learner is refitted after this line.
    selection = particle_tree(target, config["selection_n"], seeds["selection"])
    assessment = particle_tree(target, config["assessment_n"], seeds["assessment"])
    sel, ass = tree_data(selection, models, names), tree_data(assessment, models, names)
    lap("predictions")
    libraries = {"7": [i for i, name in enumerate(names) if name in lib.ORIGINAL], "11": list(range(len(names)))}
    singles, families = {}, {}
    for size, columns in libraries.items():
        if not columns:
            continue
        bank = lib.weight_bank(len(columns), seeds["weights"] + len(columns), config["draws"])
        vertices = bank[:len(columns)]
        chosen = _best(outcomes(sel, [vertices]*4, "stack", columns))
        value = outcomes(ass, [vertices[chosen:chosen + 1]]*4, "stack", columns)[:, 0]
        singles[size] = dict(learner=names[columns[chosen]], assessment=value, columns=columns, bank=bank)
        for rule in ("vote", "stack"):
            selected = outcomes(sel, [bank]*4, rule, columns)
            c = _best(selected)
            stage_weights = [bank[c:c + 1]]*4
            families[f"{rule}_{size}"] = dict(rule=rule, size=size, stage_weights=stage_weights,
                                              selection_value=float(selected[:, c].mean()), index=c)
    if "11" in singles:
        bank, columns = singles["11"]["bank"], singles["11"]["columns"]
        current = [families["stack_11"]["stage_weights"][0][0]]*4
        for _ in range(config["passes"]):
            for s in (3, 2, 1, 0):
                candidates = [bank if t == s else np.tile(current[t], (len(bank), 1)) for t in range(4)]
                values = outcomes(sel, candidates, "stack", columns)
                c = _best(values)
                current[s] = bank[c]
                selection_value = float(values[:, c].mean())
        families["stage_stack_11"] = dict(rule="stack", size="11", stage_weights=[w[None] for w in current],
                                          selection_value=selection_value, index=None)
    lap("selection")
    optimal = exact_value(target)
    records = {}
    for family, spec in families.items():
        single = singles[spec["size"]]
        value = outcomes(ass, spec["stage_weights"], spec["rule"], single["columns"])[:, 0]
        headroom = estimate((value - single["assessment"]).tolist())
        denominator = optimal - float(single["assessment"].mean())
        member_names = [names[i] for i in single["columns"]]
        records[family] = dict(
            rule=spec["rule"], library=member_names, assessment_value=float(value.mean()),
            selection_value=spec["selection_value"], headroom=headroom,
            gap_closed=headroom["mean"]/denominator if denominator > .005 else None,
            weights=[_named(w[0], member_names) for w in spec["stage_weights"]],
            concentration=[_concentration(w[0]) for w in spec["stage_weights"]])
    oracle = tree_outcomes(assessment, Oracle(target))
    oracle_estimate = estimate(oracle.tolist())
    direct = {name: bool(np.allclose(tree_outcomes(assessment, models[name]),
                                     outcomes(ass, [np.eye(len(names))[i:i + 1]]*4, "stack", list(range(len(names))))[:, 0],
                                     atol=1e-12, rtol=0)) for i, name in enumerate(names)}
    reference_ok = abs(oracle_estimate["mean"] - optimal) <= 3*oracle_estimate["mcse"] + 1e-12
    lap("assessment_and_checks")
    library_effect = (estimate((singles["11"]["assessment"] - singles["7"]["assessment"]).tolist())
                      if "7" in singles and "11" in singles else None)
    return dict(
        world=world, replicate=replicate, phase=phase, config_sha256=digest(config), status="completed",
        seeds=seeds, learner_failures=learner_failures, learners=names,
        best_single={size: dict(learner=s["learner"], assessment_value=float(s["assessment"].mean()))
                     for size, s in singles.items()},
        families=records, library_effect=library_effect, exact_optimal_value=optimal,
        diversity={size: diversity(ass, columns) for size, columns in libraries.items() if columns},
        numerical=dict(oracle_tree_value=oracle_estimate, reference_check=reference_ok,
                       direct_equals_vectorized=direct, passed=reference_ok and all(direct.values())),
        timings=timings, elapsed_seconds=time.monotonic() - start,
        deployable=False, clinical_release=False)


def _task(args):
    phase, world, replicate, config = args
    try:
        return run_dataset(phase, world, replicate, config)
    except Exception as error:  # Failures stay in the denominator.
        return dict(world=world, replicate=replicate, phase=phase, config_sha256=digest(config), status="failed",
                    error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(), clinical_release=False)


def go(headroom, margin):
    """The protocol's GO condition for one family in one world."""
    return (headroom["n"] > 1 and headroom["mcse"] is not None and headroom["mean"] >= margin
            and headroom["mean"] - 2*headroom["mcse"] > 0)


def summarize(records, config):
    expected = {(w, r) for w in config["worlds"] for r in range(config["replicates"])}
    keys = [(r["world"], r["replicate"]) for r in records]
    if len(keys) != len(set(keys)) or not set(keys) <= expected or any(r["config_sha256"] != digest(config) for r in records):
        raise ValueError("Duplicate, foreign or configuration-mismatched record")
    margin, groups = config["margin"], {}
    for world in config["worlds"]:
        rows = [r for r in records if r["world"] == world]
        ok = [r for r in rows if r["status"] == "completed"]
        group = dict(attempted=len(rows), completed=len(ok),
                     failures=[r["error"] for r in rows if r["status"] != "completed"])
        group["families"] = {}
        for family in FAMILIES:
            values = [r["families"][family]["headroom"]["mean"] for r in ok if family in r["families"]]
            closed = [r["families"][family]["gap_closed"] for r in ok
                      if family in r["families"] and r["families"][family]["gap_closed"] is not None]
            headroom = estimate(values)
            group["families"][family] = dict(headroom=headroom, go=go(headroom, margin), gap_closed=estimate(closed),
                                             datasets_above_half_margin=sum(v > margin/2 for v in values))
        group["stack_minus_vote_7"] = estimate([r["families"]["stack_7"]["assessment_value"] -
                                                r["families"]["vote_7"]["assessment_value"]
                                                for r in ok if {"stack_7", "vote_7"} <= set(r["families"])])
        group["library_effect"] = estimate([r["library_effect"]["mean"] for r in ok if r["library_effect"]])
        group["diversity"] = {size: {field: estimate([r["diversity"][size][field] for r in ok
                                                      if size in r["diversity"] and r["diversity"][size][field] is not None])
                                     for field in ("action_disagreement", "contrast_correlation")}
                              for size in ("7", "11")}
        group["best_single"] = {size: {name: sum(r["best_single"].get(size, {}).get("learner") == name for r in ok)
                                       for name in lib.NAMES} for size in ("7", "11")}
        group["learner_failures"] = {name: sum(name in r["learner_failures"] for r in ok) for name in lib.NAMES}
        group["numerical_pass"] = bool(ok) and all(r["numerical"]["passed"] for r in ok)
        groups[world] = group
    verdicts = {}
    for family in FAMILIES:
        worlds = [w for w, g in groups.items() if g["families"][family]["go"]]
        verdicts[family] = dict(go_worlds=worlds, verdict="broad_go" if len(worlds) >= config["broad_worlds"]
                                else "go" if worlds else "no_go",
                                minimum_go_headroom=min((groups[w]["families"][family]["headroom"]["mean"] for w in worlds),
                                                        default=None))
    qualifying = [f for f in GLOBAL_FAMILIES if verdicts[f]["go_worlds"]]
    complete = len(keys) == len(expected) and all(r["status"] == "completed" for r in records)
    elapsed = [r["elapsed_seconds"] for r in records if r["status"] == "completed"]
    return dict(version=VERSION, config=config, groups=groups, verdicts=verdicts,
                next_study_family=max(qualifying, key=lambda f: verdicts[f]["minimum_go_headroom"]) if qualifying else None,
                predictions=predictions(groups, margin), attempted=len(keys), expected=len(expected),
                failed=sum(r["status"] != "completed" for r in records), complete=complete,
                numerical_pass=complete and all(g["numerical_pass"] for g in groups.values()),
                runtime=dict(mean_dataset_seconds=statistics.mean(elapsed) if elapsed else None,
                             max_dataset_seconds=max(elapsed) if elapsed else None),
                deployable_weights=False, clinical_release=False)


def predictions(groups, margin):
    """The protocol's predictions, evaluated mechanically. None means not evaluable."""
    if set(groups) != set(WORLDS) or not all(g["completed"] for g in groups.values()):
        return {name: None for name in ("P1_vote_7_reproduces_no_headroom", "P2_stack_beats_vote_in_four_worlds",
                                        "P3_more_disagreement_with_eleven", "P4_stage_stack_go_in_stage_specialists",
                                        "P5_stack_11_go_somewhere", "P6_no_headroom_where_one_learner_is_right")}

    def mean(world, family):
        return groups[world]["families"][family]["headroom"]["mean"]
    disagreement = [(g["diversity"]["11"]["action_disagreement"]["mean"], g["diversity"]["7"]["action_disagreement"]["mean"])
                    for g in groups.values()]
    return {
        "P1_vote_7_reproduces_no_headroom": all(mean(w, "vote_7") < margin/2 for w in ORIGINAL_WORLDS),
        "P2_stack_beats_vote_in_four_worlds": sum(g["stack_minus_vote_7"]["mean"] > 0 for g in groups.values()) >= 4,
        "P3_more_disagreement_with_eleven": (all(a is not None and b is not None and a > b for a, b in disagreement)),
        "P4_stage_stack_go_in_stage_specialists": groups["stage_specialists"]["families"]["stage_stack_11"]["go"],
        "P5_stack_11_go_somewhere": any(g["families"]["stack_11"]["go"] for g in groups.values()),
        "P6_no_headroom_where_one_learner_is_right": all(mean(w, f) < margin/2 for w in ("shared", "nonlinear")
                                                          for f in FAMILIES),
    }


def tasks(phase, config):
    return [(phase, world, r, config) for world in config["worlds"] for r in range(config["replicates"])]


def run(output, phase, config, jobs=1, resume=False):
    output = Path(output)
    protocol = dict(version=VERSION, phase=phase, config=config, source=source_identity()["sha256"],
                    protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                    families=list(FAMILIES), learners=list(lib.NAMES), deployable=False)
    if output.exists() and not resume:
        raise FileExistsError(f"{output} exists; completed studies are immutable")
    records_dir = output / "records"
    if resume:
        if json.loads((output / "protocol.json").read_text()) != protocol:
            raise ValueError("Source, configuration or protocol changed; start a new output directory")
    else:
        records_dir.mkdir(parents=True)
        atomic_json(output / "protocol.json", protocol)
        atomic_json(output / "environment.json", environment())
    todo = [(args, records_dir / f"{args[1]}_{args[2]}.json") for args in tasks(phase, config)]
    todo = [(args, path) for args, path in todo if not path.exists()]
    started = time.monotonic()
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (args, path), record in zip(todo, pool.map(_task, [a for a, _ in todo])):
            atomic_json(path, record)
            status = record["status"] if record["status"] == "completed" else "failed " + record["error"]
            print(f"{args[1]} {args[2]}: {status} ({record.get('elapsed_seconds', 0):.0f}s)", flush=True)
    records = [json.loads(p.read_text()) for p in sorted(records_dir.glob("*.json"))]
    summary = summarize(records, config)
    summary["runtime"].update(jobs=jobs, wall_seconds=time.monotonic() - started)
    atomic_json(output / "summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--phase", choices=PHASES, default="screen")
    parser.add_argument("--replicates", type=int, help="fixture runs only; the screen's count is fixed")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    if args.phase == "screen" and args.replicates not in (None, SCREEN["replicates"]):
        parser.error("The screen's configuration is fixed by the protocol")
    if args.jobs < 1 or (args.replicates is not None and args.replicates < 1):
        parser.error("Positive jobs and replicates required")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    config = dict(SCREEN, replicates=args.replicates or SCREEN["replicates"])
    summary = run(args.output_dir, args.phase, config, args.jobs, args.resume)
    print(json.dumps(dict(verdicts=summary["verdicts"], predictions=summary["predictions"],
                          runtime=summary["runtime"]), indent=2))


if __name__ == "__main__":
    main()
