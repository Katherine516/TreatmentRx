from __future__ import annotations

import hashlib
import math
from datetime import datetime, timezone

from typing import Any

from treatmentrx.data import units
from treatmentrx.domain import ConditionRecord, Observation, PatientRecord, TreatmentEvent


def normalise_observation_code(code: str) -> str:
    """The one spelling of an observation code the rest of Layer 1 uses.

    Lives here because the adapter is the first thing to see a code; the data
    contract and the stage builder both normalise the same way, and having three
    copies of `lower().replace(...)` is how they drift apart.
    """
    return code.lower().replace("-", "_").replace(" ", "_")


class FHIRAdapter:
    """Parses a small useful subset of HL7 FHIR R4 Bundle resources.

    The adapter accepts real FHIR-ish dictionaries but intentionally normalizes
    into our internal dataclasses. Full FHIR coverage belongs in a later adapter.
    """

    def patient_hash(self, patient_id: str) -> str:
        """Stable pseudonym. The raw identifier never leaves this layer."""
        return hashlib.sha256(patient_id.encode("utf-8")).hexdigest()[:16]

    def parse_bundle(self, bundle: dict[str, Any]) -> PatientRecord:
        from treatmentrx.regimens import parse_exposure

        raw_entries = bundle.get("entry", [])
        entries = [entry.get("resource", {}) for entry in raw_entries]
        patient_entries = [
            entry for entry in raw_entries
            if entry.get("resource", {}).get("resourceType") == "Patient"
        ]
        if len(patient_entries) != 1:
            raise ValueError(
                "FHIR bundle must contain exactly one Patient resource "
                f"(found {len(patient_entries)})"
            )
        patient_entry = patient_entries[0]
        patient = patient_entry["resource"]

        patient_id = str(patient.get("id", "unknown"))
        self._validate_subject_scope(entries, patient_id, patient_entry.get("fullUrl"))
        demographics = {
            "birthDate": patient.get("birthDate"),
            "gender": patient.get("gender"),
        }

        condition_records = tuple(
            self._parse_condition(resource)
            for resource in entries
            if resource.get("resourceType") == "Condition"
        )
        conditions = [record.display for record in condition_records if record.routing_eligible]
        observations = [
            self._parse_observation(resource, bundle.get("baselineDateTime"))
            for resource in entries
            if resource.get("resourceType") == "Observation"
        ]
        supply = self._supply_records(entries)
        orders = [resource for resource in entries
                  if resource.get("resourceType") in {"MedicationRequest", "MedicationStatement"}]
        linked_supply = {id(order): [] for order in orders}
        for record in supply:
            candidates = []
            for order in orders:
                start = int(order.get("authoredOnDay", order.get("startDay", 0)))
                stop = order.get("stopDay")
                if record["day"] < start or (stop is not None and record["day"] >= stop):
                    continue
                aliases = {str(order.get("id")), f"{order['resourceType']}/{order.get('id')}"} if order.get("id") else set()
                aliases.update(entry["fullUrl"] for entry in raw_entries
                               if entry.get("resource") is order and entry.get("fullUrl"))
                if record["order_references"]:
                    matched = bool(aliases & set(record["order_references"]))
                else:
                    name = self._display(order.get("medicationCodeableConcept", order.get("medication", {})))
                    matched = name != "unknown" and record["name"].casefold() == name.casefold()
                if matched:
                    candidates.append(order)
            # Ambiguous or unrelated supply remains in realized_exposures, but
            # cannot silently become adherence or a switch for another order.
            if len(candidates) == 1:
                linked_supply[id(candidates[0])].append(record)
        medications = [
            self._parse_medication(resource, linked_supply[id(resource)])
            for resource in orders
        ]
        encounters = [
            int(resource.get("period", {}).get("startDay", resource.get("day", 0)))
            for resource in entries
            if resource.get("resourceType") == "Encounter"
        ]
        allergies = [
            self._display(resource.get("code", {}))
            for resource in entries
            if resource.get("resourceType") == "AllergyIntolerance"
        ]

        # An excluded Condition must not fall back to an unverified bundle label.
        disease = conditions[0] if conditions else (
            "No eligible diagnosis" if condition_records else bundle.get("disease", "Unknown disease")
        )
        outcomes = bundle.get("outcomes", {})
        return PatientRecord(
            patient_id=patient_id,
            disease=disease,
            demographics=demographics,
            conditions=conditions,
            allergies=allergies,
            medications=sorted(medications, key=lambda item: item.start_day),
            observations=sorted(observations, key=lambda item: item.days_from_baseline),
            encounters=sorted(encounters),
            outcomes=outcomes,
            condition_records=condition_records,
            realized_exposures=tuple(parse_exposure(r, self._display(
                r.get("medicationCodeableConcept", r.get("medication", {}))))
                for r in entries if r.get("resourceType") in
                {"MedicationDispense", "MedicationAdministration"}),
        )

    def _validate_subject_scope(
        self,
        entries: list[dict[str, Any]],
        patient_id: str,
        patient_full_url: str | None,
    ) -> None:
        """Reject a Bundle that mixes resources from different patients.

        The prototype accepts unscoped resources in a one-patient collection, as
        its fixtures do, but whenever a FHIR subject/patient reference is present
        it must name the one Patient resource selected above.
        """
        aliases = {patient_id, f"Patient/{patient_id}"}
        if patient_full_url:
            aliases.add(str(patient_full_url))

        for resource in entries:
            if resource.get("resourceType") == "Patient":
                continue
            reference = self._subject_reference(resource)
            if reference is None:
                continue
            if reference in aliases or reference.endswith(f"/Patient/{patient_id}"):
                continue
            raise ValueError(
                f"{resource.get('resourceType', 'Resource')} references {reference!r}, "
                f"not the bundle patient Patient/{patient_id}"
            )

    def _subject_reference(self, resource: dict[str, Any]) -> str | None:
        for field in ("subject", "patient"):
            value = resource.get(field)
            if isinstance(value, str):
                return value
            if isinstance(value, dict) and value.get("reference"):
                return str(value["reference"])
        return None

    def _first(self, entries: list[dict[str, Any]], resource_type: str) -> dict[str, Any] | None:
        return next((entry for entry in entries if entry.get("resourceType") == resource_type), None)

    def _parse_condition(self, resource: dict[str, Any]) -> ConditionRecord:
        def status(field):
            concept = resource.get(field)
            if concept is None:
                return None
            codes = {item.get("code") for item in concept.get("coding", [])}
            return next(iter(codes)) if len(codes) == 1 else "unknown"

        concept = resource.get("code", {})
        return ConditionRecord(
            display=self._display(concept),
            coding=tuple((item.get("system", ""), item.get("code", ""))
                         for item in concept.get("coding", [])),
            verification_status=status("verificationStatus"),
            clinical_status=status("clinicalStatus"),
            recorded_date=resource.get("recordedDate"),
        )

    @staticmethod
    def _timestamp(value: str) -> datetime:
        """This day-resolution research adapter requires full timezone-aware timestamps."""
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Time requires a full timezone-aware timestamp; partial dates are unsupported")
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Timestamp requires an explicit timezone")
        return parsed.astimezone(timezone.utc)

    @staticmethod
    def _day(value, field: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{field} must be an explicit integer day")
        return value

    def _observation_times(self, resource, baseline):
        effective = resource.get("effectiveDateTime", resource.get("effectiveInstant"))
        period = resource.get("effectivePeriod")
        if period is not None:
            if effective is not None or not period.get("start") or not period.get("end"):
                raise ValueError("Observation requires one effective time or a bounded effectivePeriod")
            if self._timestamp(period["start"]) > self._timestamp(period["end"]):
                raise ValueError("Observation effectivePeriod ends before it starts")
            effective = period["end"]  # Never use an unfinished interval as a baseline result.
        custom = resource.get("effectiveDay", resource.get("day"))
        issued = resource.get("issued")
        if effective is not None or issued is not None:
            if baseline is None:
                raise ValueError("Standard observation timestamps require explicit bundle baselineDateTime")
            origin = self._timestamp(baseline)
        if effective is not None:
            offset = (self._timestamp(effective) - origin).total_seconds() / 86400
            day = math.floor(offset)
            if custom is not None and self._day(custom, "effectiveDay") != day:
                raise ValueError("Conflicting effectiveDay and effective timestamp")
            # Decisions are represented at a day's start. A later result on the
            # same day is withheld until the next boundary, not rounded backward.
            earliest_available = math.ceil(offset)
        elif custom is not None:
            day = earliest_available = self._day(custom, "effectiveDay")
        else:
            raise ValueError("Observation requires a known effective day or timestamp; cannot default to day 0")
        available = resource.get("availableDay")
        if issued is not None:
            issued_offset = (self._timestamp(issued) - origin).total_seconds() / 86400
            if issued_offset < (offset if effective is not None else day):
                raise ValueError("Observation issued before its effective time")
            issued_day = math.ceil(issued_offset)
            if available is not None and self._day(available, "availableDay") != issued_day:
                raise ValueError("Conflicting availableDay and issued timestamp")
            available = issued_day
        elif effective is not None and available is None:
            raise ValueError("Standard observation requires issued or explicit availableDay")
        available = earliest_available if available is None else self._day(available, "availableDay")
        if available < earliest_available:
            raise ValueError("Observation availability precedes measurement")
        return day, available, effective, issued

    def _parse_observation(self, resource: dict[str, Any], baseline=None) -> Observation:
        quantity = resource.get("valueQuantity") or {}
        value = quantity.get("value", resource.get("valueString", resource.get("valueBoolean", resource.get("valueInteger"))))
        absent = resource.get("dataAbsentReason")
        if absent is not None and value is not None:
            raise ValueError("Observation cannot contain both a value and dataAbsentReason")
        if resource.get("status") in {"entered-in-error", "cancelled", "preliminary", "registered"}:
            value = None
            absent = {"text": "observation_not_final"}
        if isinstance(value, int) and not isinstance(value, bool):
            value = float(value)
        code = self._display(resource.get("code", {}))
        unit = quantity.get("unit")
        # Converted here, where the raw resource is; *reported* by the contract,
        # which is the gate. The `unit` field keeps what the record said so the
        # contract can say what was assumed or changed — the value below is
        # always in `units.CANONICAL_UNITS`.
        value, _ = units.convert(normalise_observation_code(code), value, unit)
        day, available, effective, issued = self._observation_times(resource, baseline)
        return Observation(
            code=code,
            value=value,
            unit=unit,
            days_from_baseline=day,
            available_day=available,
            absent_reason=self._display(absent) if absent is not None else ("missing_value" if value is None else None),
            effective_timestamp=effective,
            issued_timestamp=issued,
        )

    def _supply_records(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Dispense and administration resources, sorted by the day they happened.

        These are what distinguish *assigned* from *realized* treatment. Without
        them `SwitchingRecord.realized` can only echo the order, and the
        ITT / per-protocol / as-treated split has no input to work from.
        """
        records = []
        for resource in entries:
            kind = resource.get("resourceType")
            if kind not in {"MedicationDispense", "MedicationAdministration"}:
                continue
            medication = resource.get(
                "medicationCodeableConcept", resource.get("medication", {})
            )
            day = resource.get(
                "whenHandedOverDay",
                resource.get("effectiveDay", resource.get("day", 0)),
            )
            records.append(
                {
                    "name": self._display(medication),
                    "day": int(day),
                    "days_supply": resource.get("daysSupply"),
                    "order_references": self._order_references(resource),
                }
            )
        return sorted(records, key=lambda record: record["day"])

    def _order_references(self, resource):
        if resource["resourceType"] == "MedicationDispense":
            refs = resource.get("authorizingPrescription", [])
        else:
            refs = [resource["request"]] if "request" in resource else []
        if not isinstance(refs, list) or any(not isinstance(ref, dict) or
                not isinstance(ref.get("reference"), str) for ref in refs):
            return ["__unresolved_order_reference__"]
        return [ref["reference"] for ref in refs]

    def _parse_medication(
        self, resource: dict[str, Any], supply: list[dict[str, Any]] | None = None
    ) -> TreatmentEvent:
        medication = resource.get("medicationCodeableConcept", resource.get("medication", {}))
        start_day = int(resource.get("authoredOnDay", resource.get("startDay", 0)))
        stop_day = resource.get("stopDay")
        dispensed_name, days_supply = self._realized(supply or [], start_day, stop_day)
        from treatmentrx.regimens import parse_exposure

        return TreatmentEvent(
            name=self._display(medication),
            start_day=start_day,
            dose=resource.get("dose"),
            stop_day=stop_day,
            response=resource.get("response"),
            discontinuation_reason=resource.get("discontinuationReason"),
            dispensed_name=dispensed_name,
            dispensed_days_supply=days_supply,
            exposure=parse_exposure(resource, self._display(medication)),
        )

    def _realized(
        self, supply: list[dict[str, Any]], start_day: int, stop_day: int | None
    ) -> tuple[str | None, int | None]:
        """What was dispensed inside this order's window, and for how many days.

        The window is `[start_day, stop_day)`; an open order takes everything
        from its start onward. Multiple dispenses inside one window are summed
        for days supply and the first one names the molecule, which is the
        common case of a repeat prescription filled several times.
        """
        inside = [
            record
            for record in supply
            if record["day"] >= start_day and (stop_day is None or record["day"] < stop_day)
        ]
        if not inside:
            return None, None
        total = sum(
            int(record["days_supply"])
            for record in inside
            if record.get("days_supply") is not None
        )
        return inside[0]["name"], (total or None)

    def _display(self, codeable: dict[str, Any]) -> str:
        if "text" in codeable:
            return str(codeable["text"])
        coding = codeable.get("coding", [])
        if coding:
            return str(coding[0].get("display", coding[0].get("code", "unknown")))
        return "unknown"
