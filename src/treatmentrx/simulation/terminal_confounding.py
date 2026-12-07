"""Non-randomized training cohorts for the unchanged terminal-benefit worlds.

Research only; every number is fictional. Protocol:
`docs/TERMINAL_CONFOUNDING_PROTOCOL_20261207.md`. Only treatment assignment
changes, so a policy's true value, the exact optimum and the particle trees of
the randomized worlds stay valid.

A `Record` carries no assignment probability, because real records do not. The
truth (`Draw.probability`, `Draw.hidden`) is returned separately and belongs to
the feedback module.

The hidden confounder U is fresh at every visit and is part of that visit's
outcome noise, whose SD stays 0.5. It therefore changes what the records
suggest and no policy's value.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random

from treatmentrx.simulation import terminal_benefit as original
from treatmentrx.simulation.terminal_revision import transition

NOISE_SD = .5


@dataclass(frozen=True)
class Scenario:
    """P(action 1) = expit(strength * severity - hidden_pull * U)."""
    strength: float
    hidden_pull: float = 0.
    hidden_noise: float = 0.


SCENARIOS = dict(moderate=Scenario(1.), randomized=Scenario(0.), poor_overlap=Scenario(1.75),
                 hidden=Scenario(1., 1., .25))


@dataclass(frozen=True)
class Record:
    patient_id: str
    histories: tuple
    actions: tuple

    @property
    def endpoint(self):
        return self.histories[4].biomarker


@dataclass(frozen=True)
class Draw:
    """`probability[i][t]` is the true P(action 1), given U where U exists."""
    records: tuple
    probability: tuple
    hidden: tuple
    noise: tuple


def severity(h, stage):
    """Sicker patients are intensified more often, and patients tend to stay on their last treatment."""
    persistence = .4*(2*h.previous - 1) if stage else 0.
    return -.8*math.tanh(h.biomarker/1.5) - .4*h.state - .3*h.x + persistence


def expit(v):
    return 1/(1 + math.exp(-v)) if v >= 0 else math.exp(v)/(1 + math.exp(v))


def generate(n, seed_value, target, scenario):
    """Every scenario consumes the same random numbers, so scenarios are paired patient by patient."""
    if type(n) is not int or n < 1 or scenario not in SCENARIOS or target.n_actions != 2:
        raise ValueError("Positive cohort size, known scenario and binary target required")
    s = SCENARIOS[scenario]
    rest = math.sqrt(NOISE_SD**2 - s.hidden_noise**2)
    rng = random.Random(seed_value)
    records, probability, hidden, noise = [], [], [], []
    for i in range(n):
        histories, actions, ps, us, es = [original.initial_history(rng)], [], [], [], []
        for t in range(4):
            u, choice, state, e = rng.gauss(0, 1), rng.random(), rng.random(), rng.gauss(0, 1)
            h = histories[-1]
            p = expit(s.strength*severity(h, t) - s.hidden_pull*u)
            a = int(choice < p)
            epsilon = s.hidden_noise*u + rest*e
            histories.append(transition(target, h, t, a, state, epsilon))
            actions.append(a)
            ps.append(p)
            us.append(u)
            es.append(epsilon)
        records.append(Record(f"{seed_value}:{i}", tuple(histories), tuple(actions)))
        probability.append(tuple(ps))
        hidden.append(tuple(us))
        noise.append(tuple(es))
    return Draw(tuple(records), tuple(probability), tuple(hidden), tuple(noise))
