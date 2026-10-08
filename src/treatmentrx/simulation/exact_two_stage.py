"""Finite, rational two-stage reference laboratory. No clinical interpretation.

Path enumeration and Bellman summation are separate evaluators. Outcomes are
averaged AFTER clamping. Death is observed and absorbing; observation loss
changes the available record, never the complete utility or clinical RNG.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
import random

ACTIONS = (0, 1)


@dataclass(frozen=True)
class World:
    name: str
    stochastic: bool = True
    death: bool = False
    loss: bool = False
    weak_support: bool = False
    near_tie: bool = False
    baseline_b_per1000: int | None = None
    terminal_b_per1000: int = 500
    state_dependent_loss: bool = False
    switching: bool = False

    def __post_init__(self):
        for p in (self.baseline_b_per1000, self.terminal_b_per1000):
            if p is not None and (type(p) is not int or not 0 < p < 1000):
                raise ValueError("Assignment probabilities must be integer thousandths in (0,1000)")

    def baseline_probability(self, h):
        if self.baseline_b_per1000 is not None and h == 1:
            return F(self.baseline_b_per1000, 1000)
        return F(1, 50) if self.weak_support and h == 1 else F(1, 2)

    def high_probability(self, h, action):
        return F(1 + 2*action, 4) if self.stochastic else F(action)

    def death_probability(self, h, action):
        return F(1 + action, 10) if self.death else F(0)

    def observation_probability(self, h, action, state=None):
        if self.state_dependent_loss:
            if state not in ACTIONS:
                raise ValueError("State required for informative-loss sensitivity world")
            return F(4 if state else 19, 20)
        return F(13 + 3*(1-h) - action, 20) if self.loss else F(1)

    def immediate(self, h, action):
        # With stochastic transitions, +0.125 removes the h=0 action gap.
        return F(4 - 2*action + h, 10) + (F(1, 8) if self.near_tie and action == 0 else 0)

    def terminal_atoms(self, h, state, action):
        center = F(2 + 5*state + action*(1+state) + h, 10)
        if self.switching:
            center = F(2 + 4*state + h, 10) + action*F((2*state-1)*(1+2*h), 10)
        noise = ((F(-1, 5), F(1, 2)), (F(1, 5), F(1, 2))) if self.stochastic else ((F(0), F(1)),)
        return tuple((max(F(0), min(F(1), center+e)), p) for e, p in noise)


WORLDS = (
    World("deterministic", stochastic=False),
    World("stochastic_clamped"),
    World("death_and_loss", death=True, loss=True),
    World("near_tie", near_tie=True),
    World("weak_support", death=True, loss=True, weak_support=True),
)


def continuation(h, state):
    """Externally fixed policy, NOT an estimated optimal policy."""
    return state


def paths(world, h, action):
    """Enumerate complete potential paths including separate observation events."""
    immediate = world.immediate(h, action)
    death = world.death_probability(h, action)
    if death:
        yield death, immediate-1, immediate-1, "death"
    high = world.high_probability(h, action)
    for state, chance in ((0, 1-high), (1, high)):
        observed = world.observation_probability(h, action, state)
        for reward, outcome_chance in world.terminal_atoms(h, state, continuation(h, state)):
            mass = (1-death)*chance*outcome_chance
            for retained, retention_chance in ((True, observed), (False, 1-observed)):
                if mass*retention_chance:
                    yield mass*retention_chance, immediate+reward, immediate+(reward if retained else 0), "observed" if retained else "lost"


def enumerated_values(world):
    values = {}
    for h in ACTIONS:
        for action in ACTIONS:
            branches = list(paths(world, h, action))
            if sum(x[0] for x in branches) != 1:
                raise AssertionError("Reference path probabilities do not sum to one")
            values[(0, h, -1, action)] = sum(p*y for p, y, _, _ in branches)
        for state in ACTIONS:
            for action in ACTIONS:
                values[(1, h, state, action)] = sum(y*p for y, p in world.terminal_atoms(h, state, action))
    return values


def bellman_values(world):
    """Independent recursion; never calls the path enumerator."""
    values = {}
    for h in ACTIONS:
        for state in ACTIONS:
            for action in ACTIONS:
                values[(1, h, state, action)] = sum(y*p for y, p in world.terminal_atoms(h, state, action))
        for action in ACTIONS:
            p = world.high_probability(h, action)
            future = (1-p)*values[(1, h, 0, 0)] + p*values[(1, h, 1, 1)]
            d = world.death_probability(h, action)
            values[(0, h, -1, action)] = world.immediate(h, action)-d+(1-d)*future
    return values


@dataclass(frozen=True)
class Record:
    identity: str
    h: int
    action: int
    immediate: float
    dead: bool
    observed: bool
    state: int | None
    next_action: int | None
    terminal: float | None

    def __post_init__(self):
        if not self.identity or self.h not in ACTIONS or self.action not in ACTIONS:
            raise ValueError("Invalid patient/action identity")
        if self.dead and self.observed:
            raise ValueError("No visit follows death")
        if self.observed:
            if self.state not in ACTIONS or self.next_action not in ACTIONS or self.terminal is None:
                raise ValueError("Observed continuation must be complete")
        elif any(x is not None for x in (self.state, self.next_action, self.terminal)):
            raise ValueError("Unobserved future cannot enter estimation")


def cohort(world, n, seed, role):
    if type(n) is not int or n < 1 or type(seed) is not int or seed < 0:
        raise ValueError("Positive size and nonnegative integer seed required")
    clinical, observation = random.Random(seed), random.Random(seed+901000000)
    rows = []
    for i in range(n):
        h = int(clinical.random() < .5)
        a = int(clinical.random() < world.baseline_probability(h))
        dead = clinical.random() < world.death_probability(h, a)
        s, b, y = None, None, None
        seen = False
        if not dead:
            s = int(clinical.random() < world.high_probability(h, a))
            b = int(clinical.random() < world.terminal_b_per1000/1000)
            atoms = world.terminal_atoms(h, s, b)
            u, cumulative = clinical.random(), 0.
            for reward, p in atoms:
                cumulative += float(p)
                if u < cumulative:
                    y = float(reward)
                    break
            seen = observation.random() < world.observation_probability(h, a, s)
            if not seen:
                s, b, y = None, None, None
        rows.append(Record(f"{role}-{seed}-{i}", h, a, float(world.immediate(h, a)), dead, seen, s, b, y))
    return rows
