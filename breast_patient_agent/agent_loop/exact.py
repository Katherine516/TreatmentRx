"""Exact valuation: model policies, usual care and the assisted system on the history tree.

`patient_agents.sequential.evaluate` walks every observed history with one
likelihood per hidden class and asks a policy what it would do at each node.
The adaptors here turn each node into the same protocol `Observation` the
cohort would emit, so the agent, the clinicians and the rules see exactly what
they see in the loop. A model policy is deterministic; usual care and the
assisted system are stochastic, and their exact value includes every branch.

This is the evaluator's view: it is the only module that compares against the
best same-information policy and the privileged oracle.
"""
from __future__ import annotations

from agent_loop import learners, protocol
from patient_agents import sequential as seq


def observation(inf):
    states, actions = inf["states"], inf["actions"]
    history = [{"month": seq.VISITS[i], "disease": protocol.DISEASE[d], "function": f}
               for i, (d, f) in enumerate(states)]
    orders = [{"month": seq.VISITS[i], "action": a} for i, a in enumerate(actions)]
    return protocol.observation("EXACT", len(actions), seq.VISITS[len(actions)], dict(inf["persona"]),
                                history, orders)


class ModelPolicy:
    """A Layer 2 model followed exactly: its greedy feasible action at every node."""
    privileged = False

    def __init__(self, model, name=None):
        self.model, self.name = model, name or getattr(model, "name", "model")
        self._cache = {}

    def act(self, inf):
        key = (inf["persona"], inf["states"], inf["actions"])
        if key not in self._cache:
            self._cache[key] = learners.greedy(self.model, observation(inf))
        return self._cache[key]


class UsualCarePolicy:
    privileged = False
    stochastic = True

    def __init__(self, usual):
        self.usual, self.name = usual, usual.name

    def probabilities(self, inf):
        return self.usual.probabilities(observation(inf))


class SystemPolicy:
    """The assisted system: the agent recommends, the clinician decides."""
    privileged = False
    stochastic = True

    def __init__(self, agent, assisted):
        self.agent, self.assisted = agent, assisted
        self.name = "agent round {} + {}".format(agent.round, assisted.name)

    def probabilities(self, inf):
        obs = observation(inf)
        return self.assisted.probabilities(obs, self.agent.recommend(obs))


def value(world, policy):
    return seq.evaluate(world, policy)["b24"]


def benchmarks(world):
    """The evaluator's fixed comparators for one world."""
    return {
        "best same-information": value(world, seq.optimal_policy(world)),
        "privileged oracle": value(world, seq.optimal_policy(world, privileged=True)),
        "simple observed rule": value(world, seq.SIMPLE),
        "always standard": value(world, seq.REFERENCE),
    }


def status_mass(world, agent):
    """Exact expected number of decisions per patient at each status, under the agent followed exactly.

    Walks the tree under the agent's own leader (its model policy), so it
    describes how often the agent would speak, not how often it was heard.
    """
    mass = {s: 0.0 for s in protocol.STATUSES}
    best = seq.optimal_policy(world)
    agree = {"recommend_matches_best": 0.0, "recommend_total": 0.0}

    def walk(key, classes, states, actions, likelihood, weight):
        if len(actions) == seq.DECISIONS:
            return
        inf = seq.info(key, states, actions)
        obs = observation(inf)
        rec = agent.recommend(obs)
        p = weight * sum(likelihood)
        mass[rec["status"]] += p
        if rec["status"] == "recommend":
            agree["recommend_total"] += p
            agree["recommend_matches_best"] += p * (rec["action"] == best.act(inf))
        a = rec["top_scored"]
        for s2, l2 in seq._step(world.name, classes, likelihood, states[-1], a).items():
            walk(key, classes, states + (s2,), actions + (a,), l2, weight)

    for key, classes in seq.groups(world).items():
        for s0, likelihood in seq._starts(classes).items():
            walk(key, classes, (s0,), (), likelihood, 1.0)
    precision = (agree["recommend_matches_best"] / agree["recommend_total"]) if agree["recommend_total"] else None
    return mass, precision
