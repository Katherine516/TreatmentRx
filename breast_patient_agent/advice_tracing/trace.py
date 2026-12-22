"""Trace a multi-stage agent's benefit to speaking, timing and action.

Protocol: `docs/ADVICE_TRACING_KNOWN_ANSWER_PROTOCOL_20261215.md`. Simulation only.

An advice policy is two lists with one [history, profile] array per visit:
`offer`, the probability of speaking, and `lead`, the probability that the named
treatment is the intensified one. Valuation is a single forward pass over the
history tree of `worldscreen.world`, which keeps every patient class separate.
There is no sampling, so a contrast that should be zero is zero to rounding.

The random-timing arm copies the agent's offer rate *per visit*. A single
overall rate would credit an agent with "timing" merely for speaking more at the
visits where everybody's advice matters more.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from patient_agents import sequential as seq
from patient_agents.world import TRAIT_CELLS
from worldscreen import world as w

MATERIAL = .01  # expected loss that counts as material, as in Study D


@lru_cache(maxsize=4)
def _final(world):
    """Q[last-visit history, trait, action, endpoint]: final outcome times history probability."""
    level = w.tree(world)[-1]
    ahead = np.einsum("jsaz,ze->jsae", w.transitions(world), w.G)
    index = level.function[:, None] + 4*np.arange(3)[None]
    return np.stack([np.einsum("nd,ndae->nae", level.alpha[:, j], ahead[j][index])
                     for j in range(len(TRAIT_CELLS))], axis=1)


@lru_cache(maxsize=4)
def masses(world):
    """Per visit, P(observed states given the actions, and the profile) as [history, profile]."""
    _, weight = w.profiles(world)
    return tuple(np.einsum("nj,gnj->ng", level.alpha.sum(axis=2), weight[:, level.start]) for level in w.tree(world))


def intensify(level, lead, offer, acceptance):
    """Probability of an intensified order: follow the offer, else usual care."""
    usual = level.usual[:, None]
    return np.where(level.choice[:, None], usual + acceptance*offer*(lead - usual), 0.)


def measure(world, lead, offer, acceptance=w.ACCEPTANCE):
    """Exact outcomes of one advice policy, following the histories it creates itself."""
    _, weight = w.profiles(world)
    levels, mass = w.tree(world), masses(world)
    reach = np.ones_like(mass[0])
    offers, chances = [], []
    for visit, level in enumerate(levels):
        if visit:
            before = p[level.parent]
            reach = reach[level.parent]*np.where(level.action[:, None] == 1, before, 1 - before)
        here = reach*mass[visit]*level.choice[:, None]
        offers.append(float((here*offer[visit]).sum()))
        chances.append(float(here.sum()))
        p = intensify(level, lead[visit], offer[visit], acceptance)
    q, totals = _final(world), 0.
    for first in np.unique(level.start):
        rows = level.start == first
        part = (np.einsum("ng,nje->gje", (reach*(1 - p))[rows], q[rows, :, 0], optimize=True)
                + np.einsum("ng,nje->gje", (reach*p)[rows], q[rows, :, 1], optimize=True))
        totals = totals + weight[:, first][:, :, None]*part
    share = weight.sum(axis=1)  # [profile, trait]
    return dict(zip(w.ENDPOINTS, map(float, totals.sum(axis=(0, 1)))), classes=totals[:, :, 0]/share, share=share,
                offers=offers, chances=chances, rates=[o/c if c else 0. for o, c in zip(offers, chances)])


def blind(world, rates):
    """Offers that ignore the patient: one probability per visit, at two-option visits."""
    return [np.broadcast_to(rate*level.choice[:, None], mass.shape)
            for rate, level, mass in zip(rates, w.tree(world), masses(world))]


def account(u, rs, rl, gs, gl):
    """Skill effects and the additive account, from five values of one endpoint."""
    timing, action = gl - rl, gl - gs
    timing_reference, action_random = gs - rs, rl - rs
    return dict(total=gl - u, speaking=rs - u, timing_share=(timing + timing_reference)/2,
                action_share=(action + action_random)/2, timing_skill=timing, action_skill=action,
                timing_with_reference=timing_reference, action_at_random=action_random,
                interaction=gl - gs - rl + rs)


def trace(world, lead, offer, reference, acceptance=w.ACCEPTANCE):
    """The five systems and their account on every endpoint."""
    nobody = blind(world, [0.]*seq.DECISIONS)
    cells = dict(U=measure(world, reference, nobody, acceptance), GL=measure(world, lead, offer, acceptance))
    random = blind(world, cells["GL"]["rates"])
    cells["GS"] = measure(world, reference, offer, acceptance)
    cells["RL"] = measure(world, lead, random, acceptance)
    cells["RS"] = measure(world, reference, random, acceptance)
    out = {e: account(*(cells[k][e] for k in ("U", "RS", "RL", "GS", "GL"))) for e in w.ENDPOINTS}
    out["cells"] = {}
    for name, cell in cells.items():
        loss = cell["classes"] - cells["U"]["classes"]
        out["cells"][name] = dict({e: cell[e] for e in w.ENDPOINTS}, offers=sum(cell["offers"]), rates=cell["rates"],
                                  harmed=float(cell["share"][loss <= -MATERIAL].sum()))
    return out
