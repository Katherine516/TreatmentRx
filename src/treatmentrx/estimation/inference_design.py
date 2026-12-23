"""Prespecified conditional-outcome bases, separate from policy selection.

Only measured decision-time covariates enter this module. No simulation truth
or estimated test-set coverage is used to construct or select a basis.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from treatmentrx.estimation.model_registry import FeatureDesign, MANDATORY

INFERENCE_SPECS = ("linear", "nonlinear", "nonlinear_modifier")
ALL_INFERENCE_SPECS = INFERENCE_SPECS + ("linear_modifier",)
NONLINEAR_TERMS = ("activity_squared", "renal_squared", "activity_x_renal", "sex_x_renal")
MODIFIER_TERMS = ("modifier", "activity_x_modifier")


@dataclass(frozen=True)
class InferenceDesign:
    base: FeatureDesign
    specification: str
    modifier_mean: float = 0.
    modifier_scale: float = 1.

    @classmethod
    def fit(cls, cohort, specification):
        if specification not in ALL_INFERENCE_SPECS:
            raise ValueError("Unknown inference specification")
        base = FeatureDesign.fit(cohort, "history")
        mean, scale = 0., 1.
        if specification in ("linear_modifier", "nonlinear_modifier"):
            values = [cls.modifier(s.features) for p in cohort for s in p.stages]
            mean = sum(values)/len(values)
            scale = max(1e-6, math.sqrt(sum((x-mean)**2 for x in values)/len(values)))
        return cls(base, specification, mean, scale)

    @staticmethod
    def modifier(features):
        value = features.get("modifier")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Missing/nonfinite measured predecision effect modifier")
        return float(value)

    @property
    def free_names(self):
        return self.base.free_names + (NONLINEAR_TERMS if self.specification in ("nonlinear", "nonlinear_modifier") else ()) + (
            MODIFIER_TERMS if self.specification == "nonlinear_modifier" else
            ("modifier",) if self.specification == "linear_modifier" else ())

    @property
    def support_names(self):
        return MANDATORY + (("modifier",) if self.specification in ("linear_modifier", "nonlinear_modifier") else ())

    def support_vector(self, features):
        # Do not count polynomial transformations as extra independent axes of
        # the neighborhood; explicitly include measured modifier support.
        values = self.base.free(features)[1:]
        if self.specification in ("linear_modifier", "nonlinear_modifier"):
            values.append((self.modifier(features)-self.modifier_mean)/self.modifier_scale)
        return values

    def free(self, features):
        values = self.base.free(features)
        z = dict(zip(MANDATORY, values[1:]))
        if self.specification in ("nonlinear", "nonlinear_modifier"):
            values += [z["activity"]**2, z["renal"]**2,
                       z["activity"]*z["renal"], z["sex"]*z["renal"]]
        if self.specification in ("linear_modifier", "nonlinear_modifier"):
            modifier = (self.modifier(features)-self.modifier_mean)/self.modifier_scale
            values.append(modifier)
            if self.specification == "nonlinear_modifier":
                values.append(z["activity"]*modifier)
        return values
