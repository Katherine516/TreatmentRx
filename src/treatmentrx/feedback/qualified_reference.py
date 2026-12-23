"""Integrated reference values for the RA generator, under two dropout targets.

`ra_cohort.oracle_action_value` is a mean-path recursion: it evaluates the
noise-free clamped outcome and follows the conditional-mean transition. Its
docstring already says that is not the stochastic value. This module computes
the value the generator defines for an explicitly chosen continuation. Reference
integration and matching the continuation target are separate requirements.

**What is integrated, and how.**

* At the terminal block the expectation is exact. The outcome is
  `clamp(f(X) + tau_a(X) + e, 0, 1)` with `e ~ N(0, sd^2)`, and the mean of a
  clamped normal has a closed form, so no simulation is involved.
* One stage back it is Monte Carlo over the outcome noise and the four
  transition noises, with the continuation evaluated exactly. Every action at a
  given state uses the same random sequence (common random numbers), so the
  standard error of a contrast is the spread of paired differences and is
  usually far smaller than either value's.
* Two stages back it is nested Monte Carlo. The inner maximum over noisy
  estimates is biased upward by an amount of the order of the inner standard
  error; the reported standard error covers the outer draws only and says so in
  `method`. The default serving contract requires a completed line plus an
  explicit pending decision; it does not automatically append that decision.
  Stage 0 still requires qualification for whole-horizon research.

**Two dropout targets, reported side by side.** The generator lets a patient
leave after any non-terminal stage with `dropout_probability(X, Y, A)`, which is
response-dependent and higher on the burdensome infusion arms.

* `complete_followup` is the value had the patient stayed in care. It is what
  an IPCW-weighted Q-function estimates (invariant 43 records the same
  distinction for the doubly robust value).
* `retained` is the value a patient accrues when reward stops at dropout. It is
  the target `oracle_action_value` and `rollout_value` describe.

They differ most on the arms whose dropout is arm-dependent, which is where
the pipeline diagnostic's stage-1 misses concentrate. Which one is the clinical
estimand is a decision for the people who own the protocol
(`docs/OPEN_CLINICAL_DECISIONS.md`), so neither is privileged here.

**Continuation identity.** By default continuation maximises over the whole arm
menu. Supplying `FrozenContinuation` evaluates that identified policy instead;
full forward paths avoid the nested-max bias at stage 0. `freeze_q_policy`
captures a fitted greedy policy's coefficients and menu. Reference values record
which continuation was used. This describes the synthetic generator only.
"""

from __future__ import annotations

import math
import random
import hashlib
import json
from dataclasses import dataclass

from treatmentrx.simulation import ra_cohort as rc
from treatmentrx.simulation.population.streams import canonical_seed

COMPLETE_FOLLOWUP = "complete_followup"
RETAINED = "retained"
TARGETS = (COMPLETE_FOLLOWUP, RETAINED)

# 400 paired draws put the stage-1 contrast's Monte Carlo SE at or below about
# 0.0009 on the 2026-10-08 pipeline diagnostic (169 stage-1 patients), against
# served interval half-widths near 0.04. Raise it before reading differences
# smaller than a few thousandths.
DEFAULT_DRAWS = 400
DEFAULT_INNER_DRAWS = 64

_SQRT2 = math.sqrt(2.0)
_INV_SQRT_2PI = 1.0 / math.sqrt(2.0 * math.pi)


@dataclass(frozen=True)
class World:
    """The generator settings the reference integrates under."""

    curvature: float = rc.DEFAULT_CURVATURE
    blip_modifier: float = rc.DEFAULT_BLIP_MODIFIER
    transition_alt_curve: float = 0.0
    retention_scenario: str = "baseline"


DEFAULT_WORLD = World()


def world_dropout(features, outcome, arm, stage, world=DEFAULT_WORLD):
    from treatmentrx.simulation.retention_worlds import dropout_probability
    return dropout_probability(features, outcome, arm, stage, world.retention_scenario)


def world_transition(features, arm, outcome, rng, world=DEFAULT_WORLD):
    """Opt-in nonlinear transition stress, shared by generator and reference.

    Kept outside estimation. Zero leaves the historical dynamics bit-for-bit
    unchanged; a positive curve violates the fitted linear transition mean.
    """
    following = rc.transition(features, arm, outcome, rng)
    if world.transition_alt_curve and arm in rc.HEPATOTOXIC_ARMS:
        following["alt"] = rc.clamp(following["alt"]+world.transition_alt_curve*((features["alt"]-40)/40)**2,5.,200.)
    return following


@dataclass(frozen=True)
class ReferenceValue:
    value: float
    monte_carlo_se: float
    draws: int
    method: str  # "exact", "monte_carlo" or "nested_monte_carlo_outer_se_only"
    continuation_id: str = "optimal_unconstrained"


@dataclass(frozen=True)
class FrozenContinuation:
    """An explicitly identified deterministic future policy on a declared menu.

    Generic callers own freezing their callable. `freeze_q_policy` captures
    coefficients and basis functions, so later refits cannot change its actions.
    """

    policy_id: str
    policy: object
    arms: tuple[str, ...] = rc.TREATMENT_ARMS

    def __post_init__(self):
        if not isinstance(self.policy_id, str) or not self.policy_id.strip() or not callable(self.policy):
            raise ValueError("A frozen continuation needs a callable and an explicit identity")
        if not isinstance(self.arms, tuple) or not self.arms or len(set(self.arms)) != len(self.arms) or any(a not in rc.TREATMENT_ARMS for a in self.arms):
            raise ValueError("Frozen continuation must declare a unique known action menu")

    def __call__(self, features, stage):
        chosen = self.policy(dict(features), stage)
        if chosen not in self.arms:
            raise ValueError("Frozen continuation chose an action outside its declared menu")
        return chosen


def freeze_q_policy(model) -> FrozenContinuation:
    """Snapshot an unconstrained, greedy Q policy without retaining a live model.

    Boundaries remain those learned by this particular fit. This does not freeze
    an arbitrary external feasibility function or a mutable policy closure.
    """
    if model.feasible_actions is not None or model.continuation_policy is not None or model.feature_design is not None:
        raise ValueError("Snapshot helper requires an unconstrained greedy Q model")
    beta = tuple(model.flat_parameters())
    arms, stages, width = tuple(model.arms), model.n_stages, model._n_free
    free, blip = model._free_basis, model._blip_basis
    starts = {j: {a: tuple(model._blip_starts(j, a)) for a in arms} for j in range(stages)}
    payload = {"beta": beta, "arms": arms, "stages": stages,
               "free_names": model._free_names, "blip_names": model._blip_names,
               "starts": starts, "rule": "raw_q_argmax_first_in_menu_v1"}
    identity = "q_snapshot:" + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    # Each arm's blip coefficients, flattened in the (start, i) order the sum
    # below has always used, so the arithmetic and therefore every tie-break
    # is unchanged; only the per-call indexing and generator overhead go.
    blip_width = len(model._blip_names)
    flat = {j: {a: tuple(beta[start + i] for start in starts[j][a] for i in range(blip_width))
                for a in arms} for j in range(stages)}

    def policy(features, stage):
        if type(stage) is not int or not 0 <= stage < stages:
            raise ValueError("Continuation stage outside the frozen policy horizon")
        h = blip(features)
        if len(h) != blip_width:
            raise ValueError("Blip basis length differs from the frozen policy's declared names")
        # Prognosis is common to all actions, but retain it to match raw Q.
        offset = stage * width
        base = 0
        for i, value in enumerate(free(features)):
            base += beta[offset + i] * value
        best, best_score, coefficients = None, None, flat[stage]
        for a in arms:
            # Same as sum(...) over (start, i): int 0 start, left-to-right adds.
            total, row = 0, coefficients[a]
            for k in range(len(row)):
                total += row[k] * h[k % blip_width]
            score = base + total
            # max() keeps the first maximal arm; only a strictly larger score replaces it.
            if best is None or score > best_score:
                best, best_score = a, score
        return best

    return FrozenContinuation(identity, policy, arms)


def substream_seed(seed: int, *parts: object) -> int:
    """A reproducible integer seed for one named substream.

    Delegates to `simulation.population.streams.canonical_seed`, the one
    key-to-seed implementation: a canonical JSON list hashed with SHA-256, not
    the per-process-salted `hash()` or an ambiguous delimiter join.
    """
    return canonical_seed(seed, *parts)


def _cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / _SQRT2))


def _pdf(z: float) -> float:
    return _INV_SQRT_2PI * math.exp(-0.5 * z * z)


def clamped_normal_mean(mean: float, sd: float) -> float:
    """E[clamp(Z, 0, 1)] for Z ~ N(mean, sd^2), exactly.

    `E[Z; 0 <= Z <= 1] + P(Z > 1)`, with the truncated first moment in closed
    form. It equals `clamp(mean, 0, 1)` only when the bounds are many standard
    deviations away, which is the gap the mean-path reference ignores.
    """
    if sd <= 0.0:
        return rc.clamp(mean, 0.0, 1.0)
    lower = (0.0 - mean) / sd
    upper = (1.0 - mean) / sd
    below, above = _cdf(lower), _cdf(upper)
    return mean * (above - below) + sd * (_pdf(lower) - _pdf(upper)) + (1.0 - above)


def latent_mean(features: dict[str, float], arm: str, world: World = DEFAULT_WORLD) -> float:
    """The unclamped mean outcome the generator adds noise to."""
    return (
        rc.treatment_free_value(features, world.curvature)
        + rc.true_blip(arm, features, world.blip_modifier)
    )


def terminal_value(features: dict[str, float], arm: str, world: World = DEFAULT_WORLD) -> float:
    """Expected terminal-stage outcome, integrated over the outcome noise."""
    return clamped_normal_mean(latent_mean(features, arm, world), rc._OUTCOME_NOISE_SD)


def _validate(stage: int, stages: int, target: str, draws: int, inner_draws: int) -> None:
    if target not in TARGETS:
        raise ValueError(f"target must be one of {TARGETS}, got {target!r}")
    if type(stages) is not int or stages < 1:
        raise ValueError("stages must be a positive integer")
    if type(stage) is not int or not 0 <= stage < stages:
        raise ValueError(f"stage must be an integer in [0, {stages}), got {stage!r}")
    for name, value in (("draws", draws), ("inner_draws", inner_draws)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{name} must be an integer of at least 2")


def _continuation(
    features: dict[str, float],
    stage: int,
    stages: int,
    target: str,
    inner_draws: int,
    seed: int,
    world: World,
) -> float:
    """V(x, stage): the best action's value from here on."""
    if stage >= stages - 1:
        return max(terminal_value(features, arm, world) for arm in rc.TREATMENT_ARMS)
    return max(
        sum(paths) / len(paths)
        for paths in (
            _paths(features, arm, stage, stages, target, inner_draws, inner_draws, seed, world)
            for arm in rc.TREATMENT_ARMS
        )
    )


def _paths(
    features: dict[str, float],
    arm: str,
    stage: int,
    stages: int,
    target: str,
    draws: int,
    inner_draws: int,
    seed: int,
    world: World,
    continuation: FrozenContinuation | None = None,
) -> list[float]:
    """Per-draw value-to-go of `arm` at a non-terminal stage.

    The same `seed` gives every arm the same noise sequence, and the inner seed
    depends only on the draw index, so nested evaluations are paired as well.
    """
    if continuation is not None:
        # Rao-Blackwellised full paths under a fixed policy: no noisy inner max.
        rng = random.Random(seed)
        values = []
        for _ in range(draws):
            current, action, weight, value = dict(features), arm, 1.0, 0.0
            for j in range(stage, stages):
                if j == stages - 1:
                    value += weight * terminal_value(current, action, world)
                    break
                outcome = rc.clamp(latent_mean(current, action, world)
                                   + rng.gauss(0.0, rc._OUTCOME_NOISE_SD), 0.0, 1.0)
                value += weight * outcome
                if target == RETAINED:
                    weight *= 1.0 - world_dropout(current, outcome, action, j, world)
                current = world_transition(current, action, outcome, rng, world)
                action = continuation(current, j + 1)
            values.append(value)
        return values
    mean = latent_mean(features, arm, world)
    rng = random.Random(seed)
    values = []
    for index in range(draws):
        outcome = rc.clamp(mean + rng.gauss(0.0, rc._OUTCOME_NOISE_SD), 0.0, 1.0)
        stays = (
            1.0 if target == COMPLETE_FOLLOWUP
            else 1.0 - world_dropout(features, outcome, arm, stage, world)
        )
        following = world_transition(features, arm, outcome, rng, world)
        future = _continuation(
            following, stage + 1, stages, target, inner_draws,
            substream_seed(seed, "inner", index), world,
        )
        values.append(outcome + stays * future)
    return values


def _method(stage: int, stages: int, continuation=None) -> str:
    if stage >= stages - 1:
        return "exact"
    if stage == stages - 2 or continuation is not None:
        return "monte_carlo"
    return "nested_monte_carlo_outer_se_only"


def action_paths(
    features: dict[str, float],
    stage: int,
    stages: int = rc.DEFAULT_STAGES,
    target: str = COMPLETE_FOLLOWUP,
    draws: int = DEFAULT_DRAWS,
    inner_draws: int = DEFAULT_INNER_DRAWS,
    seed: int = 0,
    arms: tuple[str, ...] = rc.TREATMENT_ARMS,
    world: World = DEFAULT_WORLD,
    continuation: FrozenContinuation | None = None,
) -> dict[str, list[float]]:
    """Value-to-go samples per arm, paired across arms; one sample if exact."""
    _validate(stage, stages, target, draws, inner_draws)
    if not arms or len(set(arms)) != len(arms) or any(a not in rc.TREATMENT_ARMS for a in arms):
        raise ValueError("Reference requires a unique known current action menu")
    if continuation is not None and not isinstance(continuation, FrozenContinuation):
        raise ValueError("Continuation must have an explicit frozen-policy identity")
    if stage >= stages - 1:
        return {arm: [terminal_value(features, arm, world)] for arm in arms}
    return {
        arm: _paths(features, arm, stage, stages, target, draws, inner_draws, seed, world, continuation)
        for arm in arms
    }


def _summarise(samples: list[float], scale: float, method: str, continuation_id="optimal_unconstrained") -> ReferenceValue:
    count = len(samples)
    mean = sum(samples) / count
    if count < 2:
        return ReferenceValue(mean / scale, 0.0, count, method, continuation_id)
    variance = sum((value - mean) ** 2 for value in samples) / (count - 1)
    return ReferenceValue(mean / scale, math.sqrt(variance / count) / scale, count, method, continuation_id)


def action_value(
    features: dict[str, float],
    arm: str,
    stage: int,
    stages: int = rc.DEFAULT_STAGES,
    target: str = COMPLETE_FOLLOWUP,
    draws: int = DEFAULT_DRAWS,
    inner_draws: int = DEFAULT_INNER_DRAWS,
    seed: int = 0,
    world: World = DEFAULT_WORLD,
    continuation: FrozenContinuation | None = None,
) -> ReferenceValue:
    """Q(x, arm) as value-to-go, on the generator's undivided scale."""
    samples = action_paths(
        features, stage, stages, target, draws, inner_draws, seed, (arm,), world, continuation
    )[arm]
    return _summarise(samples, 1.0, _method(stage, stages, continuation),
                      continuation.policy_id if continuation else "optimal_unconstrained")


def contrasts(
    features: dict[str, float],
    stage: int,
    stages: int = rc.DEFAULT_STAGES,
    target: str = COMPLETE_FOLLOWUP,
    draws: int = DEFAULT_DRAWS,
    inner_draws: int = DEFAULT_INNER_DRAWS,
    seed: int = 0,
    arms: tuple[str, ...] = rc.TREATMENT_ARMS,
    world: World = DEFAULT_WORLD,
    continuation: FrozenContinuation | None = None,
) -> dict[tuple[str, str], ReferenceValue]:
    """Every ordered pair's contrast on the reported per-remaining-visit scale.

    Divided by the remaining horizon, as `coverage.reported_scale_contrast` and
    `QLearningModel.sandwich_contrast` are, so it can be compared with the
    served interval directly. Each arm's paths are computed once.
    """
    paths = action_paths(features, stage, stages, target, draws, inner_draws, seed, tuple(arms), world, continuation)
    horizon = float(max(stages - stage, 1))
    method = _method(stage, stages, continuation)
    result = {}
    for arm in arms:
        for comparator in arms:
            if arm == comparator:
                continue
            differences = [a - b for a, b in zip(paths[arm], paths[comparator])]
            result[(arm, comparator)] = _summarise(differences, horizon, method,
                                                  continuation.policy_id if continuation else "optimal_unconstrained")
    return result


def contrast(
    features: dict[str, float],
    arm: str,
    comparator: str,
    stage: int,
    stages: int = rc.DEFAULT_STAGES,
    target: str = COMPLETE_FOLLOWUP,
    draws: int = DEFAULT_DRAWS,
    inner_draws: int = DEFAULT_INNER_DRAWS,
    seed: int = 0,
    world: World = DEFAULT_WORLD,
    continuation: FrozenContinuation | None = None,
) -> ReferenceValue:
    """One pair's contrast; see `contrasts`."""
    if arm == comparator:
        raise ValueError("a contrast needs two different arms")
    return contrasts(
        features, stage, stages, target, draws, inner_draws, seed, (arm, comparator), world, continuation
    )[(arm, comparator)]


__all__ = [
    "COMPLETE_FOLLOWUP",
    "DEFAULT_DRAWS",
    "DEFAULT_INNER_DRAWS",
    "DEFAULT_WORLD",
    "RETAINED",
    "ReferenceValue",
    "TARGETS",
    "World",
    "FrozenContinuation",
    "freeze_q_policy",
    "action_paths",
    "action_value",
    "clamped_normal_mean",
    "contrast",
    "contrasts",
    "latent_mean",
    "substream_seed",
    "terminal_value",
]
