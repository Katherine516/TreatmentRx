from __future__ import annotations

from dataclasses import dataclass

from treatmentrx.arms import (
    MANUAL_REVIEW,
    TREATMENT_ARMS,
    is_concomitant,
    is_current_decision,
    normalize_arm,
)
from treatmentrx.data import units
from treatmentrx.domain import DataContractIssue, DataContractReport, PatientRecord


class DataContractError(ValueError):
    """The record cannot support a treatment-regime estimate at all.

    Raised out of `DataLayer.build_patient_state` rather than allowing a
    downstream module to fail on data the contract already rejected. Carries the
    report so a caller can say *which* requirement failed.
    """

    def __init__(self, report: DataContractReport) -> None:
        self.report = report
        self.issues = [issue for issue in report.issues if issue.severity == "error"]
        super().__init__("; ".join(issue.message for issue in self.issues) or "data contract failed")


# Physiologically possible ranges. A value outside these is a corrupt record,
# not an unusual patient: DAS28 is bounded by its own formula, and a negative
# inflammatory marker does not exist. Silently modelling one changes the
# recommendation with no indication that anything was wrong.
PLAUSIBLE_RANGES = {
    "das28": (0.0, 10.0),
    "crp": (0.0, 500.0),
    "esr": (0.0, 200.0),
    "egfr": (0.0, 200.0),
    "alt": (0.0, 5000.0),
    "ast": (0.0, 5000.0),
    "haq_di": (0.0, 3.0),
}


@dataclass(frozen=True)
class RAStudyConfig:
    """Active RA study definition used before training or inference."""

    primary_endpoint: str = "DAS28_response"
    # One completed treatment line plus the explicit open decision marker.
    minimum_treatment_events: int = 2
    minimum_encounters: int = 2
    required_variable_families: tuple[str, ...] = (
        "disease_activity",
        "inflammation",
        "serostatus",
        "safety_labs",
    )


class RADataContract:
    """Validates that a longitudinal patient record is usable for the RA MVP."""

    # The scoreable menu, straight from the shared vocabulary — the estimators,
    # the feasible-set filter and this contract must agree on arm names.
    treatment_arms = set(TREATMENT_ARMS)

    disease_activity_codes = {"das28", "cdai", "sdai", "tender_joint_count", "swollen_joint_count", "haq_di"}
    inflammation_codes = {"crp", "esr"}
    serostatus_codes = {"anti_ccp", "anti_ccp_positive", "rheumatoid_factor", "rf_positive"}
    safety_lab_codes = {"egfr", "alt", "ast", "pregnant", "pregnancy"}

    def __init__(self, config: RAStudyConfig | None = None) -> None:
        self.config = config or RAStudyConfig()

    def validate(self, patient: PatientRecord) -> DataContractReport:
        issues: list[DataContractIssue] = []
        line_events = [
            medication for medication in patient.medications
            if not is_concomitant(medication.name)
        ]

        from treatmentrx.diseases import rheumatoid_arthritis_definition
        eligible = ([record.display for record in patient.condition_records if record.routing_eligible]
                    if patient.condition_records else patient.conditions or [patient.disease])
        if not any(rheumatoid_arthritis_definition().matches(name) for name in eligible):
            issues.append(
                DataContractIssue(
                    field="disease",
                    severity="error",
                    message="RA MVP requires a rheumatoid arthritis diagnosis.",
                )
            )

        if len(line_events) < self.config.minimum_treatment_events:
            issues.append(
                DataContractIssue(
                    field="medications",
                    severity="error",
                    message=(
                        "At least one completed treatment-line event plus an open current "
                        "decision-point event are required."
                    ),
                )
            )
        if line_events and not is_current_decision(line_events[-1].name):
            issues.append(
                DataContractIssue(
                    field="medications.current_decision",
                    severity="error",
                    message=(
                        "The final treatment-line event must explicitly mark the current "
                        "decision point; otherwise the agent cannot know which visit it is "
                        "being asked to score."
                    ),
                )
            )
        elif line_events and line_events[-1].stop_day is not None:
            issues.append(
                DataContractIssue(
                    field="medications.current_decision.stop_day",
                    severity="error",
                    message="The current decision-point event must be open (no stopDay).",
                )
            )
        elif (
            line_events
            and line_events[-1].response
            and "unknown" not in line_events[-1].response.lower()
        ):
            issues.append(
                DataContractIssue(
                    field="medications.current_decision.response",
                    severity="error",
                    message=(
                        "The open current decision point cannot carry a known response; "
                        "that outcome has not occurred yet."
                    ),
                )
            )

        if len(patient.encounters) < self.config.minimum_encounters:
            issues.append(
                DataContractIssue(
                    field="encounters",
                    severity="warning",
                    message="Fewer than two encounters limits visit-intensity correction.",
                )
            )

        starts = [medication.start_day for medication in patient.medications]
        if starts != sorted(starts):
            issues.append(
                DataContractIssue(
                    field="medications.start_day",
                    severity="error",
                    message="Treatment events must be sortable into chronological stages.",
                )
            )

        # Three ways a medication list corrupts the stage history, all of which
        # `StageHistoryBuilder` reconstructed from silently. Invariant 13's rule:
        # an impossible value is an error, because modelling it moves the
        # recommendation with nothing to show for it. Measured before being
        # written — of six malformed records, five were accepted.
        negative = [
            medication for medication in patient.medications
            if medication.stop_day is not None
            and medication.stop_day < medication.start_day
        ]
        if negative:
            issues.append(
                DataContractIssue(
                    field="medications.stop_day",
                    severity="error",
                    message=(
                        "A treatment event ends before it starts "
                        f"({negative[0].name}: {negative[0].start_day} to "
                        f"{negative[0].stop_day}); the stage it defines has no duration."
                    ),
                )
            )

        # A duplicated FHIR resource is the one that reaches a number. It adds
        # a *stage*, so `stage_index` moves, and with it the remaining horizon
        # that `q_values` divides by (invariant 9) and the stage block the blip
        # is read from. Measured: duplicating one entry took the demo patient
        # from three stages to four with no diagnostic anywhere.
        seen: set[tuple[str, int]] = set()
        for medication in patient.medications:
            key = (medication.name, medication.start_day)
            if key in seen:
                issues.append(
                    DataContractIssue(
                        field="medications",
                        severity="error",
                        message=(
                            f"Duplicate treatment event ({medication.name} on day "
                            f"{medication.start_day}); it would be reconstructed as a "
                            "second decision point and shift the remaining horizon."
                        ),
                    )
                )
                break
            seen.add(key)

        # Overlap is a *warning*, not an error, and the difference is clinical
        # rather than technical: concomitant and combination therapy overlap
        # legitimately, and `is_concomitant` already excludes the clearest
        # cases from the line events above. What the estimators cannot
        # represent is two *line* treatments running at once, because the
        # sequential regime assumes one arm per stage. So it is reported and
        # served rather than refused; widening this to an error is a decision
        # about real extracts, not about this fixture.
        overlaps = [
            (first.name, second.name)
            for first, second in zip(line_events, line_events[1:])
            if first.stop_day is not None and first.stop_day > second.start_day
        ]
        if overlaps:
            issues.append(
                DataContractIssue(
                    field="medications.stop_day",
                    severity="warning",
                    message=(
                        f"{len(overlaps)} treatment line(s) overlap the next "
                        f"(first: {overlaps[0][0]} into {overlaps[0][1]}); the "
                        "sequential regime assumes one arm per stage."
                    ),
                )
            )

        # Units first: a range check on a value in the wrong unit is a range
        # check on the wrong number, and the conversion has already happened by
        # the time the record reaches here.
        issues.extend(self._unit_issues(patient))
        issues.extend(self._implausible_values(patient))
        issues.extend(self._unusable_values(patient))
        for record in patient.condition_records:
            if record.verification_status is None:
                issues.append(DataContractIssue(
                    field="conditions.verification_status", severity="warning",
                    message="Diagnosis verification status missing; accepted only under legacy research-input compatibility.",
                ))

        families = self._available_families(patient)
        missing = [family for family in self.config.required_variable_families if family not in families]
        for family in missing:
            issues.append(
                DataContractIssue(
                    field=f"observations.{family}",
                    severity="warning",
                    message=f"Missing RA variable family: {family}.",
                )
            )

        observed_arms = [self.normalize_treatment_arm(medication.name) for medication in patient.medications]
        if all(arm == MANUAL_REVIEW for arm in observed_arms):
            issues.append(
                DataContractIssue(
                    field="medications.name",
                    severity="warning",
                    message="No medication could be mapped to a configured RA treatment arm.",
                )
            )

        return DataContractReport(
            disease="Rheumatoid Arthritis",
            primary_endpoint=self.config.primary_endpoint,
            treatment_arms=sorted(self.treatment_arms),
            issues=issues,
            missing_variable_families=missing,
        )

    def normalize_treatment_arm(self, medication_name: str) -> str:
        return normalize_arm(medication_name)

    def _unit_issues(self, patient: PatientRecord) -> list[DataContractIssue]:
        """Report what was done with each reported unit.

        `data/units.py` converts recognised equivalents in the adapter; this is
        where the record says so. An incompatible unit — an ALT in mg/dL — is an
        error for the same reason an impossible value is: the number is not the
        quantity it claims to be, and modelling it anyway moves the
        recommendation with nothing on the face of it to show that.

        An unrecognised or absent unit is a *warning*, not an error. The value is
        modelled as canonical, which is the only thing that can be done with an
        unlabelled number, and the warning is the difference between a documented
        assumption and a silent one.
        """
        issues = []
        for observation in patient.observations:
            code = self._normalise(observation.code)
            result = units.check(code, observation.unit)
            if result is None or result.status == "canonical":
                continue
            severity = {
                "incompatible": "error",
                "unrecognised": "warning",
                "absent": "warning",
                "converted": "info",
            }[result.status]
            issues.append(
                DataContractIssue(
                    field=f"observations.{code}.unit",
                    severity=severity,
                    message=result.message,
                )
            )
        return issues

    def _implausible_values(self, patient: PatientRecord) -> list[DataContractIssue]:
        """Range-check the clinical values the estimators condition on."""
        issues = []
        for observation in patient.observations:
            code = self._normalise(observation.code)
            bounds = PLAUSIBLE_RANGES.get(code)
            if bounds is None or isinstance(observation.value, bool):
                continue
            if not isinstance(observation.value, (int, float)):
                continue
            low, high = bounds
            if not low <= float(observation.value) <= high:
                issues.append(
                    DataContractIssue(
                        field=f"observations.{code}",
                        severity="error",
                        message=(
                            f"{code}={observation.value} is outside the physiologically "
                            f"possible range [{low:g}, {high:g}]."
                        ),
                    )
                )
        return issues

    def _unusable_values(self, patient: PatientRecord) -> list[DataContractIssue]:
        """Flag values that will silently fall back to a default.

        A DAS28 recorded as the string "high" is not missing — the record claims
        to carry it — but nothing downstream can read it, so the estimators use
        a default and nobody is told.
        """
        return [
            DataContractIssue(
                field=f"observations.{self._normalise(observation.code)}",
                severity="error" if observation.value is None or isinstance(observation.value, bool) else "warning",
                message=(
                    f"{self._normalise(observation.code)} is recorded as a non-numeric value "
                    f"({observation.value!r}); " + (
                        "missing or boolean numeric observations are refused."
                        if observation.value is None or isinstance(observation.value, bool)
                        else "estimators will fall back to a default."
                    )
                ),
            )
            for observation in patient.observations
            if self._normalise(observation.code) in PLAUSIBLE_RANGES
            and (not isinstance(observation.value, (int, float)) or isinstance(observation.value, bool))
        ]

    def _normalise(self, code: str) -> str:
        return code.lower().replace("-", "_").replace(" ", "_")

    def _available_families(self, patient: PatientRecord) -> set[str]:
        codes = {self._normalise(observation.code) for observation in patient.observations
                 if observation.value is not None}
        families: set[str] = set()
        if codes & self.disease_activity_codes:
            families.add("disease_activity")
        if codes & self.inflammation_codes:
            families.add("inflammation")
        if codes & self.serostatus_codes:
            families.add("serostatus")
        if codes & self.safety_lab_codes:
            families.add("safety_labs")
        return families
