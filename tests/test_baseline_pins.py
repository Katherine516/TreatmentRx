"""Pins on the default cohort, the served output and the serving import path.

The invariants in `docs/INVARIANTS.md` quote hashes ("the served output over 40
patients hashes identically before and after") that no test checked, so a
change could move them without anything failing. These tests are those checks.

**A failing pin is a migration, not a bug report.** If a change is meant to
move the default cohort or what is served, measure what moved, record it, and
update the pin in the same commit with the reason in the message. If it was not
meant to, the pin has found the regression it exists for.

The import test is the quarantine the simulation plan asks for: new research
modules (population tables, integrated references, diagnosis studies) must not
reach the serving path. It is an explicit allowlist, because `training` already
imports the legacy `ra_cohort` generator and a blanket "serving imports no
simulator" rule would contradict the code.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

from treatmentrx.estimation import training
from treatmentrx.simulation.fhir_export import simulated_bundles
from treatmentrx.simulation.ra_cohort import generate_ra_cohort

ROOT = Path(__file__).resolve().parents[1]

# Pinned 2026-10-08 on commit c2d8dbe's serving code (after the stage-1 dWOLS
# exclusion). Update only together with a recorded reason.
DEFAULT_COHORT_DIGEST = "9199181e015fca3c"
SERVED_PROJECTION_DIGEST = "a8cc259627d0f595"

# What the serving process actually loads, measured by running a request, the
# health and capability routes, and the model card. `ra_cohort` is the legacy
# exception (training fits on it); `fhir_export` and `subgroups` are loaded by
# the model card only.
SERVING_SIMULATION_ALLOWLIST = {
    "treatmentrx.simulation",
    "treatmentrx.simulation.ra_cohort",
    "treatmentrx.simulation.fhir_export",
}
SERVING_FEEDBACK_ALLOWLIST = {
    "treatmentrx.feedback",
    "treatmentrx.feedback.estimands",
    "treatmentrx.feedback.offline_evaluation",
    "treatmentrx.feedback.override_governance",
    "treatmentrx.feedback.subgroups",
    "treatmentrx.feedback.switching_aware_ope",
    "treatmentrx.feedback.validation_ladder",
}


def _digest(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]


class BaselinePinTests(unittest.TestCase):
    def setUp(self):
        # A study that changed these and did not restore them would make every
        # pin below fail for a reason that has nothing to do with this file.
        self.assertEqual((training.COHORT_SIZE, training.COHORT_SEED), (400, 7),
                         "a previous test left the training constants changed")

    def test_the_default_cohort_is_unchanged(self):
        cohort = [dataclasses.asdict(trajectory) for trajectory in generate_ra_cohort(400, 7)]
        self.assertEqual(_digest(cohort), DEFAULT_COHORT_DIGEST,
                         "generate_ra_cohort(400, 7) moved; every published number depends on it")

    def test_what_is_served_is_unchanged(self):
        from treatmentrx.orchestrator import TreatmentRxOrchestrator

        training.reset()
        runner = TreatmentRxOrchestrator.legacy_ra()
        projection = []
        for bundle in simulated_bundles(40, seed=991):
            card = runner.run(bundle)
            projection.append({
                "status": card.status.value,
                "recommended_arm": card.recommended_arm,
                "top_scored_arm": card.top_scored_arm,
                "q_values": sorted(card.q_values.items()),
                "candidate_arms": list(card.audit_event.get("candidate_arms", [])),
                "safety_flags": sorted(flag.code for flag in card.safety_flags),
                "estimator_exclusions": [e["name"] for e in card.audit_event.get("estimator_exclusions", [])],
            })
        self.assertEqual(_digest(projection), SERVED_PROJECTION_DIGEST,
                         "the served output over 40 simulated patients moved")


class ServingImportQuarantineTests(unittest.TestCase):
    def test_serving_loads_only_the_allowlisted_research_modules(self):
        script = (
            "import sys, json\n"
            "from treatmentrx.service import RecommendationService\n"
            "from treatmentrx.demo_data import sample_ra_bundle\n"
            "svc = RecommendationService(legacy_ra=True)\n"
            "svc.recommend(sample_ra_bundle()); svc.health(); svc.capabilities(); svc.model_card()\n"
            "print(json.dumps(sorted(m for m in sys.modules if m.startswith('treatmentrx'))))\n"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script], capture_output=True, text=True, check=True,
            cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"},
        )
        loaded = set(json.loads(completed.stdout.strip().splitlines()[-1]))
        simulation = {m for m in loaded if m.startswith("treatmentrx.simulation")}
        feedback = {m for m in loaded if m.startswith("treatmentrx.feedback")}
        self.assertLessEqual(simulation, SERVING_SIMULATION_ALLOWLIST,
                             f"serving now loads {sorted(simulation - SERVING_SIMULATION_ALLOWLIST)}")
        self.assertLessEqual(feedback, SERVING_FEEDBACK_ALLOWLIST,
                             f"serving now loads {sorted(feedback - SERVING_FEEDBACK_ALLOWLIST)}")
        # The sweep has to have reached the serving path, or it proves nothing.
        self.assertIn("treatmentrx.decision", loaded)
        self.assertIn("treatmentrx.simulation.ra_cohort", loaded)

    def test_the_default_breast_service_adds_only_the_checklist_reader(self):
        # The default target is closed: it reads its gates through the
        # stdlib-only breast checklist reader and must fit nothing.
        script = (
            "import copy, sys, json\n"
            "from treatmentrx.service import RecommendationService\n"
            "from treatmentrx.diseases import DiseaseNotReadyError\n"
            "from treatmentrx.demo_data import sample_ra_bundle\n"
            "from treatmentrx.estimation import training\n"
            "bundle = copy.deepcopy(sample_ra_bundle())\n"
            "for entry in bundle['entry']:\n"
            "    if entry['resource'].get('resourceType') == 'Condition':\n"
            "        entry['resource']['code'] = {'text': 'Breast cancer'}\n"
            "svc = RecommendationService()\n"
            "try:\n    svc.recommend(bundle)\nexcept DiseaseNotReadyError:\n    pass\n"
            "svc.health(); svc.capabilities(); svc.model_card(); svc.biomarkers()\n"
            "print(json.dumps([training._FITTED is None,\n"
            "                  sorted(m for m in sys.modules if m.startswith('treatmentrx'))]))\n"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script], capture_output=True, text=True, check=True,
            cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"},
        )
        unfitted, modules = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertTrue(unfitted, "the closed breast target must not fit the RA models")
        loaded = set(modules)
        simulation = {m for m in loaded if m.startswith("treatmentrx.simulation")}
        feedback = {m for m in loaded if m.startswith("treatmentrx.feedback")}
        self.assertLessEqual(simulation, SERVING_SIMULATION_ALLOWLIST)
        self.assertLessEqual(feedback, SERVING_FEEDBACK_ALLOWLIST | {"treatmentrx.feedback.breast_readiness"})
        self.assertIn("treatmentrx.feedback.breast_readiness", loaded)


if __name__ == "__main__":
    unittest.main()
