"""Versioned finite-transition stress experiments with exactly enumerable truth.

The three-point transition noise is deliberate: coverage is compared with an
exact conditional value, not another noisy Monte Carlo estimate. Fictional
drugs only; no censoring/death/rescue is generated or silently approximated.
"""
from __future__ import annotations

import random
import math
from dataclasses import dataclass

from treatmentrx.simulation.dose_cohort import (
    A_HIGH, A_LOW, ARMS, B, assignment, feasible_actions, mean_reward, next_features,
)
from treatmentrx.simulation.ra_cohort import CohortStage, CohortTrajectory

SCENARIO_VERSION = "finite-transition-dose-v1"
SCENARIOS = ("baseline", "near_ties", "rare_high_dose", "nonlinear", "delayed_harm", "population_shift", "omitted_modifier")
TRANSITIONS = ((-.05, .25), (0., .5), (.05, .25))


class _FixedNoise:
    def __init__(self, value):
        self.value = value

    def gauss(self, mean, sd):
        return self.value


@dataclass(frozen=True)
class Scenario:
    name: str
    high_dose_multiplier: float | None = None

    def __post_init__(self):
        if self.name not in SCENARIOS:
            raise ValueError("Unknown uncertainty scenario")
        if self.high_dose_multiplier is not None and (
                isinstance(self.high_dose_multiplier, bool) or not math.isfinite(self.high_dose_multiplier)
                or self.high_dose_multiplier <= 0):
            raise ValueError("Positive finite dose-frequency multiplier required")

    def reward(self, features, action):
        reward = mean_reward(features, action)
        base = .50 - .15 * features["activity"] - .4 * features["toxicity"]
        if self.name == "near_ties":
            return base + .02 * (reward - base)
        if self.name == "nonlinear":
            reward += (.4 * (features["activity"] - .4)**2 if action == A_HIGH else
                       .08 * features["sex"] * features["renal"] if action == B else 0.)
        if self.name == "omitted_modifier" and action == B:
            # Recorded in simulation truth, intentionally excluded from the
            # inference/candidate bases. Independent of treatment assignment:
            # this stresses omitted effect modification, not hidden confounding.
            reward += .18 * features["modifier"]
        return reward

    def probabilities(self, features, stage):
        probabilities = assignment(features, stage)
        multiplier = self.high_dose_multiplier if self.high_dose_multiplier is not None else (.02 if self.name == "rare_high_dose" else 1.)
        if multiplier != 1.:
            probabilities[A_HIGH] *= multiplier
            total = sum(probabilities.values())
            probabilities = {a: p / total for a, p in probabilities.items()}
        return probabilities

    def transition(self, features, action, noise):
        transition_action = A_LOW if self.name == "near_ties" else action
        result = next_features(features, transition_action, _FixedNoise(noise))
        result["prior_response"] = self.reward(features, transition_action)
        if self.name == "delayed_harm" and action == A_HIGH:
            result["toxicity"] = min(.95, result["toxicity"] + .35)
        return result

    def cohort(self, n, seed):
        rng = random.Random(seed)
        cohort = []
        for index in range(n):
            shift = self.name == "population_shift"
            features = dict(activity=rng.uniform(.05, 1), age=rng.uniform(55 if shift else 25, 90 if shift else 80),
                            sex=float(rng.randrange(2)), prior_response=rng.uniform(0, .7),
                            renal=rng.uniform(.25, .75 if shift else 1), toxicity=rng.uniform(0, .35),
                            modifier=float(rng.choice((-1, 1))))
            stages = []
            for j in range(2):
                probabilities = self.probabilities(features, j)
                action = rng.choices(ARMS, weights=[probabilities[a] for a in ARMS])[0]
                stages.append(CohortStage(j+1, 90*j, dict(features), action, probabilities[action],
                              self.reward(features, action) + rng.gauss(0, .06), interval_days=90))
                noise = rng.choices([x for x, _ in TRANSITIONS], weights=[p for _, p in TRANSITIONS])[0]
                features = self.transition(features, action, noise)
            cohort.append(CohortTrajectory(index, tuple(stages)))
        return cohort

    def true_values(self, policy, features, stage):
        if type(stage) is not int or stage not in (0, 1):
            raise ValueError("Unknown stage")
        values = {}
        for action in feasible_actions(features, stage):
            value = self.reward(features, action)
            if stage == 0:
                for noise, probability in TRANSITIONS:
                    following = self.transition(features, action, noise)
                    value += probability * self.reward(following, policy(following, 1))
            values[action] = value / (2-stage)
        return values
