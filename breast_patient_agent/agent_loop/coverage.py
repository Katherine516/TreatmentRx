"""Are the agent's contrast intervals honest, and what does the choice of interval do to patients?

For each cohort the agent is fitted once; copies of it then differ only in how
Layer 2 builds the contrast interval (`--intervals`; the default is Section 7a's
three):
    sandwich      the HC0 sandwich, pseudo-outcomes treated as fixed (the default);
                  Layer 3's robust-separation check widens it 1.25x
    sandwich_hc3  the HC3 sandwich on every ridge stage; same point estimates,
                  same 1.25x widening
    bootstrap     TreatmentRx's m-out-of-n bootstrap over whole trajectories,
                  read by Layer 3 as already honest (no widening)
    bootstrap_ordinary  the same procedure with m = n
    envelope      the union of the widened sandwich and the ordinary bootstrap,
                  read as conservative: separation needs both

Coverage is measured at fresh decision points drawn under usual care, against two
targets:
    Q*          the exact contrast if care continues optimally: what Q-learning
                estimates, so a miss here mixes bias with width
    limit       the same learners, with the same weights, fitted on 20,000 patients:
                the estimator's own large-sample value, so a miss here is width alone
Then the assisted system with each interval is valued exactly, per patient class,
and its history tree is walked once more to ask, where the agent RECOMMENDs:
does the interval Layer 3 acts on cover the limit, is the recommendation
materially wrong against Q*, and if so did the limit have the right sign (an
interval failure) or the wrong one (the learners' bias)?

    PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.coverage --sizes 300 500 1000 4000 --replicates 20 --jobs 8
    # Section 7b: fresh seed, four intervals
    ... -m agent_loop.coverage --seed 20261115 --intervals sandwich sandwich_hc3 bootstrap_ordinary envelope ...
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
from agent_loop.treatmentrx_agent import INTERVALS as agent_intervals, TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from patient_agents import sequential as seq
from treatmentrx.estimation.inference import (DEFAULT_ALPHA, SANDWICH_INFLATION, normal_critical_value,
                                              simultaneous_alpha)

SEED = 20261114
LIMIT_N = 20000
PROBE_N = 300
REPLICATES = 100
ACCEPTANCE = .9
INTERVALS = ("sandwich", "bootstrap", "bootstrap_ordinary")  # Section 7a
GUARDED = ("sandwich", "sandwich_hc3")  # Layer 3 widens these 1.25x


def methods(intervals):
    """Coverage is reported for each interval as Layer 2 builds it and, for a sandwich, as Layer 3 widens it."""
    out = []
    for name in intervals:
        out += [name, name + "_inflated"] if name in GUARDED else [name]
    return tuple(out)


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


def agents_for(fit, trajectories, intervals, replicates):
    """One fit, one agent per interval: the bootstraps and the HC3 sandwich are added to the same fit, so
    every agent shares its point estimates and weights."""
    seed = TreatmentRxResearchAgent().seed
    if "bootstrap" in intervals:
        basis, distribution = learners.bootstrap(fit, trajectories, replicates, seed)
        fit = replace(fit, basis=basis, bootstrap=distribution)
    if "bootstrap_ordinary" in intervals or "envelope" in intervals:
        basis, distribution = learners.bootstrap(fit, trajectories, replicates, seed, ordinary=True)
        fit = replace(fit, basis=basis, bootstrap_ordinary=distribution)
    fits = {name: fit for name in intervals}
    if "sandwich_hc3" in intervals:
        fits["sandwich_hc3"] = learners.with_sandwich(fit, trajectories, "hc3")
    agents = {}
    for name in intervals:
        agents[name] = TreatmentRxResearchAgent(interval=name, replicates=replicates)
        agents[name].fit, agents[name].round = fits[name], 0
    return fit, agents


def where_it_speaks(world, agent, assisted, q, limit):
    """Exact, at every RECOMMEND under the assisted system, weighted by how often the system reaches it.

    Returns the RECOMMEND mass per patient; the share of it where the interval
    Layer 3 acts on (a sandwich widened 1.25x) covers the limit; the share that is
    materially wrong against Q*; and the share of those where the limit had the
    right sign, so the interval, not the learners' bias, failed.
    """
    policy = exact.SystemPolicy(agent, assisted)
    alpha = simultaneous_alpha(len(seq.ACTIONS), DEFAULT_ALPHA)
    widen = SANDWICH_INFLATION if agent.interval in GUARDED else 1.0
    totals = {"mass": 0.0, "covers": 0.0, "wrong": 0.0, "interval_failure": 0.0}
    for key, classes in seq.groups(world).items():
        def walk(states, actions, likelihood, weight):
            if len(actions) == seq.DECISIONS:
                return
            inf = seq.info(key, states, actions)
            obs = exact.observation(inf)
            rec = agent.recommend(obs)
            if rec["status"] == "recommend" and len(rules.feasible(obs)[0]) > 1:
                mass = weight * sum(likelihood)
                sign = 1.0 if rec["action"] == learners.TREATED else -1.0
                difference, _, low, high, _, _ = agent.interval_for(obs, alpha)
                low, high = difference - widen * (difference - low), difference + widen * (high - difference)
                target = limit.difference(obs)
                values = q[_key(obs)]
                gap = sign * (values[learners.TREATED] - values["standard"])
                totals["mass"] += mass
                totals["covers"] += mass * (low <= target <= high)
                if gap <= -exact.MATERIAL:
                    totals["wrong"] += mass
                    totals["interval_failure"] += mass * (sign * target <= 0)
            for act, p in seq._actions(policy, inf):
                for s2, l2 in seq._step(world.name, classes, likelihood, states[-1], act).items():
                    walk(states + (s2,), actions + (act,), l2, weight * p)

        for s0, likelihood in seq._starts(classes).items():
            walk((s0,), (), likelihood, 1.0)
    return totals


def replicate(world_name, n, index, seed=SEED, replicates=REPLICATES, intervals=INTERVALS):
    world = seq.World(world_name)
    usual = clinicians.UsualCare()
    assisted = clinicians.AssistedCare(usual, ACCEPTANCE)
    # Only the point fit is needed here; agents_for adds each interval, so the default's bootstrap would be wasted.
    base = TreatmentRxResearchAgent(interval="sandwich")
    learn_from(base, "h", usual_run(world, "coverage-{}-{}".format(n, index), seed, n))
    base.refit()
    fit, agents = agents_for(base.fit, base.store.trajectories, intervals, replicates)
    q, limit = truth(world_name), learners.Combination(limit_library(world_name, seed), fit.combination.weights)

    z = normal_critical_value(.05)
    measured = methods(intervals)
    points = {m: {"covers_q": 0, "covers_limit": 0, "width": 0.0} for m in measured}
    by_stage = {m: {k: [0, 0] for k in range(seq.DECISIONS)} for m in measured}
    count = 0
    probe = usual_run(world, "coverage-probe-{}-{}".format(n, index), seed, PROBE_N)
    for observations in probe.observations.values():
        for o in observations:
            if len(rules.feasible(o)[0]) < 2:
                continue
            values = q[_key(o)]
            targets = {"q": values["intensified"] - values["standard"], "limit": limit.difference(o)}
            intervals_at = {}
            for name, agent in agents.items():
                difference, se, low, high, _, _ = agent.interval_for(o, .05)
                intervals_at[name] = (low, high)
                if name in GUARDED:
                    intervals_at[name + "_inflated"] = (difference - SANDWICH_INFLATION * z * se,
                                                        difference + SANDWICH_INFLATION * z * se)
            count += 1
            for m, (low, high) in intervals_at.items():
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
    for name in intervals:
        agent = agents[name]
        classes = exact.class_values(world, exact.SystemPolicy(agent, assisted))
        mass, precision = exact.status_mass(world, agent)
        effect = exact.individual_effects(classes, usual_classes)
        systems[name] = {"minus_usual": exact.total(classes) - exact.total(usual_classes),
                         "share_harmed_material": effect["share_harmed_material"],
                         "share_helped_material": effect["share_helped_material"],
                         "recommend_per_patient": mass["recommend"], "recommend_precision": precision,
                         "speaks": where_it_speaks(world, agent, assisted, q, limit)}
    record = {"n": n, "replicate": index, "points": count, "weights": dict(fit.combination.weights),
              "coverage": coverage, "systems": systems}
    if fit.bootstrap is not None:
        record.update(resample_size=fit.bootstrap.m, non_regularity=fit.bootstrap.non_regularity,
                      bootstrap_failures=len(fit.bootstrap.failures))
    if fit.bootstrap_ordinary is not None:
        record["ordinary_failures"] = len(fit.bootstrap_ordinary.failures)
    return record


def _pooled(rows, field):
    mass = sum(r["mass"] for r in rows)
    return sum(r[field] for r in rows) / mass if mass else None


def summarize(results, intervals=INTERVALS):
    out = {}
    measured = methods(intervals)
    for n in sorted({r["n"] for r in results}):
        rs = [r for r in results if r["n"] == n]
        out[n] = {"replicates": len(rs),
                  "resample_size": _summary([r["resample_size"] for r in rs if "resample_size" in r]),
                  "coverage": {m: {t: _summary([r["coverage"][m][t] for r in rs]) for t in ("q", "limit", "width")}
                               for m in measured},
                  "limit_by_stage": {m: {k: _summary([r["coverage"][m]["limit_by_stage"][k] for r in rs
                                                      if k in r["coverage"][m]["limit_by_stage"]])
                                         for k in range(seq.DECISIONS)} for m in measured},
                  "systems": {s: {"minus_usual": _summary([r["systems"][s]["minus_usual"] for r in rs]),
                                  "below_usual": sum(r["systems"][s]["minus_usual"] < 0 for r in rs),
                                  "share_harmed_material": _summary([r["systems"][s]["share_harmed_material"] for r in rs]),
                                  "share_helped_material": _summary([r["systems"][s]["share_helped_material"] for r in rs]),
                                  "recommend_per_patient": _summary([r["systems"][s]["recommend_per_patient"] for r in rs]),
                                  "recommend_precision": _summary([r["systems"][s]["recommend_precision"] for r in rs
                                                                   if r["systems"][s]["recommend_precision"] is not None]),
                                  "speaks": _speaks([r["systems"][s]["speaks"] for r in rs if "speaks" in r["systems"][s]])}
                              for s in intervals}}
    return out


def _speaks(rows):
    """Pooled over cohorts: coverage where the agent RECOMMENDs, the materially wrong share, and the
    share of those that are interval failures."""
    if not rows:
        return None
    wrong = sum(r["wrong"] for r in rows)
    return {"recommend_per_patient": sum(r["mass"] for r in rows) / len(rows), "covers_limit": _pooled(rows, "covers"),
            "materially_wrong": _pooled(rows, "wrong"),
            "interval_failure_share": sum(r["interval_failure"] for r in rows) / wrong if wrong else None}


def _task(args):
    return replicate(*args)


def run(world_name="S1", sizes=(1000,), replicates=20, jobs=1, seed=SEED, boot_replicates=REPLICATES,
        intervals=INTERVALS):
    tasks = [(world_name, n, i, seed, boot_replicates, tuple(intervals)) for n in sizes for i in range(replicates)]
    if jobs > 1:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(_task, tasks))
    else:
        results = [_task(t) for t in tasks]
    return {"world": world_name, "seed": seed, "limit_n": LIMIT_N, "probe_n": PROBE_N, "intervals": list(intervals),
            "bootstrap_replicates": boot_replicates, "results": results, "summary": summarize(results, intervals)}


def render(out):
    def f(s, pct=False):
        if s is None:
            return "n/a"
        return ("{:.1%} ({:.1%} to {:.1%})" if pct else "{:+.4f} ({:+.4f} to {:+.4f})").format(s["mean"], s["min"], s["max"])
    lines = ["Interval coverage and its consequences, world {} (fictional); {} bootstrap draws; limit fit on {} patients".format(
        out["world"], out["bootstrap_replicates"], out["limit_n"])]
    measured = methods(out.get("intervals", INTERVALS))
    for n, s in out["summary"].items():
        resample = s["resample_size"]
        lines += ["", "N = {}, {} cohorts{}".format(n, s["replicates"], "; m-out-of-n resample size {:.0f}".format(
                      resample["mean"]) if resample else ""),
                  "  {:<22} {:>26} {:>26} {:>10}".format("interval", "covers Q* (range)", "covers limit (range)", "width")]
        for m in measured:
            c = s["coverage"][m]
            lines.append("  {:<22} {:>26} {:>26} {:>10.4f}".format(m, f(c["q"], True), f(c["limit"], True), c["width"]["mean"]))
        for m in measured:
            lines.append("  {:<22} covers limit by stage: {}".format(m, ", ".join(
                "{} {:.1%}".format(k, v["mean"]) for k, v in s["limit_by_stage"][m].items() if v)))
        for name, v in s["systems"].items():
            lines.append("  system with {:<10} minus usual care {}; below usual {}/{}; harmed by >= .01 {}; "
                         "RECOMMENDs/patient {:.2f}; best action {}".format(
                             name, f(v["minus_usual"]), v["below_usual"], s["replicates"],
                             f(v["share_harmed_material"], True), v["recommend_per_patient"]["mean"],
                             f(v["recommend_precision"], True)))
            speaks = v.get("speaks")
            if speaks and speaks["covers_limit"] is not None:
                lines.append("      where it RECOMMENDs: covers limit {:.1%}; materially wrong {:.2%}; of which "
                             "interval failure {}".format(
                                 speaks["covers_limit"], speaks["materially_wrong"],
                                 "n/a" if speaks["interval_failure_share"] is None
                                 else "{:.0%}".format(speaks["interval_failure_share"])))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", default="S1", choices=seq.WORLDS)
    parser.add_argument("--sizes", type=int, nargs="+", default=[1000])
    parser.add_argument("--replicates", type=int, default=20)
    parser.add_argument("--bootstrap", type=int, default=REPLICATES, help="bootstrap draws per fit")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--intervals", nargs="+", default=list(INTERVALS), choices=agent_intervals)
    parser.add_argument("--json")
    args = parser.parse_args(argv)
    out = run(args.world, tuple(args.sizes), args.replicates, args.jobs, args.seed, args.bootstrap, tuple(args.intervals))
    print(render(out))
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
