"""Demographic tables for simulated cohorts: a validator, a sampler and an audit.

A table is a versioned JSON aggregate, loaded from this package with
`importlib.resources`, never re-typed as Python constants
(`docs/DISEASE_DEMOGRAPHICS_SOURCES.md` section 6). The validator enforces the
parts of that contract that code can check; the parts that need a person (is
this the right population, may it be redistributed) are recorded fields whose
values the validator only checks for presence and consistency.

**What a table can and cannot claim.** `evidence_status` says where the masses
came from: observed, model_based, constructed or illustrative. An illustrative
table may only be used for software testing, and the validator refuses any other
`approved_use` for it, so an invented table cannot quietly become a calibrated
population. Reproducing a table's shares is a calibration check of the
sampler, not evidence that the simulated population is representative.

**States that are not zero.** A cell is observed, a structural zero, suppressed
or unknown. Suppressed and unknown cells cannot be sampled and cannot be
replaced by zero, so a table carrying them is refused for sampling until they
are resolved. Unknown age/sex mass is either absent, or explicitly excluded,
which changes the target and is recorded in the sampling manifest.

**Ages.** Bands are `[age_lower, age_upper)` in whole years. Only the oldest
band of each sex may be open (`age_upper` null), and then the table must state
`assumptions.open_band_width_years`, because sampling inside an open band needs
a top-coding assumption and the sampler will not invent one. Within a band,
ages are uniform unless the table says otherwise; no other within-band shape is
implemented, and the validator refuses one.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from importlib import resources
from statistics import NormalDist

from treatmentrx.simulation.population.streams import stream

SCHEMA_VERSION = "treatmentrx-demographic-table-v1"
EVIDENCE_STATUSES = ("observed", "model_based", "constructed", "illustrative")
SAMPLING_STATUSES = ("enabled", "disabled")
CELL_STATUSES = ("observed", "structural_zero", "suppressed", "unknown")
UNKNOWN_MASS_STATUSES = ("none", "excluded")
SEXES = ("female", "male")
WITHIN_BAND_SHAPES = ("uniform",)
ILLUSTRATIVE_USE = "software_testing_only"
MASS_TOLERANCE = 1e-9
_REQUIRED_SECTIONS = ("population", "variables", "source", "governance", "assumptions")


class DemographicTableError(ValueError):
    """A table that breaks the artifact contract."""


@dataclass(frozen=True)
class Cell:
    age_lower: int
    age_upper: int | None
    sex: str
    status: str
    mass: float | None


@dataclass(frozen=True)
class DemographicTable:
    table_id: str
    table_version: str
    evidence_status: str
    sampling_status: str
    approved_use: str
    cells: tuple[Cell, ...]
    unknown_mass_status: str
    unknown_mass: float
    open_band_width_years: int | None
    within_band_age: str
    raw: dict

    @property
    def sampleable(self) -> tuple[Cell, ...]:
        return tuple(c for c in self.cells if c.status == "observed" and c.mass)


def _fail(message: str) -> None:
    raise DemographicTableError(message)


def _finite_nonnegative(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        _fail(f"{where}: mass must be a finite non-negative number, got {value!r}")
    return float(value)


def validate(document: dict) -> DemographicTable:
    """Check a parsed table against the contract and return it typed.

    Refuses rather than repairs: a negative or non-finite mass, duplicate or
    overlapping bands, an unexplained total, an illustrative table claiming a
    real use, or an unresolved cell in a table marked for sampling.
    """
    if not isinstance(document, dict):
        _fail("a table must be a JSON object")
    if document.get("schema_version") != SCHEMA_VERSION:
        _fail(f"schema_version must be {SCHEMA_VERSION!r}")
    for key in ("table_id", "table_version", "approved_use"):
        if not isinstance(document.get(key), str) or not document[key].strip():
            _fail(f"{key} must be a non-empty string")
    for section in _REQUIRED_SECTIONS:
        if not isinstance(document.get(section), dict) or not document[section]:
            _fail(f"{section} must be a non-empty object")
    for section, keys in (
        ("population", ("description", "geography", "years", "case_definition", "unit", "setting", "index_time", "intended_use")),
        ("source", ("citation", "extraction")),
        ("governance", ("license", "redistribution", "review_status")),
    ):
        for key in keys:
            value = document[section].get(key)
            if not isinstance(value, str) or not value.strip():
                _fail(f"{section}.{key} must be a non-empty string")
    age = document["variables"].get("age")
    if not isinstance(age, dict) or age.get("unit") != "years" or age.get("bands") != "[age_lower, age_upper)":
        _fail("variables.age must declare years and [age_lower, age_upper) bands")
    sex = document["variables"].get("sex")
    if (not isinstance(sex, dict) or sex.get("categories") != list(SEXES)
            or not isinstance(sex.get("semantics"), str) or not sex["semantics"].strip()):
        _fail("variables.sex must declare female/male categories and their semantics")
    evidence = document.get("evidence_status")
    if evidence not in EVIDENCE_STATUSES:
        _fail(f"evidence_status must be one of {EVIDENCE_STATUSES}")
    sampling = document.get("sampling_status")
    if sampling not in SAMPLING_STATUSES:
        _fail(f"sampling_status must be one of {SAMPLING_STATUSES}")
    if evidence == "illustrative" and document["approved_use"] != ILLUSTRATIVE_USE:
        _fail(f"an illustrative table may only be approved for {ILLUSTRATIVE_USE!r}")
    for key in ("license", "redistribution", "review_status"):
        if not document["governance"].get(key):
            _fail(f"governance.{key} is required")

    assumptions = document["assumptions"]
    shape = assumptions.get("within_band_age", "uniform")
    if shape not in WITHIN_BAND_SHAPES:
        _fail(f"assumptions.within_band_age must be one of {WITHIN_BAND_SHAPES}")
    open_width = assumptions.get("open_band_width_years")
    if open_width is not None and (type(open_width) is not int or open_width <= 0):
        _fail("assumptions.open_band_width_years must be a positive integer")

    raw_cells = document.get("cells")
    if not isinstance(raw_cells, list) or not raw_cells:
        _fail("cells must be a non-empty list")
    cells = []
    for i, raw in enumerate(raw_cells):
        where = f"cells[{i}]"
        if not isinstance(raw, dict):
            _fail(f"{where} must be an object")
        lower, upper = raw.get("age_lower"), raw.get("age_upper")
        if type(lower) is not int or lower < 0:
            _fail(f"{where}: age_lower must be a non-negative integer")
        if upper is not None and (type(upper) is not int or upper <= lower):
            _fail(f"{where}: age_upper must be null or an integer above age_lower")
        if raw.get("sex") not in SEXES:
            _fail(f"{where}: sex must be one of {SEXES}")
        status = raw.get("status")
        if status not in CELL_STATUSES:
            _fail(f"{where}: status must be one of {CELL_STATUSES}")
        mass = raw.get("mass")
        if status == "observed":
            mass = _finite_nonnegative(mass, where)
        elif status == "structural_zero":
            if _finite_nonnegative(mass, where) != 0:
                _fail(f"{where}: a structural zero carries mass 0")
            mass = 0.0
        elif mass is not None:
            _fail(f"{where}: a {status} cell has no usable mass; leave it null rather than zero")
        cells.append(Cell(lower, upper, raw["sex"], status, mass))

    for sex in SEXES:
        bands = sorted((c for c in cells if c.sex == sex), key=lambda c: c.age_lower)
        for first, second in zip(bands, bands[1:]):
            if first.age_upper is None:
                _fail(f"{sex}: only the oldest band may be open")
            if second.age_lower < first.age_upper:
                _fail(f"{sex}: bands [{first.age_lower}, {first.age_upper}) and "
                      f"[{second.age_lower}, ...) overlap or duplicate")
        if any(c.age_upper is None and c.status == "observed" and c.mass for c in bands) and open_width is None:
            _fail(f"{sex}: an open upper band needs assumptions.open_band_width_years")

    unknown = document.get("unknown_mass", {})
    if not isinstance(unknown, dict):
        _fail("unknown_mass must be an object")
    unknown_status = unknown.get("status")
    if unknown_status not in UNKNOWN_MASS_STATUSES:
        _fail(f"unknown_mass.status must be one of {UNKNOWN_MASS_STATUSES}")
    unknown_value = _finite_nonnegative(unknown.get("mass", 0.0), "unknown_mass")
    if unknown_status == "none" and unknown_value:
        _fail("unknown_mass.status 'none' requires mass 0")
    if unknown_status == "excluded" and not unknown.get("target_change"):
        _fail("excluding unknown mass changes the target; unknown_mass.target_change must say how")

    unresolved = [c for c in cells if c.status in ("suppressed", "unknown")]
    resolved_total = sum(c.mass for c in cells if c.status in ("observed", "structural_zero"))
    if not unresolved:
        if abs(resolved_total + unknown_value - 1.0) > MASS_TOLERANCE:
            _fail(f"cell masses plus unknown mass sum to {resolved_total + unknown_value!r}, not 1")
    elif resolved_total + unknown_value > 1.0 + MASS_TOLERANCE:
        _fail("resolved masses already exceed 1 before the unresolved cells")
    if sampling == "enabled":
        if unresolved:
            _fail("a table with suppressed or unknown cells cannot be enabled for sampling")
        if not any(c.status == "observed" and c.mass for c in cells):
            _fail("a table enabled for sampling needs at least one observed cell with mass")

    return DemographicTable(
        table_id=document["table_id"],
        table_version=document["table_version"],
        evidence_status=evidence,
        sampling_status=sampling,
        approved_use=document["approved_use"],
        cells=tuple(cells),
        unknown_mass_status=unknown_status,
        unknown_mass=unknown_value,
        open_band_width_years=open_width,
        within_band_age=shape,
        raw=document,
    )


def load_packaged(name: str) -> DemographicTable:
    """Load and validate one table shipped in this package's `tables/`."""
    if "/" in name or "\\" in name or not name.endswith(".json"):
        raise ValueError("name must be a bare .json file name in the tables directory")
    text = resources.files("treatmentrx.simulation.population").joinpath("tables").joinpath(name).read_text("utf-8")
    return validate(json.loads(text))


@dataclass(frozen=True)
class SampledDemographics:
    patient_id: int
    sex: str
    age_years: float
    cell_index: int


def sample(table: DemographicTable, n: int, seed: int, world_version: str) -> list[SampledDemographics]:
    """Draw `n` patients' age and sex jointly, one independent stream each.

    IID inverse-CDF over the sampleable cells (renormalised when unknown mass is
    excluded, which the table had to declare), then a uniform age within the
    band. Patient `i` is identical whatever `n` is.
    """
    if table.sampling_status != "enabled":
        raise DemographicTableError(f"table {table.table_id!r} is not enabled for sampling")
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    # Validate the stream key even when there are no patients to draw.
    stream(world_version, seed, 0, "population", 0, "demographics", 0)
    cells = [(i, c) for i, c in enumerate(table.cells) if c.status == "observed" and c.mass]
    total = sum(c.mass for _, c in cells)
    out = []
    for patient in range(n):
        rng = stream(world_version, seed, patient, "population", 0, "demographics", 0)
        target = rng.random() * total
        cumulative = 0.0
        chosen_index, chosen = cells[-1]
        for index, cell in cells:
            cumulative += cell.mass
            if target < cumulative:
                chosen_index, chosen = index, cell
                break
        upper = chosen.age_upper if chosen.age_upper is not None else chosen.age_lower + table.open_band_width_years
        age = chosen.age_lower + rng.random() * (upper - chosen.age_lower)
        out.append(SampledDemographics(patient, chosen.sex, age, chosen_index))
    return out


def audit(table: DemographicTable, draws: list[SampledDemographics], family_alpha: float = 0.01) -> dict:
    """Target versus achieved shares, with the multiplicity and rare cells handled.

    For IID draws each cell count is binomial. A standardised residual is
    compared against a Bonferroni threshold across the cells that can be
    assessed; both the expected cell count and its complement must be at
    least five. Otherwise the cell is reported but not judged, because the
    normal approximation does not hold there. A single
    three-SE rule per cell would fail somewhere by chance in a table this size.
    """
    if (isinstance(family_alpha, bool) or not isinstance(family_alpha, (int, float))
            or not 0 < family_alpha < 1):
        raise ValueError("family_alpha must be a number strictly between 0 and 1")
    if table.sampling_status != "enabled":
        raise DemographicTableError("a disabled table cannot certify a sampling audit")
    cells = [(i, c) for i, c in enumerate(table.cells) if c.status == "observed" and c.mass]
    total = sum(c.mass for _, c in cells)
    n = len(draws)
    counts = {i: 0 for i, _ in cells}
    patient_ids = set()
    for draw in draws:
        if type(draw.patient_id) is not int or draw.patient_id < 0 or draw.patient_id in patient_ids:
            raise ValueError("audit draws require distinct non-negative integer patient IDs")
        patient_ids.add(draw.patient_id)
        if draw.cell_index not in counts:
            raise ValueError(f"draw for patient {draw.patient_id} is in a cell that cannot be sampled")
        counts[draw.cell_index] += 1
        cell = table.cells[draw.cell_index]
        upper = cell.age_upper if cell.age_upper is not None else cell.age_lower + table.open_band_width_years
        if not cell.age_lower <= draw.age_years < upper or draw.sex != cell.sex:
            raise ValueError(f"patient {draw.patient_id}'s age or sex lies outside its cell")
    assessable = [i for i, c in cells if min(n * c.mass / total, n * (1.0 - c.mass / total)) >= 5.0]
    threshold = NormalDist().inv_cdf(1.0 - family_alpha / (2.0 * max(len(assessable), 1)))
    report = []
    worst = 0.0
    for i, cell in cells:
        p = cell.mass / total
        expected = n * p
        entry = {"cell_index": i, "sex": cell.sex, "age_lower": cell.age_lower, "age_upper": cell.age_upper,
                 "target_share": round(p, 6), "achieved_share": round(counts[i] / n, 6) if n else None,
                 "expected": round(expected, 3), "observed": counts[i]}
        if i in assessable:
            z = (counts[i] - expected) / math.sqrt(n * p * (1.0 - p)) if 0 < p < 1 else 0.0
            entry["z"] = round(z, 3)
            worst = max(worst, abs(z))
        else:
            entry["z"] = None
            entry["note"] = "expected cell or complement count under 5: reported, not judged"
        report.append(entry)
    return {
        "table_id": table.table_id,
        "evidence_status": table.evidence_status,
        "approved_use": table.approved_use,
        "draws": n,
        "unknown_mass_excluded": table.unknown_mass if table.unknown_mass_status == "excluded" else 0.0,
        "family_alpha": family_alpha,
        "threshold_abs_z": round(threshold, 4),
        "max_abs_z": round(worst, 4),
        "cells_assessed": len(assessable),
        "status": "assessed" if assessable else "not_assessable",
        "passed": worst <= threshold if assessable else None,
        "cells": report,
    }


__all__ = [
    "Cell",
    "DemographicTable",
    "DemographicTableError",
    "SCHEMA_VERSION",
    "SampledDemographics",
    "audit",
    "load_packaged",
    "sample",
    "validate",
]
