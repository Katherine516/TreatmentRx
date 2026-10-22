"""Disease isolation: one explicit definition owns each clinical workflow.

The six-layer sequence is reusable; its clinical contents are not.  A disease
definition binds the data contract, treatment vocabulary, endpoint, DAG, model
family, safety policy, explanation knowledge and feedback implementation into one
unit.  The registry fails closed when no such unit exists, so an unsupported
diagnosis can never fall through to another disease's model.

Breast cancer is the only target disease, so it is the only definition in the
default registry. It is registered *closed*: a breast diagnosis is recognised,
and refused with the list of gates still open, because no breast data contract,
model, endpoint or oncology safety library exists. Registration names the
target; it does not authorise scoring. Rheumatoid arthritis is kept as the
legacy reference implementation, reachable only through
`DiseaseRegistry.legacy_ra()`, so its pinned behaviour stays reproducible
without the default agent ever serving it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Callable

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.biomarkers import BiomarkerRegistry
from treatmentrx.scientific import EstimandContract, ScientificMode, ra_dtr_estimand


class UnsupportedDiseaseError(ValueError):
    """No registered workflow is allowed to score this diagnosis."""

    def __init__(self, disease: str, supported: list[str]) -> None:
        self.disease = disease
        self.supported = supported
        super().__init__(
            f"No disease workflow is registered for {disease!r}; supported: "
            + ", ".join(supported)
        )


class DiseaseNotReadyError(UnsupportedDiseaseError):
    """The diagnosis is a registered target whose workflow is not ready to score.

    A subclass on purpose: every caller that already fails closed on an
    unsupported disease also fails closed here, so a closed target can never
    be mistaken for a scoreable one by code written before targets existed.
    """

    def __init__(self, disease_id: str, display_name: str, open_gates: list[str]) -> None:
        self.disease_id = disease_id
        self.display_name = display_name
        self.open_gates = list(open_gates)
        ValueError.__init__(
            self,
            f"{display_name} is a registered target, but its workflow is not ready "
            f"to score; open gates: " + "; ".join(self.open_gates),
        )
        self.disease = disease_id
        self.supported = []


@dataclass
class DiseaseWorkflow:
    """The concrete six layers and model owner for one disease."""

    data: Any
    estimation: Any
    decision: Any
    safety: Any
    agent: Any
    feedback: Any
    training: Any
    biomarkers: BiomarkerRegistry = field(default_factory=BiomarkerRegistry)


@dataclass(frozen=True)
class DiseaseDefinition:
    disease_id: str
    display_name: str
    diagnosis_terms: tuple[str, ...]
    treatment_arms: tuple[str, ...]
    endpoint: str
    dag: str
    model_family: str
    safety_policy: str
    knowledge_base: str
    # None means no implementation exists; such a definition can never score.
    workflow_factory: Callable[[], DiseaseWorkflow] | None = field(repr=False, compare=False)
    operating_modes: tuple[ScientificMode, ...] = (ScientificMode.DTR_RESEARCH,)
    estimand_contracts: tuple[EstimandContract, ...] = ()
    status: str = "active"
    # Returns the gates still open. Asked at call time, never cached, so the
    # report follows the checklist instead of a claim frozen into the code.
    readiness: Callable[[], list[str]] | None = field(default=None, repr=False, compare=False)

    def open_gates(self) -> list[str]:
        gates = [] if self.readiness is None else list(self.readiness())
        if self.workflow_factory is None:
            gates.append("no workflow implementation exists for this disease")
        return gates

    def ready(self) -> bool:
        return not self.open_gates()

    def matches(self, diagnosis: str) -> bool:
        # An allowlist, not a natural-language diagnosis classifier. Free-text
        # negation, family history and uncertain diagnoses require adjudication.
        normalised = " ".join(diagnosis.casefold().split())
        return normalised in {" ".join(term.casefold().split()) for term in
                              (*self.diagnosis_terms, self.display_name, self.disease_id)}

    def capability(self) -> dict[str, object]:
        return {
            "disease_id": self.disease_id,
            "display_name": self.display_name,
            "diagnosis_terms": list(self.diagnosis_terms),
            "treatment_arms": list(self.treatment_arms),
            "endpoint": self.endpoint,
            "dag": self.dag,
            "model_family": self.model_family,
            "safety_policy": self.safety_policy,
            "knowledge_base": self.knowledge_base,
            "operating_modes": [mode.value for mode in self.operating_modes],
            "estimand_contracts": [
                estimand.as_dict() for estimand in self.estimand_contracts
            ],
            "status": self.status,
            "can_score": self.ready(),
            "open_gates": self.open_gates(),
        }

    def estimand_for(self, mode: ScientificMode) -> EstimandContract:
        matches = [
            estimand for estimand in self.estimand_contracts if estimand.mode is mode
        ]
        if len(matches) != 1:
            raise ValueError(
                f"disease {self.disease_id!r} requires exactly one estimand for "
                f"mode {mode.value!r}; found {len(matches)}"
            )
        return matches[0]


class DiseaseRegistry:
    """Deterministic diagnosis-to-workflow routing, with no default fallback."""

    def __init__(self, definitions: tuple[DiseaseDefinition, ...] | None = None) -> None:
        definitions = definitions or (breast_cancer_definition(),)
        ids = [definition.disease_id for definition in definitions]
        if len(ids) != len(set(ids)):
            raise ValueError("Disease definitions must have unique disease_id values")
        self._definitions = {definition.disease_id: definition for definition in definitions}

    def resolve(self, diagnosis: str) -> DiseaseDefinition:
        return self.resolve_diagnoses([diagnosis])

    def resolve_diagnoses(self, diagnoses: list[str]) -> DiseaseDefinition:
        """Resolve across a problem list rather than trusting its first entry."""
        matches = [
            definition for definition in self._definitions.values()
            if any(definition.matches(diagnosis) for diagnosis in diagnoses)
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(
                f"Diagnoses {diagnoses!r} ambiguously match "
                + ", ".join(definition.disease_id for definition in matches)
            )
        rendered = "; ".join(diagnoses) or "Unknown disease"
        raise UnsupportedDiseaseError(rendered, self.supported_ids())

    def get(self, disease_id: str) -> DiseaseDefinition:
        try:
            return self._definitions[disease_id]
        except KeyError:
            raise UnsupportedDiseaseError(disease_id, self.supported_ids())

    def supported_ids(self) -> list[str]:
        return sorted(self._definitions)

    def capabilities(self) -> list[dict[str, object]]:
        return [
            self._definitions[disease_id].capability()
            for disease_id in self.supported_ids()
        ]

    @classmethod
    def legacy_ra(cls) -> "DiseaseRegistry":
        """The legacy RA reference workflow alone, exactly as served before 2026-10-22."""
        return cls((rheumatoid_arthritis_definition(),))


def _ra_workflow() -> DiseaseWorkflow:
    # Local imports keep the registry from creating a package-wide import cycle.
    from treatmentrx.agent import AgentLayer
    from treatmentrx.data import DataLayer
    from treatmentrx.decision import DecisionLayer
    from treatmentrx.estimation import EstimationLayer, training
    from treatmentrx.feedback import FeedbackLayer
    from treatmentrx.safety import SafetyLayer

    return DiseaseWorkflow(
        data=DataLayer(),
        estimation=EstimationLayer(),
        decision=DecisionLayer(),
        safety=SafetyLayer(),
        agent=AgentLayer(),
        feedback=FeedbackLayer(),
        training=training,
    )


def rheumatoid_arthritis_definition() -> DiseaseDefinition:
    return DiseaseDefinition(
        disease_id="rheumatoid_arthritis",
        display_name="Rheumatoid Arthritis",
        diagnosis_terms=("rheumatoid", "rheumatoid arthritis", "RA"),
        treatment_arms=TREATMENT_ARMS,
        endpoint="response_text (synthetic-cohort default)",
        dag="RA_v1.0",
        model_family="sequential_ra_regime",
        safety_policy="ra_safety_v1",
        knowledge_base="ra-kb-2026Q1",
        workflow_factory=_ra_workflow,
        operating_modes=(ScientificMode.DTR_RESEARCH,),
        estimand_contracts=(ra_dtr_estimand(TREATMENT_ARMS),),
        status="legacy_reference",
    )


BREAST_PROTOCOL = Path(__file__).resolve().parents[2] / "examples" / "breast_focus_protocol_v1.json"


def breast_open_gates(path: Path = BREAST_PROTOCOL) -> list[str]:
    """The breast protocol's unresolved decisions and undocumented reviews.

    A missing or unreadable checklist is itself an open gate, so an installed
    package without the repository's `examples/` stays closed. A complete
    checklist closes none of the implementation gates: the research checker
    cannot authorise fitting or release, by its own contract.
    """
    from treatmentrx.feedback.breast_readiness import protocol_status

    try:
        status = protocol_status(json.loads(Path(path).read_text()))
    except (OSError, ValueError) as error:
        return [f"breast protocol checklist unavailable ({type(error).__name__})"]
    return ([f"clinical decision unresolved: {key}" for key in status["unresolved_decisions"]]
            + [f"review undocumented: {role}" for role in status["undocumented_reviews"]]
            + ["approval authenticity not verified; fitting and release not authorised"])


def breast_cancer_definition() -> DiseaseDefinition:
    # An allowlist of exact terms, like RA's. Subtype, line and setting are
    # eligibility questions for the clinical protocol, not routing questions.
    return DiseaseDefinition(
        disease_id="breast_cancer",
        display_name="Breast Cancer",
        diagnosis_terms=("breast cancer", "breast carcinoma", "carcinoma of breast",
                         "malignant neoplasm of breast", "metastatic breast cancer"),
        treatment_arms=(),
        endpoint="unresolved (protocol decision endpoint_direction_and_horizon)",
        dag="none",
        model_family="none",
        safety_policy="none (oncology safety library required)",
        knowledge_base="none",
        workflow_factory=None,
        operating_modes=(ScientificMode.DTR_RESEARCH,),
        estimand_contracts=(),
        status="target_closed",
        readiness=breast_open_gates,
    )


__all__ = [
    "BREAST_PROTOCOL",
    "DiseaseDefinition",
    "DiseaseNotReadyError",
    "DiseaseRegistry",
    "DiseaseWorkflow",
    "UnsupportedDiseaseError",
    "breast_cancer_definition",
    "breast_open_gates",
    "rheumatoid_arthritis_definition",
]
