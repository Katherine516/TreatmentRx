"""Four-decision terminal-only benchmark with an exact optimal-value reference.

Continuous biomarker noise is integrated analytically for the optimal rule, not
replaced by a mean state for arbitrary learned policies. All numbers are fictional.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
import math
import random

VERSION = "terminal-benefit-v1"
MONTHS = (0, 6, 12, 18, 24)
WORLDS = ("shared", "stage_varying", "nonlinear", "complementary", "delayed", "near_ties")
BASELINE = (-1.0, -0.5, 0.5, 1.0)
STREAMS = ("fixture", "pilot", "confirmation", "sensitivity")


def stream_seed(purpose, world, replicate, role):
    if purpose not in STREAMS or world not in WORLDS or type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid terminal-study seed namespace")
    if role not in ("train", "evaluation", "folds", "search", "forest"):
        raise ValueError("Unknown terminal-study seed role")
    key = f"{VERSION}/{purpose}/{world}/{replicate}/{role}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


@dataclass(frozen=True)
class Target:
    world: str = "shared"
    n_actions: int = 2
    version: str = VERSION

    def __post_init__(self):
        if self.world not in WORLDS or type(self.n_actions) is not int or self.n_actions not in (2, 3):
            raise ValueError("Unknown world/action menu")
        if self.version != VERSION:
            raise ValueError("Unknown target version")

    def contract(self):
        return dict(version=self.version, world=self.world, observation_months=MONTHS,
                    decision_months=MONTHS[:-1], n_actions=self.n_actions,
                    outcome="B24", direction="higher_is_better", estimand="E[B24^pi]",
                    intermediate_rewards=False, censoring=False, death=False,
                    assignment="known sequential uniform randomization",
                    clinical_release=False)


@dataclass(frozen=True)
class History:
    biomarker: float
    x: float
    y: float
    state: int
    previous: int

    def validate(self, target):
        if (any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                for v in (self.biomarker, self.x, self.y)) or
                self.x not in BASELINE or self.y not in BASELINE or
                type(self.state) is not int or self.state not in (-1, 1) or
                type(self.previous) is not int or self.previous not in range(target.n_actions)):
            raise ValueError("Invalid or out-of-domain predecision history")


@dataclass(frozen=True)
class Trajectory:
    patient_id: str
    histories: tuple[History, ...]
    actions: tuple[int, ...]
    probabilities: tuple[float, ...]
    months: tuple[int, ...] = MONTHS

    @property
    def endpoint(self):
        return self.histories[4].biomarker


def validate_cohort(cohort, target):
    if not cohort or len({p.patient_id for p in cohort}) != len(cohort):
        raise ValueError("Nonempty unique-patient cohort required")
    for p in cohort:
        if (not isinstance(p.patient_id, str) or not p.patient_id or p.months != MONTHS
                or len(p.histories) != 5 or len(p.actions) != 4 or len(p.probabilities) != 4):
            raise ValueError("Exactly five visits and four decisions required")
        for h in p.histories:
            h.validate(target)
        for t, (a, probability) in enumerate(zip(p.actions, p.probabilities)):
            if type(a) is not int or a not in range(target.n_actions):
                raise ValueError("Action outside the declared menu")
            if (isinstance(probability, bool) or not isinstance(probability, (int, float))
                    or not math.isfinite(probability) or
                    not math.isclose(probability, 1 / target.n_actions, abs_tol=1e-12)):
                raise ValueError("This profile requires known uniform randomization")
            if p.histories[t + 1].previous != a:
                raise ValueError("Treatment history is inconsistent")
            if (p.histories[t + 1].x, p.histories[t + 1].y) != (p.histories[0].x, p.histories[0].y):
                raise ValueError("Baseline covariates changed")


def _validate_decision(target, stage, action):
    if type(stage) is not int or stage not in range(4):
        raise ValueError("No treatment decision at month 24")
    if type(action) is not int or action not in range(target.n_actions):
        raise ValueError("Infeasible action")


def increment(target, h, stage, action):
    """Synthetic transition mean; training modules must never call this function."""
    _validate_decision(target, stage, action)
    x, y, z = h.x, h.y, h.state
    effect = .55 * x + .25 * z
    if target.world == "stage_varying":
        effect = (1, -1, 1, -1)[stage] * (.8 * x + .35 * y) + .15 * z
    elif target.world == "nonlinear":
        effect = 1.2 * x * y + .7 * (x * x - .625) + .2 * z
    elif target.world == "complementary":
        effect = .8 * x if x < 0 else 1.1 * y * z
    elif target.world == "delayed":
        effect = .7 + .2 * x + .15 * z
    elif target.world == "near_ties":
        effect *= .04
    # Reference action is zero. A third fictional action is a separate exposure.
    treatment = 0.0 if action == 0 else effect if action == 1 else -.6 * effect + .1 * y
    carryover = -1.4 * (h.previous != 0) if target.world == "delayed" else 0.0
    return .12 * x + .08 * y + .15 * z + treatment + carryover


def state_probability(target, h, action):
    # Treatment changes future tailoring histories in every world.
    scale = .04 if target.world == "near_ties" else 1.
    return .5 + .12 * h.state + .08 * h.x + scale * (.10 * (action == 1) - .08 * (action == 2))


def transition(target, h, stage, action, uniform, noise):
    _validate_decision(target, stage, action)
    return History(h.biomarker + increment(target, h, stage, action) + noise,
                   h.x, h.y, 1 if uniform < state_probability(target, h, action) else -1, action)


def initial_history(rng):
    return History(rng.gauss(0, 1), rng.choice(BASELINE), rng.choice(BASELINE), rng.choice((-1, 1)), 0)


def generate(n, seed, target=Target()):
    if type(n) is not int or n < 1:
        raise ValueError("Positive integer cohort size required")
    rng = random.Random(seed)
    cohort = []
    for i in range(n):
        history = [initial_history(rng)]
        actions = []
        for t in range(4):
            a = rng.randrange(target.n_actions)
            actions.append(a)
            history.append(transition(target, history[-1], t, a, rng.random(), rng.gauss(0, .5)))
        cohort.append(Trajectory(f"{seed}:{i}", tuple(history), tuple(actions), (1 / target.n_actions,) * 4))
    validate_cohort(cohort, target)
    return tuple(cohort)


@lru_cache(maxsize=None)
def optimal_intercept(target, stage, x, y, state, previous):
    if stage == 4:
        return 0.0
    h = History(0., x, y, state, previous)
    return max(oracle_values(target, h, stage))


def oracle_values(target, h, stage):
    _validate_decision(target, stage, 0)
    values = []
    for a in range(target.n_actions):
        p = state_probability(target, h, a)
        future = sum(prob * optimal_intercept(target, stage + 1, h.x, h.y, z, a)
                     for z, prob in ((1, p), (-1, 1 - p)))
        values.append(h.biomarker + increment(target, h, stage, a) + future)
    return tuple(values)


@dataclass(frozen=True)
class Oracle:
    target: Target

    def choose(self, histories, stage):
        return [max(range(self.target.n_actions), key=lambda a: oracle_values(self.target, h, stage)[a])
                for h in histories]


def exact_optimal_value(target):
    # E[B0]=0; all 32 baseline/state combinations have equal probability.
    return sum(optimal_intercept(target, 0, x, y, z, 0)
               for x in BASELINE for y in BASELINE for z in (-1, 1)) / 32


def rollout(policies, target, n, seed):
    """Independent intervention trajectories, paired by exogenous random draws."""
    if type(n) is not int or n < 2:
        raise ValueError("At least two evaluation patients required")
    rng = random.Random(seed)
    initial = [initial_history(rng) for _ in range(n)]
    uniforms = [[rng.random() for _ in range(n)] for _ in range(4)]
    noises = [[rng.gauss(0, .5) for _ in range(n)] for _ in range(4)]
    outcomes = {}
    for name, policy in policies.items():
        histories = list(initial)
        for t in range(4):
            actions = policy.choose(histories, t)
            if len(actions) != n:
                raise ValueError("Policy returned the wrong number of actions")
            if any(isinstance(a, bool) or a not in range(target.n_actions) for a in actions):
                raise ValueError("Policy returned a noninteger or infeasible action")
            histories = [transition(target, h, t, int(a), u, e)
                         for h, a, u, e in zip(histories, actions, uniforms[t], noises[t])]
        outcomes[name] = [h.biomarker for h in histories]
    return outcomes
