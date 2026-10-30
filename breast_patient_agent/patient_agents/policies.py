"""Comparator policies for the breast demo (plan Section 9).

A policy sees only what `engine.info1` and `engine.info2` hand it: the visible
persona, the decision-time observations and its own earlier choice. Only a
policy marked `privileged` also receives hidden traits, and it is labeled as an
unattainable benchmark wherever it is reported.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FixedPolicy:
    name: str
    action1: str
    action2: str
    privileged: bool = False

    def first(self, info):
        return self.action1

    def second(self, info):
        return self.action2


@dataclass(frozen=True)
class SimpleRule:
    """Lower intensity after severe toxicity or high reported symptoms; escalate
    only for residual disease without current severe toxicity."""
    name: str = "simple observed rule"
    privileged: bool = False

    def first(self, info):
        response, toxicity, symptoms = info["obs1"]
        return "lower" if toxicity == "severe" or symptoms == "high" else "continue"

    def second(self, info):
        residual, toxicity, symptoms = info["obs2"]
        return "escalated" if residual == "yes" and toxicity == "none" else "standard"


REFERENCE = FixedPolicy("fixed reference (continue, standard)", "continue", "standard")
ALWAYS_LOWER = FixedPolicy("always lower intensity", "lower", "standard")
ALWAYS_ESCALATE = FixedPolicy("always escalate adjuvant", "continue", "escalated")
SIMPLE = SimpleRule()
FIXED = (REFERENCE, ALWAYS_LOWER, ALWAYS_ESCALATE, SIMPLE)
