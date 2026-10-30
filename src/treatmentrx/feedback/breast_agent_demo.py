"""Breast patient-agent demo: persona agents, two decisions, who recovers by 24 months.

Opt-in research demo of `docs/BREAST_PATIENT_AGENT_SIMULATION_PLAN_20261023.md`
at its working defaults. Every number is fictional; it shows how the simulator
and policies behave, not how any real patient or treatment would. Nothing here
is registered as a disease workflow or reachable from serving.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics

from treatmentrx.simulation.breast_agents import engine, exports, narratives, policies
from treatmentrx.simulation.breast_agents.world import LEDGER, WORLDS, World

DEFAULT_SEED = 20261030


def constitution(persona):
    fit = "fit" if persona.fitness == "high" else "low fitness"
    return f"{fit}, {'comorbid' if persona.comorbidity == 'some' else 'no comorbidity'}"


def policy_table(world):
    best = engine.optimal_policy(world)
    oracle = engine.optimal_policy(world, privileged=True)
    ordered = policies.FIXED + (best, oracle)
    return best, [(p, engine.evaluate(world, p)["all"]) for p in ordered]


def integrity(world, sample_policy=policies.SIMPLE):
    """Exact tables against the independent forward reference, on every class."""
    from treatmentrx.simulation.breast_agents import persona as personas
    from treatmentrx.simulation.breast_agents.world import TRAIT_CELLS, miss_probability
    worst, seen = 0., set()
    for persona in personas.distribution():
        reporting = persona.reporting if world.noisy else "typical"
        key = (persona.comorbidity, miss_probability(world, persona), reporting)
        if key in seen:
            continue
        seen.add(key)
        for traits in TRAIT_CELLS:
            table = engine.class_table(world, traits, *key)
            mass = sum(by_a2["standard"][0] for by_a1 in table.values() for by_a2 in by_a1["continue"].values())
            exact = [0.]*4
            for o1, by_a1 in table.items():
                a1 = sample_policy.first(dict(obs1=o1))
                for o2, by_a2 in by_a1[a1].items():
                    entry = by_a2[sample_policy.second(dict(obs2=o2))]
                    exact = [e + v for e, v in zip(exact, entry[1:])]
            forward = engine.forward_reference(
                world, traits, *key, lambda o: sample_policy.first(dict(obs1=o)),
                lambda o1, a1, o2: sample_policy.second(dict(obs2=o2)))
            worst = max(worst, abs(mass - 1), *(abs(a - b) for a, b in zip(exact, forward)))
    return worst


def cohort_summary(world, policy, seed, n, exact):
    traces = engine.simulate_cohort(world, policy, seed, n)
    r24 = [t.outcome["r24"] for t in traces]
    mean, se = statistics.mean(r24), statistics.stdev(r24)/math.sqrt(n)
    return traces, dict(patients=n, r24=mean, r24_se=se, exact_r24=exact["r24"],
                        within_3_se=abs(mean - exact["r24"]) <= 3*se,
                        recovered=sum(t.outcome["recovered"] for t in traces)/n,
                        disease_event=sum(t.outcome["event"] for t in traces)/n,
                        u_months=statistics.mean(t.outcome["u_months"] for t in traces))


def pick_stories(traces, k):
    """Up to k patients with different endings: recovered, not fully recovered, disease event."""
    kinds = (lambda t: t.outcome["recovered"], lambda t: not t.outcome["event"] and not t.outcome["recovered"],
             lambda t: t.outcome["event"])
    chosen = []
    for kind in kinds:
        chosen += [t for t in traces if kind(t) and t not in chosen][:1]
    chosen += [t for t in traces if t not in chosen][:max(0, k - len(chosen))]
    return chosen[:k]


def run(world_name, n, seed, stories):
    world = World(world_name)
    best, rows = policy_table(world)
    reference = rows[0][1]
    by_group = {name: engine.evaluate(world, p, constitution) for name, p in
                (("reference", policies.REFERENCE), ("best", best))}
    traces, cohort = cohort_summary(world, best, seed, n, dict(rows[-2][1]))
    return dict(
        world=world.name, description=world.description, roles=world.roles(), fictional=True,
        policies=[dict(policy=p.name, gain_vs_reference=r["r24"] - reference["r24"], **r) for p, r in rows],
        recovery_by_constitution={g: dict(share=by_group["reference"][g]["share"],
                                          recovered_reference=by_group["reference"][g]["recovered"],
                                          recovered_best=by_group["best"][g]["recovered"])
                                  for g in sorted(by_group["reference"])},
        cohort=cohort, stories=[narratives.story(t) for t in pick_stories(traces, stories)],
        example_export=exports.observed_history(traces[0]) if traces else None,
        integrity_max_difference=integrity(world))


def render(result):
    out = [f"TreatmentRx breast patient-agent demo — fictional working defaults, not a clinical model",
           f"World {result['world']}: {result['description']}",
           "Persona roles: " + "; ".join(f"{k} {v}" for k, v in result["roles"].items()), "",
           "Exact values over every patient (R24 on 0-1; recovered = disease-free with full function at 24 months)",
           f"{'policy':<42}{'R24':>7}{'gain':>8}{'recovered':>11}{'event':>8}{'function':>10}"]
    for row in result["policies"]:
        out.append(f"{row['policy']:<42}{row['r24']:>7.3f}{row['gain_vs_reference']:>+8.3f}"
                   f"{row['recovered']:>10.1%}{row['event']:>8.1%}{row['function']:>10.3f}")
    out += ["", "Recovered by constitution (fixed reference -> best with the same information)"]
    for group, row in result["recovery_by_constitution"].items():
        out.append(f"  {group:<30} {row['share']:>6.1%} of patients   {row['recovered_reference']:>6.1%} -> "
                   f"{row['recovered_best']:.1%}")
    c = result["cohort"]
    out += ["", f"Simulated cohort of {c['patients']} patient agents under the best same-information policy",
            f"  R24 {c['r24']:.3f} (SE {c['r24_se']:.3f}; exact {c['exact_r24']:.3f}; "
            f"{'within' if c['within_3_se'] else 'OUTSIDE'} 3 SE)  recovered {c['recovered']:.1%}  "
            f"disease event {c['disease_event']:.1%}  function-weighted event-free months {c['u_months']:.1f}",
            "", "Patient stories"]
    out += [f"  {s}" for s in result["stories"]]
    out += ["", f"Integrity: exact tables vs independent forward reference, worst difference "
                f"{result['integrity_max_difference']:.1e}",
            "All parameters are fictional (see the ledger with --ledger); nothing here is clinical evidence."]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", choices=WORLDS, default="W1")
    parser.add_argument("--patients", type=int, default=400)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--stories", type=int, default=3)
    parser.add_argument("--json", help="also write the full result to this path")
    parser.add_argument("--ledger", action="store_true", help="print the fictional parameter ledger and exit")
    args = parser.parse_args(argv)
    if args.ledger:
        print("\n".join(f"{p['name']}: {p['value']} [{p['status']}]" for p in LEDGER))
        return
    if args.patients < 2 or args.stories < 0:
        parser.error("At least two patients and a nonnegative story count required")
    result = run(args.world, args.patients, args.seed, args.stories)
    print(render(result))
    if args.json:
        with open(args.json, "w") as handle:
            json.dump(result, handle, indent=2, default=str)


if __name__ == "__main__":
    main()
