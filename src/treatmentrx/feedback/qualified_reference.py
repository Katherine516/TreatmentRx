"""Integrated reference values for the RA generator, under two dropout targets.

`ra_cohort.oracle_action_value` is a mean-path recursion: it evaluates the
noise-free clamped outcome and follows the conditional-mean transition. Its
docstring already says that is not the stochastic value. This module computes
the value the generator actually defines, so that a coverage miss can be
attributed to an estimator rather than to its yardstick.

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
  `method`. No served decision is at stage 0, because Layer 1 appends the
  pending visit, so this path exists for the stage sweep rather than serving.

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

**What it is not.** The continuation maximises over the whole arm menu, as the
legacy oracle does; a safety-constrained or frozen continuation is a different
target. It describes this generator only, with its curvature and omitted
modifier settings; it says nothing about real patients.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass

from treatmentrx.simulation import ra_cohort as rc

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


DEFAULT_WORLD = World()


@dataclass(frozen=True)
class ReferenceValue:
    value: float
    monte_carlo_se: float
    draws: int
    method: str  # "exact", "monte_carlo" or "nested_monte_carlo_outer_se_only"


def substream_seed(seed: int, *parts: object) -> int:
    """A reproducible integer seed for one named substream.

    Hashes a canonical JSON list rather than calling `hash()`, which is salted
    per process, or joining strings, which is ambiguous at the delimiter.
    """
    key = json.dumps([seed, *parts], separators=(",", ":"), sort_keys=True)
    return int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big")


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
) -> list[float]:
    """Per-draw value-to-go of `arm` at a non-terminal stage.

    The same `seed` gives every arm the same noise sequence, and the inner seed
    depends only on the draw index, so nested evaluations are paired as well.
    """
    mean = latent_mean(features, arm, world)
    rng = random.Random(seed)
    values = []
    for index in range(draws):
        outcome = rc.clamp(mean + rng.gauss(0.0, rc._OUTCOME_NOISE_SD), 0.0, 1.0)
        stays = (
            1.0 if target == COMPLETE_FOLLOWUP
            else 1.0 - rc.dropout_probability(features, outcome, arm)
        )
        following = rc.transition(features, arm, outcome, rng)
        future = _continuation(
            following, stage + 1, stages, target, inner_draws,
            substream_seed(seed, "inner", index), world,
        )
        values.append(outcome + stays * future)
    return values


def _method(stage: int, stages: int) -> str:
    if stage >= stages - 1:
        return "exact"
    if stage == stages - 2:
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
) -> dict[str, list[float]]:
    """Value-to-go samples per arm, paired across arms; one sample if exact."""
    _validate(stage, stages, target, draws, inner_draws)
    if stage >= stages - 1:
        return {arm: [terminal_value(features, arm, world)] for arm in arms}
    return {
        arm: _paths(features, arm, stage, stages, target, draws, inner_draws, seed, world)
        for arm in arms
    }


def _summarise(samples: list[float], scale: float, method: str) -> ReferenceValue:
    count = len(samples)
    mean = sum(samples) / count
    if count < 2:
        return ReferenceValue(mean / scale, 0.0, count, method)
    variance = sum((value - mean) ** 2 for value in samples) / (count - 1)
    return ReferenceValue(mean / scale, math.sqrt(variance / count) / scale, count, method)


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
) -> ReferenceValue:
    """Q(x, arm) as value-to-go, on the generator's undivided scale."""
    samples = action_paths(
        features, stage, stages, target, draws, inner_draws, seed, (arm,), world
    )[arm]
    return _summarise(samples, 1.0, _method(stage, stages))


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
) -> dict[tuple[str, str], ReferenceValue]:
    """Every ordered pair's contrast on the reported per-remaining-visit scale.

    Divided by the remaining horizon, as `coverage.reported_scale_contrast` and
    `QLearningModel.sandwich_contrast` are, so it can be compared with the
    served interval directly. Each arm's paths are computed once.
    """
    paths = action_paths(features, stage, stages, target, draws, inner_draws, seed, tuple(arms), world)
    horizon = float(max(stages - stage, 1))
    method = _method(stage, stages)
    result = {}
    for arm in arms:
        for comparator in arms:
            if arm == comparator:
                continue
            differences = [a - b for a, b in zip(paths[arm], paths[comparator])]
            result[(arm, comparator)] = _summarise(differences, horizon, method)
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
) -> ReferenceValue:
    """One pair's contrast; see `contrasts`."""
    if arm == comparator:
        raise ValueError("a contrast needs two different arms")
    return contrasts(
        features, stage, stages, target, draws, inner_draws, seed, (arm, comparator), world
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
    "action_paths",
    "action_value",
    "clamped_normal_mean",
    "contrast",
    "contrasts",
    "latent_mean",
    "substream_seed",
    "terminal_value",
]
