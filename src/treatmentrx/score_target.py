"""Estimator-owned score semantics; not an upstream request label.

A matching declaration is necessary, not evidence of unbiased estimation.
New adapters must be tested against an independently verified reference.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json


@dataclass(frozen=True)
class ScoreTarget:
    outcome: str
    horizon: tuple[int, ...]
    information_set: tuple[str, ...]
    feasible_actions: tuple[str, ...]
    continuation_policy: str
    scale: str
    population: str
    observation_strategy: str

    def __post_init__(self):
        for name in ("outcome", "continuation_policy", "scale", "population", "observation_strategy"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise ValueError(f"Explicit score target {name} required")
        if (not self.horizon or any(type(x) is not int or x < 0 for x in self.horizon)
                or tuple(sorted(set(self.horizon))) != self.horizon):
            raise ValueError("An ordered, nonempty stage horizon is required")
        for name in ("information_set", "feasible_actions"):
            values = getattr(self, name)
            if not isinstance(values, tuple) or not values or len(values) != len(set(values)) or any(not isinstance(x, str) or not x for x in values):
                raise ValueError(f"Explicit unique {name} required")

    @property
    def fingerprint(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()

    def assert_compatible(self, other):
        if not isinstance(other, ScoreTarget):
            raise ValueError("Every estimator must declare its own score target")
        differences = [name for name in self.__dataclass_fields__ if getattr(self, name) != getattr(other, name)]
        if differences:
            raise ValueError("Incompatible score targets: " + ", ".join(differences))


def legacy_score_target(stage, n_stages, menu, sequential, continuation_id="", frozen_continuation=False):
    """Describe the legacy adapter's actual regression target, not its request.

    dWOLS fits observed immediate outcomes. Q fits backward value-to-go, divided
    by the remaining horizon. Only at the terminal stage do these targets agree.
    This does not certify the shared-blip assumption or either model's intervals.
    """
    if type(stage) is not int or not 0 <= stage < n_stages:
        raise ValueError("Unsupported score stage")
    future = sequential and stage < n_stages - 1
    return ScoreTarget(
        outcome="legacy_synthetic_stage_response",
        horizon=tuple(range(stage, n_stages)) if future else (stage,),
        information_set=("das28", "crp", "anti_ccp", "prior_tnf", "egfr", "alt"),
        feasible_actions=tuple(sorted(menu)),
        continuation_policy=(("frozen_policy:" if frozen_continuation else "fitted_greedy_unconstrained:") + continuation_id) if future else "none_terminal",
        scale="mean_response_per_remaining_stage" if future else "single_stage_response",
        population="legacy_synthetic_RA",
        observation_strategy="inverse_censor_weighted_continuation" if future else "observed_stage_outcome",
    )
