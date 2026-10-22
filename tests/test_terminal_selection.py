"""Matched-policy targets, repeated-patient selection and artifact isolation."""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.feedback import terminal_selection as study
from treatmentrx.estimation.terminal_selection import fit_selection, select_repeated
from treatmentrx.estimation.terminal_mechanism import CANDIDATES, fit_nested
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(n) for n in ("numpy", "sklearn"))


class SelectionContracts(unittest.TestCase):
    def test_namespaces_are_distinct(self):
        from treatmentrx.feedback.terminal_mechanism import seed as old_seed
        new = {study.seed(p, w, 1000, i, r) for p in ("fixture", "diagnostic", "independent")
               for w in sim.WORLDS for i in range(3) for r in ("train", "fit", "score_audit", "evaluation")}
        old = {old_seed("independent", w, 1000, i, r) for w in sim.WORLDS for i in range(10)
               for r in ("train", "fit", "profiles", "reference", "evaluation")}
        self.assertEqual(len(new), 3*8*3*4)
        self.assertFalse(new & old)
        with self.assertRaises(ValueError):
            study.seed("bad", "shared", 1000, 0, "train")

    def test_failure_and_duplicate_records(self):
        config = dict(phase="diagnostic", worlds=["shared"], replicates=2)
        row = dict(world="shared", replicate=0, status="failed", config_sha256=study.digest(config))
        summary = study.summarize([row], config)
        self.assertEqual((summary["expected"], summary["attempted"], summary["failed"]), (2, 1, 1))
        self.assertFalse(summary["numerical_pass"])
        with self.assertRaises(ValueError):
            study.summarize([row, row], config)

    def test_changed_preserved_artifact_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root/"old.json"
            study.atomic_json(artifact, dict(value=1))
            study.atomic_json(root/"preservation_before.json", {str(artifact): hashlib.sha256(artifact.read_bytes()).hexdigest()})
            self.assertEqual(study.verify_preservation(root), 1)
            study.atomic_json(artifact, dict(value=2))
            with self.assertRaises(ValueError):
                study.verify_preservation(root)

    def test_unlocked_execution_is_rejected(self):
        with tempfile.TemporaryDirectory() as root, self.assertRaises(ValueError):
            study.run(root, dict(phase="independent"), 1, {})

    def test_no_truth_or_serving_imports(self):
        root = Path(__file__).resolve().parents[1]/"src/treatmentrx"
        tree = ast.parse((root/"estimation/terminal_selection.py").read_text())
        imports = {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}
        self.assertFalse(imports & {"Oracle", "generate", "transition", "increment", "tree_outcomes"})
        for directory in ("agent", "data", "decision", "safety", "orchestrator"):
            for path in (root/directory).rglob("*.py"):
                self.assertNotIn("terminal_selection", path.read_text())
        for name in ("estimation/training.py", "service.py"):
            self.assertNotIn("terminal_selection", (root/name).read_text())


@unittest.skipUnless(OPTIONAL, "Optional research dependencies required")
class SelectionQuantities(unittest.TestCase):
    def test_decomposition_sign_and_paired_mcse(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        scores = np.ones((5, 7))*3
        fold = np.tile(np.arange(5)[:, None], (1, 7)).astype(float)
        full = fold+2
        scores[:, 1] += 4
        fold[:, 1] += 1
        full[:, 1] += 3
        d = study.decompose(scores, fold, full, scores-.5)
        row = d["contrast"][CANDIDATES[1]]
        self.assertEqual((row["score_error"], row["refit_shift"], row["total_gap"]), (3., 2., 1.))
        self.assertEqual(row["shift_rollout_mcse"], 0.)
        self.assertEqual(row["identity_residual"], 0.)

    def test_repeat_is_not_an_extra_patient(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        scores = np.zeros((1, 20, 7))
        scores[0, :, 1] = np.linspace(-1, 3, 20)
        a, first = select_repeated(scores)
        b, twice = select_repeated(np.repeat(scores, 2, axis=0))
        self.assertEqual(a, b)
        self.assertEqual(first["rules"]["repeated"], twice["rules"]["repeated"])
        self.assertEqual(twice["patient_n"], 20)
        self.assertFalse(twice["inference_valid"])

    def test_consensus_rejects_one_partition_gain(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        scores = np.zeros((2, 10, 7))
        scores[0, :, 1], scores[1, :, 1] = 5., -1.
        chosen, _ = select_repeated(scores)
        self.assertEqual(chosen["repeated"], 1)
        self.assertEqual(chosen["consensus"], 0)

    def test_constant_positive_gains_can_pass_consensus(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        scores = np.zeros((2, 10, 7))
        scores[:, :, 4] = .2
        chosen, _ = select_repeated(scores)
        self.assertEqual(chosen["consensus"], 4)

    def test_ties_anchor_and_invalid_data_fail(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        scores = np.zeros((2, 10, 7))
        self.assertEqual(set(select_repeated(scores)[0].values()), {0})
        for bad in (scores[0], scores[:, :1], np.full_like(scores, np.nan), np.full_like(scores, np.inf)):
            with self.assertRaises(ValueError):
                select_repeated(bad)
        with self.assertRaises(ValueError):
            study.decompose(scores[0], scores[0], scores[0], np.full((10, 7), np.nan))


@unittest.skipUnless(OPTIONAL, "Optional research dependencies required")
class SelectionIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = sim.target_for("stage_specialists")
        cls.cohort = sim.generate(301, 91276, cls.target)
        with patch.object(sim, "increment", side_effect=AssertionError("truth leak")), patch.object(sim, "transition", side_effect=AssertionError("truth leak")):
            cls.fit = fit_selection(cls.cohort, cls.target, 2317, repeats=2, random_draws=0)
        cls.old = fit_nested(cls.cohort, cls.target, 2317, random_draws=0)

    def test_first_repeat_and_refit_match_original(self):
        self.assertEqual(self.fit.scores[0].tolist(), self.old.audit["patient_scores"])
        self.assertEqual(self.fit.audit["selected"]["original"], self.old.audit["selected"])
        self.assertEqual(self.fit.audit["final_audit"], self.old.audit["final_audit"])
        for t in range(4):
            hs = [p.histories[t] for p in self.cohort]
            self.assertEqual(self.fit.policies["original"].choose(hs, t).tolist(), self.old.policy.choose(hs, t).tolist())

    def test_each_patient_once_per_repeat_and_excluded_from_inner_fits(self):
        def ids(value):
            if isinstance(value, dict):
                found = set()
                for k, v in value.items():
                    found |= set(v) if k.endswith("_ids") else ids(v)
                return found
            if isinstance(value, list):
                return set().union(*(ids(v) for v in value))
            return set()
        for repeat in range(2):
            seen = []
            for fold in self.fit.audit["folds"]:
                if fold["repeat"] != repeat:
                    continue
                used = ids(fold["inner_audit"])
                self.assertTrue(used <= set(fold["training_ids"]))
                self.assertFalse(used & set(fold["validation_ids"]))
                seen.extend(fold["validation_ids"])
            self.assertEqual(sorted(seen), sorted(p.patient_id for p in self.cohort))

    def test_audit_and_rollout_decompose_exact_fits_with_unequal_folds(self):
        cohort = sim.generate(301, 91277, self.target)
        result = study.evaluate_fit(self.fit, self.target, cohort, 80, 333)
        weights = [r["weight"] for r in result["audit"]["frozen_fold_records"] if r["repeat"] == 0]
        self.assertAlmostEqual(sum(weights), 1.)
        self.assertEqual(sorted(weights), sorted([100/301, 100/301, 101/301]))
        for row in result["candidates"]["contrast"].values():
            self.assertAlmostEqual(row["total_gap"], row["score_error"]-row["refit_shift"])
        self.assertTrue(result["numerical_pass"])
        for name, j in self.fit.selected.items():
            self.assertIs(self.fit.policies[name], self.fit.full_fit.policies[CANDIDATES[j]])

    def test_reused_audit_cohort_is_rejected(self):
        with self.assertRaises(ValueError):
            study.evaluate_fit(self.fit, self.target, self.cohort, 80, 333)

    def test_invalid_fit_controls_are_rejected(self):
        for controls in (dict(repeats=3), dict(outer_folds=1), dict(outer_folds=True)):
            with self.assertRaises(ValueError):
                fit_selection(self.cohort, self.target, 2317, **controls)


if __name__ == "__main__":
    unittest.main()
