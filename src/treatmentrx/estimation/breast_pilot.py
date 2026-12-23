"""Small one-decision policy library for the fictional interface fixture only.

No clinical data adapter calls this module. Known assignment/observation design
probabilities are a simulation convenience, not observational nuisance estimates.
Policies and scores share one terminal utility; no intermediate Q mixing occurs.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import statistics

from treatmentrx.simulation.breast_pilot import STATES, Row

LIBRARY = ("pooled", "x", "z", "xz_shrink8")


@dataclass(frozen=True)
class Fit:
    name: str
    q: tuple[tuple[float, ...], ...]
    actions: tuple[int, ...]
    training_ids: frozenset[str]


def check_rows(rows):
    if not rows or any(not isinstance(r, Row) for r in rows):
        raise ValueError("Nonempty fictional typed cohort required")
    if len({r.patient_id for r in rows}) != len(rows):
        raise ValueError("Duplicate patients do not create independent support")


def fit(rows, name):
    check_rows(rows)
    if name not in LIBRARY:
        raise ValueError("Unknown pilot learner")
    def group(state):
        return () if name == "pooled" else state[:1] if name == "x" else state[1:] if name == "z" else state
    observed = [r for r in rows if r.utility is not None]
    def average(bank):
        weights = [1/(r.assignment_probability*r.observation_probability) for r in bank]
        return sum(w*r.utility for w, r in zip(weights, bank))/sum(weights)
    if any(not any(r.action == a for r in observed) for a in range(3)):
        raise ValueError("An action has no observed training outcome")
    global_means = tuple(average([r for r in observed if r.action == a]) for a in range(3))
    q = []
    for state in STATES:
        values = []
        for a in range(3):
            bank = [r for r in observed if r.action == a and group(r.state) == group(state)]
            # Fixed shrinkage, not tuned on audit outcomes. Empty cells explicitly
            # fall back to arm means; support counts remain visible in reports.
            shrink = 8 if name == "xz_shrink8" else 0
            value = ((len(bank)*average(bank) + shrink*global_means[a])/(len(bank)+shrink)
                     if bank else global_means[a])
            values.append(value)
        q.append(tuple(values))
    actions = tuple(max(range(3), key=lambda a: (values[a], -a)) for values in q)
    return Fit(name, tuple(q), actions, frozenset(r.patient_id for r in rows))


def vote(models, weights):
    if len(models) != len(weights) or not weights or any(not math.isfinite(w) or w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError("Finite nonnegative aligned weights required")
    return tuple(max(range(3), key=lambda a: (sum(w for m, w in zip(models, weights) if m.actions[s] == a), -a))
                 for s in range(4))


def weight_grid():
    return tuple((a/4, b/4, c/4, (4-a-b-c)/4)
                 for a in range(5) for b in range(5-a) for c in range(5-a-b))


def scores(rows, actions, nuisance, method="aipw"):
    check_rows(rows)
    if method not in ("aipw", "ipw") or len(actions) != 4 or any(type(a) is not int or a not in range(3) for a in actions):
        raise ValueError("Unknown scorer or invalid policy")
    if nuisance.training_ids.intersection(r.patient_id for r in rows):
        raise ValueError("Scoring patients overlap nuisance training")
    result, weights = [], []
    for row in rows:
        s = STATES.index(row.state)
        a = actions[s]
        observed_match = row.utility is not None and row.action == a
        weight = 1/(row.assignment_probability*row.observation_probability) if observed_match else 0.
        q = nuisance.q[s][a] if method == "aipw" else 0.
        result.append(q + weight*(row.utility-q) if observed_match else q)
        weights.append(weight)
    return tuple(result), dict(matched_observed=sum(w > 0 for w in weights),
                              ess=sum(weights)**2/sum(w*w for w in weights) if any(weights) else 0.,
                              max_weight=max(weights))


def select(models, selection, nuisance):
    if any(m.training_ids.intersection(r.patient_id for r in selection) for m in models):
        raise ValueError("Selection patients overlap candidate training")
    singles = [statistics.mean(scores(selection, m.actions, nuisance)[0]) for m in models]
    chosen = max(range(len(models)), key=lambda j: (singles[j], -j))
    # Start from selected-single so exact ties cannot force an ensemble switch.
    winner = tuple(float(j == chosen) for j in range(len(models)))
    best, seen = singles[chosen], {models[chosen].actions}
    for weights in weight_grid():
        actions = vote(models, weights)
        if actions in seen:
            continue
        seen.add(actions)
        score = statistics.mean(scores(selection, actions, nuisance)[0])
        if score > best + 1e-12:
            best, winner = score, weights
    return chosen, winner, dict(single_scores=singles, selected_score=best,
                               distinct_vote_policies=len(seen),
                               ranking_uncertainty_resolved=False)
