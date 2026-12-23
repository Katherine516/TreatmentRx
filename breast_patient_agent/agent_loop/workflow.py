"""The workflow: phases P1-P5 on fresh cohorts of patient agents, and the command-line study.

    P1 retrospective  usual care treats cohort H; its records seed the agent's store
    P2 development    the agent fits; exact values of every learner, the
                      combination, usual care and the benchmarks; the gate
    P3 silent         usual care treats cohort S while the agent recommends unseen
    P4 trial          cohort T randomized 1:1 to assisted or usual care; every
                      patient also has a usual-care twin (same patient, same draws)
    P5 learning loop  assisted care treats each new cohort; the agent refits

Design: `docs/BREAST_PATIENT_AGENT_INTERACTION_ARCHITECTURE_20261114.md`.

    PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.workflow --world S1
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path

from agent_loop import clinicians, exact, protocol
from agent_loop.environment import Cohort, Oracle
from agent_loop.treatmentrx_agent import DEFAULT_INTERVAL, INTERVALS, TreatmentRxResearchAgent
from patient_agents import sequential as seq
from treatmentrx.domain import CareGoal

SEED = 20261114


@dataclass
class CohortRun:
    cohort: Cohort
    modes: dict
    observations: dict
    orders: dict
    recommendations: dict
    outcomes: dict


def run_cohort(cohort, modes, usual, agent=None, assisted=None):
    """Advance every patient to month 24. `modes[pid]` is 'usual', 'shadow' or 'assisted'.

    Recommendations are requested in one batch per visit for every patient whose
    mode involves the agent; in 'shadow' they are recorded and never shown.
    """
    pids = [p.patient_id for p in cohort.patients]
    observations = {pid: [] for pid in pids}
    orders = {pid: [] for pid in pids}
    recommendations = {pid: [] for pid in pids}
    while not cohort.done:
        batch = cohort.observations()
        asking = [o for o in batch if modes[o["patient"]] != "usual"]
        recs = dict(zip((o["patient"] for o in asking), agent.recommend_batch(asking))) if asking else {}
        out = {}
        for o in batch:
            pid, k = o["patient"], o["decision"]
            u_choice = cohort.uniform(pid, "assignment", k, "choice")
            if modes[pid] == "assisted":
                order = assisted.order(o, recs[pid], cohort.uniform(pid, "communication", k, "accept"), u_choice)
            else:
                order = usual.order(o, u_choice)
            out[pid] = order
            observations[pid].append(o)
            orders[pid].append(order)
            if pid in recs:
                protocol.check_recommendation(recs[pid])
                recommendations[pid].append(recs[pid])
        cohort.apply(out)
    outcomes = {m["patient"]: protocol.check_outcome(m) for m in cohort.outcomes()}
    return CohortRun(cohort, modes, observations, orders, recommendations, outcomes)


def learn_from(agent, label, run):
    agent.store.add_cohort(label, run.observations, run.orders, run.outcomes)


def mean_ci(values):
    n = len(values)
    m = sum(values) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1)) if n > 1 else 0.0
    return m, sd / math.sqrt(n) if n else 0.0


def statuses(run):
    counts = {s: 0 for s in protocol.STATUSES}
    for recs in run.recommendations.values():
        for r in recs:
            counts[r["status"]] += 1
    return counts


def exact_models(world, agent, names):
    fit = agent.fit
    values = {n: exact.value(world, exact.ModelPolicy(fit.library[n], n)) for n in names}
    values["combination"] = exact.value(world, exact.ModelPolicy(fit.combination))
    return values


def p2_development(world, agent, usual, assisted, bench):
    fit = agent.refit()
    models = exact_models(world, agent, agent.names)
    best_single = max(agent.names, key=lambda n: models[n])
    mass, precision = exact.status_mass(world, agent)
    system = exact.class_values(world, exact.SystemPolicy(agent, assisted))
    usual_classes = exact.class_values(world, exact.UsualCarePolicy(usual))
    return {
        "trajectories": fit.n_trajectories,
        "weights": dict(fit.combination.weights),
        "cv_value": {"combination": fit.cv_values[fit.combination.weights], **fit.single_learner_cv},
        "cv_se": {"combination": fit.cv_se[fit.combination.weights],
                  **{n: fit.cv_se[fit.single(n)] for n in fit.library}},
        "calibration_error": fit.calibration_error,
        "calibrated": agent.calibrated,
        "exact_value": models,
        "gate": {"combination_minus_best_single": models["combination"] - models[best_single],
                 "best_single": best_single},
        "exact_usual_care": exact.total(usual_classes),
        "exact_system": exact.total(system),
        "exact_system_effect_by_class": exact.individual_effects(system, usual_classes),
        "regret_vs_best_same_information": bench["best same-information"] - models["combination"],
        "status_per_patient_if_followed": mass,
        "recommend_matches_best_action": precision,
    }


def p3_silent(world, cohort, agent, usual, best):
    run = run_cohort(cohort, {p.patient_id: "shadow" for p in cohort.patients}, usual, agent)
    agree = followed = matches = 0
    for pid, recs in run.recommendations.items():
        for r, o, obs in zip(recs, run.orders[pid], run.observations[pid]):
            if r["status"] == "recommend":
                followed += 1
                agree += o["action"] == r["action"]
                inf = dict(persona=tuple(obs["persona"].items()), truth=None,
                           states=tuple(_state(h) for h in obs["history"]),
                           actions=tuple(x["action"] for x in obs["orders"]))
                matches += r["action"] == best.act(inf)
    return run, {
        "patients": len(cohort),
        "statuses": statuses(run),
        "recommendations": followed,
        "usual_care_agrees_with_recommendation": agree / followed if followed else None,
        "recommendation_is_best_same_information_action": matches / followed if followed else None,
    }


def _state(visit):
    return protocol.DISEASE.index(visit["disease"]), visit["function"]


def p4_trial(world, cohort, twin, agent, usual, assisted, exact_effect):
    modes = {p.patient_id: ("assisted" if cohort.uniform(p.patient_id, "assignment", 0, "trial-arm") < .5 else "usual")
             for p in cohort.patients}
    run = run_cohort(cohort, modes, usual, agent, assisted)
    twin_run = run_cohort(twin, {p.patient_id: "usual" for p in twin.patients}, usual)
    oracle, twin_oracle = Oracle(cohort), Oracle(twin)
    arm = {m: [run.outcomes[pid]["b24"] for pid in modes if modes[pid] == m] for m in ("assisted", "usual")}
    (ma, sa), (mu, su) = mean_ci(arm["assisted"]), mean_ci(arm["usual"])
    diff, se = ma - mu, math.sqrt(sa ** 2 + su ** 2)
    helped = harmed = 0
    assisted_ids = [pid for pid in modes if modes[pid] == "assisted"]
    for pid in assisted_ids:
        delta = oracle.true_b24(pid) - twin_oracle.true_b24(pid)
        helped += delta > 1e-12
        harmed += delta < -1e-12
    sources = {}
    for pid in assisted_ids:
        for o in run.orders[pid]:
            sources[o["source"]] = sources.get(o["source"], 0) + 1
    return run, twin_run, {
        "patients": {m: len(v) for m, v in arm.items()},
        "observed_difference": diff,
        "observed_95_interval": (diff - 1.96 * se, diff + 1.96 * se),
        "exact_system_effect": exact_effect,
        "assisted_patients_helped_vs_twin": helped / len(assisted_ids),
        "assisted_patients_harmed_vs_twin": harmed / len(assisted_ids),
        "assisted_order_sources": sources,
    }


def run(world_name="S1", seed=SEED, n_history=1000, n_shadow=2000, n_trial=2000, rounds=2, n_round=1000,
        acceptance=.9, equipoise="usual", care_goal=CareGoal.INDUCTION, transcript_dir=None, log=print,
        interval=DEFAULT_INTERVAL):
    world = seq.World(world_name)
    usual = clinicians.UsualCare()
    assisted = clinicians.AssistedCare(usual, acceptance, equipoise)
    agent = TreatmentRxResearchAgent(care_goal=care_goal, interval=interval)
    transcripts = {} if transcript_dir else None

    def cohort(label, n):
        if transcripts is not None:
            transcripts[label] = []
        return Cohort(world, label, seed, n)

    log("Benchmarks (exact) ...")
    best = seq.optimal_policy(world)
    bench = exact.benchmarks(world)
    out = {"world": world_name, "seed": seed, "acceptance": acceptance, "equipoise": equipoise,
           "care_goal": care_goal.value, "interval": interval, "benchmarks": bench}

    log("P1 retrospective: usual care, N = {} ...".format(n_history))
    h = cohort("history", n_history)
    p1 = run_cohort(h, {p.patient_id: "usual" for p in h.patients}, usual)
    _save(transcripts, "history", p1)
    learn_from(agent, "history", p1)
    out["P1"] = {"patients": n_history,
                 "mean_observed_b24": mean_ci([o["b24"] for o in p1.outcomes.values()])[0],
                 "exact_usual_care": exact.value(world, exact.UsualCarePolicy(usual))}

    log("P2 development: fit and exact valuation ...")
    out["P2"] = p2_development(world, agent, usual, assisted, bench)

    log("P3 silent deployment, N = {} ...".format(n_shadow))
    s = cohort("shadow", n_shadow)
    p3, out["P3"] = p3_silent(world, s, agent, usual, best)
    out["P3"]["exact_system_if_deployed"] = out["P2"]["exact_system"]
    _save(transcripts, "shadow", p3)

    log("P4 in-silico trial, N = {} ...".format(n_trial))
    t = cohort("trial", n_trial)
    twin = Cohort(world, "trial", seed, n_trial)
    p4, _, out["P4"] = p4_trial(world, t, twin, agent, usual, assisted,
                                out["P2"]["exact_system"] - out["P2"]["exact_usual_care"])
    _save(transcripts, "trial", p4)
    learn_from(agent, "shadow", p3)
    learn_from(agent, "trial", p4)

    out["P5"] = []
    for r in range(1, rounds + 1):
        log("P5 learning round {}: assisted care, N = {}, then refit ...".format(r, n_round))
        c = cohort("round{}".format(r), n_round)
        run_r = run_cohort(c, {p.patient_id: "assisted" for p in c.patients}, usual, agent, assisted)
        _save(transcripts, "round{}".format(r), run_r)
        learn_from(agent, "round{}".format(r), run_r)
        agent.refit()
        models = exact_models(world, agent, agent.names)
        best_single = max(agent.names, key=lambda n: models[n])
        out["P5"].append({
            "round": agent.round, "trajectories": agent.fit.n_trajectories,
            "weights": dict(agent.fit.combination.weights), "calibrated": agent.calibrated,
            "statuses_in_cohort": statuses(run_r), "exact_value": models,
            "gate": models["combination"] - models[best_single],
            "exact_system": exact.value(world, exact.SystemPolicy(agent, assisted)),
        })

    if transcript_dir:
        path = Path(transcript_dir)
        path.mkdir(parents=True, exist_ok=True)
        for label, lines in transcripts.items():
            (path / "{}.jsonl".format(label)).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def _save(transcripts, label, run):
    """A cohort's transcript, patient by patient in visit order: observation, recommendation if any, order; then outcome."""
    if transcripts is None:
        return
    lines = transcripts[label]
    for pid in run.observations:
        recs = iter(run.recommendations[pid])
        for o, order in zip(run.observations[pid], run.orders[pid]):
            lines.append(protocol.dumps(o))
            if run.modes[pid] != "usual":
                lines.append(protocol.dumps(next(recs)))
            lines.append(protocol.dumps(order))
        lines.append(protocol.dumps(run.outcomes[pid]))


def render(out):
    lines = ["Patient-agent loop, world {} (fictional), seed {}; acceptance {}, equipoise {}, care goal {}; interval {}".format(
        out["world"], out["seed"], out["acceptance"], out["equipoise"], out["care_goal"], out["interval"]), "",
        "Exact benchmarks (mean B24):"]
    lines += ["  {:<28} {:.4f}".format(k, v) for k, v in out["benchmarks"].items()]
    p1, p2, p3, p4 = out["P1"], out["P2"], out["P3"], out["P4"]
    lines += ["", "P1 retrospective: {} patients under usual care; mean observed B24 {:.4f}; exact usual care {:.4f}".format(
        p1["patients"], p1["mean_observed_b24"], p1["exact_usual_care"])]
    lines += ["", "P2 development (round 0, {} trajectories)".format(p2["trajectories"]),
              "  weights: " + ", ".join("{} {:g}".format(k, v) for k, v in p2["weights"].items()),
              "  calibration error {:.4f} ({})".format(p2["calibration_error"], "calibrated" if p2["calibrated"] else "NOT calibrated"),
              "  {:<14} {:>10} {:>8} {:>12}".format("model", "CV DR", "SE", "exact value")]
    for name, v in p2["exact_value"].items():
        lines.append("  {:<14} {:>10.4f} {:>8.4f} {:>12.4f}".format(name, p2["cv_value"][name], p2["cv_se"][name], v))
    lines += ["  gate (combination - best single, exact): {:+.4f} (best single: {})".format(
                  p2["gate"]["combination_minus_best_single"], p2["gate"]["best_single"]),
              "  regret vs best same-information: {:.4f}".format(p2["regret_vs_best_same_information"]),
              "  exact: usual care {:.4f}; assisted system {:.4f}".format(p2["exact_usual_care"], p2["exact_system"]),
              "  expected effect by patient class: harmed {} (by >= .01: {}), helped {} (by >= .01: {}); worst class {:+.4f}".format(
                  _pct(p2["exact_system_effect_by_class"]["share_harmed"]),
                  _pct(p2["exact_system_effect_by_class"]["share_harmed_material"]),
                  _pct(p2["exact_system_effect_by_class"]["share_helped"]),
                  _pct(p2["exact_system_effect_by_class"]["share_helped_material"]),
                  p2["exact_system_effect_by_class"]["worst_class"]["effect"]),
              "  statuses per patient if followed: " + ", ".join("{} {:.2f}".format(k, v) for k, v in p2["status_per_patient_if_followed"].items()),
              "  RECOMMENDs matching the best same-information action: {}".format(_pct(p2["recommend_matches_best_action"]))]
    lines += ["", "P3 silent deployment: {} patients".format(p3["patients"]),
              "  statuses: " + ", ".join("{} {}".format(k, v) for k, v in p3["statuses"].items()),
              "  usual care already agrees with {} of RECOMMENDs; {} of RECOMMENDs are the best same-information action".format(
                  _pct(p3["usual_care_agrees_with_recommendation"]), _pct(p3["recommendation_is_best_same_information_action"]))]
    lo, hi = p4["observed_95_interval"]
    lines += ["", "P4 in-silico trial: {} assisted, {} usual care".format(p4["patients"]["assisted"], p4["patients"]["usual"]),
              "  observed difference {:+.4f} (95% {:+.4f} to {:+.4f}); exact system effect {:+.4f}".format(
                  p4["observed_difference"], lo, hi, p4["exact_system_effect"]),
              "  realized outcomes vs usual-care twin (includes chance after divergence): helped {}, harmed {}".format(
                  _pct(p4["assisted_patients_helped_vs_twin"]), _pct(p4["assisted_patients_harmed_vs_twin"])),
              "  assisted orders by source: " + ", ".join("{} {}".format(k, v) for k, v in sorted(p4["assisted_order_sources"].items()))]
    for r in out["P5"]:
        lines += ["", "P5 round {}: {} trajectories; weights {}; {}".format(
            r["round"], r["trajectories"], ", ".join("{} {:g}".format(k, v) for k, v in r["weights"].items() if v),
            "calibrated" if r["calibrated"] else "NOT calibrated"),
            "  exact: combination {:.4f}; gate {:+.4f}; assisted system {:.4f}".format(
                r["exact_value"]["combination"], r["gate"], r["exact_system"]),
            "  statuses in cohort: " + ", ".join("{} {}".format(k, v) for k, v in r["statuses_in_cohort"].items())]
    return "\n".join(lines)


def _pct(x):
    return "n/a" if x is None else "{:.1f}%".format(100 * x)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", default="S1", choices=seq.WORLDS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--history", type=int, default=1000)
    parser.add_argument("--shadow", type=int, default=2000)
    parser.add_argument("--trial", type=int, default=2000)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--round-size", type=int, default=1000)
    parser.add_argument("--acceptance", type=float, default=.9)
    parser.add_argument("--equipoise", default="usual", choices=("usual", "randomize"))
    parser.add_argument("--care-goal", default="induction", choices=[g.value for g in CareGoal])
    parser.add_argument("--interval", default=DEFAULT_INTERVAL, choices=INTERVALS,
                        help="Layer 2's contrast interval; Section 6 was run with sandwich")
    parser.add_argument("--json", help="write the full summary here")
    parser.add_argument("--transcript", help="directory for JSONL message transcripts, one per cohort")
    args = parser.parse_args(argv)
    out = run(args.world, args.seed, args.history, args.shadow, args.trial, args.rounds, args.round_size,
              args.acceptance, args.equipoise, CareGoal(args.care_goal), args.transcript, interval=args.interval)
    print(render(out))
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
