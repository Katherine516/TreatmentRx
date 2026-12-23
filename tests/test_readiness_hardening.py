"""Regression checks for fail-closed boundaries before external validation."""

import copy
import unittest

from treatmentrx.data import DataLayer
from treatmentrx.data.endpoints import (
    EULARResponseEndpoint,
    MissingEndpointError,
    ResponseTextEndpoint,
)
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.domain import RecommendationStatus
from treatmentrx.estimation import EstimationLayer
from treatmentrx.orchestrator import TreatmentRxOrchestrator
from treatmentrx.service import RecommendationService
from treatmentrx.simulation.fhir_export import simulated_bundles


def _without_lab(code):
    bundle = copy.deepcopy(sample_ra_bundle())
    bundle["entry"] = [
        entry for entry in bundle["entry"]
        if not (
            entry["resource"].get("resourceType") == "Observation"
            and entry["resource"].get("code", {}).get("text", "").lower() == code
        )
    ]
    return bundle


class ReadinessHardeningTests(unittest.TestCase):
    def test_missing_current_safety_lab_never_yields_a_recommendation(self):
        agent = TreatmentRxOrchestrator.legacy_ra()
        complete = agent.run(sample_ra_bundle())
        self.assertEqual(
            complete.audit_event["outcome_provenance"][-1],
            {"stage": complete.audit_event["stage"], "source": "pending"},
        )
        for lab in ("alt", "egfr"):
            with self.subTest(lab=lab):
                recommendation = agent.run(_without_lab(lab))
                self.assertEqual(recommendation.status, RecommendationStatus.BLOCKED)
                self.assertIsNone(recommendation.recommended_arm)
                self.assertTrue(any(
                    flag.code == "missing_safety_labs"
                    for flag in recommendation.safety_flags
                ))

    def test_old_available_labs_are_not_claimed_to_be_fresh(self):
        bundle = copy.deepcopy(sample_ra_bundle())
        for entry in bundle["entry"]:
            resource = entry["resource"]
            if (resource.get("resourceType") == "Observation" and
                    resource.get("code", {}).get("text", "").lower() in ("alt", "egfr")):
                resource["effectiveDay"] = 0
        state = DataLayer().build_patient_state(bundle)
        self.assertEqual(state.latest.start_day, 365)
        self.assertEqual(state.latest.features["alt"], 25.0)
        self.assertEqual(state.latest.features["egfr"], 82.0)
        recommendation = TreatmentRxOrchestrator.legacy_ra().run(bundle)
        self.assertFalse(any(flag.code == "missing_safety_labs" for flag in recommendation.safety_flags))
        # Present is not current. These are 365 days old at the decision, and
        # until `feature_days` existed nothing in the system could say so.
        self.assertTrue(any(flag.code == "stale_safety_labs" for flag in recommendation.safety_flags))

    def test_measured_outcome_missingness_requires_an_explicit_policy(self):
        with self.assertRaises(MissingEndpointError):
            DataLayer(endpoint=EULARResponseEndpoint()).build_patient_state(
                sample_ra_bundle()
            )
        state = DataLayer(endpoint=EULARResponseEndpoint(
            fallback=ResponseTextEndpoint()
        )).build_patient_state(sample_ra_bundle())
        self.assertEqual(state.stages[0].outcome_source, "fallback:response_text")
        self.assertEqual(state.stages[-1].outcome_source, "pending")
        with self.assertRaises(MissingEndpointError):
            EULARResponseEndpoint(fallback=ResponseTextEndpoint()).score(
                None, [], 0, 90
            )

    def test_synthetic_serving_fit_rejects_a_measured_history_endpoint(self):
        state = DataLayer(endpoint=EULARResponseEndpoint()).build_patient_state(
            simulated_bundles(1, seed=4242)[0]
        )
        with self.assertRaisesRegex(ValueError, "not been validated"):
            EstimationLayer().estimate(state)

    def test_trial_service_rejects_fractional_or_boolean_treatment(self):
        service = RecommendationService(legacy_ra=True)
        payload = self._trial_payload()
        for code in (0.1, 1.9, True):
            with self.subTest(code=code):
                altered = copy.deepcopy(payload)
                altered["records"][0]["treatment"] = code
                with self.assertRaisesRegex(ValueError, "integer 0 or 1"):
                    service.trial_precision(altered)

    def test_caller_cannot_claim_external_validation(self):
        service = RecommendationService(legacy_ra=True)
        payload = self._trial_payload()
        payload["prognostic_artifact"]["externally_validated"] = True
        with self.assertRaisesRegex(ValueError, "caller-declared external validation"):
            service.trial_precision(payload)

    @staticmethod
    def _trial_payload():
        return {
            "records": [
                {
                    "outcome": 0.2 * (i % 2) + i / 20,
                    "treatment": i % 2,
                    "prognostic_score": i / 20,
                }
                for i in range(12)
            ],
            "outcome": "response",
            "horizon_days": 90,
            "prognostic_artifact": {
                "artifact_id": "research-only",
                "artifact_version": "1",
                "endpoint": "response",
                "horizon_days": 90,
                "reference_treatment": "control",
                "independence_strategy": "external_frozen",
                "externally_validated": False,
            },
        }


if __name__ == "__main__":
    unittest.main()


def _lab_aged(code, days):
    """The demo bundle with one observation backdated by `days`."""
    bundle = copy.deepcopy(sample_ra_bundle())
    for entry in bundle["entry"]:
        resource = entry["resource"]
        if (
            resource.get("resourceType") == "Observation"
            and resource.get("code", {}).get("text", "").lower() == code
        ):
            resource["effectiveDay"] = resource["effectiveDay"] - days
    return bundle


class SafetyLabFreshnessTests(unittest.TestCase):
    """The age of the labs the feasible set rests on.

    `missing_safety_labs` asks whether ALT and eGFR are present. It cannot ask
    whether they are current, because `StageRecord.features` was last-value-wins
    with the date discarded — measured, an ALT drawn 9,000 days before the
    decision produced a clean recommendation and no flag. `feature_days` carries
    the date now and these pin the rule that reads it.
    """

    def test_a_lab_inside_the_bound_raises_nothing(self):
        flags = TreatmentRxOrchestrator.legacy_ra().run(_lab_aged("alt", 60)).safety_flags
        self.assertNotIn("stale_safety_labs", [flag.code for flag in flags])

    def test_a_lab_past_the_bound_is_flagged(self):
        from treatmentrx.safety.rules import SAFETY_LAB_MAX_AGE_DAYS

        flags = TreatmentRxOrchestrator.legacy_ra().run(
            _lab_aged("alt", SAFETY_LAB_MAX_AGE_DAYS + 1)
        ).safety_flags
        stale = [flag for flag in flags if flag.code == "stale_safety_labs"]
        self.assertEqual(len(stale), 1)
        self.assertIn("alt", stale[0].message)
        # The defect this exists for: it used to be served with nothing said.
        self.assertIn(str(SAFETY_LAB_MAX_AGE_DAYS), stale[0].message)

    def test_an_undated_lab_is_not_treated_as_fresh(self):
        """Invariant 25's shape: absent provenance must not read as satisfied."""
        from treatmentrx.domain import StageRecord
        from treatmentrx.safety.rules import SafetyRules

        latest = DataLayer().build_patient_state(sample_ra_bundle()).stages[-1]
        self.assertTrue(latest.feature_days, "the builder must record provenance")
        stripped = StageRecord(**(latest.__dict__ | {"feature_days": {}}))
        flag = SafetyRules()._stale_safety_labs(stripped)
        self.assertIsNotNone(flag)
        self.assertIn("no measurement date", flag.message)
        # And a recorded date on the same record raises nothing.
        self.assertIsNone(SafetyRules()._stale_safety_labs(latest))

    def test_the_flag_does_not_narrate_a_routing(self):
        """Invariant 70: a flag reports what it observed, never the status."""
        from treatmentrx.safety.rules import SAFETY_LAB_MAX_AGE_DAYS

        flags = TreatmentRxOrchestrator.legacy_ra().run(
            _lab_aged("egfr", SAFETY_LAB_MAX_AGE_DAYS + 30)
        ).safety_flags
        stale = next(f for f in flags if f.code == "stale_safety_labs")
        for word in ("routed", "blocked", "not blocked", "escalat", "equipoise"):
            self.assertNotIn(word, stale.message.lower())

    def test_the_bound_carries_no_load_on_this_cohort(self):
        """Measured, not assumed: every simulated lab is 0 days old.

        The simulator writes a fresh observation at every visit, so this rule
        protects against a real extract and against nothing here. Recording that
        is the difference between a gate with no load and a gate that is broken.
        """
        agent = TreatmentRxOrchestrator.legacy_ra()
        fired = sum(
            1
            for bundle in simulated_bundles(20)
            if any(f.code == "stale_safety_labs" for f in agent.run(bundle).safety_flags)
        )
        self.assertEqual(fired, 0)
