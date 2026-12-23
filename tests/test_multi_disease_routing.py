"""What the resolver does with every kind of problem list it can be handed.

Invariant 34 says there is no cross-disease fallback. This is the matrix behind
it, built from minimal bundles rather than a disease generator, so it can run
before any oncology fixture exists (simulation plan section 8.2).

Two rows pin *current* behaviour that is under clinical review, not behaviour
anyone has approved: an RA patient whose problem list also carries a cancer, or
an unregistered autoimmune disease, is routed to RA and served normally. That is
`docs/OPEN_CLINICAL_DECISIONS.md` section 6. If the decision there changes the
behaviour, these two tests are the ones to update, with the decision cited.
"""

from __future__ import annotations

import copy
import unittest
from dataclasses import replace

from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.diseases import DiseaseRegistry, UnsupportedDiseaseError, rheumatoid_arthritis_definition
from treatmentrx.orchestrator import TreatmentRxOrchestrator

_VERIFICATION = "http://terminology.hl7.org/CodeSystem/condition-ver-status"


def _bundle(*conditions: object) -> dict:
    """The demo RA bundle with its problem list replaced.

    Each condition is a display string, or a (display, verification code) pair.
    The RA observations stay, so a refusal cannot be explained by missing data.
    """
    bundle = copy.deepcopy(sample_ra_bundle())
    bundle["entry"] = [e for e in bundle["entry"] if e["resource"]["resourceType"] != "Condition"]
    for condition in conditions:
        display, status = condition if isinstance(condition, tuple) else (condition, None)
        resource = {"resourceType": "Condition", "code": {"text": display}}
        if status is not None:
            resource["verificationStatus"] = {"coding": [{"system": _VERIFICATION, "code": status}]}
        bundle["entry"].append({"resource": resource})
    return bundle


class RoutingMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = TreatmentRxOrchestrator.legacy_ra()

    def test_ra_alone_routes_to_ra(self):
        card = self.runner.run(_bundle("Rheumatoid Arthritis"))
        self.assertEqual(card.audit_event["disease_definition"]["disease_id"], "rheumatoid_arthritis")

    def test_a_cancer_alone_is_refused_even_with_ra_shaped_observations(self):
        # The diagnosis decides, not whether the record carries a DAS28.
        for diagnosis in ("Malignant neoplasm of breast", "Glioblastoma"):
            with self.assertRaises(UnsupportedDiseaseError, msg=diagnosis):
                self.runner.run(_bundle(diagnosis))

    def test_an_unknown_or_empty_problem_list_is_refused(self):
        with self.assertRaises(UnsupportedDiseaseError):
            self.runner.run(_bundle("Systemic lupus erythematosus"))
        with self.assertRaises(UnsupportedDiseaseError):
            self.runner.run(_bundle())

    def test_an_unconfirmed_or_refuted_ra_diagnosis_cannot_route(self):
        for status in ("unconfirmed", "refuted", "entered-in-error"):
            with self.assertRaises(UnsupportedDiseaseError, msg=status):
                self.runner.run(_bundle(("Rheumatoid Arthritis", status)))
        card = self.runner.run(_bundle(("Rheumatoid Arthritis", "confirmed")))
        self.assertEqual(card.audit_event["disease_definition"]["disease_id"], "rheumatoid_arthritis")

    def test_a_family_history_string_is_not_a_diagnosis(self):
        # The resolver is an exact allowlist, so context words stop a match.
        with self.assertRaises(UnsupportedDiseaseError):
            self.runner.run(_bundle("Family history of rheumatoid arthritis"))

    def test_two_registered_matches_are_refused_not_chosen(self):
        second = replace(rheumatoid_arthritis_definition(), disease_id="test_second_disease",
                         display_name="Test Second Disease", diagnosis_terms=("test second disease",))
        runner = TreatmentRxOrchestrator(DiseaseRegistry((rheumatoid_arthritis_definition(), second)))
        with self.assertRaisesRegex(ValueError, "ambiguously match"):
            runner.run(_bundle("Rheumatoid Arthritis", "Test Second Disease"))

    # --- current behaviour under clinical review (OPEN_CLINICAL_DECISIONS.md §6)

    def test_current_behaviour_ra_with_a_cancer_is_served_as_ra(self):
        plain = self.runner.run(_bundle("Rheumatoid Arthritis"))
        comorbid = self.runner.run(_bundle("Rheumatoid Arthritis", "Malignant neoplasm of breast"))
        self.assertEqual(comorbid.audit_event["disease_definition"]["disease_id"], "rheumatoid_arthritis")
        self.assertEqual(comorbid.status, plain.status)
        self.assertEqual(comorbid.recommended_arm, plain.recommended_arm)
        # Nothing reads the malignancy: no flag the RA-only card lacks.
        self.assertEqual({f.code for f in comorbid.safety_flags}, {f.code for f in plain.safety_flags})

    def test_current_behaviour_ra_with_an_unregistered_autoimmune_disease_is_served_as_ra(self):
        plain = self.runner.run(_bundle("Rheumatoid Arthritis"))
        overlap = self.runner.run(_bundle("Rheumatoid Arthritis", "Systemic lupus erythematosus"))
        self.assertEqual(overlap.audit_event["disease_definition"]["disease_id"], "rheumatoid_arthritis")
        self.assertEqual(overlap.recommended_arm, plain.recommended_arm)


if __name__ == "__main__":
    unittest.main()
