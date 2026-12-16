"""Why does the non-randomized gate need 4,762 datasets?

Opt-in research only; exploratory; reads the completed development phase of
`terminal_confounding` and changes nothing in it. The protocol's sizing uses the
spread of (LS-11 minus the CV-chosen learner). That comparator is chosen by a
score that multiplies four estimated treatment probabilities per patient, so one
badly estimated patient can decide the winner. This module refits each
development dataset's folds and re-scores the eleven learners four ways:

    recorded         estimated probabilities, clipped at .05 (must reproduce the record)
    clip_10          the same, clipped at .10
    self_normalized  estimated, each visit's path weights divided by their mean
    true             the simulator's own probabilities (unavailable in practice)

`self_normalized` (weighted doubly robust scoring) is the repair of interest
because it has nothing to tune. dr_forest's own training still uses the recorded
probabilities in every column, so only the choice between learners changes. The
true value of each learner comes from the stored record; nothing is re-evaluated.

These datasets motivated the repair, so they cannot confirm it. A repaired
study needs its own frozen protocol and fresh development data.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import statistics

from treatmentrx.estimation import terminal_confounding as tc
from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation import terminal_stack as stack
from treatmentrx.estimation.terminal_ensemble import _operator, backend
from treatmentrx.feedback import terminal_confounding as study
from treatmentrx.simulation.terminal_confounding import generate
from treatmentrx.simulation.terminal_revision import target_for

SOURCE = study.ROOT / "artifacts" / "terminal-confounding-dev-v1"
SCORINGS = ("recorded", "clip_10", "self_normalized", "true")


def components(train, heldout, target, train_actions, heldout_actions):
    """`tc.score_actions` before any probability enters.

    Returns the model value at the first visit, the four residual terms and the
    four match indicators; a score is value + sum of path weight x residual.
    """
    np = backend()
    n, m, c = len(train), len(heldout), heldout_actions[0].shape[1]
    pseudo = np.repeat(np.asarray([p.endpoint for p in train])[:, None], c, axis=1)
    later = np.repeat(np.asarray([p.endpoint for p in heldout])[:, None], c, axis=1)
    residual, match = np.empty((4, m, c)), np.empty((4, m, c))
    for t in reversed(range(4)):
        ht, hv = [p.histories[t] for p in train], [p.histories[t] for p in heldout]
        at, av = [p.actions[t] for p in train], np.asarray([p.actions[t] for p in heldout])
        beta = _operator(tc._nuisance_design(ht, target, at), 1.) @ pseudo
        qt = np.stack([tc._nuisance_design(ht, target, [a]*n) @ beta for a in (0, 1)], axis=2)
        qv = np.stack([tc._nuisance_design(hv, target, [a]*m) @ beta for a in (0, 1)], axis=2)
        pseudo = np.take_along_axis(qt, train_actions[t][:, :, None], axis=2)[:, :, 0]
        actual = np.take_along_axis(qv, np.broadcast_to(av[:, None, None], (m, c, 1)), axis=2)[:, :, 0]
        residual[t] = later - actual
        match[t] = heldout_actions[t] == av[:, None]
        later = np.take_along_axis(qv, heldout_actions[t][:, :, None], axis=2)[:, :, 0]
    return later, residual, match


def score(value, residual, match, received, normalized=False):
    """Mean score per learner; `received` is each patient's probability of the treatment given."""
    np = backend()
    weight = np.cumprod(match / received.T[:, :, None], axis=0)
    if normalized:
        total = weight.mean(axis=1, keepdims=True)
        weight = np.divide(weight, total, out=np.zeros_like(weight), where=total > 0)
    return value.mean(axis=0) + (weight*residual).sum(axis=0).mean(axis=0), float(weight.max())


def diagnose(record):
    np = backend()
    world, replicate = record["world"], record["replicate"]
    config = study.configuration("development")
    seeds = {role: study.seed("development", world, replicate, role) for role in study.ROLES}
    target = target_for(world)
    draw = generate(config["n"], seeds["train"], target, study.MAIN)
    shared = tc.fit_folds(draw.records, target, seeds["fit"] % 2**31, seeds["folds"], config["repeats"], config["folds"])
    n, names = len(draw.records), list(lib.NAMES)
    truth = np.asarray(draw.probability)
    treated = np.asarray([p.actions for p in draw.records]) == 1
    bank = [dict(family="single", rule="stack", columns=list(range(len(names))), weights=np.eye(len(names)))]
    value = np.empty((shared.repeats, n, len(names)))
    residual, match = np.empty((shared.repeats, 4, n, len(names))), np.empty((shared.repeats, 4, n, len(names)))
    estimated, wide = np.empty((shared.repeats, n, 4)), np.empty((shared.repeats, n, 4))
    for (r, f, held), (train, heldout, models, failed) in zip(shared.splits, shared.fits):
        if failed:
            raise ValueError(f"Learner failure in a dataset recorded as clean: {failed}")
        models = dict(models)
        models[tc.DR] = tc.fit_dr(train, target, shared.fit_seed + 1000*(r*shared.folds + f + 1) + 300, tc.estimated)
        assignment = tc.estimated(train, target)
        estimated[r, held] = tc.probabilities(assignment, heldout)
        wide[r, held] = np.clip(estimated[r, held], .10, .90)
        value[r, held], residual[r][:, held], match[r][:, held] = components(
            train, heldout, target, stack.candidate_actions(models, names, train, bank),
            stack.candidate_actions(models, names, heldout, bank))
    out = {}
    for label in SCORINGS:
        means, largest = [], 0.
        for r in range(shared.repeats):
            p = {"clip_10": wide[r], "true": truth}.get(label, estimated[r])
            s, w = score(value[r], residual[r], match[r], np.where(treated, p, 1 - p), label == "self_normalized")
            means.append(s)
            largest = max(largest, w)
        means = np.mean(means, axis=0)
        chosen = names[int(means.argmax())]
        out[label] = dict(learner=chosen, value=record["learner_values"][chosen], cv_score=float(means.max()),
                          largest_weight=largest)
    return dict(world=world, replicate=replicate, scorings=out,
                loss_stack=record["policy_values"][study.LOSS], best=max(record["learner_values"].values()),
                recorded_learner=record["selected"]["single"]["learner"],
                recorded_score=record["selected"]["single"]["cv_score"])


def planned_total(rows, label, reference):
    """The protocol's own sizing rule with this comparator's spread."""
    expected = {w: reference["groups"][w]["difference_from_cv_single"][study.LOSS]["mean"] for w in study.WORLDS}
    effects = {w: study.GO_FRACTION*expected[w] if w in study.GO_WORLDS
               else study.BASE["margin"] + min(0., expected[w]) for w in study.WORLDS}
    sds = {w: statistics.stdev(r["loss_stack"] - r["scorings"][label]["value"] for r in rows if r["world"] == w)
           for w in study.WORLDS}
    counts, _ = study.required_sizes(effects, sds)
    return dict(total=sum(counts.values()), counts=counts, sds=sds)


def summarize(rows, reference):
    mismatch = [(r["world"], r["replicate"]) for r in rows
                if r["scorings"]["recorded"]["learner"] != r["recorded_learner"]
                or abs(r["scorings"]["recorded"]["cv_score"] - r["recorded_score"]) > 1e-9]
    out = dict(datasets=len(rows), recorded_mismatches=mismatch, scorings={})
    for label in SCORINGS:
        loss = [r["best"] - r["scorings"][label]["value"] for r in rows]
        gain = {w: statistics.mean(r["loss_stack"] - r["scorings"][label]["value"] for r in rows if r["world"] == w)
                for w in study.WORLDS}
        out["scorings"][label] = dict(
            mean_loss_to_best=statistics.mean(loss), worst_loss=max(loss), losses_over_0_2=sum(v > .2 for v in loss),
            largest_weight=max(r["scorings"][label]["largest_weight"] for r in rows),
            ls11_gain=gain, ls11_mean_gain=statistics.mean(gain.values()), **planned_total(rows, label, reference))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=study.ROOT / "docs/results/terminal_confounding_diagnosis.json")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args(argv)
    records = [json.loads(p.read_text()) for p in sorted((SOURCE / "records").glob("*.json"))][:args.limit]
    with ProcessPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(diagnose, records))
    reference = json.loads((study.ROOT / study.REFERENCE).read_text())
    result = dict(exploratory=True, rows=rows) if args.limit else \
        dict(exploratory=True, summary=summarize(rows, reference), rows=rows)
    args.output.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    for label, v in result.get("summary", {}).get("scorings", {}).items():
        print(label, v["total"], round(v["mean_loss_to_best"], 4), v["losses_over_0_2"], round(v["largest_weight"]))


if __name__ == "__main__":
    main()
