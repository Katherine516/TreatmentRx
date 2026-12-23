"""Independent, reproducible random streams for each part of a simulated patient.

`generate_ra_cohort` draws everything from one `random.Random(seed)`, and every
published number depends on that exact draw order. A new layer that consumed
from the same stream would move all of them. So each layer, patient, stage and
event gets its own stream, derived from a canonical structured key:

    (world_version, seed, patient_id, layer, stage, event_kind, substream_id)

Two properties are the point. Adding or toggling one layer cannot change the
draws of another, and a patient's draws do not depend on how many patients came
before them, so patient 17 is the same patient in a cohort of 100 or of 10,000.

The key is serialised as a JSON list and hashed with SHA-256. Python's `hash()`
is salted per process, and joining strings with a delimiter is ambiguous
("a:b" + "c" and "a" + "b:c" collide), so neither is used. Floats are refused in
the integer fields, because 1 and 1.0 serialise differently and a caller who
passes one where they meant the other would silently get a different stream.
"""

from __future__ import annotations

import hashlib
import json
import random

LAYERS = (
    "population",
    "baseline",
    "communication",
    "assignment",
    "clinical",
    "observation",
    "reference",
)


def canonical_seed(*parts: object) -> int:
    """A 64-bit seed from any JSON-serialisable parts, in order.

    The one implementation of the key-to-seed step; `stream_seed` and
    `feedback.qualified_reference.substream_seed` both call it.
    """
    key = json.dumps(list(parts), separators=(",", ":"), sort_keys=True, ensure_ascii=True)
    return int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big")


def _require_int(name: str, value: object, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer of at least {minimum}, got {value!r}")


def stream_seed(
    world_version: str,
    seed: int,
    patient_id: str | int,
    layer: str,
    stage: int = 0,
    event_kind: str = "draw",
    substream_id: int = 0,
) -> int:
    """The seed for one (patient, layer, stage, event) stream."""
    if not isinstance(world_version, str) or not world_version.strip():
        raise ValueError("world_version must be a non-empty string")
    _require_int("seed", seed)
    if not (type(patient_id) is int or (isinstance(patient_id, str) and patient_id)):
        raise ValueError("patient_id must be a non-negative integer or a non-empty string")
    if type(patient_id) is int and patient_id < 0:
        raise ValueError("patient_id must be a non-negative integer or a non-empty string")
    if layer not in LAYERS:
        raise ValueError(f"layer must be one of {LAYERS}, got {layer!r}")
    _require_int("stage", stage)
    if not isinstance(event_kind, str) or not event_kind:
        raise ValueError("event_kind must be a non-empty string")
    _require_int("substream_id", substream_id)
    return canonical_seed(world_version, seed, patient_id, layer, stage, event_kind, substream_id)


def stream(
    world_version: str,
    seed: int,
    patient_id: str | int,
    layer: str,
    stage: int = 0,
    event_kind: str = "draw",
    substream_id: int = 0,
) -> random.Random:
    """A fresh `random.Random` for one (patient, layer, stage, event)."""
    return random.Random(
        stream_seed(world_version, seed, patient_id, layer, stage, event_kind, substream_id)
    )


__all__ = ["LAYERS", "canonical_seed", "stream", "stream_seed"]
