"""Versioned candidate library: feature selection never removes confounders."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass


# This is the declared DAG adjustment set for the SYNTHETIC dose study, not a
# claim about sufficient adjustment for rheumatoid arthritis in clinical data.
MANDATORY = ("activity", "age", "sex", "prior_response", "renal", "toxicity")
FEATURE_SETS = {
    "clinical": ("activity", "prior_response"),
    "demographic": ("activity", "age", "sex"),
    "history": ("activity", "age", "sex", "prior_response", "renal", "toxicity"),
    "nonlinear": ("activity", "age", "sex", "prior_response", "renal", "toxicity", "activity_squared"),
}


@dataclass(frozen=True)
class ModelSpec:
    algorithm: str
    feature_set: str
    ridge: float = .25
    version: str = "dose-library-v1"

    def __post_init__(self):
        if self.algorithm not in {"q_shared", "q_pooled", "q_stage", "dwols_stage"}:
            raise ValueError("Unregistered learning algorithm")
        if self.feature_set not in FEATURE_SETS or not math.isfinite(self.ridge) or self.ridge <= 0:
            raise ValueError("Invalid model specification")

    @property
    def model_id(self):
        digest = hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:10]
        return f"{self.algorithm}:{self.feature_set}:{digest}"


def candidate_registry() -> tuple[ModelSpec, ...]:
    return tuple(ModelSpec(algorithm, feature_set)
                 for algorithm in ("q_shared", "q_pooled", "q_stage", "dwols_stage")
                 for feature_set in FEATURE_SETS)


@dataclass(frozen=True)
class FeatureDesign:
    """Training-only normalization; mandatory data fail closed, never imputed."""
    feature_set: str
    means: dict[str, float]
    scales: dict[str, float]

    def __post_init__(self):
        if (self.feature_set not in FEATURE_SETS or set(self.means) != set(MANDATORY)
                or set(self.scales) != set(MANDATORY)
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                       for v in self.means.values())
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) or v <= 0 for v in self.scales.values())):
            raise ValueError("Invalid fitted feature design")

    @classmethod
    def fit(cls, cohort, feature_set):
        if feature_set not in FEATURE_SETS:
            raise ValueError("Unknown feature set")
        rows = [stage.features for patient in cohort for stage in patient.stages]
        if not rows:
            raise ValueError("Cannot fit preprocessing without training rows")
        for row in rows:
            cls.validate(row)
        means = {name: sum(float(row[name]) for row in rows) / len(rows) for name in MANDATORY}
        scales = {name: max(1e-6, math.sqrt(sum((float(row[name]) - means[name]) ** 2
                                             for row in rows) / len(rows))) for name in MANDATORY}
        return cls(feature_set, means, scales)

    @staticmethod
    def validate(features):
        for name in MANDATORY:
            if name not in features or isinstance(features[name], bool) or not isinstance(features[name], (int, float)) or not math.isfinite(features[name]):
                raise ValueError(f"Missing/nonfinite mandatory predecision covariate: {name}")

    @property
    def free_names(self):
        return ("intercept",) + MANDATORY

    @property
    def blip_names(self):
        return ("intercept",) + FEATURE_SETS[self.feature_set]

    def _values(self, features):
        self.validate(features)
        values = {name: (float(features[name]) - self.means[name]) / self.scales[name] for name in MANDATORY}
        values["activity_squared"] = values["activity"] ** 2
        return values

    def free(self, features):
        values = self._values(features)
        return [1.0] + [values[name] for name in MANDATORY]

    def blip(self, features):
        values = self._values(features)
        return [1.0] + [values[name] for name in FEATURE_SETS[self.feature_set]]
