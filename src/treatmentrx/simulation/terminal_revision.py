"""Additional terminal-benefit stress worlds; the original benchmark is unchanged."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
import random

from treatmentrx.simulation import terminal_benefit as original

WORLDS = original.WORLDS + ("stage_specialists", "region_specialists")
VERSION = "terminal-revision-v1"


def seed(phase, world, n, replicate, role):
    if phase not in ("fixture", "development", "sensitivity", "independent") or world not in WORLDS:
        raise ValueError("Invalid revision seed namespace")
    if type(n) is not int or n < 1 or type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid dataset identity")
    if role not in ("train", "fit", "backward", "headroom", "evaluation", "profiles"):
        raise ValueError("Unknown revision seed role")
    key = f"{VERSION}/{phase}/{world}/{n}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


@dataclass(frozen=True)
class StressTarget:
    world: str
    n_actions: int = 2
    version: str = VERSION

    def __post_init__(self):
        if self.world not in WORLDS[-2:] or self.n_actions != 2 or self.version != VERSION:
            raise ValueError("Unknown binary revision stress world")

    def contract(self):
        return dict(original.Target().contract(), world=self.world, version=self.version)


def target_for(world):
    return original.Target(world) if world in original.WORLDS else StressTarget(world)


def increment(target, h, stage, action):
    if target.world in original.WORLDS:
        return original.increment(target, h, stage, action)
    original._validate_decision(target, stage, action)
    if target.world == "stage_specialists":
        effect = (.8*h.x + .3*h.state if stage < 2 else
                  1.2*h.x*h.y + .6*(h.x*h.x-.625) - .2*h.state)
    else:
        effect = (-.9*h.y + .2*h.state if h.x < 0 else
                  .9*h.y*h.state + .4*(abs(h.x) > .5) - .2)
    return .12*h.x + .08*h.y + .15*h.state + action*effect


def transition(target, h, stage, action, uniform, noise):
    if target.world in original.WORLDS:
        return original.transition(target, h, stage, action, uniform, noise)
    return original.History(h.biomarker+increment(target, h, stage, action)+noise,
                            h.x, h.y, 1 if uniform < original.state_probability(target, h, action) else -1, action)


def generate(n, seed_value, target):
    if target.world in original.WORLDS:
        return original.generate(n, seed_value, target)
    rng = random.Random(seed_value)
    rows = []
    for i in range(n):
        histories, actions = [original.initial_history(rng)], []
        for t in range(4):
            a = rng.randrange(2)
            actions.append(a)
            histories.append(transition(target, histories[-1], t, a, rng.random(), rng.gauss(0, .5)))
        rows.append(original.Trajectory(f"{seed_value}:{i}", tuple(histories), tuple(actions), (.5,)*4))
    original.validate_cohort(rows, target)
    return tuple(rows)


@lru_cache(maxsize=None)
def intercept(target, stage, x, y, z, previous):
    if stage == 4:
        return 0.
    return max(values(target, original.History(0., x, y, z, previous), stage))


def values(target, h, stage):
    original._validate_decision(target, stage, 0)
    out = []
    for a in (0, 1):
        p = original.state_probability(target, h, a)
        future = p*intercept(target, stage+1, h.x, h.y, 1, a) + (1-p)*intercept(target, stage+1, h.x, h.y, -1, a)
        out.append(h.biomarker+increment(target, h, stage, a)+future)
    return tuple(out)


@dataclass(frozen=True)
class Oracle:
    target: object

    def choose(self, histories, stage):
        return [int(values(self.target, h, stage)[1] > values(self.target, h, stage)[0]) for h in histories]


def exact_value(target):
    return sum(intercept(target, 0, x, y, z, 0)
               for x in original.BASELINE for y in original.BASELINE for z in (-1, 1))/32
