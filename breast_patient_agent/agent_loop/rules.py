"""Declared hard rules for the fictional sequential world.

One rule set, read by both usual care and the agent's Layer 4, because in a
real service the standard-of-care constraints bind the clinician and the
decision-support tool alike. Removing an arm here happens before comparison,
so neither the clinician nor the agent can choose it, and the agent never needs
an estimate for it.

The only rule today: once disease is advanced, which this world makes
absorbing, intensifying cannot change the disease and B24 is already 0, so it is
removed. Further rules belong in this list with a reason each, never inline in
a policy.
"""
from __future__ import annotations

from patient_agents.sequential import ACTIONS

RULES = (
    ("intensified", lambda current: current["disease"] == "advanced",
     "advanced disease is absorbing in this world; intensifying cannot change it"),
)


def feasible(observation):
    """(feasible actions in menu order, {removed action: reason})."""
    current = observation["history"][-1]
    removed = {}
    for action, applies, reason in RULES:
        if applies(current):
            removed[action] = reason
    return [a for a in ACTIONS if a not in removed], removed
