"""Common draws and a time-stamped patient/clinician adapter for E4."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from followup.choice import receipt
from followup.cohort import draw, tables
from followup.worlds import B, STATES, transition
from patient_agents import sequential as seq
from patient_agents.world import TRAIT_CELLS
from selection_timing.policies import ACCEPTANCE

DAYS = 180
DELAYS = (0, 7, 30, 90, DAYS)
WORLDS = ("S1", "S3", "S5")
MISSING = .10


@lru_cache(None)
def tolerance():
    cdf = np.zeros((len(TRAIT_CELLS), 12, 2, 12))
    for j, trait in enumerate(TRAIT_CELLS):
        for k, state in enumerate(STATES):
            for a in range(2):
                for nxt, prob in transition("S5", trait, state, a):
                    cdf[j,k,a,STATES.index(nxt)] += prob
    np.testing.assert_allclose(cdf.sum(axis=-1), 1., atol=1e-12)
    return cdf.cumsum(axis=-1)


class Draws:
    """Keep followup.cohort's RNG order to permit pathwise control checks."""
    def __init__(self, seed, n):
        rng = np.random.default_rng(seed)
        profiles, masses, traits, starts, _ = tables()
        idx = draw(masses, rng.random(n))
        self.trait = draw(traits[idx], rng.random(n))
        self.initial = draw(starts[idx], rng.random(n))
        self.assignment, self.accept, self.movement, self.patient = rng.random((4,4,n))
        self.preference = rng.random(n)
        self.noise = rng.normal(0., seq.NOISE, n)
        self.change = rng.integers(1, DAYS+1, size=(4,n))
        self.delay = rng.choice(DELAYS, size=(4,n))
        self.missing = rng.random((4,n)) < MISSING
        self.persona = np.array([[p.age_band == "50_plus", p.comorbidity == "some",
                                  p.fitness == "high", p.activity == "high", p.support == "limited"]
                                 for p in profiles], dtype=float)[idx]
        self.classes = (self.persona @ (2**np.arange(5))).astype(int)*len(TRAIT_CELLS)+self.trait


@dataclass
class View:
    """At the decision time, reconciled results exist for earlier visits only."""
    persona: np.ndarray
    reports: list = field(default_factory=list)
    functions: list = field(default_factory=list)
    orders: list = field(default_factory=list)
    received: list = field(default_factory=list)
    reconciled: list = field(default_factory=list)
    ages: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    assessed: list = field(default_factory=list)
    issued: list = field(default_factory=list)

    def variables(self, t):
        d, f = self.reports[t], self.functions[t]
        prev = self.received[t-1] if t else np.zeros_like(f)
        fell = f < self.functions[t-1] if t else np.zeros_like(f, dtype=bool)
        return d, f, prev, fell

    def usual(self, t):
        d, _, _, fell = self.variables(t)
        return np.where(d == 2, 0., np.where(d == 1, np.where(fell,.35,.75),.15))

    def features(self, t, belief, persona):
        d, f, prev, fell = self.variables(t)
        active = (d == 1).astype(float) if belief is None else belief
        relapse = active * (self.reports[t-1] == 0) if t else np.zeros_like(active)
        share = np.mean(self.received[:t], axis=0) if t else np.zeros_like(active)
        x = np.column_stack((active, f/3, fell, prev, relapse, share))
        return np.column_stack((x, self.persona)) if persona else x


def observe(t, now, before, age, absent, change):
    # Each interval has at most one disease change, uniform on days 1..180.
    # An absent report falls back to the reconciled previous visit.
    current = (now == 2) | (t == 0)
    missing = absent & ~current
    age = np.where(current, 0, np.where(missing, DAYS, age))
    assessed = t*DAYS - age
    issued = np.where(missing, (t-1)*DAYS+1, t*DAYS)
    reported = np.where(change <= DAYS-age, now, before)
    if np.any((assessed > issued) | (issued > t*DAYS)):
        raise ValueError("A future result entered the observation")
    return reported, age, missing, assessed, issued


@dataclass
class Run:
    view: View
    events: list
    truth: np.ndarray
    states: np.ndarray
    endpoint: np.ndarray

    def outcomes(self):
        state = self.states[-1]
        return dict(value=B[state], advanced=(state//4 == 2).astype(float),
                    function=state%4, controlled=(state//4 == 0).astype(float))


def simulate(draws, world, policy=None, delay=None, mode="F0"):
    if world not in WORLDS or (delay is not None and (world != "S3" or delay not in DELAYS)):
        raise ValueError("Unknown observation setting")
    kernel = tolerance() if world == "S5" else tables()[-1]
    state = draws.initial
    view = View(draws.persona)
    states, events = [state], []
    decide = receipt(mode)
    for t in range(4):
        now = state//4
        if t:
            view.reconciled.append(states[t-1]//4)
        age = draws.delay[t] if world == "S3" and delay is None else np.full(len(now), delay or 0)
        absent = draws.missing[t] & (world == "S3" and delay is None)
        before = view.reconciled[-1] if t else now
        report, age, missing, assessed, issued = observe(t, now, before, age, absent, draws.change[t])
        view.reports.append(report)
        view.ages.append(age)
        view.missing.append(missing)
        view.assessed.append(assessed)
        view.issued.append(issued)
        view.functions.append(state%4)
        can = report != 2
        p = view.usual(t)
        usual = (draws.assignment[t] < p).astype(int)
        advice = np.full(len(now), -1)
        blocked = np.zeros_like(can)
        if policy is not None:
            action, blocked = policy(view, t)
            if action.shape != now.shape or not np.isin(action, (0,1)).all():
                raise ValueError("Invalid advice")
            advice[can] = action[can]
        followed = (advice >= 0) & (draws.accept[t] < ACCEPTANCE)
        order = np.where(followed, advice, usual)
        _, _, prev, fell = view.variables(t)
        received = decide(order, prev, fell, draws.preference, draws.patient[t])
        if (order[~can] != 0).any() or np.any(received > order):
            raise ArithmeticError("Infeasible order or receipt")
        view.orders.append(order)
        view.received.append(received)
        events.append(dict(advice=advice, accepted=followed, veto=blocked & can, order=order,
                           received=received, changed=can & (advice >= 0) & (advice != (report == 1))))
        state = draw(kernel[draws.trait,state,received], draws.movement[t])
        states.append(state)
    return Run(view, events, np.asarray(states[:-1])//4, np.asarray(states), B[state]+draws.noise)


def simple(view, t):
    action = view.reports[t] == 1
    return action, np.zeros_like(action)
