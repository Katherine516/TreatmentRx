"""Exact S1 evaluation. The Study D tree drops advanced states with zero B24.
For function and disease outcomes integrate those branches to month 24 under
their sole feasible order. No hidden trait enters a policy.
"""
from functools import lru_cache
import numpy as np

from agent_loop import abstention, clinicians, protocol
from patient_agents import sequential as seq
from .policies import ACCEPTANCE


def check(x, y, label):
    if not np.allclose(x, y, atol=1e-10, rtol=0):
        raise ArithmeticError(label)


def state_id(obs):
    now = obs["history"][-1]
    return protocol.DISEASE.index(now["disease"])*4 + now["function"]


@lru_cache(None)
def tail(trait, state, action, remaining):
    """Final disease masses, final function and total falls on a branch leaving the tree."""
    result = np.zeros(5)
    for (d, f), p in seq.transition("S1", trait, state, action):
        result[4] += p * (f < state[1])
        if remaining == 1:
            result[d] += p
            result[3] += p * f
        elif d == 2:
            result += p * tail(trait, (d, f), "standard", remaining-1)
    return result


class Tree:
    def __init__(self, care="current"):
        t = self.base = abstention.tree()
        self.keys = np.asarray(t.key)
        self.parents = np.asarray(t.parent)
        self.previous = np.asarray(t.action)
        self.mass = np.asarray(t.mass)
        self.stage = np.array([o["decision"] for o in t.observations])
        self.visit = self.stage[self.keys]
        self.levels = [np.flatnonzero(self.visit == i) for i in range(4)]
        self.usual = clinicians.UsualCare(**abstention.CARE[care])
        self.u = np.asarray(abstention.usual_policy(care))
        self.weights = np.array([w for _, w in t.classes])
        check(self.weights.sum(), 1, "Class mass")
        terminal, offset, std, intensified = zip(*t.terminal)
        self.end = np.array(terminal)
        self.std, self.delta = np.array(std), np.array(intensified) - std
        self.index = np.asarray(offset)[:, None] + np.arange(self.std.shape[1])
        self.secondary = self._secondary()
        self.usual_reach = self.reach(self.u)
        self.u_gap = self._usual_continuation()
        check(self.mass[self.levels[0]].sum(), 1., "Initial mass")
        if care == "current" and (round(self.value(self.u), 4) != .5990 or round(t.best, 4) != .6394):
            raise ArithmeticError("S1 benchmark changed")

    def _secondary(self):
        # Reconstruct node masses by hidden class, preserving Study D's ordering.
        t = self.base
        traits = tuple(k[1] for k, _ in t.classes[:self.std.shape[1]])
        starts = {}
        for (persona, _), classes in seq.groups(seq.World("S1")).items():
            if tuple(x[0] for x in classes) != traits:
                raise ArithmeticError("Unequal class grids")
            for state, masses in seq._starts(classes).items():
                starts[persona, state] = masses
        state = np.array([state_id(o) for o in t.observations])[self.keys]
        transitions = np.zeros((8, 2, 12, len(traits)))
        moments = np.zeros((4, 8, 2, len(traits), 5))
        for s in range(8):
            for a, action in enumerate(seq.ACTIONS):
                for j, trait in enumerate(traits):
                    for (d, f), p in seq.transition("S1", trait, divmod(s, 4), action):
                        transitions[s, a, 4*d+f, j] = p
                    for v in range(4):
                        moments[v, s, a, j] = tail(trait, divmod(s, 4), action, 4-v)
        check(transitions.sum(axis=2), 1, "Transition probabilities")
        likelihood = np.empty((len(state), len(traits)))
        for i in self.levels[0]:
            persona = tuple(t.observations[self.keys[i]]["persona"].items())
            likelihood[i] = starts[persona, divmod(state[i], 4)]
        for idx in self.levels[1:]:
            parent = self.parents[idx]
            likelihood[idx] = likelihood[parent]*transitions[state[parent], self.previous[idx], state[idx]]
        check(likelihood.sum(axis=1), self.mass, "Node mass")
        out = np.empty((len(state), 2, 5))
        for v, idx in enumerate(self.levels):
            for s in range(8):
                rows = idx[state[idx] == s]
                out[rows] = np.einsum("ij,ajk->iak", likelihood[rows], moments[v, s])
        return out

    def reach(self, p, standard=None):
        """Policy action factors only. For coupled prefixes, the two factors can sum to <1."""
        if standard is None:
            standard = 1-p
        w = np.ones(len(self.mass))
        for idx in self.levels[1:]:
            parent = self.parents[idx]
            k = self.keys[parent]
            w[idx] = w[parent] * np.where(self.previous[idx], p[k], standard[k])
        return w

    def per_class(self, p, reach):
        vals = self.std + p[self.keys[self.end], None]*self.delta
        totals = np.bincount(self.index.ravel(), (vals*reach[self.end, None]).ravel())
        return totals/self.weights

    def value(self, p):
        return float(self.per_class(p, self.reach(p)) @ self.weights)

    def _usual_continuation(self):
        b = np.zeros((len(self.mass), 2))
        b[self.end, 0] = self.std.sum(axis=1)
        b[self.end, 1] = (self.std+self.delta).sum(axis=1)
        for idx in self.levels[:0:-1]:
            value = b[idx, 0] + self.u[self.keys[idx]]*(b[idx, 1]-b[idx, 0])
            np.add.at(b, (self.parents[idx], self.previous[idx]), value)
        return (b[:, 1]-b[:, 0])/self.mass

    def stages(self, node_mass):
        return np.bincount(self.visit, node_mass, minlength=4)

    def measure(self, leader, offers, eligible, disagreement, acceptance=ACCEPTANCE):
        if np.any((offers < 0) | (offers > 1)) or not 0 <= acceptance <= 1:
            raise ValueError("Invalid probability")
        follow = acceptance*offers
        p = self.u + follow*(leader-self.u)
        w = self.reach(p)
        values = self.per_class(p, w)
        k = self.keys
        mass = w*self.mass
        visit_mass = self.stages(mass)
        elig = self.stages(mass*eligible[k])
        count = self.stages(mass*offers[k])
        # Probability of first divergence from the coupled U twin. Prior to
        # divergence identical policies see exactly the same clinical state.
        joint1 = self.u*(1-follow*(1-leader))
        joint0 = (1-self.u)*(1-follow*leader)
        shared = self.reach(joint1, joint0)
        changes = self.stages(self.mass*shared*(1-joint1-joint0)[k])
        effect = self.stages(self.mass*self.usual_reach*(p-self.u)[k]*self.u_gap)
        moment = (np.einsum("i,ij->j", w*(1-p[k]), self.secondary[:, 0]) +
                  np.einsum("i,ij->j", w*p[k], self.secondary[:, 1]))
        check(moment[:3].sum(), 1, "Missing advanced branches")
        n_offers = float(count.sum())
        stats = dict(value=float(values @ self.weights), controlled=moment[0], active=moment[1],
                     advanced=moment[2], function=moment[3], declines=moment[4],
                     offers=n_offers, accepted=n_offers*acceptance,
                     changed=float(changes.sum()), first_change=changes.tolist(),
                     two_option=visit_mass.tolist(), eligible=elig.tolist(),
                     stage_offers=count.tolist(), stage_accepted=(count*acceptance).tolist(),
                     disagreement=self.stages(mass*offers[k]*disagreement[k]).tolist(),
                     stage_rate=np.divide(count, elig, out=np.zeros(4), where=elig>0).tolist(),
                     no_eligible=(elig == 0).tolist(), one_visit_gain=effect.tolist())
        return stats, values
