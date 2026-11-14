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


def optimal_q(world):
    """Exact Q*: {(visible persona, states, actions): {action: expected B24}} at every history.

    Q*(h, a) is the expected B24 of taking `a` at history h and following the best
    same-information policy afterwards: the quantity backward Q-learning
    estimates. The recursion is `sequential.optimal_policy`'s; the values per
    action are divided by the probability mass of the history, so they are
    conditional expectations, not mass-weighted sums.
    """
    q = {}

    def solve(key, classes, states, actions, likelihood):
        if len(actions) == seq.DECISIONS:
            return sum(likelihood) * seq.benefit(states[-1])
        values = {}
        for a in seq.ACTIONS:
            values[a] = sum(solve(key, classes, states + (s2,), actions + (a,), l2)
                            for s2, l2 in seq._step(world.name, classes, likelihood, states[-1], a).items())
        mass = sum(likelihood)
        q[(key[0], states, actions)] = {a: v / mass for a, v in values.items()}
        return max(values["standard"], values["intensified"])

    for key, classes in seq.groups(world).items():
        for s0, likelihood in seq._starts(classes).items():
            solve(key, classes, (s0,), (), likelihood)
    return q


def value(world, policy):
    return seq.evaluate(world, policy)["b24"]


def class_values(world, policy):
    """Expected B24 for every patient class under a same-information policy.

    A class is (visible persona, hidden traits, comorbidity): everything that
    distinguishes one patient from another before chance. The tree walk is the
    engine's, but the leaves add into one total per class instead of one sum, so
    `sum(weight * value)` equals `value(world, policy)` exactly. Returns
    {class: (weight, expected B24)}.
    """
    out = {}
    for key, classes in seq.groups(world).items():
        totals = [0.0] * len(classes)

        def walk(states, actions, likelihood, weight):
            if len(actions) == seq.DECISIONS:
                b = seq.benefit(states[-1])
                for c, l in enumerate(likelihood):
                    if l:
                        totals[c] += weight * l * b
                return
            for a, p in seq._actions(policy, seq.info(key, states, actions)):
                for s2, l2 in seq._step(world.name, classes, likelihood, states[-1], a).items():
                    walk(states + (s2,), actions + (a,), l2, weight * p)

        for s0, likelihood in seq._starts(classes).items():
            walk((s0,), (), likelihood, 1.0)
        for c, (traits, comorbidity, w) in enumerate(classes):
            out[(key[0], traits, comorbidity)] = (w, totals[c] / w)
    return out


MATERIAL = 0.01  # declared: a change of at least 0.01 in expected B24 (0-1 scale) counts as material


def individual_effects(treated, control, tolerance=1e-9):
    """Expected effect of one policy over another, class by class (both from `class_values`).

    The share of patients (by class weight) whose *expected* B24 falls is the
    harm the system does by design, with chance removed; the realized twin
    comparison in the trial includes chance after the twins diverge.
    """
    rows = sorted(((treated[k][0], treated[k][1] - control[k][1], k) for k in treated),
                  key=lambda r: (r[1], repr(r[2])))
    total = sum(w for w, _, _ in rows)
    harmed = [r for r in rows if r[1] < -tolerance]
    helped = [r for r in rows if r[1] > tolerance]

    def quantile(q):
        acc = 0.0
        for w, d, _ in sorted(rows, key=lambda r: r[1]):
            acc += w
            if acc >= q * total:
                return d
        return rows[-1][1]

    by_trait = {}
    for w, d, (_, traits, _) in rows:
        for name in ("sensitivity", "susceptibility", "recovery"):
            level = getattr(traits, name)
            slot = by_trait.setdefault("{}={}".format(name, level), [0.0, 0.0, 0.0])
            slot[0] += w
            slot[1] += w * d
            slot[2] += w * (d < -tolerance)
    worst = min(rows, key=lambda r: r[1])
    return {
        "mean": sum(w * d for w, d, _ in rows) / total,
        "share_harmed": sum(w for w, _, _ in harmed) / total,
        "share_helped": sum(w for w, _, _ in helped) / total,
        "share_harmed_material": sum(w for w, d, _ in rows if d <= -MATERIAL) / total,
        "share_helped_material": sum(w for w, d, _ in rows if d >= MATERIAL) / total,
        "mean_loss_among_harmed": (sum(w * d for w, d, _ in harmed) / sum(w for w, _, _ in harmed)) if harmed else 0.0,
        "quantiles": {"5%": quantile(.05), "50%": quantile(.5), "95%": quantile(.95)},
        "worst_class": {"effect": worst[1], "persona": dict(worst[2][0]), "traits": vars(worst[2][1]),
                        "comorbidity": worst[2][2], "weight": worst[0] / total},
        "by_trait": {k: {"share": s / total, "mean_effect": m / s, "share_harmed": h / s}
                     for k, (s, m, h) in sorted(by_trait.items())},
    }


def total(values):
    return sum(w * v for w, v in values.values())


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
