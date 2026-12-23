"""Versioned, dose-preserving research exposures. No clinical dose defaults."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class DoseExposure:
    medication: str
    amount: float | None = None
    unit: str | None = None
    route: str | None = None
    frequency_per_day: float | None = None
    source: str = "prescribed"
    source_id: str | None = None
    status: str = "unresolved"
    reason: str = "Missing structured dose"
    raw: str = ""
    day: int | None = None


@dataclass(frozen=True)
class ActionSpec:
    medication: str
    amount: float
    unit: str
    route: str
    frequency_per_day: float
    duration_days: int
    formulation: str = "tablet"
    operation: str = "set-regimen"
    combination: tuple[str, ...] = ()
    version: str = "1"
    provenance: str = "synthetic protocol; not a prescribing instruction"

    def __post_init__(self):
        if (any(not isinstance(v, str) or not v.strip() for v in
                (self.medication, self.route, self.formulation, self.version, self.provenance))
                or self.unit != "mg" or any(isinstance(v, bool) or not isinstance(v, (float, int))
                or not math.isfinite(v) or v <= 0 for v in (self.amount, self.frequency_per_day))
                or type(self.duration_days) is not int or self.duration_days <= 0):
            raise ValueError("Action requires positive canonical mg dose, schedule, duration and provenance")
        if self.operation not in {"set-regimen", "start", "continue", "increase", "decrease", "switch"}:
            raise ValueError("Unsupported operation; stopping/titration require a separate protocol")

    @property
    def action_id(self) -> str:
        canonical = asdict(self)
        # JSON encodes 5 and 5.0 differently, although they are the same dose.
        # Preserve the existing integer catalog IDs while canonicalizing inputs.
        for name in ("amount", "frequency_per_day"):
            value = canonical[name]
            canonical[name] = int(value) if float(value).is_integer() else value
        payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        return "regimen-" + hashlib.sha256(payload.encode()).hexdigest()[:16]

    @property
    def label(self) -> str:
        return f"{self.medication} {self.amount:g} {self.unit}, {self.route}, {self.frequency_per_day:g}/day"


def parse_exposure(resource: dict[str, Any], medication: str) -> DoseExposure:
    """Accept only unambiguous fixed FHIR R4 doses; retain everything else raw.

    A mass per kg/m2, a range, PRN order, taper, rate or multiple instructions
    needs a protocol-specific resolver. Never infer a dose from a drug class.
    """
    kind = resource.get("resourceType", "MedicationRequest")
    source = {"MedicationRequest": "prescribed", "MedicationStatement": "reported", "MedicationDispense": "dispensed",
              "MedicationAdministration": "administered"}.get(kind, "unknown")
    raw = json.dumps(resource.get("dosageInstruction", resource.get("dosage", resource.get("dose"))), sort_keys=True)
    day = next((resource[k] for k in ("authoredOnDay", "startDay", "whenHandedOverDay", "effectiveDay", "day")
                if k in resource), None)
    base = dict(medication=medication, source=source, source_id=resource.get("id"), raw=raw, day=day)
    def unresolved(reason):
        return DoseExposure(**base, reason=reason)
    instructions = resource.get("dosageInstruction")
    if kind == "MedicationStatement":
        instructions = resource.get("dosage")
    if not isinstance(instructions, list) or len(instructions) != 1:
        return unresolved("Exactly one structured fixed dosageInstruction is required")
    dose = instructions[0]
    if not isinstance(dose, dict):
        return unresolved("Invalid dosage instruction")
    if dose.get("asNeededBoolean") or dose.get("asNeededCodeableConcept"):
        return unresolved("PRN regimen requires an explicit strategy")
    rates = dose.get("doseAndRate", [])
    if not isinstance(rates, list) or len(rates) != 1 or not isinstance(rates[0], dict) or set(rates[0]) - {"type", "doseQuantity"}:
        return unresolved("Dose ranges, rates and multiple dose components are unresolved")
    quantity = rates[0].get("doseQuantity", {})
    if not isinstance(quantity, dict):
        return unresolved("Invalid dose quantity")
    if quantity.get("comparator"):
        return unresolved("Dose comparator is not an exact exposure")
    unit = quantity.get("code", quantity.get("unit"))
    if quantity.get("system") not in (None, "http://unitsofmeasure.org"):
        return unresolved("Unsupported dose unit system")
    factors = {"mg": 1.0, "g": 1000.0, "ug": .001, "mcg": .001}
    timing = dose.get("timing", {})
    if not isinstance(timing, dict) or set(timing) - {"repeat"}:
        return unresolved("Complex or coded timing requires protocol adjudication")
    repeat = timing.get("repeat", {})
    if not isinstance(repeat, dict):
        return unresolved("Invalid schedule")
    if set(repeat) - {"frequency", "period", "periodUnit"}:
        return unresolved("Variable/complex timing requires protocol adjudication")
    days = {"h": 1 / 24, "d": 1, "wk": 7}
    route = dose.get("route", {})
    if not isinstance(route, dict):
        return unresolved("Invalid route")
    coding = route.get("coding", [])
    if not isinstance(coding, list) or any(not isinstance(c, dict) for c in coding):
        return unresolved("Invalid route coding")
    route = route.get("text") or next((c.get("code") for c in coding if c.get("code")), None)
    try:
        values = (quantity["value"], repeat["frequency"], repeat["period"])
        if any(isinstance(x, bool) or not isinstance(x, (int, float))
               or not math.isfinite(x) or x <= 0 for x in values):
            raise ValueError()
        if type(repeat["frequency"]) is not int:
            raise ValueError("FHIR frequency must be a positive integer")
        amount = quantity["value"] * factors[unit]
        frequency = repeat["frequency"] / (repeat["period"] * days[repeat["periodUnit"]])
        if not isinstance(route, str) or not route.strip() or not all(math.isfinite(x) and x > 0 for x in (amount, frequency)):
            raise ValueError()
    except (KeyError, ValueError, TypeError, ZeroDivisionError):
        return unresolved("Missing/unsupported exact mass, route or schedule")
    return DoseExposure(**base, amount=amount, unit="mg", route=route,
                        frequency_per_day=frequency, status="resolved", reason="")


def resolve_exposure(exposure: DoseExposure, catalog: tuple[ActionSpec, ...], *,
                     duration_days: int, formulation: str, operation: str = "set-regimen") -> str:
    """Protocol must supply duration/formulation; no class or nearest-dose match."""
    matches = [a.action_id for a in catalog if exposure.status == "resolved"
               and a.medication == exposure.medication and a.unit == exposure.unit
               and a.route == exposure.route and a.amount == exposure.amount
               and a.frequency_per_day == exposure.frequency_per_day
               and a.duration_days == duration_days and a.formulation == formulation
               and a.operation == operation and not a.combination]
    if len(matches) != 1:
        raise ValueError("Exposure is unresolved or does not identify one protocol action")
    return matches[0]
