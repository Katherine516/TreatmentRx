"""Protocol v1: the four messages that cross a component boundary.

Messages are plain dicts so they can be written to a JSONL transcript or sent
across a process boundary unchanged. Constructors build them; `check_*`
validate them. Intake is an allowlist, not a filter: an unexpected field is an
error, because silently dropping it would hide a leak instead of reporting it.
A separate denylist rejects, anywhere in a message, any key that names hidden
truth.
"""
from __future__ import annotations

import json

PROTOCOL = "agent-loop-protocol-v1"
DISEASE = ("controlled", "active", "advanced")
STATUSES = ("recommend", "equipoise", "review", "blocked")
SOURCES = ("followed", "usual_care", "equipoise_randomized")
HIDDEN = frozenset(("traits", "sensitivity", "susceptibility", "recovery", "truth", "b24_true", "hidden"))

OBSERVATION_FIELDS = frozenset(("protocol", "kind", "patient", "decision", "month", "persona", "history", "orders"))
HISTORY_FIELDS = frozenset(("month", "disease", "function"))
ORDER_ITEM_FIELDS = frozenset(("month", "action"))
RECOMMENDATION_FIELDS = frozenset(("protocol", "kind", "patient", "decision", "status", "action", "top_scored",
                                   "candidates", "q_values", "contrast", "removed", "rationale", "card", "agent"))
ORDER_FIELDS = frozenset(("protocol", "kind", "patient", "decision", "action", "source", "propensity"))
OUTCOME_FIELDS = frozenset(("protocol", "kind", "patient", "month", "b24"))


class ProtocolError(ValueError):
    """A message that must not cross the boundary."""


def _hidden_keys(value, path="message"):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in HIDDEN:
                yield "{}.{}".format(path, key)
            yield from _hidden_keys(item, "{}.{}".format(path, key))
    elif isinstance(value, (list, tuple)):
        for i, item in enumerate(value):
            yield from _hidden_keys(item, "{}[{}]".format(path, i))


def _check(message, kind, fields):
    if not isinstance(message, dict):
        raise ProtocolError("{} must be a dict".format(kind))
    leaked = list(_hidden_keys(message))
    if leaked:
        raise ProtocolError("hidden truth in a {}: {}".format(kind, ", ".join(leaked)))
    extra = set(message) - fields
    missing = fields - set(message)
    if extra or missing:
        raise ProtocolError("{} fields: unexpected {}, missing {}".format(kind, sorted(extra), sorted(missing)))
    if message["protocol"] != PROTOCOL or message["kind"] != kind:
        raise ProtocolError("not a {} {}".format(PROTOCOL, kind))


def observation(patient, decision, month, persona, history, orders):
    return {"protocol": PROTOCOL, "kind": "observation", "patient": patient, "decision": decision, "month": month,
            "persona": dict(persona), "history": [dict(h) for h in history], "orders": [dict(o) for o in orders]}


def check_observation(message, actions):
    _check(message, "observation", OBSERVATION_FIELDS)
    history, orders = message["history"], message["orders"]
    if len(history) != message["decision"] + 1 or len(orders) != message["decision"]:
        raise ProtocolError("history must hold one more visit than orders, ending at the current decision")
    for visit in history:
        if set(visit) != HISTORY_FIELDS:
            raise ProtocolError("history entry fields {}".format(sorted(visit)))
        if visit["disease"] not in DISEASE or not (isinstance(visit["function"], int) and 0 <= visit["function"] <= 3):
            raise ProtocolError("history entry out of range: {}".format(visit))
    for order in orders:
        if set(order) != ORDER_ITEM_FIELDS or order["action"] not in actions:
            raise ProtocolError("order entry {}".format(order))
    if not all(isinstance(v, str) for v in message["persona"].values()):
        raise ProtocolError("persona values must be category labels")
    return message


def recommendation(patient, decision, status, action, top_scored, candidates, q_values, contrast, removed,
                   rationale, card, agent):
    return {"protocol": PROTOCOL, "kind": "recommendation", "patient": patient, "decision": decision,
            "status": status, "action": action, "top_scored": top_scored, "candidates": list(candidates),
            "q_values": dict(q_values), "contrast": contrast, "removed": dict(removed), "rationale": rationale,
            "card": card, "agent": dict(agent)}


def check_recommendation(message):
    _check(message, "recommendation", RECOMMENDATION_FIELDS)
    if message["status"] not in STATUSES:
        raise ProtocolError("status {}".format(message["status"]))
    if (message["status"] == "recommend") != (message["action"] is not None):
        raise ProtocolError("an action is named exactly when the status is recommend")
    return message


def order(patient, decision, action, source, propensity):
    return {"protocol": PROTOCOL, "kind": "order", "patient": patient, "decision": decision, "action": action,
            "source": source, "propensity": propensity}


def check_order(message, actions):
    _check(message, "order", ORDER_FIELDS)
    if message["action"] not in actions or message["source"] not in SOURCES:
        raise ProtocolError("order {}".format(message))
    if not 0.0 < message["propensity"] <= 1.0:
        raise ProtocolError("an order's propensity must be in (0, 1]: {}".format(message["propensity"]))
    return message


def outcome(patient, month, b24):
    return {"protocol": PROTOCOL, "kind": "outcome", "patient": patient, "month": month, "b24": b24}


def check_outcome(message):
    _check(message, "outcome", OUTCOME_FIELDS)
    return message


def dumps(message):
    """One transcript line: sorted keys, so equal messages give equal bytes."""
    return json.dumps(message, sort_keys=True, separators=(",", ":"))
