"""Breast cancer is the only target, registered closed; RA is a legacy reference.

What has to hold: the default agent scores nothing (no breast workflow exists
and RA is not a target), a breast record is refused with the gates that are
actually open, before any layer reads it, and the legacy RA workflow is
reachable only by asking for it.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from treatmentrx import DiseaseNotReadyError, TreatmentRxOrchestrator, UnsupportedDiseaseError
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.diseases import (
    BREAST_PROTOCOL, DiseaseDefinition, DiseaseRegistry, breast_cancer_definition,
    breast_open_gates, rheumatoid_arthritis_definition,
)
from treatmentrx.feedback.breast_readiness import DECISIONS, REVIEWERS
from treatmentrx.service import RecommendationService, build_server

ROOT = Path(__file__).resolve().parents[1]


def with_conditions(*texts):
    bundle = copy.deepcopy(sample_ra_bundle())
    template = next(e for e in bundle["entry"] if e["resource"].get("resourceType") == "Condition")
    bundle["entry"] = [e for e in bundle["entry"] if e["resource"].get("resourceType") != "Condition"]
    for text in texts:
        entry = copy.deepcopy(template)
        entry["resource"]["code"] = {"text": text}
        bundle["entry"].append(entry)
    return bundle


def completed_protocol():
    payload = json.loads(BREAST_PROTOCOL.read_text())
    payload["decisions"] = {key: "recorded for this test" for key in DECISIONS}
    payload["reviews"] = {role: dict(reviewer="r", date="2026-10-22", protocol_id=payload["protocol_id"],
                                     evidence_reference="test") for role in REVIEWERS}
    return payload


class DefaultRegistryTests(unittest.TestCase):
    def test_breast_is_the_only_registered_disease_and_is_closed(self):
        registry = DiseaseRegistry()
        self.assertEqual(registry.supported_ids(), ["breast_cancer"])
        capability = registry.capabilities()[0]
        self.assertEqual(capability["status"], "target_closed")
        self.assertFalse(capability["can_score"])
        self.assertEqual(capability["treatment_arms"], [])

    def test_open_gates_are_read_from_the_checklist(self):
        gates = breast_cancer_definition().open_gates()
        for key in DECISIONS:
            self.assertIn(f"clinical decision unresolved: {key}", gates)
        for role in REVIEWERS:
            self.assertIn(f"review undocumented: {role}", gates)
        self.assertIn("no workflow implementation exists for this disease", gates)

    def test_a_complete_checklist_still_does_not_open_scoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "protocol.json"
            path.write_text(json.dumps(completed_protocol()))
            gates = breast_open_gates(path)
        self.assertFalse([g for g in gates if g.startswith(("clinical decision", "review"))])
        self.assertIn("approval authenticity not verified; fitting and release not authorised", gates)
        self.assertFalse(breast_cancer_definition().ready())

    def test_a_missing_checklist_is_itself_an_open_gate(self):
        gates = breast_open_gates(Path("/nonexistent/breast_focus_protocol_v1.json"))
        self.assertEqual(len(gates), 1)
        self.assertTrue(gates[0].startswith("breast protocol checklist unavailable"))

    def test_any_open_gate_blocks_even_with_a_workflow(self):
        # The gate logic is generic: an implementation does not override open gates.
        ra = rheumatoid_arthritis_definition()
        gated = DiseaseDefinition(**{**ra.__dict__, "disease_id": "gated", "display_name": "Gated",
                                     "diagnosis_terms": ("gated",), "readiness": lambda: ["reviewer pending"]})
        self.assertFalse(gated.ready())
        self.assertEqual(gated.open_gates(), ["reviewer pending"])

    def test_legacy_registry_is_ra_alone_and_scoreable(self):
        registry = DiseaseRegistry.legacy_ra()
        self.assertEqual(registry.supported_ids(), ["rheumatoid_arthritis"])
        self.assertEqual(registry.capabilities()[0]["status"], "legacy_reference")
        self.assertTrue(registry.capabilities()[0]["can_score"])


class DefaultAgentTests(unittest.TestCase):
    def test_a_breast_record_is_refused_with_its_open_gates(self):
        with self.assertRaises(DiseaseNotReadyError) as caught:
            TreatmentRxOrchestrator().run(with_conditions("Breast cancer"))
        self.assertIsInstance(caught.exception, UnsupportedDiseaseError)
        self.assertEqual(caught.exception.disease_id, "breast_cancer")
        self.assertEqual(caught.exception.open_gates, breast_cancer_definition().open_gates())

    def test_an_ra_record_is_unsupported_not_served(self):
        with self.assertRaises(UnsupportedDiseaseError) as caught:
            TreatmentRxOrchestrator().run(sample_ra_bundle())
        self.assertNotIsInstance(caught.exception, DiseaseNotReadyError)
        self.assertEqual(caught.exception.supported, ["breast_cancer"])

    def test_ra_alongside_breast_never_routes_to_ra(self):
        with self.assertRaises(DiseaseNotReadyError):
            TreatmentRxOrchestrator().run(with_conditions("Rheumatoid arthritis", "Breast cancer"))

    def test_no_layer_or_model_is_touched_by_a_refusal(self):
        # In a fresh process, so no other test's fit can mask it.
        script = (
            "import copy, json, sys\n"
            "sys.path.insert(0, 'tests')\n"
            "from test_breast_registry import with_conditions\n"
            "from treatmentrx import TreatmentRxOrchestrator, DiseaseNotReadyError\n"
            "from treatmentrx.estimation import training\n"
            "o = TreatmentRxOrchestrator()\n"
            "try:\n    o.run(with_conditions('Breast cancer'))\nexcept DiseaseNotReadyError:\n    pass\n"
            "print(json.dumps([training._FITTED is None, o._workflows == {}, o.estimation is None]))\n"
        )
        completed = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True,
                                   cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"})
        self.assertEqual(json.loads(completed.stdout.strip().splitlines()[-1]), [True, True, True])

    def test_legacy_ra_agent_still_recommends(self):
        recommendation = TreatmentRxOrchestrator.legacy_ra().run(sample_ra_bundle())
        self.assertEqual(recommendation.provenance["disease_definition"]["disease_id"], "rheumatoid_arthritis")


class DefaultServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = build_server(port=0, warm=False)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls._stderr = contextlib.redirect_stderr(io.StringIO())
        cls._stderr.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls._stderr.__exit__(None, None, None)

    def post(self, bundle):
        request = urllib.request.Request(self.base + "/recommend", data=json.dumps(bundle).encode(),
                                         method="POST", headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_breast_record_is_422_with_open_gates(self):
        status, payload = self.post(with_conditions("Breast cancer"))
        self.assertEqual(status, 422)
        self.assertEqual(payload["error"], "disease workflow not ready")
        self.assertEqual(payload["disease"], "breast_cancer")
        self.assertFalse(payload["can_recommend_individual_treatment"])
        self.assertIn("no workflow implementation exists for this disease", payload["open_gates"])

    def test_ra_record_is_422_unsupported(self):
        status, payload = self.post(sample_ra_bundle())
        self.assertEqual(status, 422)
        self.assertEqual(payload["error"], "unsupported disease")
        self.assertEqual(payload["supported_diseases"], ["breast_cancer"])

    def test_model_card_and_health_describe_the_closed_target(self):
        service = RecommendationService()
        card = service.model_card()
        self.assertIsNone(card["fitted_model"])
        self.assertFalse(card["can_recommend_individual_treatment"])
        self.assertEqual([t["disease_id"] for t in card["targets"]], ["breast_cancer"])
        health = service.health()
        self.assertEqual(health["scoreable_diseases"], [])
        self.assertFalse(health["legacy_ra"])
        self.assertEqual(service.biomarkers()["artifacts"], [])


if __name__ == "__main__":
    unittest.main()
