"""Study-only offers. Never attach a learned interval to a substituted action."""
from dataclasses import dataclass
from typing import Tuple

from agent_loop import protocol, rules
from patient_agents.persona import draw
from patient_agents.sequential import ACTIONS

ARMS = ("U", "S-full", "SA", "LA", "SR", "LR", "SG", "LG")
ACCEPTANCE = .9


@dataclass(frozen=True)
class Policy:
    arm: str
    rates: Tuple[float, ...] = (0.,) * 4

    def __post_init__(self):
        if self.arm not in ARMS or len(self.rates) != 4 or not all(0 <= q <= 1 for q in self.rates):
            raise ValueError("Invalid policy or visit rates")

    def offer(self, snap, visit):
        if self.arm == "U" or not snap.two:
            return None, 0.
        if self.arm == "S-full":
            return snap.simple, 1.
        if not snap.eligible:
            return None, 0.
        leader = snap.simple if self.arm[0] == "S" else snap.learned
        p = {"A": 1., "G": float(snap.gate), "R": self.rates[visit]}[self.arm[1]]
        return leader, p


def order(obs, snap, policy, usual, offer_draw, accept_draw, assignment_draw, acceptance=ACCEPTANCE):
    """Condition on the offer for the clinician, marginalize it for the logged propensity."""
    candidate, p = policy.offer(snap, obs["decision"])
    base = usual.probabilities(obs)
    if not 0 <= acceptance <= 1 or (p and candidate not in rules.feasible(obs)[0]):
        raise ValueError("Invalid clinician or infeasible proposal")
    made = offer_draw < p
    accepted = made and accept_draw < acceptance
    actual = candidate if accepted else draw(base, assignment_draw)

    def probability(rate):
        return (1 - acceptance*rate)*base[actual] + acceptance*rate*(actual == candidate)

    msg = protocol.order(obs["patient"], obs["decision"], actual,
                         "followed" if accepted else "usual_care", probability(p))
    protocol.check_order(msg, ACTIONS)
    return msg, dict(offer_probability=p, offered=made, proposed=candidate if made else None,
                     accepted=accepted, actual=actual, marginal=msg["propensity"],
                     conditional=probability(float(made)))
