"""Fictional one-decision engineering world, NOT a breast cancer efficacy model.

The breast project uses this only to exercise a future research interface.
Three abstract regimen/dose labels have invented effects and no drug mapping.
Population, assignment, benefit, toxicity and observation have separate streams.
Exact expectations average toxicity, not a realized patient's counterfactuals.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from treatmentrx.simulation.population.streams import stream

VERSION = "breast-engineering-fixture-v1"
ACTIONS = ("fictional_A_low", "fictional_A_high", "fictional_B")
STATES = ((0, 0), (0, 1), (1, 0), (1, 1))
WORLDS = ("homogeneous", "effect_modification", "weak_support", "missing_followup")
TARGET = "invented_terminal_marker_minus_0.5_times_toxicity"


def validate_world(world):
    if world not in WORLDS:
        raise ValueError("Unknown engineering world")


def validate_state_action(state, action):
    if state not in STATES or any(type(x) is not int for x in state) or type(action) is not int or action not in range(3):
        raise ValueError("Invalid fictional state/action")


def population(world):
    validate_world(world)
    # A declared joint distribution, never reconstructed from SEER marginals.
    return (.35, .15, .20, .30)


def assignment(world, state):
    validate_world(world)
    validate_state_action(state, 0)
    return (.49, .02, .49) if world == "weak_support" and state == (1, 1) else (1/3, 1/3, 1/3)


def observation(world, state, action):
    validate_world(world)
    validate_state_action(state, action)
    return .55 if world == "missing_followup" and state[1] and action == 1 else .9 if world == "missing_followup" else 1.


def mean_benefit(world, state, action):
    validate_world(world)
    validate_state_action(state, action)
    x, z = state
    base = .5 + .2*x - .2*z
    effect = (0., .3, .1)[action]
    if world != "homogeneous":
        effect = (0., .1 + .65*x - .45*z + .6*x*z, .45*z - .3*x)[action]
    return base + effect


def toxicity(state, action):
    validate_state_action(state, action)
    return (.05, .25 + .15*state[1], .10)[action]


def mean_utility(world, state, action):
    return mean_benefit(world, state, action) - .5*toxicity(state, action)


@dataclass(frozen=True)
class Row:
    patient_id: str
    state: tuple[int, int]
    action: int
    assignment_probability: float
    observation_probability: float
    utility: float | None

    def __post_init__(self):
        validate_state_action(self.state, self.action)
        if not isinstance(self.patient_id, str) or not self.patient_id:
            raise ValueError("Patient identity required")
        for p in (self.assignment_probability, self.observation_probability):
            if type(p) not in (int, float) or not math.isfinite(p) or not 0 < p <= 1:
                raise ValueError("Known design probability must be in (0,1]")
        if self.utility is not None and (type(self.utility) not in (int, float) or not math.isfinite(self.utility)):
            raise ValueError("Observed utility must be finite; missing is None")


def generate(world, n, seed):
    validate_world(world)
    if type(n) is not int or n < 1 or type(seed) is not int or seed < 0:
        raise ValueError("Positive sample size and nonnegative seed required")
    rows = []
    for i in range(n):
        def rng(layer, kind):
            return stream(VERSION + ":" + world, seed, i, layer, event_kind=kind)
        u = rng("population", "joint_state").random()
        c = 0.
        for state, mass in zip(STATES, population(world)):
            c += mass
            if u < c:
                break
        u, c = rng("assignment", "action").random(), 0.
        probs = assignment(world, state)
        for action, mass in enumerate(probs):
            c += mass
            if u < c:
                break
        marker = mean_benefit(world, state, action) + rng("clinical", "marker_noise").gauss(0, .4)
        harm = rng("clinical", "toxicity").random() < toxicity(state, action)
        observed = rng("observation", "followup").random() < observation(world, state, action)
        rows.append(Row(f"synthetic-{world}-{seed}-{i}", state, action, probs[action],
                        observation(world, state, action), marker - .5*harm if observed else None))
    return tuple(rows)


def exact_value(world, actions):
    """Finite population integration; no Monte Carlo reference error."""
    if len(actions) != len(STATES):
        raise ValueError("Policy must cover all fictional states")
    return sum(p * mean_utility(world, s, a) for p, s, a in zip(population(world), STATES, actions))


def oracle_policy(world):
    return tuple(max(range(3), key=lambda a: (mean_utility(world, s, a), -a)) for s in STATES)
