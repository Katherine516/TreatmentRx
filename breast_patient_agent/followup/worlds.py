"""E3 exact information screen. The evaluator integrates hidden states.

A policy sees only the visit, visible persona (optional), and Record. The
reference continuation always offers the simple action on two-option visits.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import product

import numpy as np
from scipy.sparse import csr_matrix

from patient_agents import sequential as seq
from patient_agents.world import TRAIT_CELLS
from selection_timing.policies import ACCEPTANCE
from selection_timing.snapshots import atomic
from .timing import OUTPUT

WORLDS = ("S1", "S2", "S3", "S4", "S5", "S6")
STATES = tuple(product(range(3), range(4)))
B = np.array([seq.benefit(s) for s in STATES])
MISSING = -1


@dataclass(frozen=True)
class Record:
    disease: int
    function: int
    fell: bool
    previous: int

    @property
    def usual(self):
        if self.disease == 2:
            return 0.
        if self.disease == 0:
            return .15
        return .35 if self.fell else .75


def reports(world, state, previous_d=None, previous_f=None, action=MISSING):
    """S3 delays non-advanced disease only. Advanced is always observed."""
    if world not in WORLDS:
        raise ValueError(world)
    d, f = state
    if world == "S3" and previous_d is not None and d != 2:
        d = previous_d
    functions = {f: 1.}
    if world == "S2":
        neighbors = [x for x in (f - 1, f + 1) if 0 <= x <= seq.TOP]
        functions = {f: .8, **{x: .2 / len(neighbors) for x in neighbors}}
    orders = {action: 1.}
    if world == "S6" and action != MISSING:
        orders = {action: .7, MISSING: .3}
    for measured, p in functions.items():
        for last, q in orders.items():
            yield Record(d, measured, previous_f is not None and measured < previous_f, last), p * q


def transition(world, trait, state, action):
    """S5 sensitivity analysis adds functional loss on previously non-falling paths."""
    for (d, f), p in seq.transition("S1", trait, state, seq.ACTIONS[action]):
        if (world == "S5" and action and trait.susceptibility == "high"
                and state[1] > 0 and f >= state[1]):
            yield (d, state[1] - 1), p * .4
            p *= .6
        yield (d, f), p


def nodes(world):
    # Construct the finite set of possible (truth, record) pairs.
    out = {}
    for s in STATES:
        for prev in [(None, None, MISSING), *product(range(2), range(4), range(2))]:
            for obs, _ in reports(world, s, *prev):
                out.setdefault((s, obs), len(out))
    return out


def kernel(world, index, trait, action):
    row, col, prob = [], [], []
    for (s, obs), i in index.items():
        a = 0 if s[0] == 2 else action
        for nxt, p in transition(world, trait, s, a):
            for record, q in reports(world, nxt, s[0], obs.function, a):
                row.append(i)
                col.append(index[nxt, record])
                prob.append(p * q)
    matrix = csr_matrix((prob, (row, col)), shape=(len(index), len(index)))
    np.testing.assert_allclose(matrix.sum(axis=1), 1., atol=1e-12, rtol=0)
    return matrix


def initial(world, index):
    groups = seq.groups(seq.World("S4" if world == "S4" else "S1"))
    mass = np.zeros((len(groups), len(TRAIT_CELLS), len(index)))
    for g, classes in enumerate(groups.values()):
        for trait, comorbidity, weight in classes:
            for s, p in seq.initial_states(comorbidity).items():
                for obs, q in reports(world, s):
                    mass[g, TRAIT_CELLS.index(trait), index[s, obs]] += weight * p * q
    np.testing.assert_allclose(mass.sum(), 1., atol=1e-12, rtol=0)
    return mass


def observable_score(mass, delta, records, persona):
    gain = (mass * delta).sum(axis=1)
    if not persona:
        gain = gain.sum(axis=0, keepdims=True)
    by_record = np.array([np.bincount(records, row) for row in gain])
    return by_record[:, records]


def optimize(mass, delta, records, simple, persona, risk=None):
    """Choose a sign AFTER integrating over all hidden paths per visible cell."""
    score = observable_score(mass, delta, records, persona)
    action = np.where(abs(score) < 1e-15, simple, score > 0)[:, None, :]
    if risk is not None:
        excess = observable_score(mass, risk, records, persona)[:, None, :] * (action - simple)
        action = np.where(excess > 1e-15, simple, action)
    change = action.astype(float) - simple
    return action, dict(gain=float(ACCEPTANCE * (mass * delta * change).sum()),
                        disagreement=float((mass * abs(change)).sum()))


@lru_cache(maxsize=None)
def screen(world, veto=False):
    index = nodes(world)
    obs = [o for _, o in index]
    ids = {o: i for i, o in enumerate(dict.fromkeys(obs))}
    records = np.array([ids[o] for o in obs])
    usual = np.array([o.usual for o in obs])
    simple = np.array([o.disease == 1 for o in obs], dtype=float)
    reference = usual + ACCEPTANCE * (simple - usual)
    matrices = [[kernel(world, index, t, a) for t in TRAIT_CELLS] for a in range(2)]
    terminal = np.array([seq.benefit(s) for s, _ in index])
    def continuation(endpoint):
        future = np.tile(endpoint, (len(TRAIT_CELLS), 1))
        deltas = []
        for _ in range(4):
            q0, q1 = [np.array([m @ v for m, v in zip(ms, future)]) for ms in matrices]
            deltas.append(q1 - q0)
            future = q0 + reference * (q1 - q0)
        return future, deltas[::-1]

    future, deltas = continuation(terminal)
    risks = continuation([float(s[0] == 2) for s, _ in index])[1] if veto else [None]*4
    start = initial(world, index)

    def advance(mass, probability):
        new = np.zeros_like(mass)
        for ms, action_mass in zip(matrices, (mass * (1 - probability), mass * probability)):
            for j, matrix in enumerate(ms):
                new[:, j] += (matrix.T @ action_mass[:, j].T).T
        np.testing.assert_allclose(new.sum(), 1., atol=1e-12, rtol=0)
        return new

    mass = start
    policies = {"usual": [usual] * 4, "simple": [reference] * 4, "history": [], "persona": []}
    opportunities = []
    for delta, risk in zip(deltas, risks):
        stage = {}
        for name in ("history", "persona"):
            action, stage[name] = optimize(mass, delta, records, simple, name == "persona", risk)
            policies[name].append(usual + ACCEPTANCE * (action - usual))
        if not veto and stage["persona"]["gain"] + 1e-12 < stage["history"]["gain"]:
            raise ArithmeticError("More information reduced one-visit optimal value")
        opportunities.append(stage)
        mass = advance(mass, reference)
    results = {}
    for name, policy in policies.items():
        mass = start
        for p in policy:
            mass = advance(mass, p)
        end = mass.sum(axis=(0, 1))
        results[name] = dict(value=float(end @ terminal),
                             advanced=float(end @ [s[0] == 2 for s, _ in index]),
                             function=float(end @ [s[1] for s, _ in index]))
    np.testing.assert_allclose(results["simple"]["value"], (start * future).sum(), atol=1e-12, rtol=0)
    return dict(arms=results, one_visit=opportunities)


if __name__ == "__main__":
    results = {world: screen(world) for world in WORLDS}
    atomic(OUTPUT / "worlds.json", results)
    for w, row in results.items():
        print(w, {name: round(a["value"], 7) for name, a in row["arms"].items()})
