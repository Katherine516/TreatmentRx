"""Clinicians: usual care, and assisted care that reads the agent's recommendation.

Both return the exact probability of the action they gave, so every record the
loop produces carries a true propensity and supports off-policy evaluation.
Both are functions of the observed record (plus, when assisted, the agent's
deterministic recommendation for that record), so the system as a whole is a
stochastic policy of the observed history and can be valued exactly.

Randomness is coupled. Usual care draws its choice from the `assignment` uniform
for (patient, decision); assisted care uses the same uniform whenever it falls
back to usual care, and a separate `communication` uniform for whether the
clinician accepts. A patient and its twin therefore differ only where a
recommendation was followed or an equipoise was randomized.

Every parameter is declared, not measured.
"""
from __future__ import annotations

from agent_loop import protocol, rules
from patient_agents import persona as personas
from patient_agents.sequential import ACTIONS

FLOOR = .10


class UsualCare:
    """Confounded standard of care, reading only the observed record.

    Intensify mostly while disease is active and function has held; much less
    after a fall in function; rarely while disease is controlled. Every
    feasible action keeps at least 10% probability.
    """

    name = "usual care"

    def __init__(self, active=.75, active_after_fall=.35, controlled=.15):
        self.active, self.active_after_fall, self.controlled = active, active_after_fall, controlled

    def probabilities(self, observation):
        allowed, _ = rules.feasible(observation)
        if len(allowed) == 1:
            return {allowed[0]: 1.0}
        history = observation["history"]
        current = history[-1]
        fell = len(history) > 1 and current["function"] < history[-2]["function"]
        if current["disease"] == "active":
            p = self.active_after_fall if fell else self.active
        else:
            p = self.controlled
        p = min(1 - FLOOR, max(FLOOR, p))
        return {"standard": 1 - p, "intensified": p}

    def order(self, observation, u_choice):
        probabilities = self.probabilities(observation)
        action = personas.draw(probabilities, u_choice)
        return protocol.order(observation["patient"], observation["decision"], action, "usual_care",
                              probabilities[action])


class AssistedCare:
    """Usual care that follows a RECOMMEND with probability `acceptance`.

    EQUIPOISE, REVIEW and BLOCKED fall back to usual care, or, with
    `equipoise="randomize"`, an EQUIPOISE is settled 50:50 between the agent's
    feasible candidates: exploration only where the agent itself says the data
    cannot separate the arms.
    """

    def __init__(self, usual, acceptance=.9, equipoise="usual"):
        if not 0.0 <= acceptance <= 1.0 or equipoise not in ("usual", "randomize"):
            raise ValueError("acceptance in [0, 1]; equipoise 'usual' or 'randomize'")
        self.usual, self.acceptance, self.equipoise = usual, acceptance, equipoise
        self.name = "assisted care (acceptance {:g}, equipoise {})".format(acceptance, equipoise)

    def _randomized(self, observation, recommendation):
        if recommendation["status"] != "equipoise" or self.equipoise != "randomize":
            return None
        allowed, _ = rules.feasible(observation)
        candidates = [a for a in ACTIONS if a in recommendation["candidates"] and a in allowed]
        return candidates if len(candidates) > 1 else None

    def probabilities(self, observation, recommendation):
        base = self.usual.probabilities(observation)
        if recommendation["status"] == "recommend":
            followed = recommendation["action"]
            out = {a: (1 - self.acceptance) * base.get(a, 0.0) for a in ACTIONS}
            out[followed] += self.acceptance
        else:
            randomized = self._randomized(observation, recommendation)
            if randomized is None:
                return base
            out = {a: (1.0 / len(randomized) if a in randomized else 0.0) for a in ACTIONS}
        return {a: p for a, p in out.items() if p > 0}

    def order(self, observation, recommendation, u_accept, u_choice):
        probabilities = self.probabilities(observation, recommendation)
        if recommendation["status"] == "recommend" and u_accept < self.acceptance:
            action, source = recommendation["action"], "followed"
        else:
            randomized = self._randomized(observation, recommendation)
            if randomized is not None:
                action, source = randomized[min(int(u_choice * len(randomized)), len(randomized) - 1)], \
                    "equipoise_randomized"
            else:
                action, source = personas.draw(self.usual.probabilities(observation), u_choice), "usual_care"
        return protocol.order(observation["patient"], observation["decision"], action, source,
                              probabilities[action])
