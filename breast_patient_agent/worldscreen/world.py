"""A family of four-visit patient worlds around S1, valued exactly.

Protocol: `docs/WORLD_SCREEN_PROTOCOL_20261215.md`. Research only, every number
fictional, nothing here is registered with the service.

Each world starts from S1 (`patient_agents/sequential.py`) and changes up to six
declared features. The tree holds every history a policy can observe, once, with
one likelihood per hidden class (patient trait x true disease). Patient profiles
enter only as weights, because the visible profile never changes a transition
given the hidden trait. That makes the best policy, and any other policy, a sum
over a few tens of thousands of nodes: no sampling and no model training.

Care follows the patient loop: advice is followed with probability 0.90 and
usual care decides otherwise, so every value already includes that dilution.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import product

import numpy as np

from patient_agents import persona as personas
from patient_agents import sequential as seq
from patient_agents.world import TRAIT_CELLS, trait_distribution

ACCEPTANCE = .90
STATES = tuple(product(range(3), range(seq.TOP + 1)))
ENDPOINTS = ("b24", "advanced", "function")
G = np.array([[seq.benefit(s), float(s[0] == 2), s[1]/seq.TOP] for s in STATES])
LEVELS = dict(
    marker=(.5, .75, .9),             # P(visible tumor marker matches true sensitivity); .5 is no marker
    toxicity=("S1", "wide"),          # P(function falls | intensified), susceptible / not: .50/.30 or .80/.10
    predictable=("S1", "strong"),     # how well age and comorbidity predict susceptibility
    sensitive=("S1", "no_benefit"),   # does intensifying help sensitive tumors at all?
    relapse=("S1", "high"),           # relapse of a controlled resistant tumor under standard care: .30 or .60
    delay=(0, 1),                     # is non-advanced disease reported one visit late?
)
WIDE = {"high": .80, "low": .10}
HIGH_RELAPSE = .60
ATTRIBUTES = tuple(k for k in personas.ATTRIBUTES if k != "reporting") + ("marker",)


@dataclass(frozen=True)
class World:
    marker: float = .5
    toxicity: str = "S1"
    predictable: str = "S1"
    sensitive: str = "S1"
    relapse: str = "S1"
    delay: int = 0

    def __post_init__(self):
        for name, levels in LEVELS.items():
            if getattr(self, name) not in levels:
                raise ValueError(f"{name} must be one of {levels}")

    @property
    def name(self):
        return "m{:02.0f}-tox_{}-pred_{}-sens_{}-rel_{}-d{}".format(
            100*self.marker, self.toxicity, self.predictable, self.sensitive, self.relapse, self.delay)


def grid():
    return tuple(World(*levels) for levels in product(*LEVELS.values()))


@lru_cache(maxsize=None)
def transitions(world):
    """T[trait, state, action, next state] for one six-month interval."""
    t = np.zeros((len(TRAIT_CELLS), len(STATES), 2, len(STATES)))
    for j, trait in enumerate(TRAIT_CELLS):
        low = trait.sensitivity == "low"
        for i, (d, f) in enumerate(STATES):
            for a, action in enumerate(seq.ACTIONS):
                drug = "standard" if world.sensitive == "no_benefit" and not low else action
                relapse = seq.RELAPSE[trait.sensitivity][drug]
                if world.relapse == "high" and low and action == "standard":
                    relapse = HIGH_RELAPSE
                control, progress = seq.CONTROL[trait.sensitivity][drug], seq.PROGRESS[trait.sensitivity][drug]
                harm = seq.HARM[trait.susceptibility][action]
                if world.toxicity == "wide" and a:
                    harm = WIDE[trait.susceptibility]
                disease = [(1 - relapse, relapse, 0.), (control, 1 - control - progress, progress), (0., 0., 1.)][d]
                down = 0. if f == 0 else min(.9, harm + seq.DISEASE_DECLINE*(d > 0))
                up = (seq.RECOVER[trait.recovery] if f < seq.TOP else 0.)*(1 - down)
                for d2, pd in enumerate(disease):
                    for f2, pf in ((f - 1, down), (f + 1, up), (f, 1 - down - up)):
                        if pf > 0:
                            t[j, i, a, 4*d2 + f2] += pd*pf
    return t


def susceptibility(world, persona):
    older, comorbid = persona["age_band"] == "50_plus", persona["comorbidity"] == "some"
    return .05 + .30*older + .55*comorbid if world.predictable == "strong" else .15 + .20*older + .35*comorbid


@lru_cache(maxsize=None)
def profiles(world):
    """(visible profiles as 0/1 rows, weight[profile, first function, trait]).

    The 32 visible personas times the marker result. The first disease state is
    independent of the profile, so it stays in the tree.
    """
    mass = {}
    for persona, p in personas.distribution().items():
        key = tuple(int(getattr(persona, k) == personas.ATTRIBUTES[k][1]) for k in ATTRIBUTES[:-1])
        mass.setdefault(key, [0., persona])[0] += p
    rows, weight = [], []
    for key, (p, persona) in mass.items():
        base = trait_distribution(persona)
        bad = susceptibility(world, persona.as_dict())
        start = seq.initial_states(persona.comorbidity)
        first = [sum(v for (d, f), v in start.items() if f == level) for level in range(seq.TOP + 1)]
        for marker in (0, 1):  # 1 reads "resistant"
            w = np.zeros((seq.TOP + 1, len(TRAIT_CELLS)))
            for j, trait in enumerate(TRAIT_CELLS):
                old = sum(v for t, v in base.items() if t.susceptibility == trait.susceptibility)
                new = bad if trait.susceptibility == "high" else 1 - bad
                agrees = marker == (trait.sensitivity == "low")
                w[:, j] = np.array(first)*p*base[trait]/old*new*(world.marker if agrees else 1 - world.marker)
            rows.append(key + (marker,))
            weight.append(w)
    return np.array(rows), np.array(weight)


@dataclass
class Level:
    """Every history observable at one visit."""
    parent: object
    action: object
    start: object       # function at the first visit
    disease: object     # as reported
    function: object
    fell: object
    relapsed: object
    previous: object
    count: object       # intensified orders so far
    alpha: object       # [node, trait, true disease]: probability of the history given the trait

    @property
    def choice(self):
        return self.disease != 2

    @property
    def usual(self):
        return np.where(self.choice, np.where(self.disease == 1, np.where(self.fell, .35, .75), .15), 0.)

    def features(self):
        """The current summary the learners read, without the visible profile."""
        t = max(1, self.visit)
        return np.column_stack((self.disease == 1, self.function/seq.TOP, self.fell, self.previous, self.relapsed,
                                self.count/t)).astype(float)


@lru_cache(maxsize=4)
def tree(world):
    t = transitions(world)
    traits = len(TRAIT_CELLS)
    cells = [(d, f) for d in (0, 1) for f in range(seq.TOP + 1)]
    n = len(cells)
    alpha = np.zeros((n, traits, 3))
    for i, (d, _) in enumerate(cells):
        alpha[i, :, d] = seq.ACTIVE_AT_START if d else 1 - seq.ACTIVE_AT_START
    zero = np.zeros(n, dtype=int)
    f0 = np.array([f for _, f in cells])
    level = Level(zero, zero, f0, np.array([d for d, _ in cells]), f0, zero > 0, zero > 0, zero, zero, alpha)
    level.visit = 0
    levels = [level]
    for visit in range(1, seq.DECISIONS):
        old, parts = levels[-1], []
        # step[node, trait, true disease, action, next disease, next function]
        index = old.function[:, None] + 4*np.arange(3)[None]
        step = np.stack([t[j][index] for j in range(traits)], axis=1).reshape(len(index), traits, 3, 2, 3, 4)
        joint = old.alpha[:, :, :, None, None, None]*step
        for a in (0, 1):
            for report in range(3):
                for f2 in range(seq.TOP + 1):
                    child = np.zeros_like(old.alpha)
                    if report == 2:
                        child[:, :, 2] = joint[:, :, :, a, 2, f2].sum(axis=2)
                    elif world.delay:  # the report is the disease seen at the previous visit
                        child[:, :, :2] = joint[:, :, report, a, :2, f2]
                    else:
                        child[:, :, report] = joint[:, :, :, a, report, f2].sum(axis=2)
                    keep = np.nonzero((child.sum(axis=(1, 2)) > 0) & (old.choice | (a == 0)))[0]
                    if len(keep):
                        parts.append((keep, np.full(len(keep), a), np.full(len(keep), report),
                                      np.full(len(keep), f2), child[keep]))
        parent, action, disease, function, alpha = (np.concatenate(x) for x in zip(*parts))
        level = Level(parent, action, old.start[parent], disease, function, function < old.function[parent],
                      (disease == 1) & (old.disease[parent] == 0), action, old.count[parent] + action, alpha)
        level.visit = visit
        levels.append(level)
    return tuple(levels)


def _last(world, weight):
    """Q[node, action, group, endpoint] at the fourth visit, probability included."""
    level = tree(world)[-1]
    ahead = np.einsum("jsaz,ze->jsae", transitions(world), G)
    index = level.function[:, None] + 4*np.arange(3)[None]
    q = np.zeros((len(index), len(TRAIT_CELLS), 2, len(ENDPOINTS)))
    for j in range(len(TRAIT_CELLS)):
        q[:, j] = np.einsum("nd,ndae->nae", level.alpha[:, j], ahead[j][index])
    return np.einsum("njae,ngj->nage", q, weight[:, level.start].transpose(1, 0, 2), optimize=True)


def solve(world, weight, choose):
    """Backward pass. `choose(visit, level, q)` returns 1 (intensify), 0 or, for
    no advice, -1, as [node, group]; returns [group, endpoint]."""
    levels, q = tree(world), _last(world, weight)
    for visit in reversed(range(seq.DECISIONS)):
        level = levels[visit]
        usual = level.usual[:, None]
        advice = np.asarray(choose(visit, level, q))
        p = np.where(advice < 0, usual, usual + ACCEPTANCE*(advice - usual))
        p = np.where(level.choice[:, None], p, 0.)[:, :, None]
        value = (1 - p)*q[:, 0] + p*q[:, 1]
        if visit == 0:
            return value.sum(axis=0)
        above = levels[visit - 1]
        q = np.zeros((len(above.parent), 2) + value.shape[1:])
        np.add.at(q, (level.parent, level.action), value)


def usual_care(visit, level, q):
    return np.full((len(q), 1), -1)


def best(visit, level, q):
    """The optimum given the same information; ties go to standard."""
    return (q[:, 1, :, 0] > q[:, 0, :, 0] + seq.TIE).astype(int)


def if_active(visit, level, q):
    return (level.disease == 1)[:, None].astype(int)


def if_active_unless_fell(visit, level, q):
    return ((level.disease == 1) & ~level.fell)[:, None].astype(int)


TABLES = np.array(list(product((0, 1), repeat=8)))  # [rule, 4 x reported disease + function]
CHAIN = tuple(product(range(3), range(seq.TOP + 1), range(3), (0, 1)))  # true disease, function, report, fell


@lru_cache(maxsize=4)
def rule_values(world):
    """Value of every current-state rule, as [rule, first function, trait, endpoint].

    Rules: the 256 tables, then "intensify if active" and "if active, unless
    function fell". They need only the current report, so a 72-state chain per
    trait replaces the history tree; a test holds the two to the same values.
    """
    t = transitions(world)
    d, f, r, fell = np.array(CHAIN).T
    position = {c: i for i, c in enumerate(CHAIN)}
    step = np.zeros((len(TRAIT_CELLS), len(CHAIN), 2, len(CHAIN)))
    for i, (d1, f1, r1, _) in enumerate(CHAIN):
        for z, (d2, f2) in enumerate(STATES):
            report = 2 if d2 == 2 else (min(d1, 1) if world.delay else d2)
            step[:, i, :, position[d2, f2, report, int(f2 < f1)]] += t[:, 4*d1 + f1, :, z]
    active = r == 1
    advice = np.concatenate((TABLES[:, 4*np.minimum(r, 1) + f], [active], [active & (fell == 0)])).astype(float)
    usual = np.where(active, np.where(fell == 1, .35, .75), .15)
    p = np.where(r == 2, 0., usual + ACCEPTANCE*(advice - usual))
    value = np.broadcast_to(G[4*d + f], (len(p), len(TRAIT_CELLS), len(CHAIN), len(ENDPOINTS)))
    for _ in range(seq.DECISIONS):
        q = np.einsum("jxay,rjye->rjxae", step, value, optimize=True)
        value = q[:, :, :, 0] + p[:, None, :, None]*(q[:, :, :, 1] - q[:, :, :, 0])
    out = np.zeros((len(p), seq.TOP + 1, len(TRAIT_CELLS), len(ENDPOINTS)))
    for f0 in range(seq.TOP + 1):
        for d0, mass in ((0, 1 - seq.ACTIVE_AT_START), (1, seq.ACTIVE_AT_START)):
            out[:, f0] += mass*value[:, :, position[d0, f0, d0, 0]]
    return out


def simple_rules(world):
    """The best rule a clinician could memorize, with full knowledge of the world.

    A fixed table on reported disease and current function, the same at every
    visit, written separately for the two answers to one yes/no question about
    the patient (any visible attribute, or the marker). Two declared rules that
    also use a recent fall in function are in the running.
    """
    rows, weight = profiles(world)
    value = rule_values(world)
    n = len(TABLES)
    best_table = None
    for k, question in enumerate(ATTRIBUTES):
        total, tables = 0., []
        for answer in (0, 1):
            v = np.einsum("rfje,fj->re", value[:n], weight[rows[:, k] == answer].sum(axis=0))
            top = int(v[:, 0].argmax())
            total = total + v[top]
            tables.append(TABLES[top].tolist())
        if best_table is None or total[0] > best_table[0][0]:
            best_table = total, dict(question=question, tables=tables)
    everyone = np.einsum("rfje,fj->re", value, weight.sum(axis=0))
    options = {"one-question table": best_table, "intensify if active": (everyone[n], None),
               "if active, unless function fell": (everyone[n + 1], None)}
    winner = max(options, key=lambda name: options[name][0][0])
    return dict(best=dict(name=winner, value=options[winner][0], rule=options[winner][1]),
                no_question=everyone[everyone[:n, 0].argmax()], if_active=everyone[n], unless_fell=everyone[n + 1])


def simple_policy(world, rows):
    """The winning simple rule as a `choose` function over the visible profiles."""
    top = simple_rules(world)["best"]
    if top["rule"] is None:
        return if_active if top["name"] == "intensify if active" else if_active_unless_fell
    answer = rows[:, ATTRIBUTES.index(top["rule"]["question"])]
    tables = np.array(top["rule"]["tables"])

    def choose(visit, level, q):
        return tables[answer][:, 4*np.minimum(level.disease, 1) + level.function].T
    return choose
