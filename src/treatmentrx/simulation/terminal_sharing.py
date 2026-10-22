"""Four-decision terminal benchmark with a continuous stage-heterogeneity dial.

kappa scales how much the treatment effect departs from a common-across-stages
effect: 0 is exactly shared, 1 reverses the departure between early and late
stages. omitted adds a modifier (x*y) that no linear Y-tailored learner can
represent, standing in for an uncertain disease model. All numbers are fictional.

Every learned policy studied here acts on (stage, x, y, state, previous) only and
the state transition never reads the biomarker, so policy values are computed by
exact finite-state recursion: there is no rollout Monte Carlo error anywhere.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
import random

from treatmentrx.simulation import terminal_benefit as original

VERSION = "terminal-sharing-v1"
# Early/late reversal; sums to zero, so a shared fit sees only the common effect.
SIGNS = (1, 1, -1, -1)
UNIFORM = (.25, .25, .25, .25)
# "New patients": a population that over-represents high x and low y. Selection
# never sees it; it is used only to score frozen policies.
SHIFTED_X = (.1, .2, .3, .4)
SHIFTED_Y = (.4, .3, .2, .1)
# The omitted modifier is either the same at every stage or reverses with SIGNS.
MODIFIERS = ("constant", "stage_varying")


@dataclass(frozen=True)
class SharingTarget:
    kappa: float = 0.0
    omitted: float = 0.0
    n_actions: int = 2
    world: str = "sharing"
    version: str = VERSION
    modifier: str = "constant"

    def __post_init__(self):
        for v in (self.kappa, self.omitted):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 2:
                raise ValueError("kappa and omitted must be finite values in [0, 2]")
        if (self.n_actions != 2 or self.world != "sharing" or self.version != VERSION
                or self.modifier not in MODIFIERS):
            raise ValueError("Unknown sharing target")

    def contract(self):
        return dict(original.Target().contract(), world=self.world, version=self.version,
                    kappa=self.kappa, omitted=self.omitted, modifier=self.modifier)


def increment(target, h, stage, action):
    """Synthetic transition mean; training modules must never call this function."""
    original._validate_decision(target, stage, action)
    common = .3 + .5*h.x + .25*h.state
    departure = SIGNS[stage] * (.2 + .6*h.x - .5*h.y)
    shape = SIGNS[stage] if target.modifier == "stage_varying" else 1
    effect = common + target.kappa*departure + target.omitted*shape*h.x*h.y
    return .12*h.x + .08*h.y + .15*h.state + action*effect


def transition(target, h, stage, action, uniform, noise):
    return original.History(h.biomarker + increment(target, h, stage, action) + noise, h.x, h.y,
                            1 if uniform < original.state_probability(target, h, action) else -1, action)


def generate(n, seed, target):
    if type(n) is not int or n < 1:
        raise ValueError("Positive integer cohort size required")
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        histories, actions = [original.initial_history(rng)], []
        for t in range(4):
            a = rng.randrange(2)
            actions.append(a)
            histories.append(transition(target, histories[-1], t, a, rng.random(), rng.gauss(0, .5)))
        rows.append(original.Trajectory(f"{seed}:{i}", tuple(histories), tuple(actions), (.5,)*4))
    original.validate_cohort(rows, target)
    return tuple(rows)


def _next(target, stage, x, y, z, prior, action, future):
    h = original.History(0., x, y, z, prior)
    p = original.state_probability(target, h, action)
    return increment(target, h, stage, action) + p*future(stage+1, x, y, 1, action) + (1-p)*future(stage+1, x, y, -1, action)


@lru_cache(maxsize=None)
def optimal_intercept(target, stage, x, y, z, prior):
    if stage == 4:
        return 0.
    return max(_next(target, stage, x, y, z, prior, a, lambda *k: optimal_intercept(target, *k)) for a in (0, 1))


def optimal_action(target, stage, x, y, z, prior):
    q = [_next(target, stage, x, y, z, prior, a, lambda *k: optimal_intercept(target, *k)) for a in (0, 1)]
    return int(q[1] > q[0])


def _population(weights_x, weights_y):
    for w in (weights_x, weights_y):
        if len(w) != 4 or any(v < 0 for v in w) or not math.isclose(sum(w), 1, abs_tol=1e-12):
            raise ValueError("Baseline weights must be a distribution over the four levels")
    return [(wx*wy*.5, x, y, z) for x, wx in zip(original.BASELINE, weights_x)
            for y, wy in zip(original.BASELINE, weights_y) for z in (-1, 1)]


def optimal_value(target, weights_x=UNIFORM, weights_y=UNIFORM):
    # E[B0] = 0, so E[B24] is the expected sum of increments.
    return sum(w*optimal_intercept(target, 0, x, y, z, 0) for w, x, y, z in _population(weights_x, weights_y))


def policy_value(target, table, weights_x=UNIFORM, weights_y=UNIFORM):
    """Exact E[B24] for a policy given as table[stage][(x, y, z, prior)] -> action."""
    if len(table) != 4:
        raise ValueError("A policy table needs all four decisions")
    memo = {}

    def value(stage, x, y, z, prior):
        if stage == 4:
            return 0.
        key = (stage, x, y, z, prior)
        if key not in memo:
            action = table[stage][(x, y, z, prior)]
            if type(action) is not int or action not in (0, 1):
                raise ValueError("Policy table action outside the menu")
            memo[key] = _next(target, stage, x, y, z, prior, action, value)
        return memo[key]
    return sum(w*value(0, x, y, z, 0) for w, x, y, z in _population(weights_x, weights_y))


STATES = tuple((x, y, z, prior) for x in original.BASELINE for y in original.BASELINE
               for z in (-1, 1) for prior in (0, 1))


def canonical_histories():
    """One biomarker-free history per discrete state, in STATES order."""
    return [original.History(0., x, y, z, prior) for x, y, z, prior in STATES]


def policy_table(policy):
    histories = canonical_histories()
    return tuple({s: int(a) for s, a in zip(STATES, policy.choose(histories, t))} for t in range(4))


def oracle_table(target):
    return tuple({s: optimal_action(target, t, *s) for s in STATES} for t in range(4))
