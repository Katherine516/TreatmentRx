"""Contracts for the opt-in synthetic patient-benefit study, never clinical use."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math

from treatmentrx.arms import TREATMENT_ARMS

WORLD_VERSION = "patient-benefit-synthetic-v1"
SAFETY_VERSION = "patient-benefit-fictional-safety-v1"
FEATURES = ("das28", "crp", "anti_ccp", "prior_tnf", "egfr", "alt")
EVENTS = ("progression", "serious_toxicity", "treatment_discontinued", "death")
FOLLOWUP = ("next_observed", "lost_followup", "clinical_terminal", "horizon_end")


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class BenefitState:
    values: tuple[float, ...]
    progressed: bool = False
    discontinued_arms: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self.values) is not tuple or len(self.values) != len(FEATURES) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in self.values):
            raise ValueError("Complete finite synthetic covariates required")
        if self.values[2] not in (0, 1) or self.values[3] not in (0, 1) or type(self.progressed) is not bool:
            raise ValueError("Invalid binary state")
        if type(self.discontinued_arms) is not tuple or len(set(self.discontinued_arms)) != len(self.discontinued_arms) or any(a not in TREATMENT_ARMS for a in self.discontinued_arms):
            raise ValueError("Invalid discontinuation history")

    @property
    def features(self):
        return dict(zip(FEATURES, self.values))


def feasible_actions(state):
    """Fictional catalog; not the production clinical safety library."""
    f = state.features
    return tuple(a for a in TREATMENT_ARMS if a not in state.discontinued_arms and
                 not (a in ("methotrexate-optimization", "JAK-inhibitor") and (f["alt"] > 90 or f["egfr"] < 35)))


@dataclass(frozen=True)
class BenefitTarget:
    policy_fingerprint: str
    horizon_stages: int = 3
    horizon_days: None = None
    summary: str = "expected_total_remaining_patient_utility"
    observation_strategy: str = "missing_observation_not_zero_benefit"
    continuation: str = "independently_learned_frozen_feasible_policy"
    clinical_event_strategy: str = "progression_and_toxicity_change_state_and_utility_death_absorbing"
    world_version: str = WORLD_VERSION
    safety_version: str = SAFETY_VERSION

    def __post_init__(self):
        if type(self.horizon_stages) is not int or self.horizon_stages != 3 or self.horizon_days is not None:
            raise ValueError("This protocol is three-stage, not calendar-time")
        if not isinstance(self.policy_fingerprint, str) or len(self.policy_fingerprint) != 64 or any(c not in "0123456789abcdef" for c in self.policy_fingerprint):
            raise ValueError("A frozen policy SHA256 is required")
        expected = ("expected_total_remaining_patient_utility", "missing_observation_not_zero_benefit",
                    "independently_learned_frozen_feasible_policy",
                    "progression_and_toxicity_change_state_and_utility_death_absorbing", WORLD_VERSION, SAFETY_VERSION)
        if (self.summary, self.observation_strategy, self.continuation, self.clinical_event_strategy, self.world_version, self.safety_version) != expected:
            raise ValueError("Unsupported target; define a new protocol rather than relabeling a fit")

    @property
    def fingerprint(self):
        return fingerprint(asdict(self))

    def assert_compatible(self, other):
        if not isinstance(other, BenefitTarget) or other.fingerprint != self.fingerprint:
            raise ValueError("Different patient-benefit estimands or continuation policies")


@dataclass(frozen=True)
class ObservedVisit:
    stage: int
    state: BenefitState
    action: str
    utility: float
    events: tuple[str, ...]
    followup: str
    next_state: BenefitState | None

    def __post_init__(self):
        if type(self.state) is not BenefitState or (self.next_state is not None and type(self.next_state) is not BenefitState):
            raise ValueError("Observed states must use the immutable research contract")
        if type(self.stage) is not int or not 0 <= self.stage < 3 or self.action not in feasible_actions(self.state):
            raise ValueError("Unsupported stage or infeasible action")
        if isinstance(self.utility, bool) or not isinstance(self.utility, (int, float)) or not math.isfinite(self.utility) or not -1 <= self.utility <= 1:
            raise ValueError("Invalid synthetic utility")
        if type(self.events) is not tuple or len(set(self.events)) != len(self.events) or any(e not in EVENTS for e in self.events) or self.followup not in FOLLOWUP:
            raise ValueError("Clinical and observation events must be separately classified")
        if (self.next_state is not None) != (self.followup == "next_observed"):
            raise ValueError("Unavailable future states must not enter observed data")
        if ("death" in self.events) != (self.followup == "clinical_terminal"):
            raise ValueError("Death is a clinical terminal event, not censoring")
        if "death" in self.events and self.utility != -1:
            raise ValueError("Death utility must match the synthetic endpoint")
        if self.stage == 2 and self.followup not in ("horizon_end", "clinical_terminal"):
            raise ValueError("No observation beyond the declared horizon")
        if self.stage < 2 and self.followup == "horizon_end":
            raise ValueError("Early end must have an explicit clinical or observation reason")
        if ("serious_toxicity" in self.events) != ("treatment_discontinued" in self.events):
            raise ValueError("This fictional protocol discontinues treatment after serious toxicity")
        if "progression" in self.events and self.state.progressed:
            raise ValueError("Progression is an incident event in this protocol")
        if self.next_state is not None:
            expected_stops = set(self.state.discontinued_arms) | ({self.action} if "treatment_discontinued" in self.events else set())
            if (set(self.next_state.discontinued_arms) != expected_stops or
                    self.next_state.progressed != (self.state.progressed or "progression" in self.events)):
                raise ValueError("Next state must retain observed clinical event history")


@dataclass(frozen=True)
class ObservedPatient:
    patient_id: str
    visits: tuple[ObservedVisit, ...]

    def __post_init__(self):
        if not isinstance(self.patient_id, str) or not self.patient_id or type(self.visits) is not tuple or not self.visits or any(type(v) is not ObservedVisit for v in self.visits) or tuple(v.stage for v in self.visits) != tuple(range(len(self.visits))):
            raise ValueError("Patients require unique identity and a contiguous observed prefix")
        for previous, following in zip(self.visits, self.visits[1:]):
            if previous.followup != "next_observed" or previous.next_state != following.state:
                raise ValueError("Observed history cannot continue after loss or death")
        if self.visits[-1].followup == "next_observed":
            raise ValueError("Observed next state requires a next visit")


def validate_cohort(cohort):
    if not cohort or any(type(p) is not ObservedPatient for p in cohort):
        raise ValueError("Only nonempty observed-patient data may enter estimation")
    if len({p.patient_id for p in cohort}) != len(cohort):
        raise ValueError("Duplicate patient identifiers")


def design(state, specification="linear"):
    if specification not in ("linear", "nonlinear"):
        raise ValueError("Unknown prespecified basis")
    f = state.features
    activity, alt = (f["das28"]-5)/2, (f["alt"]-40)/40
    values = [1., activity, (f["crp"]-30)/30, f["anti_ccp"], f["prior_tnf"],
              (f["egfr"]-80)/40, alt, float(state.progressed)]
    # Which arm was discontinued changes future feasibility; a count alone
    # would collapse clinically different continuation states.
    values += [float(a in state.discontinued_arms) for a in TREATMENT_ARMS]
    if specification == "nonlinear":
        values += [activity*activity, max(alt, 0), alt*alt, activity*f["prior_tnf"]]
    return values
