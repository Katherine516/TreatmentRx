"""Observed export versus truth sidecar for a simulated patient.

The observed export holds only what care records would hold: the visible
persona, the decision-time observations, the actions and the 24-month outcome.
Latent traits, hidden persona attributes and the true state path stay in the
sidecar, for evaluation only.
"""
from __future__ import annotations

from treatmentrx.simulation.breast_agents.world import World, visible

LATENT_FIELDS = ("traits", "states", "steps", "hidden_persona")


def observed_history(trace):
    world = World(trace.world)
    return dict(patient_id=trace.patient_id, world=trace.world, policy=trace.policy,
                persona=dict(visible(world, trace.persona)),
                observations=[dict(o) for o in trace.observed],
                decisions=[dict(d) for d in trace.decisions],
                month_24=dict(function=trace.outcome["function"], disease_event=bool(trace.outcome["event"])))


def truth_sidecar(trace):
    world = World(trace.world)
    return dict(patient_id=trace.patient_id, traits=trace.traits.__dict__,
                hidden_persona={k: v for k, v in trace.persona.as_dict().items() if k in world.hidden},
                states=list(trace.states), steps=[dict(s) for s in trace.steps], outcome=dict(trace.outcome))
