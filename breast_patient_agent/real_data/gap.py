"""Why the world's g-formula and the doubly robust estimate disagree (protocol Section 13).

The msk1 worlds' truth is a g-formula over a piecewise-exponential hazard model;
the agent's diagnostics use cross-fitted AIPW on jackknife pseudo-values. On the
real cohort they differ by 0.011 (primary features) and 0.021 (with the tempo
proxies). This module decomposes the gap with eight estimators of the same
quantity, on the real cohort and on cohorts drawn from the worlds themselves,
where the truth is known and the hazard model is correctly specified:

- if AIPW-pv is biased where the world is true, the machinery (pseudo-values,
  clipping, the linear outcome model) is the cause;
- if it is not, the real-data gap means the hazard model does not fit the data
  where the weights look, and the world-form variants say which part of the
  model matters.

What it cannot do. Simulated censoring depends on the arm only, so covariate-
dependent censoring is examined descriptively on the real cohort, not tested.

    PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.gap \\
        --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json \\
        --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/gap-v1
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import pathlib
import shutil
import statistics
import time

from patient_agents.learners import moments, ridge_solve
from real_data import agent as ag
from real_data import sensitivity as sn
from real_data import study as st
from real_data import survival as sv
from real_data import world as wd
from real_data import world_v3 as v3

SEED = 20261224
ESTIMATORS = ("G-haz", "G-haz-cf", "A-haz", "G-pv", "IPW-pv", "AIPW-pv", "AIPW-pv-strat", "IPW-KM")
MAINS = (0.01, wd.MAIN_PENALTY, 10.0)
INTERACTIONS = (1e6, 128.0)
WORLD_INTERACTION = 1e6  # both worlds' cross-validated choice


def primary_columns(r):
    return ag.features("full", r, tempo=False)


SETS = {  # adjustment set -> (the agent's columns, the world's columns, the world's version label)
    "primary": (primary_columns, None, wd.VERSION),
    "tempo": (v3.v3_columns, v3.v3_columns, v3.VERSION),
}


def crossfit(rows, y, columns, penalty=ag.NUISANCE_PENALTY, clip=ag.CLIP):
    """Per patient (m0, m1, e): the AIPW nuisances of `agent.aipw_contrast`, same folds and penalties."""
    parts = [None] * len(rows)
    for f in range(ag.FOLDS):
        train = [i for i, r in enumerate(rows) if ag.fold_of(r["key"]) != f]
        held = [i for i, r in enumerate(rows) if ag.fold_of(r["key"]) == f]
        if not train or not held:
            continue
        x = [columns(rows[i]) for i in train]
        gram, rhs = moments([ag.design(xi, rows[i]["a"]) for xi, i in zip(x, train)], [y[i] for i in train])
        beta = ridge_solve(gram, rhs, penalty)
        ps = ag.fit_logistic(x, [rows[i]["a"] for i in train], penalty)
        for i in held:
            xi = columns(rows[i])
            m0 = sum(b * v for b, v in zip(beta, ag.design(xi, 0)))
            m1 = sum(b * v for b, v in zip(beta, ag.design(xi, 1)))
            e = min(max(1.0 / (1.0 + math.exp(-sum(b * v for b, v in zip(ps, xi)))), clip), 1.0 - clip)
            parts[i] = (m0, m1, e)
    return parts


def aipw_score(a, y, m0, m1, e):
    return m1 - m0 + a * (y - m1) / e - (1 - a) * (y - m0) / (1 - e)


def hajek(rows, y, e):
    t = [(1.0 / ei, yi) for r, yi, ei in zip(rows, y, e) if r["a"] == 1]
    c = [(1.0 / (1.0 - ei), yi) for r, yi, ei in zip(rows, y, e) if r["a"] == 0]
    return sum(w * v for w, v in t) / sum(w for w, _ in t) - sum(w * v for w, v in c) / sum(w for w, _ in c)


def weighted_km(times, events, weights):
    """Kaplan-Meier with case weights, as [(t, S(t))]; the unweighted estimator when every weight is 1."""
    order = sorted(range(len(times)), key=lambda i: times[i])
    at_risk = sum(weights)
    survival, steps, i = 1.0, [], 0
    while i < len(order):
        t = times[order[i]]
        deaths = removed = 0.0
        while i < len(order) and times[order[i]] == t:
            deaths += weights[order[i]] * events[order[i]]
            removed += weights[order[i]]
            i += 1
        if deaths:
            survival *= 1.0 - deaths / at_risk
            steps.append((t, survival))
        at_risk -= removed
    return steps


def ipw_km(rows, e):
    rmst = {}
    for a in (0, 1):
        idx = [i for i, r in enumerate(rows) if r["a"] == a]
        w = [1.0 / e[i] if a else 1.0 / (1.0 - e[i]) for i in idx]
        km = weighted_km([rows[i]["time"] for i in idx], [rows[i]["event"] for i in idx], w)
        rmst[a] = sv.rmst(km, ag.TAU) / ag.TAU
    return rmst[1] - rmst[0]


def hazard_crossfit(rows, world_columns, version, interaction=WORLD_INTERACTION, main=wd.MAIN_PENALTY):
    """Per patient (m0, m1) from a hazard-model world fitted without the patient's fold."""
    parts = [None] * len(rows)
    for f in range(ag.FOLDS):
        train = [r for r in rows if ag.fold_of(r["key"]) != f]
        world, _ = wd.fit_world(train, interaction=interaction, columns=world_columns, version=version, main=main)
        for i, r in enumerate(rows):
            if ag.fold_of(r["key"]) == f:
                parts[i] = (world.truth(r, 0), world.truth(r, 1))
    return parts


def g_formula(world, rows):
    return sum(world.truth(r, 1) - world.truth(r, 0) for r in rows) / len(rows)


def estimates(rows, set_name):
    """All eight estimators for one cohort and one adjustment set; AIPW-pv also with its SE."""
    columns, world_columns, version = SETS[set_name]
    y = st.outcome(rows)
    strat = st.outcome(rows, stratified=True)
    parts = crossfit(rows, y, columns)
    e = [p[2] for p in parts]
    a = [r["a"] for r in rows]
    scores = [aipw_score(ai, yi, m0, m1, ei) for ai, yi, (m0, m1, ei) in zip(a, y, parts)]
    strat_parts = crossfit(rows, strat, columns)
    strat_scores = [aipw_score(ai, yi, m0, m1, ei) for ai, yi, (m0, m1, ei) in zip(a, strat, strat_parts)]
    world, _ = wd.fit_world(rows, interaction=WORLD_INTERACTION, columns=world_columns, version=version)
    haz = hazard_crossfit(rows, world_columns, version)
    haz_scores = [aipw_score(ai, yi, m0, m1, ei) for ai, yi, (m0, m1), ei in zip(a, y, haz, e)]
    out = {
        "G-haz": g_formula(world, rows),
        "G-haz-cf": statistics.mean(m1 - m0 for m0, m1 in haz),
        "A-haz": statistics.mean(haz_scores),
        "G-pv": statistics.mean(m1 - m0 for m0, m1, _ in parts),
        "IPW-pv": hajek(rows, y, e),
        "AIPW-pv": statistics.mean(scores),
        "AIPW-pv-strat": statistics.mean(strat_scores),
        "IPW-KM": ipw_km(rows, e),
    }
    se = {"AIPW-pv": ag.mean_se(scores)[1], "A-haz": ag.mean_se(haz_scores)[1]}
    return out, se


def censoring_table(world, rows):
    """Share censored before 24 months by arm and by tertile of the predicted RMST24 under the received arm."""
    pred = sorted(world.truth(r, r["a"]) for r in rows)
    cuts = (pred[len(pred) // 3], pred[2 * len(pred) // 3])
    out = {}
    for a, arm in enumerate(ag.ARMS):
        for k, label in enumerate(("worst third", "middle third", "best third")):
            cell = [r for r in rows if r["a"] == a
                    and (world.truth(r, a) < cuts[0] if k == 0 else
                         cuts[0] <= world.truth(r, a) < cuts[1] if k == 1 else world.truth(r, a) >= cuts[1])]
            censored = sum(1 for r in cell if not r["event"] and r["time"] < ag.TAU)
            out["{}, {}".format(arm, label)] = dict(
                n=st.small(len(cell)),
                censored_before_24=(round(censored / len(cell), 3) if censored >= 11 and len(cell) - censored >= 11
                                    else "suppressed"))
        arm_rows = [r for r in rows if r["a"] == a]
        out[arm + ", all"] = round(sum(1 for r in arm_rows if not r["event"] and r["time"] < ag.TAU)
                                   / len(arm_rows), 3)
    return out


_WORLDS = {}


def _init(worlds):
    global _WORLDS
    _WORLDS = worlds


def _simulate(job):
    set_name, index, n = job
    world = _WORLDS[set_name]
    rows = world.draw(n, SEED + 1000 * index)
    return set_name, estimates(rows, set_name)[0]


def _r(d, k=5):
    return {key: round(v, k) for key, v in d.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", required=True)
    parser.add_argument("--raw", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--replicates", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out)
    if "artifacts" not in out.resolve().parts:
        raise SystemExit("refusing to write outside the git-ignored artifacts/ folder")
    if out.exists():
        raise SystemExit("output folder exists; completed result roots are immutable")
    out.mkdir(parents=True)
    shutil.copytree(pathlib.Path(__file__).resolve().parent, out / "source",
                    ignore=shutil.ignore_patterns("__pycache__"))
    rows = json.loads(pathlib.Path(args.cohort).read_text())
    augmented = v3.augment(rows, sn.proxies(pathlib.Path(args.raw), rows))
    t0 = time.time()
    report = dict(protocol="docs/BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md Section 13", cohort=len(rows))

    def save():
        report["seconds"] = round(time.time() - t0, 1)
        (out / "report.json").write_text(json.dumps(report, indent=2))

    report["real"] = {}
    worlds = {}
    for set_name in SETS:
        _, world_columns, version = SETS[set_name]
        est, se = estimates(augmented, set_name)
        variants = {}
        for interaction in INTERACTIONS:
            for main_penalty in MAINS:
                w, _ = wd.fit_world(augmented, interaction=interaction, columns=world_columns, version=version,
                                    main=main_penalty)
                variants["interaction {:g}, main {:g}".format(interaction, main_penalty)] = round(
                    g_formula(w, augmented), 5)
        worlds[set_name], _ = wd.fit_world(augmented, interaction=WORLD_INTERACTION, columns=world_columns,
                                           version=version)
        report["real"][set_name] = dict(estimates=_r(est), se=_r(se), gap=round(est["G-haz"] - est["AIPW-pv"], 5),
                                        world_form=variants)
        save()
    report["censoring"] = censoring_table(worlds["tempo"], augmented)
    report["truth"] = {s: round(g_formula(w, w.rows), 5) for s, w in worlds.items()}
    save()

    jobs = [(s, i, len(rows)) for s in SETS for i in range(args.replicates)]
    with ProcessPoolExecutor(args.jobs, initializer=_init, initargs=(worlds,)) as pool:
        results = list(pool.map(_simulate, jobs))
    report["simulated"] = {}
    for s in SETS:
        truth = report["truth"][s]
        runs = [r for name, r in results if name == s]
        table = {}
        for name in ESTIMATORS:
            values = [r[name] for r in runs]
            bias = statistics.mean(values) - truth
            mc = statistics.stdev(values) / math.sqrt(len(values))
            table[name] = dict(mean=round(statistics.mean(values), 5), bias=round(bias, 5), mc_se=round(mc, 5),
                               sd=round(statistics.stdev(values), 5),
                               biased_here=abs(bias) > 2 * mc and abs(bias) > 0.005)
        report["simulated"][s] = dict(truth=truth, replicates=len(runs), estimators=table)
    save()
    print(json.dumps(report["real"], indent=2))


if __name__ == "__main__":
    main()
