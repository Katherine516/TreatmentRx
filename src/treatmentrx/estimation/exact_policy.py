"""Observed-data estimators for the finite reference laboratory.

No World, transition law, true propensities or reference values enter fitting
or selection. Both methods estimate the SAME frozen-policy remaining utility.
Saturated g-computation and sequential IPW are transparent baseline candidates,
not replacements for the clinical or dose models. No global DR claim is made.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import mean

from treatmentrx.score_target import ScoreTarget
from treatmentrx.estimation.selection_precision import select_by_paired_risk

FLOOR = .05
MIN_COUNT = 5
PROFILES = ((0, 0, -1), (0, 1, -1), (1, 0, 0), (1, 0, 1), (1, 1, 0), (1, 1, 1))
METHODS = ("g_computation", "sequential_ipw", "selected")
TARGET = ScoreTarget("finite_world_clamped_utility_with_death_minus_one", (0, 1),
                     ("baseline_h", "current_action", "terminal_state_when_observed"),
                     ("A", "B"), "fixed_terminal_action_equals_state_v1", "total_remaining_utility",
                     "finite_binary_history_population", "loss_is_missing_not_zero")


def partition_check(training, selection):
    first, second = [r.identity for r in training], [r.identity for r in selection]
    if not first or not second or len(set(first)) != len(first) or len(set(second)) != len(second) or set(first) & set(second):
        raise ValueError("Distinct patients in disjoint training/selection partitions required")


def _probability(numerator, denominator):
    if denominator < 2*MIN_COUNT or numerator < MIN_COUNT or denominator-numerator < MIN_COUNT:
        raise ValueError("insufficient_action_count")
    p = numerator/denominator
    if min(p, 1-p) < FLOOR:
        raise ValueError("raw_assignment_below_floor")
    return p


@dataclass
class Nuisance:
    baseline: dict
    terminal: dict
    observation: dict
    terminal_means: dict
    counts: dict

    def future(self, row):
        if row.dead:
            return -1.
        if not row.observed or row.next_action != row.state:
            return 0.
        p = self.terminal[(row.h, row.state)]
        action_p = p if row.next_action else 1-p
        return row.terminal/(self.observation[(row.h, row.action)]*action_p)


def fit_nuisance(rows):
    baseline, terminal, observation, means, counts = {}, {}, {}, {}, {}
    for h in (0, 1):
        patients = [r for r in rows if r.h == h]
        baseline[h] = _probability(sum(r.action for r in patients), len(patients))
        for a in (0, 1):
            alive = [r for r in patients if r.action == a and not r.dead]
            n = sum(r.observed for r in alive)
            if n < MIN_COUNT or not alive or n/len(alive) < FLOOR:
                raise ValueError("insufficient_observation_support")
            observation[(h, a)] = n/len(alive)
            counts[f"alive_observed:{h}:{a}"] = n
        for s in (0, 1):
            seen = [r for r in patients if r.observed and r.state == s]
            terminal[(h, s)] = _probability(sum(r.next_action for r in seen), len(seen))
            for b in (0, 1):
                treated = [r.terminal for r in seen if r.next_action == b]
                means[(h, s, b)] = mean(treated)
                counts[f"terminal:{h}:{s}:{b}"] = len(treated)
    return Nuisance(baseline, terminal, observation, means, counts)


def fit_candidates(training):
    nuisance = fit_nuisance(training)
    g, ipw = {}, {}
    for (h, s, b), value in nuisance.terminal_means.items():
        g[(1, h, s, b)] = ipw[(1, h, s, b)] = value
    for h in (0, 1):
        for a in (0, 1):
            rows = [r for r in training if r.h == h and r.action == a]
            alive = [r for r in rows if not r.dead]
            seen = [r for r in alive if r.observed]
            death = 1-len(alive)/len(rows)
            future = mean(nuisance.terminal_means[(h, r.state, r.state)] for r in seen)
            g[(0, h, -1, a)] = mean(r.immediate for r in rows)-death+(1-death)*future
            ipw[(0, h, -1, a)] = mean(r.immediate+nuisance.future(r) for r in rows)
    return {"g_computation": g, "sequential_ipw": ipw}, nuisance


def select(training, selection, selection_rule="minimum_risk"):
    partition_check(training, selection)
    candidates, nuisance = fit_candidates(training)
    losses = {name: [] for name in candidates}
    # Held-out contrast risk, with training-only augmentation and nuisance fits.
    # Absolute risks contain pseudo-outcome noise; paired differences are used.
    for r in selection:
        base = candidates["g_computation"]
        residual = r.immediate+nuisance.future(r)-base[(0, r.h, -1, r.action)]
        p = nuisance.baseline[r.h]
        pseudo = base[(0, r.h, -1, 1)]-base[(0, r.h, -1, 0)] + (residual/p if r.action else -residual/(1-p))
        for name, model in candidates.items():
            contrast = model[(0, r.h, -1, 1)]-model[(0, r.h, -1, 0)]
            losses[name].append((contrast-pseudo)**2)
    risks = {name: mean(values) for name, values in losses.items()}
    winner, precision = select_by_paired_risk(losses, "g_computation", selection_rule)
    return {**candidates, "selected": candidates[winner]}, {
        "selected": winner, "contrast_risk": risks, "counts": nuisance.counts,
        "minimum_assignment_probability": min(min(p, 1-p) for p in (*nuisance.baseline.values(), *nuisance.terminal.values())),
        "minimum_observation_probability": min(nuisance.observation.values()),
        "target_fingerprint": TARGET.fingerprint,
        "selection_precision": precision,
    }


def contrasts(values):
    return tuple(values[(*p, 1)]-values[(*p, 0)] for p in PROFILES)
