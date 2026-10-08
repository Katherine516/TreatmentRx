"""Observed-only adapters exercising the REAL QLearningModel and DWOLSModel.

This finite-world bridge is research-only. It does not refit serving defaults.
Loss is rejected: the legacy censoring model is not silently reused under a new
observation law. Death is represented by an absorbing terminal utility of -1,
not by missing follow-up or a fabricated living patient's outcome.
"""
from __future__ import annotations

from dataclasses import dataclass

from treatmentrx.estimation.dwols import DWOLSModel
from treatmentrx.estimation.exact_policy import fit_nuisance, PROFILES
from treatmentrx.estimation.q_learning import QLearningModel
from treatmentrx.simulation.ra_cohort import CohortStage, CohortTrajectory

ARMS = ("A", "B")
CONTINUATION_ID = "fixed_terminal_action_equals_state_v1"


def features(h, state=-1, dead=False):
    s = max(0, state)
    # Synthetic coding into the legacy basis, NOT real patient covariates.
    return {"h": float(h), "s": float(s), "dead": float(dead),
            "das28": 5.5+1.5*h, "crp": 30.+25*s, "anti_ccp": float(s),
            "prior_tnf": float(h*s), "alt": 40., "egfr": 80.}


def frozen_continuation(f, stage):
    return "A" if f["dead"] else ARMS[int(f["s"])]


@dataclass(frozen=True)
class BridgeDesign:
    specification: str = "saturated"

    def __post_init__(self):
        if self.specification not in ("saturated", "omit_effect_modifiers"):
            raise ValueError("Unknown bridge design")

    @property
    def free_names(self):
        return ("alive", "alive_h", "alive_s", "alive_h_s", "dead")

    @property
    def blip_names(self):
        return ("alive", "alive_h", "alive_s", "alive_h_s") if self.specification == "saturated" else ("alive",)

    def free(self, f):
        # Absorption removes ALL living prognostic terms, not just the blip.
        alive = 1-f["dead"]
        return [alive, alive*f["h"], alive*f["s"], alive*f["h"]*f["s"], f["dead"]]

    def blip(self, f):
        xs = [1., f["h"], f["s"], f["h"]*f["s"]] if self.specification == "saturated" else [1.]
        return [(1-f["dead"])*x for x in xs]


def observed_trajectories(rows):
    if not rows or len({r.identity for r in rows}) != len(rows):
        raise ValueError("Unique observed patient records required")
    if any(not r.dead and not r.observed for r in rows):
        raise ValueError("legacy_bridge_observation_loss_not_validated")
    fit_nuisance(rows)  # Raw observed support, never simulator probabilities.
    trajectories, terminal = [], []
    for i, r in enumerate(rows):
        first = CohortStage(0, 0, features(r.h), ARMS[r.action], 1., r.immediate)
        last = CohortStage(1, 1, features(r.h, r.state if r.observed else -1, r.dead),
                           ARMS[r.next_action] if r.observed else "A", 1.,
                           r.terminal if r.observed else -1., event="death" if r.dead else "ongoing")
        # Propensity placeholders are never read: IPCW/intensity are disabled.
        trajectories.append(CohortTrajectory(i, (first, last)))
        if not r.dead:
            terminal.append(CohortTrajectory(i, (last,)))
    return trajectories, terminal


def fit_bridge_models(rows):
    trajectories, terminal = observed_trajectories(rows)
    models = {}
    for spec in ("saturated", "omit_effect_modifiers"):
        models[spec] = QLearningModel(trajectories, share_blip=False, blip_ridge=1e-6,
            arms=ARMS, reference_arm="A", use_ipcw=False, use_visit_intensity=False,
            compute_covariance=False, feature_design=BridgeDesign(spec),
            continuation_policy=frozen_continuation, continuation_id=CONTINUATION_ID)
    models["dwols_terminal"] = DWOLSModel(terminal, arms=ARMS, reference="A")
    return models


def bridge_values(model):
    if isinstance(model, QLearningModel):
        return {(*p, a): model.raw_q(features(p[1], p[2]), ARMS[a], p[0])
                for p in PROFILES for a in (0, 1)}
    # Missing nonterminal values are intentional: no compatible dWOLS estimate.
    return {(*p, a): model.treatment_free_value(features(p[1], p[2])) +
            model.blip(ARMS[a], features(p[1], p[2])) for p in PROFILES[2:] for a in (0, 1)}
