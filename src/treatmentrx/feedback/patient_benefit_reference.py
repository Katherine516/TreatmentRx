"""Stochastic evaluation of fixed policies, not optimization over policies.

Only feedback may call this simulator-based reference. Common random numbers
pair action contrasts; Monte Carlo error is reported separately from model SE.
"""
from __future__ import annotations

import math
import random

from treatmentrx.patient_benefit import BenefitTarget, feasible_actions
from treatmentrx.simulation.patient_benefit import clinical_step, observation_probability, validate_observation


def summarize_draws(draws):
    if len(draws) < 2 or any(not math.isfinite(x) for x in draws):
        raise ValueError("At least two finite draws required")
    mean = sum(draws)/len(draws)
    return {"mean": mean, "mc_se": math.sqrt(sum((x-mean)**2 for x in draws)/(len(draws)*(len(draws)-1))), "draws": len(draws)}


def rollout(state, action, stage, policy, clinical_seed, retention_seed, loss_level):
    validate_observation(loss_level, retention_seed)
    if type(stage) is not int or not 0 <= stage < 3 or type(clinical_seed) is not int or clinical_seed < 0:
        raise ValueError("Invalid rollout stage or clinical seed")
    rng, obs_rng = random.Random(clinical_seed), random.Random(retention_seed)
    total, retained, still_recorded = 0., 0., True
    for j in range(stage, 3):
        chosen = action if j == stage else policy.choose(state, j)
        step = clinical_step(state, chosen, j, rng)
        total += step.utility
        if still_recorded:
            retained += step.utility
        # Observation never changes the clinical RNG, state, policy or total.
        if step.next_state is None:
            break
        still_recorded = still_recorded and obs_rng.random() < observation_probability(step, loss_level)
        state = step.next_state
    return total, retained


def evaluate_reference(state, stage, policy, target, draws=4096, seed=100, loss_level=.25):
    validate_observation(loss_level, seed)
    BenefitTarget(policy.fingerprint).assert_compatible(target)
    if type(stage) is not int or not 0 <= stage < target.horizon_stages or type(draws) is not int or draws < 2:
        raise ValueError("Invalid reference horizon or draw count")
    menu = feasible_actions(state)
    if len(menu) < 2:
        raise ValueError("Reference contrast requires two feasible actions")
    values = {a: [] for a in menu}
    retained = {a: [] for a in menu}
    for i in range(draws):
        for arm in menu:
            total, program = rollout(state, arm, stage, policy, seed*1000003+i, seed*2000003+i, loss_level)
            values[arm].append(total)
            retained[arm].append(program)
    pairs = []
    for i, arm in enumerate(menu):
        for comparator in menu[i+1:]:
            pairs.append({"arm": arm, "comparator": comparator,
                          "patient_benefit": summarize_draws([a-b for a, b in zip(values[arm], values[comparator])]),
                          "observed_program_utility": summarize_draws([a-b for a, b in zip(retained[arm], retained[comparator])])})
    return {"target_fingerprint": target.fingerprint, "stage": stage, "pairs": pairs,
            "action_values": {a: summarize_draws(v) for a, v in values.items()},
            "scope": "stochastic_value_of_fixed_frozen_policy_not_optimal_policy",
            "retention_scope": "supplementary_observed_program_utility_not_primary_patient_benefit",
            "clinical_release": False}
