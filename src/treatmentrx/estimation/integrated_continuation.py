"""Observed-data conditional integration under an external frozen RA policy.

This research profile fits stage-specific bounded rewards and outcome-conditioned
state transitions. Deterministic normal quadrature carries reward/retention
dependence and future policy switches through the conditional expectation.
No simulator parameters or counterfactual outcomes are used in fitting.

Assumptions are explicit: the six-state Markov profile, known synthetic state
bounds, invariant anti-CCP, independent latent transition errors given state,
action and reward, and cumulative prior-TNF exposure (`prior_tnf_after`), which
is checked against every observed transition rather than estimated. These
assumptions require new validation in other worlds.
"""
from __future__ import annotations

from dataclasses import replace
import math
from statistics import NormalDist

from treatmentrx.arms import TREATMENT_ARMS, REFERENCE_ARM
from treatmentrx.estimation import linalg
from treatmentrx.estimation.bounded_continuation import BoundedNormalRegression, action_row
from treatmentrx.estimation.censoring import CensoringModel, LogisticRetentionModel
from treatmentrx.estimation.stage_retention import return_probability
from treatmentrx.score_target import legacy_score_target

STATE_KEYS = ("das28", "crp", "anti_ccp", "prior_tnf", "egfr", "alt")
BOUNDS = {"das28": (1.5, 9.0), "crp": (2.0, 120.0),
          "egfr": (15.0, 130.0), "alt": (5.0, 200.0)}
PRIMES = (2, 3, 5, 7, 11)
TNF_ARM = "TNF-inhibitor"
if TNF_ARM not in TREATMENT_ARMS:
    raise ImportError("The prior-TNF rule needs the TNF-inhibitor arm")


def prior_tnf_after(arm, prior):
    """Next prior-TNF status, by definition rather than by estimate.

    `docs/INPUT_DATA.md` derives `prior_tnf` as 1 once any completed stage used
    a TNF inhibitor, so it can never return to 0 and becomes 1 after a TNF stage.
    Estimating it per (arm, prior) cell reproduced these 0/1 values exactly where
    a cell had data and had nothing to offer where a bootstrap resample emptied
    one (`POLICY_REUSE_REPLICATION_RESULTS_20261012.md`).
    """
    return 1.0 if prior or arm == TNF_ARM else 0.0


def normal_nodes(count):
    """Fixed low-discrepancy normal nodes; no model or evaluation seed is read."""
    if type(count) is not int or count < 8:
        raise ValueError("At least eight integration nodes are required")
    normal = NormalDist()
    nodes = []
    for index in range(1, count+1):
        point = []
        for base in PRIMES:
            number, fraction, value = index, 1.0, 0.0
            while number:
                number, digit = divmod(number, base)
                fraction /= base
                value += digit*fraction
            point.append(normal.inv_cdf(value))
        nodes.append(tuple(point))
    # Antithetic nodes remove the mean drift in a finite one-sided sequence.
    return tuple(nodes + [tuple(-x for x in row) for row in nodes])


def validate_state(features):
    if any(k not in features or not math.isfinite(features[k]) for k in STATE_KEYS):
        raise ValueError("Finite complete Markov state required")
    if any(features[k] not in (0, 1) for k in ("anti_ccp", "prior_tnf")):
        raise ValueError("Binary transition state must be zero or one")
    if any(not low <= features[k] <= high for k, (low, high) in BOUNDS.items()):
        raise ValueError("State lies outside this synthetic transition profile")


def transition_row(features, arm, outcome):
    """Raw ALT is needed: sub-threshold ALT still predicts a future crossing."""
    return [1., (features["das28"]-5.5)/1.5, (features["crp"]-30)/25,
            features["anti_ccp"], features["prior_tnf"],
            (features["egfr"]-75)/30, (features["alt"]-40)/25, outcome-.5] + [
                float(arm == other) for other in TREATMENT_ARMS if other != REFERENCE_ARM]


class ConditionalTransition:
    def __init__(self, cohort, stage, censoring, minimum=5, bounded_solver="em"):
        rows, weights, following, ids = [], [], [], {a: set() for a in TREATMENT_ARMS}
        binary = {(a, p): [0., 0.] for a in TREATMENT_ARMS for p in (0, 1)}
        cell_weights = {key: {} for key in binary}
        for patient in cohort:
            if len(patient.stages) <= stage+1:
                continue
            current, future = patient.stages[stage:stage+2]
            if current.features["anti_ccp"] != future.features["anti_ccp"]:
                raise ValueError("This transition profile requires invariant anti-CCP")
            weight = censoring.row_weight(patient, stage, True)
            rows.append(transition_row(current.features, current.arm, current.outcome))
            following.append(future.features)
            weights.append(weight)
            ids[current.arm].add(patient.patient_index)
            cell = binary[(current.arm, current.features["prior_tnf"])]
            cell[0] += weight*future.features["prior_tnf"]
            cell[1] += weight
            cell_ids = cell_weights[(current.arm, current.features["prior_tnf"])]
            cell_ids[patient.patient_index] = cell_ids.get(patient.patient_index, 0.)+weight
        self.support = {a: len(values) for a, values in ids.items()}
        if min(self.support.values()) < minimum or not rows or len(rows) <= len(rows[0]):
            raise ValueError(f"Insufficient independent transition support at stage {stage}: {self.support}")
        self.binary = {key: total/mass if mass else None for key, (total, mass) in binary.items()}
        # The next prior-TNF status is fixed by its definition, so integration
        # uses the rule. Observed cells must agree with it exactly: a cohort whose
        # `prior_tnf` is not cumulative exposure has to fail here, not be overridden.
        # Where every cell has data this is bit-identical to the earlier per-cell
        # estimate, and an empty cell no longer needs an estimate or a fallback.
        violations = sorted(f"{arm}|prior={prior}" for (arm, prior), value in self.binary.items()
                            if value is not None and value != prior_tnf_after(arm, prior))
        if violations:
            raise ValueError(f"Observed prior-TNF transitions contradict cumulative exposure: {violations}")
        self.resolved_binary = {key: prior_tnf_after(*key) for key in self.binary}
        self.binary_empty_cells = sorted(f"{arm}|prior={prior}" for (arm, prior), value in self.binary.items()
                                         if value is None)
        self.binary_support = {f"{arm}|prior={prior}": {
            "independent_patients":len(values),
            "patient_cluster_weight_ess":sum(values.values())**2/sum(w*w for w in values.values()) if values else 0.,
            "probability":self.binary[(arm,prior)]}
            for (arm,prior),values in cell_weights.items()}
        self.models = {}
        for key, (low, high) in BOUNDS.items():
            outcomes = [(f[key]-low)/(high-low) for f in following]
            self.models[key] = BoundedNormalRegression(rows, outcomes, weights, solver=bounded_solver)

    def distribution(self, features, arm, outcome):
        row = transition_row(features, arm, outcome)
        means = {key: linalg.dot(row, model.beta) for key, model in self.models.items()}
        return means, self.resolved_binary[(arm, features["prior_tnf"])]

    def successor(self, features, means, normal_errors, prior):
        future = dict(features)
        future["prior_tnf"] = prior
        for index, (key, (low, high)) in enumerate(BOUNDS.items()):
            latent = means[key] + self.models[key].sd*normal_errors[index]
            future[key] = low+(high-low)*min(1., max(0., latent))
        return future


def reward_regression(cohort, stage, censoring, arms=TREATMENT_ARMS, min_arm_count=5, bounded_solver="em"):
    """One stage's weighted bounded reward fit, exactly as the integrated model makes it.

    Exposed so `feedback/terminal_inference.py` can refit only the terminal
    regression; sharing this code is what makes that study's intervals the
    integrated model's terminal intervals rather than a reimplementation's.
    Returns the fit, its independent per-arm support and the weighted design.
    """
    rows, values, weights = [], [], []
    ids = {a: set() for a in arms}
    for patient in cohort:
        if len(patient.stages) <= stage:
            continue
        record = patient.stages[stage]
        rows.append(action_row(record.features, record.arm))
        values.append(record.outcome)
        weights.append(censoring.row_weight(patient, stage, False))
        ids[record.arm].add(patient.patient_index)
    counts = {a: len(group) for a, group in ids.items()}
    if min(counts.values()) < min_arm_count:
        raise ValueError(f"Insufficient independent reward support at stage {stage}: {counts}")
    return BoundedNormalRegression(rows, values, weights, solver=bounded_solver), counts, (rows, values, weights)


class IntegratedContinuationModel:
    """Parametric g-computation, conditional on a separately learned policy.

    Each stage's immediate response is fitted on every observed current reward.
    Successor models use available transitions with fitted observation weights.
    Integration evaluates each successor's policy action before averaging its
    future value; it never substitutes the policy at the average next state.
    Retained benefit multiplies future benefit by return probability conditional
    on the same sampled current reward used in the transition.

    These are full-data parametric plug-in fits. There is no generated-target
    residual correction, adaptive feature selection or cross-fitting claim.
    Bootstrap inference must refit all nuisances and rewards while holding the
    external policy fixed. Bias under misspecification remains possible.
    """

    def __init__(self, cohort, policy, policy_id, target="complete_followup",
                 n_stages=3, min_arm_count=5, integration_nodes=32, bounded_solver="em",
                 retention="linear", retention_model=None, censoring_model=None):
        if (not cohort or not callable(policy) or not isinstance(policy_id, str) or not policy_id
                or target not in ("complete_followup", "retained")
                or type(n_stages) is not int or n_stages < 2
                or type(min_arm_count) is not int or min_arm_count < 1):
            raise ValueError("An explicit frozen policy, target, horizon and support floor are required")
        self.nodes = normal_nodes(integration_nodes)
        self.integration_nodes = integration_nodes
        self.policy, self.policy_id, self.target = policy, policy_id, target
        self.n_stages, self.arms = n_stages, TREATMENT_ARMS
        if any(component is not None and getattr(component,"n_stages",n_stages)!=n_stages
               for component in (retention_model,censoring_model)):
            raise ValueError("External retention/weight horizon must match the continuation target")
        self._cache, self.rewards, self.transitions, self.support = {}, {}, {}, {}
        for patient in cohort:
            if not patient.stages or len(patient.stages) > n_stages:
                raise ValueError("Trajectory lies outside the declared horizon")
            if len(patient.stages) < n_stages and not patient.censored:
                raise ValueError("Missing continuation without an explicit censoring event")
            for stage in patient.stages:
                validate_state(stage.features)
                if stage.arm not in self.arms:
                    raise ValueError("Unknown observed action")
        if censoring_model is not None and not callable(getattr(censoring_model,"row_weight",None)):
            raise ValueError("External observation weights must provide row_weight")
        self.censoring = CensoringModel(cohort) if censoring_model is None else censoring_model
        # The retained target multiplies future benefit by P(return). Weights
        # come from `self.censoring`; an explicit research ablation may replace
        # these separately. The serving/default fit remains unchanged.
        # `retention_model` lets a feedback diagnostic substitute a known
        # probability; an estimator must never be handed one.
        if retention not in ("linear", "logistic"):
            raise ValueError("retention must be 'linear' or 'logistic'")
        if retention_model is not None:
            if not callable(getattr(retention_model,"continuation_probability",None)):
                raise ValueError("Retention multiplier must provide continuation_probability")
            self.retention, retention_name = retention_model, type(retention_model).__name__
        elif retention == "logistic":
            self.retention, retention_name = LogisticRetentionModel(cohort), "logistic"
        else:
            self.retention, retention_name = (self.censoring if censoring_model is None
                                             else CensoringModel(cohort)), "linear"
        for j in range(n_stages):
            self.rewards[j], self.support[str(j)], _ = reward_regression(
                cohort, j, self.censoring, self.arms, min_arm_count, bounded_solver)
            if j < n_stages-1:
                self.transitions[j] = ConditionalTransition(cohort, j, self.censoring, min_arm_count, bounded_solver)
        self.terminal = self.rewards[n_stages-1]
        self.diagnostics = {"integration_nodes_per_step": len(self.nodes),
                            "independent_support": self.support,
                            "transition_support": {str(j): t.support for j, t in self.transitions.items()},
                            "binary_transition_support": {str(j): t.binary_support for j,t in self.transitions.items()},
                            "bounded_solver":bounded_solver,
                            "retention_model":retention_name,
                            "observation_weight_model":type(self.censoring).__name__,
                            "observation_weight_fit":getattr(self.censoring,"diagnostics",None),
                            "transition_error_assumption": "conditionally independent latent normal margins",
                            "fit_mode": "full_data_parametric_plugin_no_crossfit"}

    def raw_q(self, features, arm, stage):
        validate_state(features)
        if type(stage) is not int or not 0 <= stage < self.n_stages or arm not in self.arms:
            raise ValueError("Conditional score action/stage lies outside its target")
        key = (stage, arm, tuple(features[k] for k in STATE_KEYS))
        if key in self._cache:
            return self._cache[key]
        row = action_row(features, arm)
        immediate = self.rewards[stage].predict(row)
        if stage == self.n_stages-1:
            return immediate
        mu = linalg.dot(row, self.rewards[stage].beta)
        transition = self.transitions[stage]
        continuation = 0.
        for errors in self.nodes:
            outcome = min(1., max(0., mu+self.rewards[stage].sd*errors[0]))
            means, prior_probability = transition.distribution(features, arm, outcome)
            future_value = 0.
            for prior, mass in ((0., 1-prior_probability), (1., prior_probability)):
                if not mass:
                    continue
                following = transition.successor(features, means, errors[1:], prior)
                chosen = self.policy(dict(following), stage+1)
                if chosen not in self.arms:
                    raise ValueError("Frozen continuation selected an unknown action")
                future_value += mass*self.raw_q(following, chosen, stage+1)
            retention = (return_probability(self.retention,features,outcome,arm,stage)
                         if self.target == "retained" else 1.)
            if not math.isfinite(retention) or not 0<=retention<=1:
                raise ValueError("Retention multiplier returned an invalid probability")
            continuation += retention*future_value
        value = immediate+continuation/len(self.nodes)
        if not math.isfinite(value):
            raise ValueError("Non-finite integrated continuation value")
        if len(self._cache) >= 8192:
            self._cache.clear()
        self._cache[key] = value
        return value

    def contrast(self, features, arm, comparator, stage):
        return (self.raw_q(features, arm, stage)-self.raw_q(features, comparator, stage))/(self.n_stages-stage)

    def shares_backbone(self, other):
        """True when `other` is a copy of this fit differing only in target/retention."""
        return (other.rewards is self.rewards and other.transitions is self.transitions
                and other.nodes is self.nodes and other.policy is self.policy
                and other.n_stages == self.n_stages and other.arms == self.arms)

    def score_target(self, stage):
        if type(stage) is not int or not 0 <= stage < self.n_stages:
            raise ValueError("Stage lies outside the target horizon")
        target = legacy_score_target(stage, self.n_stages, self.arms, True,
                                     self.policy_id, frozen_continuation=True)
        if stage < self.n_stages-1 and self.target == "retained":
            target = replace(target, observation_strategy="benefit_stops_at_dropout")
        return target


def shared_raw_q(models, features, arm, stage):
    """`raw_q` for several models sharing one fitted backbone, in one integration pass.

    Research studies compare retention multipliers on copies of one backbone
    (`stage_retention_study.batch`). For those the reward draw, transition,
    successor and policy call at every node are identical; only the multiplier
    differs, so evaluating each model separately repeats the expensive part.
    This walks the nodes once and keeps a separate running sum per model in the
    order `raw_q` uses, so each value is bit-identical to that model's own
    `raw_q` (`tests/test_transport_calibration.py` asserts equality). Models
    that do not share a backbone are refused rather than silently mixed.
    """
    if not models or any(not models[0].shares_backbone(m) for m in models):
        raise ValueError("Shared integration requires copies of one fitted backbone")
    base = models[0]
    validate_state(features)
    if type(stage) is not int or not 0 <= stage < base.n_stages or arm not in base.arms:
        raise ValueError("Conditional score action/stage lies outside its target")
    row = action_row(features, arm)
    immediate = base.rewards[stage].predict(row)
    if stage == base.n_stages-1:
        return [immediate for _ in models]
    mu = linalg.dot(row, base.rewards[stage].beta)
    transition = base.transitions[stage]
    continuation = [0.]*len(models)
    for errors in base.nodes:
        outcome = min(1., max(0., mu+base.rewards[stage].sd*errors[0]))
        means, prior_probability = transition.distribution(features, arm, outcome)
        future_value = [0.]*len(models)
        for prior, mass in ((0., 1-prior_probability), (1., prior_probability)):
            if not mass:
                continue
            following = transition.successor(features, means, errors[1:], prior)
            chosen = base.policy(dict(following), stage+1)
            if chosen not in base.arms:
                raise ValueError("Frozen continuation selected an unknown action")
            for i, value in enumerate(shared_raw_q(models, following, chosen, stage+1)):
                future_value[i] += mass*value
        for i, model in enumerate(models):
            retention = (return_probability(model.retention, features, outcome, arm, stage)
                         if model.target == "retained" else 1.)
            if not math.isfinite(retention) or not 0<=retention<=1:
                raise ValueError("Retention multiplier returned an invalid probability")
            continuation[i] += retention*future_value[i]
    values = [immediate+c/len(base.nodes) for c in continuation]
    if any(not math.isfinite(v) for v in values):
        raise ValueError("Non-finite integrated continuation value")
    return values
