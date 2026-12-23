"""Fictional clinical trajectories and a separate observation process.

This is a new synthetic world, not a corrected claim about real RA or cancer.
Changing observation parameters cannot alter any complete clinical trajectory.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random

from treatmentrx.patient_benefit import BenefitState, FEATURES, ObservedPatient, ObservedVisit, feasible_actions
from treatmentrx.simulation.ra_cohort import (
    HEPATOTOXIC_ARMS, assignment_probabilities, clamp, sample_baseline_features,
    transition, treatment_free_value, true_blip,
)


@dataclass(frozen=True)
class ClinicalStep:
    stage: int
    state: BenefitState
    action: str
    utility: float
    events: tuple[str, ...]
    next_state: BenefitState | None


@dataclass(frozen=True)
class LatentPatient:
    patient_id: str
    steps: tuple[ClinicalStep, ...]


def clinical_step(state, action, stage, rng):
    if type(stage) is not int or not 0 <= stage < 3 or action not in feasible_actions(state):
        raise ValueError("Invalid clinical action or stage")
    f = state.features
    response = clamp(treatment_free_value(f) + true_blip(action, f) - .08*state.progressed + rng.gauss(0, .05), 0, 1)
    # Draw all innovations even after an event to preserve common-random-number
    # pairing between counterfactual actions. These rates are fictional.
    toxicity_draw, progression_draw, death_draw = rng.random(), rng.random(), rng.random()
    toxic = toxicity_draw < min(.25, .015 + .0006*max(f["alt"]-40, 0) + .025*(action in HEPATOTOXIC_ARMS))
    progression = not state.progressed and progression_draw < .025 + .12*(1-response)
    dead = death_draw < .003 + .012*state.progressed + .015*toxic
    events = tuple(e for e, yes in (("serious_toxicity", toxic), ("treatment_discontinued", toxic),
                                   ("progression", progression), ("death", dead)) if yes)
    utility = -1. if dead else max(0., response-.25*toxic-.10*(state.progressed or progression))
    following = transition(f, action, response, rng)
    stopped = tuple(sorted(set(state.discontinued_arms) | ({action} if toxic else set())))
    next_state = None if dead or stage == 2 else BenefitState(tuple(following[k] for k in FEATURES), state.progressed or progression, stopped)
    return ClinicalStep(stage, state, action, utility, events, next_state)


def generate_complete(n, seed, assignment="observational"):
    if type(n) is not int or n < 1 or type(seed) is not int or seed < 0:
        raise ValueError("Positive patient count and nonnegative integer seed required")
    if assignment not in ("observational", "randomized"):
        raise ValueError("Unknown research assignment mechanism")
    result = []
    for i in range(n):
        rng = random.Random(seed*1000003+i)
        f = sample_baseline_features(rng)
        state = BenefitState(tuple(f[k] for k in FEATURES))
        steps = []
        for stage in range(3):
            menu = feasible_actions(state)
            probabilities = assignment_probabilities(state.features)
            weights = [probabilities[a] for a in menu] if assignment == "observational" else [1.]*len(menu)
            action = rng.choices(menu, weights=weights)[0]
            step = clinical_step(state, action, stage, rng)
            steps.append(step)
            if step.next_state is None:
                break
            state = step.next_state
        result.append(LatentPatient(f"synthetic-{seed}-{i}", tuple(steps)))
    return result


def validate_observation(loss_level, seed=0):
    if not isinstance(loss_level, (int, float)) or isinstance(loss_level, bool) or not math.isfinite(loss_level) or not 0 <= loss_level <= 1:
        raise ValueError("loss_level must lie in [0,1]")
    if type(seed) is not int or seed < 0:
        raise ValueError("Nonnegative integer observation seed required")


def observation_probability(step, loss_level):
    validate_observation(loss_level)
    if step.next_state is None:
        return 1.
    loss = loss_level*(.5 + .5*(1-max(step.utility, 0)) + .25*("serious_toxicity" in step.events))
    return 1-min(.85, loss)


def observe(complete, observation_seed, loss_level=.25):
    validate_observation(loss_level, observation_seed)
    result = []
    for i, patient in enumerate(complete):
        rng = random.Random(observation_seed*1000003+i)
        visits = []
        for step in patient.steps:
            observed_next = step.next_state is not None and rng.random() < observation_probability(step, loss_level)
            status = ("clinical_terminal" if "death" in step.events else "horizon_end" if step.stage == 2 else
                      "next_observed" if observed_next else "lost_followup")
            visits.append(ObservedVisit(step.stage, step.state, step.action, step.utility, step.events, status,
                                        step.next_state if observed_next else None))
            if status != "next_observed":
                break
        result.append(ObservedPatient(patient.patient_id, tuple(visits)))
    return result


def cohort(n, seed, loss_level=.25, assignment="observational"):
    return observe(generate_complete(n, seed, assignment), seed+700000, loss_level)
