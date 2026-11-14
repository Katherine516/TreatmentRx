"""Worlds, latent traits, transitions and observations for the breast demo.

Plan Sections 2-5 and 9, at their working defaults. Every number is fictional:
the parameter ledger below records each one with its status, and none is an
estimate of a real treatment effect. Transitions are written as small ordered
component distributions (attendance, burden, toxicity, recurrence, function), so
the exact enumeration and the sampled patients use exactly the same arithmetic.

Patient state is a tuple `(b0, b, x, f, e, risk)`:
`b0` baseline burden (1 small, 2 large); `b` current burden (0 none detectable,
1 small, 2 large); `x` severe toxicity (0/1); `f` function (0, 1, 2 for 0, 0.5,
1); `e` a disease event has occurred (progression before surgery or recurrence);
`risk` residual-disease risk after surgery ("", "low", "high").
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product

VERSION = "breast-agent-demo-v1"
WORLDS = ("W0", "W1", "W2", "W3", "W4", "H1", "H4")
DESCRIPTIONS = {
    "W0": "No useful personalization: lowering intensity saves no toxicity and escalation prevents no "
          "recurrence, so the fixed reference is best for everyone.",
    "W1": "Constitution changes the benefit-harm balance: age, comorbidity, fitness and activity shape "
          "toxicity susceptibility and recovery, and all four are observed.",
    "W2": "As W1, with imperfect observation: scans misread response 20% of the time and symptom "
          "reports carry each patient's reporting style.",
    "W3": "As W1, plus lifestyle and adherence: limited support and low fitness cause missed treatment, "
          "lowering delivered exposure.",
    "W4": "As W1, but fitness is hidden from the policy: what an unobserved modifier costs.",
    "H1": "Headroom world: as W1, plus escalation that mostly helps poor preoperative responders and "
          "costs lasting function in susceptible or slow-recovering patients; every modifier observed.",
    "H4": "As H1, but fitness is hidden from the policy.",
}
ACTIONS1 = ("continue", "lower")
ACTIONS2 = ("standard", "escalated")
STEPS = ("preop_1", "preop_2", "preop_3", "surgery", "adjuvant_1", "adjuvant_2", "followup_1", "followup_2")
MONTHS = {"preop": 1.5, "surgery": 1.5, "adjuvant": 3., "followup": 6.}
RESPONSE_CATEGORIES = ("response", "stable", "progression")
SYMPTOM_LEVELS = ("low", "moderate", "high")

# The fictional parameter ledger: every value the transitions use, with its status.
LEDGER = (
    dict(name="baseline burden", value="small .55, large .45", status="fictional"),
    dict(name="baseline function", value="no comorbidity: full .85; some: full .55, else half", status="fictional"),
    dict(name="response per preoperative step", value="high sensitivity .55, low .20; x.85 at intensity .75",
         status="fictional"),
    dict(name="progression per preoperative step", value="high sensitivity .02, low .07; x(1-.6 x response gain)",
         status="fictional"),
    dict(name="severe toxicity per treatment step", value="high susceptibility .45, low .08; x.55 at intensity "
         ".75 (x1 in W0); adjuvant x.30 standard, x1 escalated", status="fictional"),
    dict(name="function", value="severe toxicity: decline .6; otherwise decline .08, recover fast .50 / slow .10; "
         "surgery adds .32 decline", status="fictional"),
    dict(name="recurrence per step", value="adjuvant: low risk .015, high risk .06 (high sensitivity) or .10; "
         "follow-up: .03, .11, .18; escalation x.45 high risk with low sensitivity, x.80 with high sensitivity, "
         "x.90 low risk (x1 in W0)", status="fictional"),
    dict(name="persona to traits", value="P(high susceptibility) = .15 + .20 if 50 plus + .35 if comorbid; "
         "P(fast recovery) = .15 + .55 if fit + .10 if active - .05 if 50 plus; sensitivity .5 for everyone",
         status="fictional"),
    dict(name="missed treatment (W3 only)", value="limited support .18, good .04; x.6 if fitness high",
         status="fictional"),
    dict(name="escalation benefit (H worlds)", value="recurrence x.25 high risk with low sensitivity, x.95 with "
         "high sensitivity, x.95 low risk", status="fictional; tuning round 3 of 3, headroom targets not met"),
    dict(name="escalation harm (H worlds)", value="extra function decline per adjuvant step: .15 if high "
         "susceptibility, +.45 if slow recovery", status="fictional; tuning round 3 of 3, headroom targets not met"),
    dict(name="observation (W2 only)", value="response misread .20; symptom reports shifted half the time by "
         "reporting style", status="fictional"),
)
RESPONSE = {"high": .55, "low": .20}
PROGRESSION = {"high": .02, "low": .07}
SEVERE = {"high": .45, "low": .08}
RECOVER = {"fast": .50, "slow": .10}
# Headroom worlds only (plan Section 10): who escalation helps, and who it harms.
ESCALATION_BENEFIT = {"low": .25, "high": .95, "low risk": .95}
ESCALATION_HARM = {"susceptible": .15, "slow": .45}
RECURRENCE = {
    "adjuvant": {"low": .015, ("high", "high"): .06, ("high", "low"): .10},
    "followup": {"low": .03, ("high", "high"): .11, ("high", "low"): .18},
}


@dataclass(frozen=True)
class World:
    """A world by name. `conceal` hides further persona attributes from policies,
    which values restricted-information benchmarks without changing the mechanics."""
    name: str
    conceal: tuple = ()

    def __post_init__(self):
        if self.name not in WORLDS:
            raise ValueError(f"world must be one of {WORLDS}")

    @property
    def headroom(self):
        return self.name.startswith("H")

    @property
    def personalized(self):
        return self.name != "W0"

    @property
    def noisy(self):
        return self.name == "W2"

    @property
    def adherence(self):
        return self.name == "W3"

    @property
    def hidden(self):
        # Reporting style is never visible: it only colors what patients report.
        base = ("fitness", "reporting") if self.name in ("W4", "H4") else ("reporting",)
        return base + tuple(a for a in self.conceal if a not in base)

    @property
    def description(self):
        return DESCRIPTIONS[self.name]

    def roles(self):
        """Each persona attribute's declared role in this world."""
        modifier = "prognostic" if self.name == "W0" else "effect modifier"
        return dict(
            age_band=modifier, comorbidity=modifier,
            fitness=("hidden effect modifier" if "fitness" in self.hidden else
                     "effect modifier and adherence driver" if self.adherence else modifier),
            activity=modifier,
            support="adherence driver" if self.adherence else "inert",
            reporting="measurement bias" if self.noisy else "inert")


@dataclass(frozen=True)
class Traits:
    sensitivity: str
    susceptibility: str
    recovery: str


TRAIT_LEVELS = {"sensitivity": ("low", "high"), "susceptibility": ("low", "high"), "recovery": ("slow", "fast")}
TRAIT_CELLS = tuple(Traits(*levels) for levels in product(*TRAIT_LEVELS.values()))


def trait_distribution(persona):
    """Latent traits given the persona; the same in every world.

    Tumor sensitivity never depends on the persona: no lifestyle-to-tumor link.
    """
    older, comorbid = persona.age_band == "50_plus", persona.comorbidity == "some"
    susceptible = .15 + .20*older + .35*comorbid
    fast = .15 + .55*(persona.fitness == "high") + .10*(persona.activity == "high") - .05*older
    marginals = dict(sensitivity={"low": .5, "high": .5},
                     susceptibility={"low": 1 - susceptible, "high": susceptible},
                     recovery={"slow": 1 - fast, "fast": fast})
    return {t: marginals["sensitivity"][t.sensitivity] * marginals["susceptibility"][t.susceptibility]
            * marginals["recovery"][t.recovery] for t in TRAIT_CELLS}


def initial_states(comorbidity):
    full = .55 if comorbidity == "some" else .85
    return {(b0, b0, 0, f, 0, ""): pb*pf for b0, pb in ((1, .55), (2, .45))
            for f, pf in ((2, full), (1, 1 - full))}


def miss_probability(world, persona):
    if not world.adherence:
        return 0.
    return (.18 if persona.support == "limited" else .04) * (.6 if persona.fitness == "high" else 1.)


def attendance(miss):
    return {True: 1 - miss, False: miss} if miss else {True: 1.}


def exposure(world, state, action, attended):
    """Delivered preoperative intensity and its toxicity multiplier.

    The safety hold after severe toxicity is the same rule for every policy, and
    a patient whose disease progressed has left the modeled pathway.
    """
    b0, b, x, f, e, risk = state
    if e or x or not attended:
        return 0., 0.
    intensity = {"continue": 1., "lower": .75}[action]
    return intensity, (1. if intensity == 1. or not world.personalized else .55)


def burden_change(traits, state, intensity):
    b0, b, x, f, e, risk = state
    if e:
        return {"same": 1.}
    gain = {1.: 1., .75: .85, 0.: 0.}[intensity]
    down = RESPONSE[traits.sensitivity] * gain if b > 0 else 0.
    up = PROGRESSION[traits.sensitivity] * (1 - .6*gain)
    return {"down": down, "up": up, "same": 1 - down - up}


def toxicity_next(traits, x, multiplier):
    if multiplier > 0:
        severe = SEVERE[traits.susceptibility] * multiplier
    else:
        severe = .15 if x else 0.
    return {1: severe, 0: 1 - severe}


def function_change(traits, f, x_new, extra_decline=0.):
    if x_new:
        down, up = .6, 0.
    else:
        down, up = .08 + extra_decline, (RECOVER[traits.recovery] if f < 2 else 0.)
    if f == 0:
        down = 0.
    return {"down": down, "up": up, "same": 1 - down - up}


def recurrence(world, traits, state, adjuvant, phase):
    b0, b, x, f, e, risk = state
    if e or not risk:
        return {1: 0., 0: 1.}
    base = RECURRENCE[phase]["low" if risk == "low" else ("high", traits.sensitivity)]
    multiplier = 1.
    if world.headroom and adjuvant == "escalated":
        multiplier = ESCALATION_BENEFIT["low risk" if risk == "low" else traits.sensitivity]
    elif world.personalized and adjuvant == "escalated":
        multiplier = .90 if risk == "low" else .45 if traits.sensitivity == "low" else .80
    hazard = base * multiplier
    return {1: hazard, 0: 1 - hazard}


def escalation_decline(world, traits, state, adjuvant, phase):
    """Extra function decline per adjuvant step from escalation; headroom worlds only."""
    b0, b, x, f, e, risk = state
    if not world.headroom or adjuvant != "escalated" or phase != "adjuvant" or e or not risk:
        return 0.
    return (ESCALATION_HARM["susceptible"]*(traits.susceptibility == "high")
            + ESCALATION_HARM["slow"]*(traits.recovery == "slow"))


def adjuvant_multiplier(state, adjuvant, phase):
    b0, b, x, f, e, risk = state
    if phase != "adjuvant" or e or not risk:
        return 0.
    return 1. if adjuvant == "escalated" else .30


def apply_burden(state, move):
    b0, b, x, f, e, risk = state
    if move == "down":
        return (b0, b - 1, x, f, e, risk)
    if move == "up":
        return (b0, b, x, f, 1, risk) if b == 2 else (b0, b + 1, x, f, e, risk)
    return state


def apply_function(f, move):
    return f - 1 if move == "down" else f + 1 if move == "up" else f


def response_observation(world, state):
    b0, b, x, f, e, risk = state
    true = "progression" if e or b > b0 else "response" if b < b0 else "stable"
    noise = .2 if world.noisy else 0.
    return {c: (1 - noise if c == true else noise/2) for c in RESPONSE_CATEGORIES if c == true or noise}


def symptom_observation(world, reporting, state):
    level = 2 - state[3]
    shift = {"under": -1, "typical": 0, "over": 1}[reporting] if world.noisy else 0
    shifted = min(2, max(0, level + shift))
    if shifted == level:
        return {SYMPTOM_LEVELS[level]: 1.}
    return {SYMPTOM_LEVELS[level]: .5, SYMPTOM_LEVELS[shifted]: .5}


def observation1(world, reporting, state):
    """What the policy sees at decision 1: scan response, graded toxicity, reported symptoms."""
    tox = "severe" if state[2] else "none"
    return {(r, tox, s): pr*ps for r, pr in response_observation(world, state).items()
            for s, ps in symptom_observation(world, reporting, state).items()}


def observation2(world, reporting, state):
    """What the policy sees at decision 2: pathologic residual disease, toxicity, symptoms."""
    risk = state[5]
    residual = "yes" if risk == "high" else "no" if risk == "low" else "not operated"
    tox = "severe" if state[2] else "none"
    return {(residual, tox, s): p for s, p in symptom_observation(world, reporting, state).items()}


def visible(world, persona):
    return tuple((k, v) for k, v in persona.as_dict().items() if k not in world.hidden)


def outcome(state):
    """(R24, recovered, disease event, function at 24 months) for a final state."""
    f, e = state[3], state[4]
    return (0. if e else f/2, float(not e and f == 2), float(e), f/2)
