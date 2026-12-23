"""The joint loop: the TreatmentRx research agent advises, the patient agent acts, over protocol messages.

Per patient, in order:

    observation     agent_loop.protocol.observation (unchanged): the patient's covariates as persona
                    labels, one history entry at month 0
    recommendation  agent_loop.protocol.recommendation (unchanged), from `real_data.agent.RealDataAgent`,
                    whose Layer 3 is TreatmentRx's DecisionLayer.assess_contrasts
    patient_action  this package's one new message: what the patient does (follow or decline the advice,
                    start or not, and every behaviour transition), each with its month
    order           agent_loop.protocol.order (unchanged), with the exact probability of that order
    outcome         agent_loop.protocol.outcome (unchanged): `b24` is the observed RMST24 fraction, or
                    None when follow-up ended before death or month 24

The patient's choice. Usual care would give arm A0 with the fitted propensity
e(x); that draw is the patient's default. On RECOMMEND a*: if a* = A0 the order
is a*; otherwise the patient follows the advice with probability rho, else keeps
A0. Any other status leaves A0. Whatever is ordered is then started with
probability 1 - pi, and a patient who took advice against their default
(discordant) deviates at kappa times the fitted rates. rho, pi and kappa are
assumed (`assumptions`); the clinician here relays the advice and adds no choice
of their own, so every departure from the advice is the patient's.

`expected` gives the exact value of the same system for one patient, which is
what the study uses; `run` produces the messages and a sampled outcome, for the
transcript and as a Monte Carlo check of `expected`.
"""
from __future__ import annotations

import math
import random

from active_patients import multistate as ms
from agent_loop import protocol
from real_data import agent as ag

KIND = "patient_action"
PATIENT_ACTION_FIELDS = frozenset(("protocol", "kind", "patient", "month", "action", "state"))
CHOICES = ("follow_advice", "decline_advice", "no_advice", "start", "not_start")
ACTIONS = CHOICES + tuple(ms.FROM_ON) + tuple(v[0] for v in ms.RETURNS.values()) + ("progression",)
PERSONA = ("ecog", "visceral", "liver", "cns", "log_ca153", "cdk_months", "progression", "de_novo", "prior_chemo",
           "prior_endocrine", "outside", "age")
AGENT_INFO = {"name": "treatmentrx-research-agent (real_data, one decision)", "layer3": "DecisionLayer.assess_contrasts"}


# Messages -------------------------------------------------------------------------------

def patient_action(patient, month, action, state):
    return {"protocol": protocol.PROTOCOL, "kind": KIND, "patient": patient, "month": month, "action": action,
            "state": state}


def check_patient_action(message):
    """Same discipline as agent_loop.protocol: an allowlist of fields and the hidden-truth denylist."""
    if not isinstance(message, dict):
        raise protocol.ProtocolError("patient_action must be a dict")
    leaked = list(protocol._hidden_keys(message))
    if leaked:
        raise protocol.ProtocolError("hidden truth in a patient_action: {}".format(", ".join(leaked)))
    if set(message) != PATIENT_ACTION_FIELDS:
        raise protocol.ProtocolError("patient_action fields {}".format(sorted(message)))
    if message["protocol"] != protocol.PROTOCOL or message["kind"] != KIND:
        raise protocol.ProtocolError("not a {} {}".format(protocol.PROTOCOL, KIND))
    if message["action"] not in ACTIONS or message["state"] not in ms.STATES + ("ordered",):
        raise protocol.ProtocolError("patient_action {}".format(message))
    return message


def _label(value):
    """A lossless category label: repr for floats, so the agent reads exactly what the record holds."""
    if value is None:
        return "none"
    return repr(value) if isinstance(value, float) else str(value)


def _parse(field, text):
    if text == "none":
        return None
    if field in ("ecog", "outside"):
        return text
    if field in ("log_ca153", "cdk_months", "age"):
        return float(text)
    return int(text)


def function_level(ecog):
    """agent_loop's `function` (0-3) from ECOG: 0 -> 3, 1 -> 2, 2+ -> 1; 0 means ECOG not recorded.
    The agent never reads it; the persona label `ecog` is authoritative."""
    return {"0": 3, "1": 2, "2+": 1}.get(ecog, 0)


def observation(patient, r):
    persona = {k: _label(r[k]) for k in PERSONA}
    history = [{"month": 0, "disease": "advanced", "function": function_level(r["ecog"])}]
    return protocol.observation(patient, 0, 0, persona, history, [])


def intake(message):
    """Layer 1: protocol checks, then the record the agent reads, rebuilt from the persona labels."""
    protocol.check_observation(message, ag.ARMS)
    row = {k: _parse(k, v) for k, v in message["persona"].items()}
    row["key"] = message["patient"]
    return row


def recommend(agent, patient, row):
    d = agent.decide(row)
    q = {ag.ARMS[a]: agent.model.q(row, a) for a in (0, 1)}
    action = None if d["action"] is None else ag.ARMS[d["action"]]
    contrast = {"difference": d["difference"], "se": d["se"], "lower": d["lower"],
                "robust_lower": d["robust_lower"], "bias_allowance": d["bias_allowance"]}
    card = "{}: {}".format(d["status"].upper(), action or "no recommendation; usual care decides")
    message = protocol.recommendation(patient, 0, d["status"], action, ag.ARMS[d["top"]], d["candidates"], q,
                                      contrast, {}, d["rationale"], card, AGENT_INFO)
    return protocol.check_recommendation(message)


# The patient's choice and its exact value ---------------------------------------------------

def order_probabilities(e1, advised, rho):
    """P(order = chemotherapy) and P(endocrine) given the usual-care propensity e1 and the advised arm."""
    if advised is None:
        return {1: e1, 0: 1 - e1}
    e = e1 if advised else 1 - e1
    return {advised: e + (1 - e) * rho, 1 - advised: (1 - e) * (1 - rho)}


def expected(world, r, advised, rho, kappa, pi, scale=1.0):
    """Exact RMST24 fraction of the system for this patient: advice `advised` (an arm or None)."""
    e1 = world.ps(r)
    if advised is None:
        return e1 * world.itt(r, 1, scale, 1.0, pi) + (1 - e1) * world.itt(r, 0, scale, 1.0, pi)
    e = e1 if advised else 1 - e1
    own = world.itt(r, advised, scale, 1.0, pi)
    return e * own + (1 - e) * (rho * world.itt(r, advised, scale, kappa, pi)
                                + (1 - rho) * world.itt(r, 1 - advised, scale, 1.0, pi))


def run(world, agent, n, seed, rho, kappa, pi, scale=1.0, log=None):
    """The loop for n patients drawn from the world's rows. Returns [(row, advised, b24, uncensored RMST24
    fraction)]; messages go to
    `log` (a list) when given. Every message is checked before it is logged."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        base = world.rows[rng.randrange(len(world.rows))]
        pid = "patient-{}-{:05d}".format(seed, i)
        u_default, u_follow = rng.random(), rng.random()
        messages = []
        obs = observation(pid, base)
        row = intake(obs)
        messages.append(obs)
        rec = recommend(agent, pid, row)
        messages.append(rec)
        e1 = world.ps(base)
        default = int(u_default < e1)
        advised = None if rec["action"] is None else ag.ARMS.index(rec["action"])
        discordant = False
        if advised is None:
            ordered, choice = default, "no_advice"
        elif advised == default:
            ordered, choice = advised, "follow_advice"
        elif u_follow < rho:
            ordered, choice, discordant = advised, "follow_advice", True
        else:
            ordered, choice = default, "decline_advice"
        messages.append(patient_action(pid, 0.0, choice, "ordered"))
        probability = order_probabilities(e1, advised, rho)[ordered]
        source = "followed" if advised is not None and ordered == advised else "usual_care"
        messages.append(protocol.check_order(protocol.order(pid, 0, ag.ARMS[ordered], source, probability), ag.ARMS))
        traj = world.patient(base, rng, ordered, scale, kappa if discordant else 1.0, pi)
        messages.append(patient_action(pid, 0.0, "start" if traj["started"] else "not_start",
                                       "on" if traj["started"] else "stopped"))
        end = min(traj["censor"], ag.TAU)
        for month, name, state in traj["events"]:
            if month < end and (traj["death"] is None or month < traj["death"]):
                messages.append(patient_action(pid, round(month, 3), name, state))
        death = traj["death"]
        if death is not None and death <= end:
            b24 = death / ag.TAU
        elif traj["censor"] >= ag.TAU:
            b24 = 1.0
        else:
            b24 = None
        messages.append(protocol.check_outcome(protocol.outcome(pid, 24, b24)))
        for m in messages:
            if m["kind"] == KIND:
                check_patient_action(m)
        if log is not None:
            log.extend(messages)
        realized = death / ag.TAU if death is not None and death < ag.TAU else 1.0
        out.append((base, advised, b24, realized))
    return out


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else math.nan
