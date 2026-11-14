"""A cohort of patient agents from a sequential world, advanced one visit at a time.

Each patient's randomness comes from streams keyed by (cohort seed, patient
index, layer, decision, event), never by the policy that treats it. The keys
for persona, traits, initial state, transitions and outcome noise are exactly
those of `patient_agents.sequential.simulate_patient`, so a patient given the
same actions here and there has the same history. Two cohorts built with the
same world, seed and size are the same patients; running one under each
system gives every patient a counterfactual twin.

Clinician randomness is supplied by the environment as well (`uniform`), on
the `assignment` and `communication` layers, so usual care draws the same
choice for a patient whether or not an agent is also advising.

Hidden traits and noise-free outcomes are reachable only through `Oracle`.
"""
from __future__ import annotations

from statistics import NormalDist

from agent_loop import protocol
from patient_agents import persona as personas
from patient_agents import sequential as seq
from patient_agents.world import trait_distribution
from treatmentrx.simulation.population.streams import canonical_seed, stream

VERSION = seq.VERSION  # the same streams as the engine's sampler


def cohort_seed(world_name, label, seed):
    """A distinct, reproducible seed per (world, cohort label, study seed)."""
    return canonical_seed("agent-loop-cohort-v1", world_name, label, seed) % (2 ** 62)


class PatientAgent:
    """One patient: persona, hidden traits, observed states, delivered actions."""

    def __init__(self, world, seed, index):
        self.world, self.seed, self.index = world, seed, index
        self.patient_id = "P-{:05d}".format(index)
        self.persona = personas.sample(stream(VERSION, seed, index, "population", 0, "persona"))
        self._traits = personas.draw(trait_distribution(self.persona), self.uniform("baseline", 0, "traits"))
        self.states = (personas.draw(seq.initial_states(self.persona.comorbidity),
                                     self.uniform("baseline", 0, "initial")),)
        self.actions = ()

    def uniform(self, layer, decision, kind):
        return stream(VERSION, self.seed, self.index, layer, decision, kind).random()

    @property
    def decision(self):
        return len(self.actions)

    @property
    def done(self):
        return self.decision == seq.DECISIONS

    def observation(self):
        if self.done:
            raise RuntimeError("no decision remains for {}".format(self.patient_id))
        history = [{"month": seq.VISITS[i], "disease": protocol.DISEASE[d], "function": f}
                   for i, (d, f) in enumerate(self.states)]
        orders = [{"month": seq.VISITS[i], "action": a} for i, a in enumerate(self.actions)]
        return protocol.observation(self.patient_id, self.decision, seq.VISITS[self.decision],
                                    dict(seq.visible(self.world, self.persona)), history, orders)

    def apply(self, action):
        """Deliver an action and draw the next six-month state."""
        if self.done:
            raise RuntimeError("no decision remains for {}".format(self.patient_id))
        k = self.decision
        table = dict(seq.transition(self.world.name, self._traits, self.states[-1], action))
        self.states += (personas.draw(table, self.uniform("clinical", k, "transition")),)
        self.actions += (action,)

    def _true_b24(self):
        return seq.benefit(self.states[-1])

    def outcome(self):
        """B24 as measured: the true value plus the engine's Gaussian measurement error."""
        if not self.done:
            raise RuntimeError("the outcome is measured at month 24")
        u = self.uniform("observation", seq.DECISIONS, "biomarker")
        noise = seq.NOISE * NormalDist().inv_cdf(min(1 - 1e-12, max(1e-12, u)))
        return protocol.outcome(self.patient_id, seq.VISITS[-1], self._true_b24() + noise)


class Cohort:
    """N patient agents of one world; the same (world, label, seed, n) is the same patients."""

    def __init__(self, world, label, seed, n):
        self.world, self.label = world, label
        self.seed = cohort_seed(world.name, label, seed)
        self.patients = [PatientAgent(world, self.seed, i) for i in range(n)]
        self._by_id = {p.patient_id: p for p in self.patients}

    def __len__(self):
        return len(self.patients)

    @property
    def done(self):
        return all(p.done for p in self.patients)

    def observations(self):
        return [p.observation() for p in self.patients if not p.done]

    def uniform(self, patient_id, layer, decision, kind):
        """Clinician randomness, keyed by patient and decision like everything else."""
        return self._by_id[patient_id].uniform(layer, decision, kind)

    def apply(self, orders):
        """Deliver one order to every patient still on the pathway."""
        pending = {p.patient_id for p in self.patients if not p.done}
        if set(orders) != pending:
            raise ValueError("orders must cover exactly the patients awaiting a decision")
        for patient_id, message in orders.items():
            protocol.check_order(message, seq.ACTIONS)
            patient = self._by_id[patient_id]
            if message["decision"] != patient.decision:
                raise ValueError("order for the wrong decision: {}".format(message))
            patient.apply(message["action"])

    def outcomes(self):
        return [p.outcome() for p in self.patients]


class Oracle:
    """The evaluator's view of a cohort: hidden traits and noise-free outcomes."""

    def __init__(self, cohort):
        self._cohort = cohort

    def traits(self, patient_id):
        return self._cohort._by_id[patient_id]._traits

    def true_b24(self, patient_id):
        patient = self._cohort._by_id[patient_id]
        if not patient.done:
            raise RuntimeError("the outcome is measured at month 24")
        return patient._true_b24()

    def history(self, patient_id):
        patient = self._cohort._by_id[patient_id]
        return patient.states, patient.actions
