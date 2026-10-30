"""Persona layer: constitution and lifestyle as finite, declared attributes.

Plan Section 3A. Each attribute is drawn from a declared dependency graph of
finite conditional tables, the schema-and-graph idea borrowed from MatrAIx, so
personas stay internally coherent (older patients carry more comorbidity, fitter
patients are more active) and the whole population can be enumerated exactly.
Every probability is fictional. An attribute has no effect unless a world gives
it a role, and none is ever drawn by, or read from, a language model.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import product

SCHEMA_VERSION = "breast-persona-v1"
ATTRIBUTES = {
    "age_band": ("under_50", "50_plus"),
    "comorbidity": ("none", "some"),
    "fitness": ("low", "high"),
    "activity": ("low", "high"),
    "support": ("good", "limited"),
    "reporting": ("under", "typical", "over"),
}
# The declared dependency graph, in sampling order. No race or ethnicity field
# exists, so no response or outcome can depend on one.
PARENTS = {
    "age_band": (),
    "comorbidity": ("age_band",),
    "fitness": ("age_band", "comorbidity"),
    "activity": ("fitness",),
    "support": (),
    "reporting": (),
}
ORDER = tuple(PARENTS)


@dataclass(frozen=True)
class Persona:
    age_band: str
    comorbidity: str
    fitness: str
    activity: str
    support: str
    reporting: str

    def __post_init__(self):
        for name, levels in ATTRIBUTES.items():
            if getattr(self, name) not in levels:
                raise ValueError(f"{name} must be one of {levels}")

    def as_dict(self):
        return asdict(self)


def conditional(name, values):
    """P(attribute level | its parents), from the declared fictional tables."""
    if name == "age_band":
        return {"under_50": .45, "50_plus": .55}
    if name == "comorbidity":
        some = .15 if values["age_band"] == "under_50" else .40
        return {"none": 1 - some, "some": some}
    if name == "fitness":
        high = .65 - .15*(values["age_band"] == "50_plus") - .20*(values["comorbidity"] == "some")
        return {"low": 1 - high, "high": high}
    if name == "activity":
        high = .70 if values["fitness"] == "high" else .30
        return {"low": 1 - high, "high": high}
    if name == "support":
        return {"good": .70, "limited": .30}
    if name == "reporting":
        return {"under": .25, "typical": .50, "over": .25}
    raise ValueError(f"Unknown persona attribute {name!r}")


def probability(persona):
    values, p = persona.as_dict(), 1.
    for name in ORDER:
        p *= conditional(name, values)[values[name]]
    return p


def distribution():
    """Every persona with its probability; the 96 cells sum to one."""
    out = {}
    for levels in product(*(ATTRIBUTES[name] for name in ORDER)):
        persona = Persona(**dict(zip(ORDER, levels)))
        p = probability(persona)
        if p > 0:
            out[persona] = p
    return out


def draw(table, u):
    """Inverse-CDF draw from an ordered {level: probability} table."""
    total = 0.
    for level, p in table.items():
        total += p
        if u < total:
            return level
    return level


def sample(rng):
    values = {}
    for name in ORDER:
        values[name] = draw(conditional(name, values), rng.random())
    return Persona(**values)
