"""The TreatmentRx research agent for the patient-agent loop: six layers over protocol messages.

    Layer 1  intake        protocol checks (allowlist, hidden-field denylist,
                           ranges) and the support cell used for OOD
    Layer 2  estimation    `learners.fit_agent`: library and weighted combination;
                           its contrast interval is the ordinary bootstrap
                           (default since the Section 7b test), the sandwich, the
                           HC3 sandwich, TreatmentRx's m-out-of-n bootstrap, or
                           the envelope of the guarded sandwich and the ordinary
                           bootstrap (`interval=`)
    Layer 3  decision      **TreatmentRx's `DecisionLayer.assess_contrasts`**,
                           unchanged: simultaneous candidate set, the sandwich
                           inflation guard, the care-goal minimum-benefit bar on
                           the smallest lower bound, OOD and calibration REVIEW
    Layer 4  safety        `rules.feasible`, applied before comparison; an arm it
                           removes is never compared or recommended
    Layer 5  agent         a deterministic one-line card
    Layer 6  feedback      `FeedbackStore`: every message, and the trajectories
                           (with logged propensities) the next refit learns from

Why Layer 3 is called rather than copied: the method's own contract is "one
decision rule for serving and precision-sensitivity diagnostics", and a second
implementation is the parallel path this repository's notes forbid. Its inputs
are built here from Layer 2: a `RegimeEstimate` for the combination, an
`Uncertainty` whose OOD and calibration readings come from the training
support and held-out calibration error, and one `ContrastTest` per feasible
comparator at TreatmentRx's all-pairs simultaneous alpha.

Research-only. Nothing is registered with TreatmentRx's disease registry, the
serving orchestrator is never called, and every number in the world it is
paired with is fictional.
"""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from agent_loop import learners, protocol, rules
from patient_agents.sequential import ACTIONS
from treatmentrx.contracts import RegimeEstimate
from treatmentrx.decision import DecisionLayer
from treatmentrx.domain import CareGoal, RegimeType, Uncertainty
from treatmentrx.estimation.inference import (DEFAULT_ALPHA, SANDWICH_INFLATION, ContrastTest,
                                              normal_critical_value, simultaneous_alpha)

VERSION = "treatmentrx-research-agent-v1"
INTERVALS = ("sandwich", "sandwich_hc3", "bootstrap", "bootstrap_ordinary", "envelope")
# Chosen by the rule prespecified in Section 7b of the architecture doc (seed 20261115): it harmed the
# fewest patients pooled over 80 cohorts without losing system value. Section 7a kept the sandwich;
# Sections 6 and 7 were run with it, which is why `replication` pins it.
DEFAULT_INTERVAL = "bootstrap_ordinary"
# Starts with "m-out-of-n", which TreatmentRx's ContrastTest reads as already honest: no 1.25x inflation.
BOOTSTRAP_CAVEAT = ("m-out-of-n bootstrap percentile interval over whole trajectories (TreatmentRx's procedure; "
                    "m = n for the ordinary variant); the combination weights and ridge penalties are held at the "
                    "full-sample fit.")
HC3_CAVEAT = ("HC3 sandwich interval on a backward Q-learning stage (residuals scaled by one minus their ridge "
              "leverage); pseudo-outcomes are still treated as fixed.")
ENVELOPE_CAVEAT = ("Envelope of the sandwich interval already widened by TreatmentRx's inflation factor and the "
                   "ordinary bootstrap percentile interval: separation requires both; weights and penalties held "
                   "at the full-sample fit.")
MIN_SUPPORT = 10
CALIBRATION_LIMIT = 0.05


class FeedbackStore:
    """Layer 6: messages in arrival order, and completed trajectories for refitting.

    Non-blocking by construction: recording never changes a recommendation
    already made. Only cohorts the workflow marks as learning data are added.
    """

    def __init__(self):
        self.messages = []
        self.trajectories = []

    def log(self, message):
        self.messages.append(message)

    def add_cohort(self, label, observations, orders, outcomes):
        """`observations[pid]`, `orders[pid]`: per-decision lists; `outcomes[pid]`: the month-24 message."""
        for pid, outcome in outcomes.items():
            self.trajectories.append(learners.Trajectory(
                key="{}:{}".format(label, pid),
                observations=tuple(observations[pid]),
                actions=tuple(o["action"] for o in orders[pid]),
                propensities=tuple(o["propensity"] for o in orders[pid]),
                y=outcome["b24"],
            ))


class TreatmentRxResearchAgent:
    def __init__(self, care_goal=CareGoal.INDUCTION, min_support=MIN_SUPPORT, names=learners.LEARNERS,
                 interval=DEFAULT_INTERVAL, replicates=100, seed=17):
        if interval not in INTERVALS:
            raise ValueError("interval must be one of {}".format(INTERVALS))
        self.care_goal, self.min_support, self.names = care_goal, min_support, names
        self.interval, self.replicates, self.seed = interval, replicates, seed
        self.decision_layer = DecisionLayer()
        self.store = FeedbackStore()
        self.fit = None
        self.round = -1
        self._cache = {}

    # Layer 2 ---------------------------------------------------------------
    def refit(self):
        if not self.store.trajectories:
            raise ValueError("no completed trajectories to learn from")
        fit = learners.fit_agent(self.store.trajectories, self.names,
                                 sandwich="hc3" if self.interval == "sandwich_hc3" else "hc0")
        if self.interval == "bootstrap":
            basis, distribution = learners.bootstrap(fit, self.store.trajectories, self.replicates, self.seed)
            fit = replace(fit, basis=basis, bootstrap=distribution)
        elif self.interval in ("bootstrap_ordinary", "envelope"):
            basis, distribution = learners.bootstrap(fit, self.store.trajectories, self.replicates, self.seed,
                                                     ordinary=True)
            fit = replace(fit, basis=basis, bootstrap_ordinary=distribution)
        self.fit = fit
        self.round += 1
        self._cache = {}
        return self.fit

    @property
    def calibrated(self):
        return self.fit is not None and self.fit.calibration_error <= CALIBRATION_LIMIT

    # Layer 1 ---------------------------------------------------------------
    def intake(self, observation):
        protocol.check_observation(observation, ACTIONS)
        return observation

    def _key(self, observation):
        columns = learners.persona_columns([learners.Trajectory("", (observation,), (), (), 0.0)])
        return (observation["decision"], tuple(learners.features("persona", observation, columns)))

    def interval_for(self, observation, alpha):
        """Layer 2's contrast, intensified minus standard: (difference, se, lower, upper, caveat, conservative).

        A sandwich interval is returned unwidened, as Layer 3 receives it; Layer 3
        widens it 1.25x before calling a separation robust. A bootstrap interval is
        read as already honest. The envelope contains the widened sandwich and the
        ordinary bootstrap, so it separates only where both do, and it is marked
        conservative so it is not widened again.
        """
        model = self.fit.combination
        if self.interval in ("sandwich", "sandwich_hc3"):
            difference, se = model.contrast(observation)
            margin = normal_critical_value(alpha) * se
            caveat = learners.CAVEAT if self.interval == "sandwich" else HC3_CAVEAT
            return difference, se, difference - margin, difference + margin, caveat, False
        loading = self.fit.basis.loading(observation)
        distribution = self.fit.bootstrap if self.interval == "bootstrap" else self.fit.bootstrap_ordinary
        difference = sum(l * p for l, p in zip(loading, distribution.point) if l)
        se = distribution.standard_error(loading)
        low, high = distribution.interval(loading, alpha)
        if self.interval != "envelope":
            return difference, se, low, high, BOOTSTRAP_CAVEAT, False
        sandwich_difference, sandwich_se = model.contrast(observation)
        margin = SANDWICH_INFLATION * normal_critical_value(alpha) * sandwich_se
        return (difference, max(se, SANDWICH_INFLATION * sandwich_se), min(low, sandwich_difference - margin),
                max(high, sandwich_difference + margin), ENVELOPE_CAVEAT, True)

    # Layers 2-5 ------------------------------------------------------------
    def recommend(self, observation):
        observation = self.intake(observation)
        key = self._key(observation)
        decided = self._cache.get(key)
        if decided is None:
            decided = self._decide(observation)
            self._cache[key] = decided
        agent = {"version": VERSION, "model_round": self.round, "interval": self.interval,
                 "weights": dict(self.fit.combination.weights) if self.fit else {}}
        return protocol.recommendation(observation["patient"], observation["decision"], agent=agent, **decided)

    def recommend_batch(self, observations):
        return [self.recommend(o) for o in observations]

    def _decide(self, observation):
        allowed, removed = rules.feasible(observation)  # Layer 4, before comparison
        if self.fit is None:
            return dict(status="review", action=None, top_scored=allowed[0], candidates=allowed,
                        q_values={}, contrast=None, removed=removed,
                        rationale="No fitted model yet; nothing is recommended.",
                        card=self._card(observation, "review", None, None))
        model = self.fit.combination
        q = {a: model.q(observation, a) for a in allowed}
        leader = learners.greedy(model, observation)
        alpha = simultaneous_alpha(len(ACTIONS), DEFAULT_ALPHA)
        contrasts = {}
        if len(allowed) > 1:
            other = "standard" if leader == learners.TREATED else learners.TREATED
            sign = 1.0 if leader == learners.TREATED else -1.0
            difference, se, low, high, caveat, conservative = self.interval_for(observation, alpha)
            lower, upper = (low, high) if sign > 0 else (-high, -low)
            contrasts[other] = ContrastTest(arm=leader, comparator=other, difference=sign * difference,
                                            standard_error=se, lower=lower, upper=upper, alpha=alpha,
                                            caveat=caveat, conservative=conservative)
        support = self.fit.support.get((observation["decision"],) + learners.cell(observation), 0)
        uncertainty = Uncertainty(aleatoric=0.0, epistemic=contrasts[next(iter(contrasts))].standard_error
                                  if contrasts else 0.0, model=0.0,
                                  ood=1.0 if support < self.min_support else 0.0, calibrated=self.calibrated,
                                  flags=["support {} at this cell".format(support)])
        selected = RegimeEstimate(estimator=model.name, regime_type=RegimeType.DTR, recommended_arm=leader,
                                  q_values=q, policy_value=self.fit.cv_values[model.weights],
                                  confidence_band=(min(q.values()), max(q.values())))
        state = SimpleNamespace(care_goal=self.care_goal, diagnostics_passed=True)
        _, candidates, contrast, status, rationale = self.decision_layer.assess_contrasts(
            state, selected, uncertainty, contrasts, expected_comparators=len(allowed) - 1)
        status = status.value
        action = leader if status == "recommend" else None
        summary = None if contrast is None else {
            "arm": contrast.arm, "comparator": contrast.comparator, "difference": contrast.difference,
            "lower": contrast.lower, "upper": contrast.upper, "alpha": contrast.alpha,
            "robustly_distinguishable": contrast.robustly_distinguishable}
        return dict(status=status, action=action, top_scored=leader, candidates=list(candidates), q_values=q,
                    contrast=summary, removed=removed, rationale=rationale,
                    card=self._card(observation, status, leader, summary))

    # Layer 5 ---------------------------------------------------------------
    @staticmethod
    def _card(observation, status, leader, contrast):
        head = "Month {}: {}".format(observation["month"], status.upper())
        if contrast is None:
            return head + (" ({} only)".format(leader) if leader else "")
        return "{} {} over {} by {:+.3f} (simultaneous {:g}% interval {:+.3f} to {:+.3f})".format(
            head + (":" if status == "recommend" else "; leader"), contrast["arm"], contrast["comparator"],
            contrast["difference"], 100 * (1 - contrast["alpha"]), contrast["lower"], contrast["upper"])
