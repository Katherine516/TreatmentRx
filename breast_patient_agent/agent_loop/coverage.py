"""Are the agent's contrast intervals honest, and what does the choice of interval do to patients?

For each cohort the agent is fitted once; three copies of it then differ only in
how Layer 2 builds the contrast interval:
    sandwich    the HC0 sandwich, pseudo-outcomes treated as fixed (the default);
                Layer 3's robust-separation check widens it 1.25x
    bootstrap   TreatmentRx's m-out-of-n bootstrap over whole trajectories,
                read by Layer 3 as already honest (no widening)
    bootstrap_ordinary  the same procedure with m = n

Coverage is measured at fresh decision points drawn under usual care, against two
targets:
    Q*          the exact contrast if care continues optimally: what Q-learning
                estimates, so a miss here mixes bias with width
    limit       the same learners, with the same weights, fitted on 20,000 patients:
                the estimator's own large-sample value, so a miss here is width alone
Then the assisted system with each interval is valued exactly, per patient class.

    PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.coverage --sizes 300 500 1000 4000 --replicates 20 --jobs 8
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path

from agent_loop import clinicians, exact, learners, protocol, rules
from agent_loop.environment import Cohort
from agent_loop.replication import _summary, usual_care_classes
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from patient_agents import sequential as seq
from treatmentrx.estimation.inference import SANDWICH_INFLATION, normal_critical_value

SEED = 20261114
LIMIT_N = 20000
PROBE_N = 300
REPLICATES = 100
ACCEPTANCE = .9
METHODS = ("sandwich", "sandwich_inflated", "bootstrap", "bootstrap_ordinary")
SYSTEMS = ("sandwich", "bootstrap", "bootstrap_ordinary")


def usual_run(world, label, seed, n):
    cohort = Cohort(world, label, seed, n)
    return run_cohort(cohort, {p.patient_id: "usual" for p in cohort.patients}, clinicians.UsualCare())


@lru_cache(maxsize=None)
def truth(world_name):
    return exact.optimal_q(seq.World(world_name))


@lru_cache(maxsize=None)
def limit_library(world_name, seed):
    """The learner library on 20,000 usual-care patients: each learner's large-sample limit."""
    agent = TreatmentRxResearchAgent()
    learn_from(agent, "limit", usual_run(seq.World(world_name), "limit", seed, LIMIT_N))
    trajectories = sorted(agent.store.trajectories, key=lambda t: t.key)
    columns = learners.persona_columns(trajectories)
    return {name: learners.fit_learner(name, trajectories, columns, covariance=False) for name in learners.LEARNERS}


def _key(observation):
    states = tuple((protocol.DISEASE.index(h["disease"]), h["function"]) for h in observation["history"])
    return tuple(observation["persona"].items()), states, tuple(o["action"] for o in observation["orders"])


def replicate(world_name, n, index, seed=SEED, replicates=REPLICATES):
    world = seq.World(world_name)
    usual = clinicians.UsualCare()
    assisted = clinicians.AssistedCare(usual, ACCEPTANCE)
    boot = TreatmentRxResearchAgent(interval="bootstrap", replicates=replicates)
    learn_from(boot, "h", usual_run(world, "coverage-{}-{}".format(n, index), seed, n))
    boot.refit()
    _, ordinary = learners.bootstrap(boot.fit, boot.store.trajectories, replicates, boot.seed, ordinary=True)
    boot.fit = replace(boot.fit, bootstrap_ordinary=ordinary)
    agents = {"bootstrap": boot}
    for name in ("sandwich", "bootstrap_ordinary"):
        agents[name] = TreatmentRxResearchAgent(interval=name)
        agents[name].fit, agents[name].round = boot.fit, boot.round
    fit = boot.fit
    q, limit = truth(world_name), learners.Combination(limit_library(world_name, seed), fit.combination.weights)

    z = normal_critical_value(.05)
    points = {m: {"covers_q": 0, "covers_limit": 0, "width": 0.0} for m in METHODS}
    by_stage = {m: {k: [0, 0] for k in range(seq.DECISIONS)} for m in METHODS}
    count = 0
    probe = usual_run(world, "coverage-probe-{}-{}".format(n, index), seed, PROBE_N)
    for observations in probe.observations.values():
        for o in observations:
            if len(rules.feasible(o)[0]) < 2:
                continue
            values = q[_key(o)]
            targets = {"q": values["intensified"] - values["standard"], "limit": limit.difference(o)}
            estimate, se = fit.combination.contrast(o)
            loading = fit.basis.loading(o)
            intervals = {"sandwich": (estimate - z * se, estimate + z * se),
                         "sandwich_inflated": (estimate - SANDWICH_INFLATION * z * se,
                                               estimate + SANDWICH_INFLATION * z * se),
                         "bootstrap": fit.bootstrap.interval(loading, .05),
                         "bootstrap_ordinary": fit.bootstrap_ordinary.interval(loading, .05)}
            count += 1
            for m, (low, high) in intervals.items():
                points[m]["covers_q"] += low <= targets["q"] <= high
                hit = low <= targets["limit"] <= high
                points[m]["covers_limit"] += hit
                points[m]["width"] += high - low
                by_stage[m][o["decision"]][0] += hit
                by_stage[m][o["decision"]][1] += 1
    coverage = {m: {"q": v["covers_q"] / count, "limit": v["covers_limit"] / count, "width": v["width"] / count,
                    "limit_by_stage": {k: h / t for k, (h, t) in by_stage[m].items() if t}}
                for m, v in points.items()}

    usual_classes = usual_care_classes(world_name)
    systems = {}
    for name in SYSTEMS:
        agent = agents[name]
        classes = exact.class_values(world, exact.SystemPolicy(agent, assisted))
        mass, precision = exact.status_mass(world, agent)
        effect = exact.individual_effects(classes, usual_classes)
        systems[name] = {"minus_usual": exact.total(classes) - exact.total(usual_classes),
                         "share_harmed_material": effect["share_harmed_material"],
                         "share_helped_material": effect["share_helped_material"],
                         "recommend_per_patient": mass["recommend"], "recommend_precision": precision}
    return {"n": n, "replicate": index, "points": count, "weights": dict(fit.combination.weights),
            "resample_size": fit.bootstrap.m, "non_regularity": fit.bootstrap.non_regularity,
            "bootstrap_failures": len(fit.bootstrap.failures), "coverage": coverage, "systems": systems}


def summarize(results):
    out = {}
    for n in sorted({r["n"] for r in results}):
        rs = [r for r in results if r["n"] == n]
        out[n] = {"replicates": len(rs), "resample_size": _summary([r["resample_size"] for r in rs]),
                  "coverage": {m: {t: _summary([r["coverage"][m][t] for r in rs]) for t in ("q", "limit", "width")}
                               for m in METHODS},
                  "limit_by_stage": {m: {k: _summary([r["coverage"][m]["limit_by_stage"][k] for r in rs
                                                      if k in r["coverage"][m]["limit_by_stage"]])
                                         for k in range(seq.DECISIONS)} for m in METHODS},
                  "systems": {s: {"minus_usual": _summary([r["systems"][s]["minus_usual"] for r in rs]),
                                  "below_usual": sum(r["systems"][s]["minus_usual"] < 0 for r in rs),
                                  "share_harmed_material": _summary([r["systems"][s]["share_harmed_material"] for r in rs]),
                                  "share_helped_material": _summary([r["systems"][s]["share_helped_material"] for r in rs]),
                                  "recommend_per_patient": _summary([r["systems"][s]["recommend_per_patient"] for r in rs]),
                                  "recommend_precision": _summary([r["systems"][s]["recommend_precision"] for r in rs
                                                                   if r["systems"][s]["recommend_precision"] is not None])}
                              for s in SYSTEMS}}
    return out


def _task(args):
    return replicate(*args)


def run(world_name="S1", sizes=(1000,), replicates=20, jobs=1, seed=SEED, boot_replicates=REPLICATES):
    tasks = [(world_name, n, i, seed, boot_replicates) for n in sizes for i in range(replicates)]
    if jobs > 1:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(_task, tasks))
    else:
        results = [_task(t) for t in tasks]
    return {"world": world_name, "seed": seed, "limit_n": LIMIT_N, "probe_n": PROBE_N,
            "bootstrap_replicates": boot_replicates, "results": results, "summary": summarize(results)}


def render(out):
    def f(s, pct=False):
        if s is None:
            return "n/a"
        return ("{:.1%} ({:.1%} to {:.1%})" if pct else "{:+.4f} ({:+.4f} to {:+.4f})").format(s["mean"], s["min"], s["max"])
    lines = ["Interval coverage and its consequences, world {} (fictional); {} bootstrap draws; limit fit on {} patients".format(
        out["world"], out["bootstrap_replicates"], out["limit_n"])]
    for n, s in out["summary"].items():
        lines += ["", "N = {}, {} cohorts; m-out-of-n resample size {:.0f}".format(n, s["replicates"], s["resample_size"]["mean"]),
                  "  {:<18} {:>26} {:>26} {:>10}".format("interval", "covers Q* (range)", "covers limit (range)", "width")]
        for m in METHODS:
            c = s["coverage"][m]
            lines.append("  {:<18} {:>26} {:>26} {:>10.4f}".format(m, f(c["q"], True), f(c["limit"], True), c["width"]["mean"]))
        for m in METHODS:
            lines.append("  {:<18} covers limit by stage: {}".format(m, ", ".join(
                "{} {:.1%}".format(k, v["mean"]) for k, v in s["limit_by_stage"][m].items() if v)))
        for name, v in s["systems"].items():
            lines.append("  system with {:<10} minus usual care {}; below usual {}/{}; harmed by >= .01 {}; "
                         "RECOMMENDs/patient {:.2f}; best action {}".format(
                             name, f(v["minus_usual"]), v["below_usual"], s["replicates"],
                             f(v["share_harmed_material"], True), v["recommend_per_patient"]["mean"],
                             f(v["recommend_precision"], True)))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", default="S1", choices=seq.WORLDS)
    parser.add_argument("--sizes", type=int, nargs="+", default=[1000])
    parser.add_argument("--replicates", type=int, default=20)
    parser.add_argument("--bootstrap", type=int, default=REPLICATES, help="bootstrap draws per fit")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--json")
    args = parser.parse_args(argv)
    out = run(args.world, tuple(args.sizes), args.replicates, args.jobs, args.seed, args.bootstrap)
    print(render(out))
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
