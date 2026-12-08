"""Print the exact facts about world S1 quoted in the paper (deterministic; fictional).

    PYTHONPATH=src:breast_patient_agent python3 paper/patient_world_checks.py           # seconds
    PYTHONPATH=src:breast_patient_agent python3 paper/patient_world_checks.py --agent   # minutes

The first part values two simple rules and tabulates the best same-information
policy. `--agent` refits the agent of the worked example (replicate 0 of the
closed-loop replication at N = 4,000) and tabulates what it recommends under its
own assisted system. One fitted agent is an illustration, not an estimate.
"""
from __future__ import annotations

import argparse
from collections import defaultdict

from patient_agents import sequential as seq

WORLD = seq.World("S1")


class IntensifyIfActive:
    privileged = False
    name = "intensify if and only if disease is active"

    def act(self, inf):
        return "intensified" if inf["states"][-1][0] == 1 else "standard"


def state(states):
    d, f = states[-1]
    fell = len(states) > 1 and f < states[-2][1]
    return ("controlled", "active")[d] + (", function just fell" if fell else ", function held")


def tabulate(policy, label):
    """Mass of each outcome of `label(inf)` by state, over two-option decisions reached under `policy`."""
    table = defaultdict(lambda: defaultdict(float))

    def walk(key, classes, states, actions, likelihood, weight):
        if len(actions) == seq.DECISIONS:
            return
        inf = seq.info(key, states, actions)
        if states[-1][0] < 2:
            table[(state(states), len(actions))][label(inf)] += weight * sum(likelihood)
        for a, p in seq._actions(policy, inf):
            for s2, l2 in seq._step(WORLD.name, classes, likelihood, states[-1], a).items():
                walk(key, classes, states + (s2,), actions + (a,), l2, weight * p)

    for key, classes in seq.groups(WORLD).items():
        for s0, likelihood in seq._starts(classes).items():
            walk(key, classes, (s0,), (), likelihood, 1.0)
    return table


def show(table):
    for name in sorted({k for k, _ in table}):
        total = defaultdict(float)
        for (s, stage), row in sorted(table.items()):
            if s == name:
                mass = sum(row.values())
                print("   month {:>2}  {:<32} {}".format(6 * stage, s, "  ".join(
                    "{} {:.0%}".format(k, v / mass) for k, v in sorted(row.items()))))
                for k, v in row.items():
                    total[k] += v
        mass = sum(total.values())
        print("   ALL       {:<32} {}".format(name, "  ".join("{} {:.0%}".format(k, v / mass)
                                                              for k, v in sorted(total.items()))))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", action="store_true")
    args = parser.parse_args(argv)
    best = seq.optimal_policy(WORLD)
    for policy in (seq.SIMPLE, IntensifyIfActive(), best):
        print("{:<46} {:.4f}".format(policy.name, seq.evaluate(WORLD, policy)["b24"]))
    print("Best same-information policy, by state:")
    show(tabulate(best, best.act))
    if args.agent:
        from agent_loop import clinicians, exact
        from agent_loop.environment import Cohort
        from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
        from agent_loop.workflow import learn_from, run_cohort
        usual = clinicians.UsualCare()
        past = Cohort(WORLD, "replicate-4000-0", 20261114, 4000)
        agent = TreatmentRxResearchAgent(interval="sandwich")
        learn_from(agent, "h", run_cohort(past, {p.patient_id: "usual" for p in past.patients}, usual))
        agent.refit()
        print("Agent of the worked example:", agent.fit.combination.name)

        def label(inf):
            rec = agent.recommend(exact.observation(inf))
            return "recommend " + rec["action"] if rec["action"] else "abstain"

        show(tabulate(exact.SystemPolicy(agent, clinicians.AssistedCare(usual, .9)), label))


if __name__ == "__main__":
    main()
