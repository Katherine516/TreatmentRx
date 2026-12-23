"""Paired simulator for the S1 control and S3 delayed-report experiment."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from agent_loop import learners, protocol
from patient_agents import persona, sequential as seq
from patient_agents.world import TRAIT_CELLS, trait_distribution
from selection_timing.policies import ACCEPTANCE
from .worlds import STATES, B


@lru_cache(None)
def tables():
    population = persona.distribution()
    profiles = tuple(population)
    masses = np.cumsum(list(population.values()))
    traits = np.cumsum([[trait_distribution(p)[t] for t in TRAIT_CELLS] for p in profiles], axis=1)
    starts = np.cumsum([[seq.initial_states(p.comorbidity).get(s, 0.) for s in STATES]
                        for p in profiles], axis=1)
    kernel = np.zeros((len(TRAIT_CELLS), 12, 2, 12))
    for j, trait in enumerate(TRAIT_CELLS):
        for k, state in enumerate(STATES):
            for a, name in enumerate(seq.ACTIONS):
                for s, prob in seq.transition("S1", trait, state, name):
                    kernel[j, k, a, STATES.index(s)] = prob
    return profiles, masses, traits, starts, kernel.cumsum(axis=-1)


def draw(cdf, u):
    return (cdf[..., :-1] <= u[:, None]).sum(axis=1)


@dataclass
class Records:
    """Only measurements, visible persona, and prior orders cross into a policy."""
    profiles: list
    disease: list
    function: list
    orders: list

    def observations(self, stage, label):
        for i, profile in enumerate(self.profiles):
            visits = [dict(month=6*t, disease=protocol.DISEASE[self.disease[t][i]],
                           function=int(self.function[t][i])) for t in range(stage+1)]
            orders = [dict(month=6*t, action=seq.ACTIONS[self.orders[t][i]]) for t in range(stage)]
            obs = protocol.observation(f"{label}-{i}", stage, 6*stage, profile, visits, orders)
            yield protocol.check_observation(obs, seq.ACTIONS)

    def features(self, stage, include_persona=True):
        d, f = self.disease[stage], self.function[stage]
        zeros = np.zeros(len(d))
        prev = self.orders[stage - 1] if stage else zeros
        fall = f < self.function[stage - 1] if stage else zeros
        relapse = (d == 1) & (self.disease[stage - 1] == 0) if stage else zeros
        share = np.mean(self.orders[:stage], axis=0) if stage else zeros
        columns = [d == 1, f/3, fall, prev, relapse, share]
        if include_persona:
            for key, values in persona.ATTRIBUTES.items():
                if key != "reporting":
                    columns.append([p[key] == values[1] for p in self.profiles])
        return np.column_stack(columns).astype(float)


def simulate(world, seed, n, policy=None, choice=None):
    if world not in ("S1", "S3"):
        raise ValueError("Sampled adapter supports S1 and S3 only")
    rng = np.random.default_rng(seed)
    profiles, masses, traits, starts, kernel = tables()
    idx = draw(masses, rng.random(n))
    trait = draw(traits[idx], rng.random(n))
    state = draw(starts[idx], rng.random(n))
    visible = [dict(seq.visible(seq.World("S1"), p)) for p in profiles]
    record = Records([visible[i] for i in idx], [], [], [])
    assignment, acceptance, movement, patient = rng.random((4, 4, n))
    preference = rng.random(n)
    prior_d, prior_f = state // 4, state % 4
    propensities, events = [], []
    previous_received = np.zeros(n, dtype=int)
    for t in range(4):
        d, f = state // 4, state % 4
        observed = np.where(d == 2, 2, prior_d) if world == "S3" else d
        record.disease.append(observed)
        record.function.append(f)
        can = observed != 2
        simple = observed == 1
        p = np.where(can, np.where(simple, np.where(f < prior_f, .35, .75), .15), 0.)
        usual = (assignment[t] < p).astype(int)
        advice = np.full(n, -1)
        if policy is not None:
            proposed = np.asarray(policy(record, t))
            if proposed.shape != (n,) or not np.isin(proposed, (0, 1)).all():
                raise ValueError("Invalid selection policy")
            advice[can] = proposed[can]
        accepted = (advice >= 0) & (acceptance[t] < ACCEPTANCE)
        order = np.where(accepted, advice, usual)
        if choice is None:
            received = order
        else:
            received = choice(order.copy(), previous_received, f < prior_f, preference, patient[t])
            if not np.isin(received, (0, 1)).all() or (received > order).any():
                raise ValueError("Invalid receipt")
        events.append(dict(advice=advice, accepted=accepted, order=order, received=received,
                           disagreement=can & (advice >= 0) & (advice != simple)))
        record.orders.append(order)
        propensities.append(p)
        prior_d, prior_f, previous_received = d, f, received
        state = draw(kernel[trait, state, received], movement[t])
    return dict(record=record, p=np.array(propensities), events=events, value=B[state],
                endpoint=B[state]+rng.normal(0., seq.NOISE, n), advanced=state//4 == 2, function=state%4)


def trajectories(sample, label):
    record = sample["record"]
    if any((event["advice"] >= 0).any() or (event["received"] != event["order"]).any()
           for event in sample["events"]):
        raise ValueError("Training requires unassisted logs with complete receipt")
    stages = [list(record.observations(t, label)) for t in range(4)]
    return [learners.Trajectory(f"{label}-{i}", tuple(s[i] for s in stages),
                                tuple(seq.ACTIONS[a[i]] for a in record.orders),
                                tuple(p[i] if a[i] else 1-p[i] for p, a in zip(sample["p"], record.orders)),
                                float(y)) for i, y in enumerate(sample["endpoint"])]


def simple_policy(record, stage):
    return record.disease[stage] == 1


def summarize(sample, reference):
    delta = sample["value"] - reference["value"]
    result = {k: float(sample[k].mean()) for k in ("value", "advanced", "function")}
    result.update(gain=float(delta.mean()), paired_mcse=float(delta.std(ddof=1)/np.sqrt(len(delta))))
    for key in ("accepted", "order", "received", "disagreement"):
        result[key] = float(sum(event[key].mean() for event in sample["events"]))
    result["offers"] = float(sum((e["advice"] >= 0).mean() for e in sample["events"]))
    return result
