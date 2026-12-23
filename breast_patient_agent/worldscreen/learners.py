"""LS-11, its eleven learners and a learned one-question rule, valued exactly.

Protocol: `docs/WORLD_SCREEN_PROTOCOL_20261215.md`, Amendment 1. The learners are
`followup/stack.py` unchanged. Two things are new: cohorts come from the screen's
worlds, and every policy is valued on the world's history tree, so the only
randomness in a comparison is the training cohort.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib

import numpy as np

from followup import stack
from patient_agents import sequential as seq
from treatmentrx.estimation import terminal_ensemble as ensemble
from treatmentrx.estimation import terminal_loss_stack as ls
from . import world as w

CURRENT = 6                                   # summary columns before the visible profile
QUESTIONS = (None,) + w.ATTRIBUTES
SIMPLE = tuple((form, question) for form in ("Y", "nonlinear") for question in QUESTIONS)
ARMS = ("ls11", "equal", "chosen_single", "learned_rule") + stack.NAMES


def seed(phase, world, replicate):
    if phase not in ("fixture", "pilot", "confirm") or type(replicate) is not int or replicate < 0:
        raise ValueError("Invalid seed namespace")
    key = f"world-screen-v1/{phase}/{world.name}/{replicate}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "big") % 2**31


@dataclass
class Cohort:
    x: object        # [visit, patient, column]
    a: object        # [visit, patient]
    p: object        # probability of intensified care; 0 where there is no choice
    y: object        # one noisy outcome per patient
    final: object    # noise-free endpoints, for checks only


def simulate(world, seed_value, n):
    """Usual care alone. Hidden trait and true disease never enter `x`."""
    rng = np.random.default_rng(seed_value)
    rows, weight = w.profiles(world)
    flat = weight.sum(axis=1).ravel()         # profile x trait
    pick = rng.choice(len(flat), size=n, p=flat/flat.sum())
    profile, trait = np.unravel_index(pick, (len(rows), weight.shape[2]))
    start = weight[profile, :, trait]
    f = (start.cumsum(axis=1)/start.sum(axis=1, keepdims=True) <= rng.random(n)[:, None]).sum(axis=1)
    d = (rng.random(n) < seq.ACTIVE_AT_START).astype(int)
    moves = w.transitions(world).cumsum(axis=-1)
    report, before, previous, count = d.copy(), f.copy(), np.zeros(n, int), np.zeros(n, int)
    earlier = np.full(n, -1)                  # the previous report
    xs, orders, ps = [], [], []
    for visit in range(seq.DECISIONS):
        fell = f < before
        xs.append(np.column_stack((report == 1, f/seq.TOP, fell, previous, (report == 1) & (earlier == 0),
                                   count/max(1, visit), rows[profile])).astype(float))
        p = np.where(report == 2, 0., np.where(report == 1, np.where(fell, .35, .75), .15))
        a = (rng.random(n) < p).astype(int)
        orders.append(a)
        ps.append(p)
        nxt = (moves[trait, 4*d + f, a][:, :-1] <= rng.random(n)[:, None]).sum(axis=1)
        earlier, before, seen = report, f, d
        d, f = nxt//4, nxt % 4
        report = np.where(d == 2, 2, np.minimum(seen, 1) if world.delay else d)
        previous, count = a, count + a
    final = w.G[4*d + f]
    return Cohort(np.array(xs), np.array(orders), np.array(ps), final[:, 0] + rng.normal(0., seq.NOISE, n), final)


def pseudo(tau, mu, a, y, p, weights):
    """LS-11's contrast target, with later visits corrected toward the combination."""
    combined, later, gamma = tau @ weights, np.zeros_like(y), np.zeros_like(p)
    for t in reversed(range(len(a))):
        m = p[t] > 0
        gamma[t, m] = stack.aipw(mu[t, m], a[t, m], (y + later)[m], p[t, m])
        later += np.maximum(combined[t], 0.) - a[t]*combined[t]
    return gamma


def simple_columns(question):
    return [0, 1] + ([] if question is None else [CURRENT + w.ATTRIBUTES.index(question)])


def fit_simple(form, question, x, a, y, p):
    spec = ensemble.Spec("one_question", "shared", form)
    return spec, stack.shared(spec, x[:, :, simple_columns(question)], a, y, p > 0)


def simple_contrast(fitted, question, x, t):
    q = stack.predict(fitted[1][t], fitted[0], x[:, simple_columns(question)], t)
    return q[:, 1] - q[:, 0]


def fit(cohort, seed_value):
    """Everything is chosen here, from observed records. Returns (contrast function, audit)."""
    x, a, p, y = cohort.x, cohort.a, cohort.p, cohort.y
    folds = np.array(ls.inner_folds(len(y), seed_value))
    q = np.full(a.shape + (2, len(stack.NAMES)), np.nan)
    simple = np.zeros(a.shape + (len(SIMPLE),))
    for fold in range(ls.INNER_FOLDS):
        keep = folds != fold
        train = x[:, keep], a[:, keep], y[keep], p[:, keep]
        models = stack.fit_library(*train, seed_value + 10*fold)
        rules = [fit_simple(*s, *train) for s in SIMPLE]
        for t in range(len(a)):
            q[t, ~keep] = stack.values(models, x[t, ~keep], t)
            for i, (_, question) in enumerate(SIMPLE):
                simple[t, ~keep, i] = simple_contrast(rules[i], question, x[t, ~keep], t)
    weights, audit = stack.weight_fit(q, a, y, p, seed_value + 200)
    mask = p > 0
    tau = np.where(mask[..., None], q[:, :, 1] - q[:, :, 0], 0.)
    gamma = pseudo(tau, q.mean(axis=3), a, y, p, weights["ls11"])
    losses = [float(np.mean((gamma[mask] - simple[mask][:, i])**2)) for i in range(len(SIMPLE))]
    form, question = SIMPLE[int(np.argmin(losses))]
    models = stack.fit_library(x, a, y, p, seed_value + 300)
    rule = fit_simple(form, question, x, a, y, p)
    mixture = np.column_stack((weights["ls11"], weights["equal"], weights["single"]))

    def contrast(rows, t):
        """[row, arm] in `ARMS` order; advise intensifying where positive."""
        v = stack.values(models, rows, t)
        v = v[:, 1] - v[:, 0]
        return np.column_stack((v @ mixture, simple_contrast(rule, question, rows, t), v))
    return contrast, dict(weights=weights["ls11"].tolist(), chosen_single=audit["single"], rule_form=form,
                          rule_question=question, fallback=any(x["fallback"] for x in audit["passes"]))


def advice(world, contrast):
    """Advice of every arm at every history and profile, predicting each distinct input once."""
    rows, _ = w.profiles(world)
    out = []
    for visit, level in enumerate(w.tree(world)):
        unique, where = np.unique(level.features(), axis=0, return_inverse=True)
        inputs = np.column_stack((np.repeat(unique, len(rows), axis=0), np.tile(rows, (len(unique), 1))))
        positive = (contrast(inputs.astype(float), visit) > 0).reshape(len(unique), len(rows), -1)
        out.append(positive[where.reshape(-1)].astype(int))
    return out


def value_arms(world, contrast, names=ARMS):
    """{arm: {endpoint: exact population value}}."""
    table, (_, weight) = advice(world, contrast), w.profiles(world)
    return {name: dict(zip(w.ENDPOINTS, map(float, w.solve(
        world, weight, lambda visit, level, q, i=i: table[visit][:, :, i]).sum(axis=0)))) for i, name in enumerate(names)}


def run(phase, world, replicate, n=1000):
    s = seed(phase, world, replicate)
    contrast, audit = fit(simulate(world, s, n), (s + 1) % 2**31)
    return dict(world=world.name, replicate=replicate, phase=phase, seed=s, n=n, arms=value_arms(world, contrast),
                audit=audit, clinical_release=False)
