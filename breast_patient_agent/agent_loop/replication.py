"""Replicate the development phase across independent cohorts: the gate's distribution, and the system's.

Each replicate draws a fresh retrospective cohort under usual care (P1), fits
the agent (P2), and values exactly:
    every single learner's policy and the cross-validated combination's (the gate);
    the assisted system (agent + clinician), and its expected effect over usual
    care for every patient class (`exact.individual_effects`): the share of
    patients the system is expected to harm, with chance removed.

Everything per replicate is exact; the only randomness is which cohort was
drawn, so the spread across replicates is the sampling distribution of the
whole pipeline at that N.

    PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.replication --replicates 20 --sizes 1000 4000 --jobs 8
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
import math
from pathlib import Path

from agent_loop import clinicians, exact
from agent_loop.environment import Cohort
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from patient_agents import sequential as seq
from treatmentrx.domain import CareGoal

SEED = 20261114
ACCEPTANCE = .9


@lru_cache(maxsize=None)
def usual_care_classes(world_name):
    """Usual care does not depend on the cohort, so its class values are computed once per process."""
    return exact.class_values(seq.World(world_name), exact.UsualCarePolicy(clinicians.UsualCare()))


def replicate(world_name, n, replicate_index, seed=SEED, acceptance=ACCEPTANCE):
    world = seq.World(world_name)
    usual = clinicians.UsualCare()
    assisted = clinicians.AssistedCare(usual, acceptance)
    cohort = Cohort(world, "replicate-{}-{}".format(n, replicate_index), seed, n)
    # Section 7 was recorded with the sandwich interval, so it is pinned here to stay reproducible.
    agent = TreatmentRxResearchAgent(care_goal=CareGoal.INDUCTION, interval="sandwich")
    learn_from(agent, "h", run_cohort(cohort, {p.patient_id: "usual" for p in cohort.patients}, usual))
    fit = agent.refit()
    models = {name: exact.value(world, exact.ModelPolicy(fit.library[name], name)) for name in agent.names}
    models["combination"] = exact.value(world, exact.ModelPolicy(fit.combination))
    best_single = max(agent.names, key=lambda name: models[name])
    system = exact.class_values(world, exact.SystemPolicy(agent, assisted))
    usual_classes = usual_care_classes(world_name)
    mass, precision = exact.status_mass(world, agent)
    weights = dict(fit.combination.weights)
    return {
        "n": n, "replicate": replicate_index, "weights": weights,
        "single_learner_chosen": max(weights.values()) == 1.0,
        "cv_combination": fit.cv_values[fit.combination.weights],
        "cv_combination_se": fit.cv_se[fit.combination.weights],
        "calibrated": agent.calibrated,
        "exact": models, "best_single": best_single,
        "gate": models["combination"] - models[best_single],
        "cv_optimism": fit.cv_values[fit.combination.weights] - models["combination"],
        "system": exact.total(system), "usual_care": exact.total(usual_classes),
        "system_effect": exact.individual_effects(system, usual_classes),
        "recommend_per_patient": mass["recommend"],
        "recommend_precision": precision,
    }


def _summary(values):
    """Mean, SE and range; None when nothing was observed (e.g. no RECOMMEND at all)."""
    n = len(values)
    if not n:
        return None
    mean = sum(values) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1)) if n > 1 else 0.0
    return {"mean": mean, "se": sd / math.sqrt(n) if n else 0.0, "min": min(values), "max": max(values)}


def summarize(results):
    out = {}
    for n in sorted({r["n"] for r in results}):
        rs = [r for r in results if r["n"] == n]
        out[n] = {
            "replicates": len(rs),
            "gate": _summary([r["gate"] for r in rs]),
            "gate_passes": sum(r["gate"] > 0 for r in rs),
            "combination": _summary([r["exact"]["combination"] for r in rs]),
            "best_single": _summary([max(v for k, v in r["exact"].items() if k != "combination") for r in rs]),
            "single_learner_chosen": sum(r["single_learner_chosen"] for r in rs),
            "cv_optimism": _summary([r["cv_optimism"] for r in rs]),
            "system_minus_usual": _summary([r["system"] - r["usual_care"] for r in rs]),
            "system_below_usual": sum(r["system"] < r["usual_care"] for r in rs),
            "share_harmed": _summary([r["system_effect"]["share_harmed"] for r in rs]),
            "share_helped": _summary([r["system_effect"]["share_helped"] for r in rs]),
            "share_harmed_material": _summary([r["system_effect"]["share_harmed_material"] for r in rs]),
            "share_helped_material": _summary([r["system_effect"]["share_helped_material"] for r in rs]),
            "worst_class_effect": _summary([r["system_effect"]["worst_class"]["effect"] for r in rs]),
            "recommend_per_patient": _summary([r["recommend_per_patient"] for r in rs]),
            "recommend_precision": _summary([r["recommend_precision"] for r in rs if r["recommend_precision"] is not None]),
            "calibrated": sum(r["calibrated"] for r in rs),
        }
    return out


def run(world_name="S1", sizes=(1000,), replicates=20, jobs=1, seed=SEED):
    tasks = [(world_name, n, i, seed) for n in sizes for i in range(replicates)]
    if jobs > 1:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(_task, tasks))
    else:
        results = [_task(t) for t in tasks]
    return {"world": world_name, "seed": seed, "acceptance": ACCEPTANCE, "results": results,
            "summary": summarize(results)}


def _task(args):
    return replicate(*args)


def render(out):
    lines = ["Replicated development phase, world {} (fictional), acceptance {}; all values exact".format(
        out["world"], out["acceptance"])]
    for n, s in out["summary"].items():
        f = lambda key: "n/a" if s[key] is None else "{mean:+.4f} (SE {se:.4f}; range {min:+.4f} to {max:+.4f})".format(**s[key])
        lines += ["", "N = {}, {} cohorts".format(n, s["replicates"]),
                  "  gate, combination - best single:  {}; passes {}/{}".format(f("gate"), s["gate_passes"], s["replicates"]),
                  "  combination value                 {}".format(f("combination")),
                  "  best single learner value         {}".format(f("best_single")),
                  "  cross-validation chose one learner in {}/{}; CV optimism {}".format(
                      s["single_learner_chosen"], s["replicates"], f("cv_optimism")),
                  "  assisted system - usual care      {}; below usual care in {}/{}".format(
                      f("system_minus_usual"), s["system_below_usual"], s["replicates"]),
                  "  share of patients expected harmed {}".format(f("share_harmed")),
                  "  share expected helped             {}".format(f("share_helped")),
                  "  share expected harmed by >= .01   {}".format(f("share_harmed_material")),
                  "  share expected helped by >= .01   {}".format(f("share_helped_material")),
                  "  worst class's expected effect     {}".format(f("worst_class_effect")),
                  "  RECOMMENDs per patient (of 4)     {}".format(f("recommend_per_patient")),
                  "  RECOMMENDs that are the best same-information action {}".format(f("recommend_precision")),
                  "  calibrated in {}/{}".format(s["calibrated"], s["replicates"])]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", default="S1", choices=seq.WORLDS)
    parser.add_argument("--sizes", type=int, nargs="+", default=[1000])
    parser.add_argument("--replicates", type=int, default=20)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--json", help="write every replicate and the summary here")
    args = parser.parse_args(argv)
    out = run(args.world, tuple(args.sizes), args.replicates, args.jobs, args.seed)
    print(render(out))
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
