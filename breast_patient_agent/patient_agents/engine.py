"""Exact policy values and individual patient-agent rollouts for the breast demo.

Exact evaluation factors the population into patient classes (latent traits,
comorbidity, attendance risk, reporting style). For each class it builds a
policy-free outcome table indexed by what a policy can see and choose:
observation 1, action 1, observation 2, action 2. Any policy is then valued by
looking up its choices, and the best policy given the same information by
maximizing over them; neither needs sampling. After surgery the remaining steps
are valued backward and memoized by state.

`forward_reference` is a deliberately separate implementation, propagating the
whole joint distribution forward under a fixed policy without the backward
values. The two must agree to rounding; that is the plan's exact-fixture check.

`simulate_patient` draws one persistent patient with event-indexed random
streams, so the same patient meets the same luck under every policy. It uses the
same component distributions as the exact tables, so sampled cohorts differ from
exact values only by Monte Carlo error.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

from patient_agents import persona as personas
from patient_agents.world import (
    ACTIONS1, ACTIONS2, MONTHS, STEPS, VERSION, adjuvant_multiplier, apply_burden, apply_function,
    attendance, burden_change, escalation_decline, exposure, function_change, initial_states, miss_probability,
    observation1,
    observation2, outcome, recurrence, toxicity_next, trait_distribution, visible,
)
from treatmentrx.simulation.population.streams import stream

POST_PHASES = ("adjuvant", "adjuvant", "followup", "followup")
OUTCOMES = ("r24", "recovered", "event", "function")
# Ties go to the reference action, so an optimal policy never departs from the
# fixed protocol without a strictly positive expected gain.
TIE = 1e-12


def preop_branches(world, traits, miss, state, action):
    """(probability, next state, what happened) for one preoperative step."""
    for attended, pa in attendance(miss).items():
        intensity, multiplier = exposure(world, state, action, attended)
        for move, pb in burden_change(traits, state, intensity).items():
            if not pb:
                continue
            moved = apply_burden(state, move)
            for x_new, px in toxicity_next(traits, state[2], multiplier).items():
                if not px:
                    continue
                for fmove, pf in function_change(traits, state[3], x_new).items():
                    if not pf:
                        continue
                    b0, b, _, f, e, risk = moved
                    yield (pa*pb*px*pf, (b0, b, x_new, apply_function(f, fmove), e, risk),
                           dict(attended=attended, held=bool(state[2] and not state[4]), intensity=intensity,
                                burden=move, toxicity=x_new, function=fmove))


def surgery_branches(traits, state):
    b0, b, x, f, e, risk = state
    if not e:
        risk, b = ("high" if b > 0 else "low"), 0
    for x_new, px in toxicity_next(traits, x, 0.).items():
        if not px:
            continue
        for fmove, pf in function_change(traits, f, x_new, extra_decline=0. if e else .32).items():
            if pf:
                yield (px*pf, (b0, b, x_new, apply_function(f, fmove), e, risk),
                       dict(operated=not e, residual=risk == "high", toxicity=x_new, function=fmove))


def post_branches(world, traits, state, adjuvant, phase):
    multiplier = adjuvant_multiplier(state, adjuvant, phase)
    decline = escalation_decline(world, traits, state, adjuvant, phase)
    for x_new, px in toxicity_next(traits, state[2], multiplier).items():
        if not px:
            continue
        for recurred, pr in recurrence(world, traits, state, adjuvant, phase).items():
            if not pr:
                continue
            for fmove, pf in function_change(traits, state[3], x_new, decline).items():
                if pf:
                    b0, b, _, f, e, risk = state
                    yield (px*pr*pf, (b0, b, x_new, apply_function(f, fmove), 1 if recurred else e, risk),
                           dict(toxicity=x_new, recurred=bool(recurred), function=fmove))


def _merge(branches):
    out = defaultdict(float)
    for q, nxt, _ in branches:
        out[nxt] += q
    return tuple(out.items())


@lru_cache(maxsize=None)
def preop_transitions(world, traits, miss, state, action):
    return _merge(preop_branches(world, traits, miss, state, action))


@lru_cache(maxsize=None)
def surgery_transitions(traits, state):
    return _merge(surgery_branches(traits, state))


@lru_cache(maxsize=None)
def observe1(world, reporting, state):
    return tuple(observation1(world, reporting, state).items())


@lru_cache(maxsize=None)
def observe2(world, reporting, state):
    return tuple(observation2(world, reporting, state).items())


def advance(dist, transitions):
    """One step of the exact distribution; `transitions(state)` gives (next, p) pairs."""
    out = defaultdict(float)
    for state, p in dist.items():
        for nxt, q in transitions(state):
            out[nxt] += p*q
    return dict(out)


@lru_cache(maxsize=None)
def post_value(world, traits, state, adjuvant, k=0):
    """Expected outcomes from decision 2 onward, by backward recursion."""
    if k == len(POST_PHASES):
        return outcome(state)
    total = [0.]*len(OUTCOMES)
    for p, nxt, _ in post_branches(world, traits, state, adjuvant, POST_PHASES[k]):
        for i, v in enumerate(post_value(world, traits, nxt, adjuvant, k + 1)):
            total[i] += p*v
    return tuple(total)


def _split(dist, observe):
    out = defaultdict(lambda: defaultdict(float))
    for state, p in dist.items():
        for o, q in observe(state):
            out[o][state] += p*q
    return out


@lru_cache(maxsize=None)
def class_table(world, traits, comorbidity, miss, reporting):
    """{obs1: {a1: {obs2: {a2: (mass, r24, recovered, event, function)}}}} for one patient class.

    Masses are joint probabilities within the class; outcome entries are
    mass-weighted sums, so tables add across classes.
    """
    dist = advance(initial_states(comorbidity), lambda s: preop_transitions(world, traits, miss, s, "continue"))
    table = {}
    for o1, d1 in _split(dist, lambda s: observe1(world, reporting, s)).items():
        table[o1] = {}
        for a1 in ACTIONS1:
            d = d1
            for _ in range(2):
                d = advance(d, lambda s: preop_transitions(world, traits, miss, s, a1))
            d = advance(d, lambda s: surgery_transitions(traits, s))
            table[o1][a1] = {}
            for o2, d2 in _split(d, lambda s: observe2(world, reporting, s)).items():
                table[o1][a1][o2] = {}
                for a2 in ACTIONS2:
                    entry = [sum(d2.values())] + [0.]*len(OUTCOMES)
                    for state, p in d2.items():
                        for i, v in enumerate(post_value(world, traits, state, a2)):
                            entry[i + 1] += p*v
                    table[o1][a1][o2][a2] = tuple(entry)
    return table


def classes(world, privileged=False, group=None):
    """(group, what the policy sees, hidden truth, weight, class table), merged.

    Patients a policy cannot tell apart and whose futures follow the same tables
    are merged into one weighted class, which keeps exact work small.
    """
    merged = defaultdict(float)
    for persona, pp in personas.distribution().items():
        miss = miss_probability(world, persona)
        reporting = persona.reporting if world.noisy else "typical"
        for traits, pt in trait_distribution(persona).items():
            truth = (persona, traits) if privileged else None
            key = (group(persona) if group else "all", visible(world, persona), truth, traits,
                   persona.comorbidity, miss, reporting)
            merged[key] += pp*pt
    for (g, seen, truth, traits, comorbidity, miss, reporting), weight in merged.items():
        yield g, seen, truth, weight, class_table(world, traits, comorbidity, miss, reporting)


def info1(seen, obs1, truth=None):
    return dict(persona=seen, obs1=obs1, truth=truth)


def info2(first, a1, obs2):
    return dict(first, a1=a1, obs2=obs2)


def _actions(policy, stage, info):
    """(action, probability) pairs; a stochastic logging policy is valued exactly too."""
    if getattr(policy, "stochastic", False):
        return [(a, p) for a, p in policy.probabilities(stage, info).items() if p]
    return [((policy.first(info) if stage == 1 else policy.second(info)), 1.)]


def evaluate(world, policy, group=None):
    """Exact expected outcomes over all patients, overall or by a persona grouping."""
    totals = defaultdict(lambda: [0.]*(1 + len(OUTCOMES)))
    for g, seen, truth, weight, table in classes(world, policy.privileged, group):
        acc = totals[g]
        for o1, by_a1 in table.items():
            first = info1(seen, o1, truth)
            for a1, p1 in _actions(policy, 1, first):
                for o2, by_a2 in by_a1[a1].items():
                    for a2, p2 in _actions(policy, 2, info2(first, a1, o2)):
                        for i, v in enumerate(by_a2[a2]):
                            acc[i] += weight*p1*p2*v
    return {g: dict(share=t[0], **{name: t[i + 1]/t[0] for i, name in enumerate(OUTCOMES)})
            for g, t in totals.items()}


@dataclass(frozen=True)
class TablePolicy:
    """A policy defined by lookup tables over information sets."""
    name: str
    table1: dict
    table2: dict
    privileged: bool = False

    def first(self, info):
        return self.table1[(info["persona"], info["truth"], info["obs1"])]

    def second(self, info):
        return self.table2[(info["persona"], info["truth"], info["obs1"], info["a1"], info["obs2"])]


def optimal_policy(world, privileged=False):
    """The best policy given the same information, by exact backward optimization.

    `privileged=True` also lets it see the latent traits and every persona
    attribute; that benchmark is not attainable from observed data.
    """
    second = defaultdict(lambda: [0., 0.])
    for _, seen, truth, weight, table in classes(world, privileged):
        for o1, by_a1 in table.items():
            for a1, by_o2 in by_a1.items():
                for o2, by_a2 in by_o2.items():
                    values = second[(seen, truth, o1, a1, o2)]
                    for j, a2 in enumerate(ACTIONS2):
                        values[j] += weight*by_a2[a2][1]
    table2 = {k: ACTIONS2[1] if v[1] > v[0] + TIE else ACTIONS2[0] for k, v in second.items()}
    first = defaultdict(lambda: [0., 0.])
    for k, v in second.items():
        first[k[:3]][ACTIONS1.index(k[3])] += max(v)
    table1 = {k: ACTIONS1[1] if v[1] > v[0] + TIE else ACTIONS1[0] for k, v in first.items()}
    name = "privileged oracle (sees hidden traits)" if privileged else "best with the same information"
    return TablePolicy(name, table1, table2, privileged)


def forward_reference(world, traits, comorbidity, miss, reporting, choose1, choose2):
    """Independent check: propagate the joint distribution forward, no backward values.

    `choose1(obs1)` and `choose2(obs1, a1, obs2)` give the actions for this class.
    Returns (r24, recovered, event, function) expectations within the class.
    """
    dist = {(s, (), ()): p for s, p in initial_states(comorbidity).items()}
    plan = (("preop", None), ("decide1", None), ("preop", 1), ("preop", 1), ("surgery", None),
            ("decide2", None)) + tuple(("post", phase) for phase in POST_PHASES)
    for kind, phase in plan:
        nxt = defaultdict(float)
        for (state, o1, o2), p in dist.items():
            if kind == "decide1":
                for o, q in observation1(world, reporting, state).items():
                    nxt[(state, (o, choose1(o)), o2)] += p*q
                continue
            if kind == "decide2":
                for o, q in observation2(world, reporting, state).items():
                    nxt[(state, o1, (o, choose2(o1[0], o1[1], o)))] += p*q
                continue
            if kind == "preop":
                branches = preop_branches(world, traits, miss, state, o1[1] if phase else "continue")
            elif kind == "surgery":
                branches = surgery_branches(traits, state)
            else:
                branches = post_branches(world, traits, state, o2[1], phase)
            for q, s, _ in branches:
                nxt[(s, o1, o2)] += p*q
        dist = nxt
    total = [0.]*len(OUTCOMES)
    for (state, _, _), p in dist.items():
        for i, v in enumerate(outcome(state)):
            total[i] += p*v
    return tuple(total)


@dataclass(frozen=True)
class Trace:
    """One simulated patient: truth, what was observed and decided, and the outcome."""
    patient_id: str
    world: str
    policy: str
    persona: personas.Persona
    traits: object
    steps: tuple
    decisions: tuple
    observed: tuple
    states: tuple
    outcome: dict


def _choose(policy, stage, info, eligible, pathway, uniform):
    """(action, probability it had). Ineligible patients follow the common pathway.

    A stochastic policy, such as a logging clinician, draws from its own
    probabilities with an assignment stream that no clinical draw shares.
    """
    if not eligible:
        return pathway, 1.
    if getattr(policy, "stochastic", False):
        probabilities = policy.probabilities(stage, info)
        action = personas.draw(probabilities, uniform)
        return action, probabilities[action]
    return (policy.first(info) if stage == 1 else policy.second(info)), 1.


def simulate_patient(world, policy, seed, index, persona=None, traits=None):
    """Draw and follow one patient. Draws are keyed by patient, step and event,
    never by policy, so every policy meets the same patient and the same luck."""
    def u(layer, stage, kind):
        return stream(VERSION, seed, index, layer, stage, kind).random()

    if persona is None:
        persona = personas.sample(stream(VERSION, seed, index, "population", 0, "persona"))
    if traits is None:
        traits = personas.draw(trait_distribution(persona), u("baseline", 0, "traits"))
    reporting = persona.reporting if world.noisy else "typical"
    miss = miss_probability(world, persona)
    state = personas.draw(initial_states(persona.comorbidity), u("baseline", 0, "initial"))
    seen = visible(world, persona)
    truth = (persona, traits) if policy.privileged else None
    states, steps, decisions, observed = [state], [], [], []
    a1, a2, first, u_months, month = "continue", "standard", None, 0., 0.
    for k, step in enumerate(STEPS):
        phase = step.split("_")[0]
        if step == "preop_2":
            o1 = personas.draw(observation1(world, reporting, state), u("observation", 1, "decision1"))
            first = info1(seen, o1, truth)
            eligible = not state[4]
            a1, p1 = _choose(policy, 1, first, eligible, "continue", u("assignment", 1, "decision1"))
            decisions.append(dict(decision=1, month=month, action=a1, eligible=eligible, propensity=p1))
            observed.append(dict(decision=1, response=o1[0], toxicity=o1[1], symptoms=o1[2]))
        if step == "adjuvant_1":
            o2 = personas.draw(observation2(world, reporting, state), u("observation", 2, "decision2"))
            eligible = not state[4]
            a2, p2 = _choose(policy, 2, info2(first, a1, o2), eligible, "standard", u("assignment", 2, "decision2"))
            decisions.append(dict(decision=2, month=month, action=a2, eligible=eligible, propensity=p2))
            observed.append(dict(decision=2, residual=o2[0], toxicity=o2[1], symptoms=o2[2]))
        if phase == "preop":
            action = a1 if step != "preop_1" else "continue"
            attended = personas.draw(attendance(miss), u("clinical", k, "attendance"))
            intensity, multiplier = exposure(world, state, action, attended)
            move = personas.draw(burden_change(traits, state, intensity), u("clinical", k, "burden"))
            moved = apply_burden(state, move)
            x_new = personas.draw(toxicity_next(traits, state[2], multiplier), u("clinical", k, "toxicity"))
            fmove = personas.draw(function_change(traits, state[3], x_new), u("clinical", k, "function"))
            b0, b, _, f, e, risk = moved
            detail = dict(attended=attended, held=bool(state[2] and not state[4]), intensity=intensity,
                          burden=move, recurred=False)
            state = (b0, b, x_new, apply_function(f, fmove), e, risk)
        elif phase == "surgery":
            b0, b, x, f, e, risk = state
            if not e:
                risk, b = ("high" if b > 0 else "low"), 0
            x_new = personas.draw(toxicity_next(traits, x, 0.), u("clinical", k, "toxicity"))
            fmove = personas.draw(function_change(traits, f, x_new, 0. if e else .32), u("clinical", k, "function"))
            detail = dict(operated=not e, residual=risk == "high", recurred=False)
            state = (b0, b, x_new, apply_function(f, fmove), e, risk)
        else:
            multiplier = adjuvant_multiplier(state, a2, phase)
            x_new = personas.draw(toxicity_next(traits, state[2], multiplier), u("clinical", k, "toxicity"))
            recurred = personas.draw(recurrence(world, traits, state, a2, phase), u("clinical", k, "recurrence"))
            decline = escalation_decline(world, traits, state, a2, phase)
            fmove = personas.draw(function_change(traits, state[3], x_new, decline), u("clinical", k, "function"))
            b0, b, _, f, e, risk = state
            detail = dict(recurred=bool(recurred and not e), adjuvant=a2 if phase == "adjuvant" else None)
            state = (b0, b, x_new, apply_function(f, fmove), 1 if recurred else e, risk)
        month += MONTHS[phase]
        u_months += MONTHS[phase] * (state[3]/2) * (1 - state[4])
        steps.append(dict(step=step, month=month, toxicity=state[2], function=state[3], event=state[4], **detail))
        states.append(state)
    r24, recovered, event, function = outcome(state)
    return Trace(f"BA-{index:05d}", world.name, policy.name, persona, traits, tuple(steps), tuple(decisions),
                 tuple(observed), tuple(states),
                 dict(r24=r24, recovered=recovered, event=event, function=function, u_months=u_months))


def simulate_cohort(world, policy, seed, n):
    return [simulate_patient(world, policy, seed, i) for i in range(n)]
