"""Fictional medications A/B: dose benefit, delayed toxicity and confounding.

No amounts or rules in this fixture are clinical dosing advice. There are two
90-day stages; all covariates are measured before each decision, no censoring.
"""
from __future__ import annotations

import math
import random

from treatmentrx.regimens import ActionSpec
from treatmentrx.scientific import EstimandContract, OutcomeDirection, ScientificMode
from treatmentrx.simulation.ra_cohort import CohortStage, CohortTrajectory

CATALOG = (ActionSpec("Fictional A", 5, "mg", "oral", 1, 90),
           ActionSpec("Fictional A", 10, "mg", "oral", 1, 90),
           ActionSpec("Fictional B", 5, "mg", "oral", 1, 90))
A_LOW, A_HIGH, B = ARMS = tuple(action.action_id for action in CATALOG)
N_STAGES = 2
ESTIMAND = EstimandContract(
    estimand_id="fictional-dose-utility", version="1", mode=ScientificMode.DTR_RESEARCH,
    target_population="Synthetic adults with complete two-stage follow-up",
    treatment_strategies=ARMS, reference_action=A_LOW,
    outcome="response utility minus 0.4 * toxicity burden per visit; synthetic continuous reward",
    outcome_direction=OutcomeDirection.HIGHER_IS_BETTER, horizon_days=180,
    summary_measure="mean cumulative utility over two 90-day stages",
    contrast_scale="utility per remaining visit", intercurrent_event_strategy=(
        ("toxicity", "included in utility and next-state safety constraints"),
        ("switch", "next-stage protocol action"),
        ("death/dropout/rescue", "not generated; unsupported, reject incomplete trajectories")),
)


def feasible_actions(features, stage_index=0):
    from treatmentrx.estimation.model_registry import FeatureDesign
    FeatureDesign.validate(features)
    # Synthetic protocol only: do not copy these numbers into a formulary.
    return tuple(a for a in ARMS if a != A_HIGH or
                 (features["renal"] >= .45 and features["toxicity"] < .65))


def assignment(features, stage_index=0):
    scores = {A_LOW: .4 - features["activity"],
              A_HIGH: 1.2 * features["activity"] - features["toxicity"] + .2 * features["sex"],
              B: .4 * features["prior_response"] + .006 * features["age"]}
    menu = feasible_actions(features, stage_index)
    weights = {a: math.exp(scores[a]) for a in menu}
    total = sum(weights.values())
    return {a: weights.get(a, 0) / total for a in ARMS}


def mean_reward(features, arm):
    base = .50 - .15 * features["activity"] - .4 * features["toxicity"]
    benefit = {A_LOW: .08 + .04 * features["prior_response"],
               A_HIGH: .11 + .28 * features["activity"] - .20 * (1 - features["renal"]),
               B: .08 + .12 * features["sex"] + .003 * (features["age"] - 45)}[arm]
    return base + benefit


def next_features(features, arm, rng):
    return dict(features, activity=max(0.0, min(1.0, features["activity"] -
                (.30 if arm == A_HIGH else .12) + rng.gauss(0, .05))),
                toxicity=max(0.0, min(.95, features["toxicity"] * .65 +
                (.35 * (1 - features["renal"]) + .12 if arm == A_HIGH else .015))),
                prior_response=mean_reward(features, arm))


def synthetic_cohort(n=360, seed=42):
    if n < 1:
        raise ValueError("Positive cohort size required")
    rng = random.Random(seed)
    cohort = []
    for patient in range(n):
        features = dict(activity=rng.uniform(.05, 1), age=rng.uniform(25, 80),
                        sex=float(rng.randrange(2)), prior_response=rng.uniform(0, .7),
                        renal=rng.uniform(.25, 1), toxicity=rng.uniform(0, .35))
        stages = []
        for j in range(N_STAGES):
            probabilities = assignment(features, j)
            arm = rng.choices(ARMS, weights=[probabilities[a] for a in ARMS])[0]
            reward = mean_reward(features, arm) + rng.gauss(0, .06)
            stages.append(CohortStage(j + 1, j * 90, dict(features), arm,
                                      probabilities[arm], reward, interval_days=90))
            features = next_features(features, arm, rng)
        cohort.append(CohortTrajectory(patient, tuple(stages)))
    return cohort
