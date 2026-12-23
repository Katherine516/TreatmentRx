"""Four-decision patient-agent world (draft; docs/BREAST_PATIENT_AGENT_FOUR_DECISION_DRAFT_20261030.md).

The professor's design on the patient-agent population: visits at 0, 6, 12, 18
and 24 months, a standard-or-intensified decision at each of the first four, and
a continuous benefit B24 at 24 months, with no death or censoring. Persona
attributes and latent traits are reused unchanged from the two-decision demo.

Disease status and function are observed exactly at every visit; only the traits
(and any concealed persona attributes) are hidden. A policy's information is
therefore the visible persona plus the observed history, and the exact value of
any policy, or the best one, is a sum over the history tree carrying one
likelihood per hidden class at each node. `forward_value` is a deliberately
separate per-class forward propagation that must agree with it to rounding.

Every number is fictional.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from statistics import NormalDist

from patient_agents import persona as personas
from patient_agents.world import TRAIT_CELLS, trait_distribution
from treatmentrx.simulation.population.streams import stream

VERSION = "breast-agent-sequential-v1"
WORLDS = ("S0", "S1", "S4")
DESCRIPTIONS = {
    "S0": "Null: intensifying changes nothing about the disease and adds a small uniform harm, so always "
          "standard is best for everyone.",
    "S1": "Intensifying controls disease, far more in low-sensitivity tumors, and costs function, far more "
          "in susceptible patients; recovery speed decides whether that loss persists. Every modifier observed.",
    "S4": "As S1, but fitness is hidden from the policy.",
}
ACTIONS = ("standard", "intensified")
VISITS = (0, 6, 12, 18, 24)
DECISIONS = 4
TOP = 3
NOISE = .05
TIE = 1e-12

# Tuning round 3 of 3 (draft Section "Results"). Keyed by trait level, then action.
RELAPSE = {"high": {"standard": .10, "intensified": .06}, "low": {"standard": .30, "intensified": .12}}
CONTROL = {"high": {"standard": .50, "intensified": .70}, "low": {"standard": .15, "intensified": .45}}
# Active disease that progresses becomes advanced (absorbing); B24 is then 0. Round 3.
PROGRESS = {"high": {"standard": .08, "intensified": .03}, "low": {"standard": .25, "intensified": .08}}
HARM = {"high": {"standard": .05, "intensified": .50}, "low": {"standard": .02, "intensified": .30}}
NULL_HARM = .05
DISEASE_DECLINE = .15
RECOVER = {"fast": .60, "slow": .05}
ACTIVE_AT_START = .40


@dataclass(frozen=True)
class World:
    """A world by name; `conceal` hides further persona attributes from policies."""
    name: str
    conceal: tuple = ()

    def __post_init__(self):
        if self.name not in WORLDS:
            raise ValueError(f"world must be one of {WORLDS}")

    @property
    def hidden(self):
        base = ("fitness", "reporting") if self.name == "S4" else ("reporting",)
        return base + tuple(a for a in self.conceal if a not in base)

    @property
    def description(self):
        return DESCRIPTIONS[self.name]


def visible(world, persona):
    return tuple((k, v) for k, v in persona.as_dict().items() if k not in world.hidden)


def initial_states(comorbidity):
    full = .45 if comorbidity == "some" else .75
    return {(d, f): pd*pf for d, pd in ((0, 1 - ACTIVE_AT_START), (1, ACTIVE_AT_START))
            for f, pf in ((TOP, full), (TOP - 1, 1 - full))}


@lru_cache(maxsize=None)
def transition(name, traits, state, action):
    """((next state, probability), ...) for one six-month interval."""
    d, f = state
    effective = "standard" if name == "S0" else action
    harm = HARM[traits.susceptibility][effective] + (NULL_HARM if name == "S0" and action == "intensified" else 0.)
    if d == 0:
        relapse = RELAPSE[traits.sensitivity][effective]
        disease = ((1, relapse), (0, 1 - relapse))
    elif d == 1:
        control, progress = CONTROL[traits.sensitivity][effective], PROGRESS[traits.sensitivity][effective]
        disease = ((0, control), (2, progress), (1, 1 - control - progress))
    else:
        disease = ((2, 1.),)
    down = 0. if f == 0 else min(.9, harm + DISEASE_DECLINE*(d > 0))
    up = (RECOVER[traits.recovery] if f < TOP else 0.) * (1 - down)
    out = defaultdict(float)
    for d2, pd in disease:
        for move, pm in ((-1, down), (1, up), (0, 1 - down - up)):
            if pd > 0 and pm > 0:
                out[(d2, f + move)] += pd*pm
    return tuple(out.items())


def benefit(state):
    d, f = state
    return f/TOP * max(0., 1 - .5*d)


def groups(world, privileged=False):
    """{(visible persona, truth): ((traits, comorbidity, weight), ...)}.

    Each key is what a policy sees before the first visit; the classes under it
    are the hidden combinations it cannot tell apart, with their joint weights.
    """
    merged = defaultdict(lambda: defaultdict(float))
    for persona, pp in personas.distribution().items():
        for traits, pt in trait_distribution(persona).items():
            key = (visible(world, persona), traits if privileged else None)
            merged[key][(traits, persona.comorbidity)] += pp*pt
    return {key: tuple((t, c, w) for (t, c), w in sorted(classes.items(), key=lambda kv: repr(kv[0])))
            for key, classes in merged.items()}


def info(key, states, actions):
    return dict(persona=key[0], truth=key[1], states=states, actions=actions)


def _actions(policy, inf):
    if getattr(policy, "stochastic", False):
        return [(a, p) for a, p in policy.probabilities(inf).items() if p]
    return [(policy.act(inf), 1.)]


def _step(name, classes, likelihood, state, action):
    nxt = defaultdict(lambda: [0.]*len(classes))
    for c, (traits, _, _) in enumerate(classes):
        if likelihood[c]:
            for s2, p in transition(name, traits, state, action):
                nxt[s2][c] += likelihood[c]*p
    return nxt


def _starts(classes):
    starts = defaultdict(lambda: [0.]*len(classes))
    for c, (_, comorbidity, w) in enumerate(classes):
        for s, p in initial_states(comorbidity).items():
            starts[s][c] += w*p
    return starts


OUTCOMES = ("b24", "disease", "function")


def _outcome(state):
    return (benefit(state), float(state[0] > 0), state[1]/TOP)


def evaluate(world, policy):
    """Exact expected B24, disease activity and function at 24 months."""
    total = [0.]*len(OUTCOMES)

    def walk(key, classes, states, actions, likelihood, weight):
        if len(actions) == DECISIONS:
            mass = weight*sum(likelihood)
            for i, v in enumerate(_outcome(states[-1])):
                total[i] += mass*v
            return
        for a, p in _actions(policy, info(key, states, actions)):
            for s2, l2 in _step(world.name, classes, likelihood, states[-1], a).items():
                walk(key, classes, states + (s2,), actions + (a,), l2, weight*p)

    for key, classes in groups(world, policy.privileged).items():
        for s0, likelihood in _starts(classes).items():
            walk(key, classes, (s0,), (), likelihood, 1.)
    return dict(zip(OUTCOMES, total))


@dataclass(frozen=True)
class TablePolicy:
    name: str
    table: dict
    privileged: bool = False

    def act(self, inf):
        return self.table[(inf["persona"], inf["truth"], inf["states"], inf["actions"])]


def optimal_policy(world, privileged=False):
    """The best policy given the same information, by exact backward recursion
    over the history tree; ties go to standard."""
    table = {}

    def solve(key, classes, states, actions, likelihood):
        if len(actions) == DECISIONS:
            return sum(likelihood)*benefit(states[-1])
        values = {}
        for a in ACTIONS:
            values[a] = sum(solve(key, classes, states + (s2,), actions + (a,), l2)
                            for s2, l2 in _step(world.name, classes, likelihood, states[-1], a).items())
        choice = "intensified" if values["intensified"] > values["standard"] + TIE else "standard"
        table[(key[0], key[1], states, actions)] = choice
        return values[choice]

    for key, classes in groups(world, privileged).items():
        for s0, likelihood in _starts(classes).items():
            solve(key, classes, (s0,), (), likelihood)
    name = "privileged oracle (sees hidden traits)" if privileged else "best with the same information"
    return TablePolicy(name, table, privileged)


def forward_value(world, policy):
    """Independent check: per patient class, propagate the joint distribution over
    observed histories forward, with no likelihood vectors or recursion."""
    total = 0.
    for persona, pp in personas.distribution().items():
        seen = visible(world, persona)
        for traits, pt in trait_distribution(persona).items():
            truth = traits if policy.privileged else None
            dist = {((s,), ()): pp*pt*p for s, p in initial_states(persona.comorbidity).items()}
            for _ in range(DECISIONS):
                nxt = defaultdict(float)
                for (states, actions), p in dist.items():
                    for a, q in _actions(policy, dict(persona=seen, truth=truth, states=states, actions=actions)):
                        for s2, r in transition(world.name, traits, states[-1], a):
                            nxt[(states + (s2,), actions + (a,))] += p*q*r
                dist = nxt
            total += sum(p*benefit(states[-1]) for (states, _), p in dist.items())
    return total


@dataclass(frozen=True)
class FixedSequence:
    sequence: tuple
    privileged: bool = False

    @property
    def name(self):
        return "fixed " + "/".join(a[0] for a in self.sequence)

    def act(self, inf):
        return self.sequence[len(inf["actions"])]


@dataclass(frozen=True)
class SimpleRule:
    """Intensify while disease is active, unless function fell since the last visit."""
    name: str = "simple observed rule"
    privileged: bool = False

    def act(self, inf):
        states = inf["states"]
        fell = len(states) > 1 and states[-1][1] < states[-2][1]
        return "intensified" if states[-1][0] == 1 and not fell else "standard"


@dataclass(frozen=True)
class Randomized:
    """The logging clinician for training data: 50:50 at every visit."""
    name: str = "randomized"
    privileged: bool = False
    stochastic: bool = True

    def probabilities(self, inf):
        return {"standard": .5, "intensified": .5}


REFERENCE = FixedSequence(("standard",)*DECISIONS)
SIMPLE = SimpleRule()
RANDOMIZED = Randomized()


def fixed_sequences():
    from itertools import product
    return tuple(FixedSequence(s) for s in product(ACTIONS, repeat=DECISIONS))


@dataclass(frozen=True)
class Trace:
    """One sampled patient: hidden truth, the observed history and the outcome."""
    patient_id: str
    persona: personas.Persona
    traits: object
    states: tuple
    actions: tuple
    propensities: tuple
    b24_true: float
    b24: float


def simulate_patient(world, policy, seed, index):
    """Draws keyed by patient, visit and event, never by policy (common random numbers)."""
    def u(layer, stage, kind):
        return stream(VERSION, seed, index, layer, stage, kind).random()

    persona = personas.sample(stream(VERSION, seed, index, "population", 0, "persona"))
    traits = personas.draw(trait_distribution(persona), u("baseline", 0, "traits"))
    states = (personas.draw(initial_states(persona.comorbidity), u("baseline", 0, "initial")),)
    actions, propensities = (), ()
    truth = traits if policy.privileged else None
    for k in range(DECISIONS):
        inf = dict(persona=visible(world, persona), truth=truth, states=states, actions=actions)
        if getattr(policy, "stochastic", False):
            probabilities = policy.probabilities(inf)
            a = personas.draw(probabilities, u("assignment", k, "decision"))
            p = probabilities[a]
        else:
            a, p = policy.act(inf), 1.
        s2 = personas.draw(dict(transition(world.name, traits, states[-1], a)), u("clinical", k, "transition"))
        states, actions, propensities = states + (s2,), actions + (a,), propensities + (p,)
    true = benefit(states[-1])
    noise = NOISE*NormalDist().inv_cdf(min(1 - 1e-12, max(1e-12, u("observation", DECISIONS, "biomarker"))))
    return Trace(f"BS-{index:05d}", persona, traits, states, actions, propensities, true, true + noise)


def headroom():
    """The draft's targets T1-T4 and the S0 guardrail, all exact."""
    s1, s4, s0 = World("S1"), World("S4"), World("S0")
    blind = World("S1", conceal=tuple(personas.ATTRIBUTES))
    v = lambda world, policy: evaluate(world, policy)["b24"]
    best = v(s1, optimal_policy(s1))
    fixed = max(v(s1, p) for p in fixed_sequences())
    return dict(best=best, privileged=v(s1, optimal_policy(s1, privileged=True)), simple=v(s1, SIMPLE),
                best_fixed=fixed, reference=v(s1, REFERENCE), best_hidden_fitness=v(s4, optimal_policy(s4)),
                best_persona_blind=v(blind, optimal_policy(blind)),
                null_gap=v(s0, optimal_policy(s0)) - v(s0, REFERENCE))


def main():
    h = headroom()
    print("Draft four-decision world (fictional). Exact B24 values in S1:")
    for name in ("best", "privileged", "simple", "best_fixed", "reference", "best_hidden_fitness",
                 "best_persona_blind"):
        print(f"  {name:<20} {h[name]:.4f}")
    for label, gap, target in (("T1 best - simple", h["best"] - h["simple"], .020),
                               ("T2 best - best fixed", h["best"] - h["best_fixed"], .030),
                               ("T3 cost of hiding fitness", h["best"] - h["best_hidden_fitness"], .010),
                               ("T4 best - persona-blind", h["best"] - h["best_persona_blind"], .010)):
        print(f"  {label:<26} {gap:.4f}  target {target:.3f}  {'met' if gap >= target else 'NOT met'}")
    print(f"  G1 S0 best - reference    {h['null_gap']:.1e}")


if __name__ == "__main__":
    main()
