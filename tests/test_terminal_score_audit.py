"""Frozen scoring, honest block roles, precision gates and preservation guards."""
from __future__ import annotations

import importlib.util
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.feedback import terminal_score_audit as audit
from treatmentrx.feedback import terminal_stack_diagnostic as previous
from treatmentrx.estimation.terminal_revision import score_actions
from treatmentrx.simulation.terminal_revision import generate, target_for
from treatmentrx.simulation.terminal_benefit import History, Trajectory
from treatmentrx.feedback.terminal_study import digest

OPTIONAL = all(importlib.util.find_spec(n) for n in ("numpy", "sklearn"))


class IntegrityTests(unittest.TestCase):
    def test_seed_roles_and_old_study_are_disjoint(self):
        new = {audit.seed(p, w, r, role, i) for p in ("fixture", "development")
               for w in audit.CONFIG["worlds"] for r in range(2) for role in audit.ROLES for i in range(2)}
        self.assertEqual(len(new), 2*4*2*6*2)
        old = {previous.seed("development", w, r, role) for w in audit.CONFIG["worlds"]
               for r in range(2) for role in previous.ROLES}
        self.assertFalse(new & old)
        with self.assertRaises(ValueError):
            audit.seed("independent", "shared", 0, "train")

    def test_existing_output_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileExistsError):
                audit.launch(directory)

    def test_missing_and_failed_tasks_never_qualify(self):
        for records in ([], [dict(world="shared", replicate=0, status="failed", config_sha256=digest(audit.CONFIG))]):
            result = audit.summarize(records, [], audit.CONFIG)
            self.assertEqual(result["status"], "inconclusive")
            self.assertEqual(result["expected"], 8)
            self.assertFalse(result["complete"])
        config = dict(audit.CONFIG, worlds=["shared"], replicates=1)
        identity = dict(world="shared", replicate=0, status="completed", config_sha256=digest(config))
        p = dict(identity, numerical={"passed": True}, precision_pass=True,
                 relative=dict(score_error=.1, cv_score=.2, fold_value=.1, full_value=.1))
        a = dict(identity, checkpoint_unchanged=True, relative=dict(error=.01, score={"mean":.11}),
                 noise=dict(full={"mean_optimism":.1}, reduced={"mean_optimism":.01}))
        phase_one = audit.summarize([p], [], config)
        self.assertTrue(phase_one["precision_pass"])
        self.assertEqual(phase_one["status"], "inconclusive")
        self.assertEqual(audit.summarize([p], [a], config)["status"], "qualified_development_diagnostic")
        p["numerical"]["passed"] = False
        self.assertEqual(audit.summarize([p], [a], config)["status"], "inconclusive")

    def test_duplicate_and_foreign_configuration_rejected(self):
        r = dict(world="shared", replicate=0, status="failed", config_sha256=digest(audit.CONFIG))
        with self.assertRaises(ValueError):
            audit.summarize([r, r], [], audit.CONFIG)
        r["config_sha256"] = "other"
        with self.assertRaises(ValueError):
            audit.summarize([r], [], audit.CONFIG)


@unittest.skipUnless(OPTIONAL, "Pinned terminal research extras required")
class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.np = audit.backend()
        self.target = target_for("shared")
        self.train = generate(100, 113, self.target)
        self.heldout = generate(100, 115, self.target)

    def actions(self, cohort):
        np = self.np
        # Fixed zero, fixed one, and a stage/history-dependent rule.
        return [np.column_stack((np.zeros(len(cohort), dtype=int), np.ones(len(cohort), dtype=int),
                                 [int(p.histories[t].x > 0) for p in cohort])) for t in range(4)]

    def test_frozen_scores_match_original_and_components_reconstruct(self):
        np = self.np
        train, held = self.actions(self.train), self.actions(self.heldout)
        reference, paths = score_actions(self.train, self.heldout, self.target, train, held)
        fitted = audit.fit_fqe(self.train, self.target, train)
        scores, frozen_paths, components = audit.fixed_scores(self.heldout, self.target, held, fitted, [0, 1, 2])
        self.assertTrue(np.allclose(reference, scores, atol=1e-12, rtol=0))
        self.assertTrue(np.array_equal(paths, frozen_paths))
        self.assertTrue(np.allclose(scores, components.sum(axis=2), atol=1e-12, rtol=0))
        delta = components[:, 1]-components[:, 0]
        self.assertAlmostEqual(float(np.cov(delta, rowvar=False).sum()), float((scores[:, 1]-scores[:, 0]).var(ddof=1)))
        # Independent exact check: enumerate every randomized action path in a
        # deterministic B24=sum(actions) world, using unrelated frozen FQE.
        # Correct randomization must cancel even a deliberately wrong nuisance.
        enumerated = []
        for i, path in enumerate(product((0, 1), repeat=4)):
            hs = [History(0., .5, .5, 1, 0)]
            for a in path:
                hs.append(History(hs[-1].biomarker+a, .5, .5, 1, a))
            enumerated.append(Trajectory(f"exact:{i}", tuple(hs), path, (.5,)*4))
        exact_scores, _, _ = audit.fixed_scores(enumerated, self.target, self.actions(enumerated), fitted, [0, 1, 2])
        self.assertTrue(np.allclose(exact_scores.mean(axis=0), [0., 4., 4.], atol=1e-10, rtol=0))

    def test_training_overlap_rejected(self):
        fitted = audit.fit_fqe(self.train, self.target, self.actions(self.train))
        with self.assertRaises(ValueError):
            audit.fixed_scores(self.train, self.target, self.actions(self.train), fitted, [0])

    def test_fixed_scores_do_not_fit_or_use_truth(self):
        fitted = audit.fit_fqe(self.train, self.target, self.actions(self.train))
        with patch.object(audit, "_operator", side_effect=AssertionError("refit")), \
             patch.object(audit, "exact_value", side_effect=AssertionError("truth")), \
             patch.object(audit.stack, "fit_stack", side_effect=AssertionError("policy refit")):
            audit.fixed_scores(self.heldout, self.target, self.actions(self.heldout), fitted, [0])

    def test_selection_test_blocks_are_distinct(self):
        np = self.np
        # In each first block candidate 3 wins; independent second block reverses it.
        rows = np.asarray([[0., 0., 0., 2.]]*4 + [[0., 0., 0., -2.]]*4)
        result = audit.noise_pairs(rows, 2, 2)
        full, reduced = result["full"]["pairs"][0], result["reduced"]["pairs"][0]
        self.assertEqual((full["selection_block"], full["test_block"]), (0, 1))
        self.assertEqual(full["optimism"], 4.)
        self.assertEqual(reduced["optimism"], 0.)
        self.assertEqual(full["winner"], 3)

    def test_independent_error_uses_both_sources_of_variance(self):
        r = audit.summary_error([0., 2., 4.], [0., 1., 2.])
        self.assertAlmostEqual(r["combined_se"]**2, 5./3)
        self.assertAlmostEqual(r["error"], 1.)
        with self.assertRaises(ValueError):
            audit.estimate([float("nan"), 2.])

    def test_fixture_runs_two_phases_and_keeps_checkpoint_frozen(self):
        config = dict(audit.CONFIG, worlds=["shared"], replicates=1, n=200, repeats=1,
                      folds=2, draws=0, assessment_n=40, chunk_n=20, audit_n=40, audit_blocks=4)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)/"cohort"
            args = ("fixture", "shared", 0, config, str(out))
            p = audit.precision_task(args)
            self.assertEqual(p["status"], "completed", p.get("traceback"))
            with patch.object(audit, "fit_fqe", side_effect=AssertionError("nuisance refit")), \
                 patch.object(audit.stack, "fit_stack", side_effect=AssertionError("policy refit")):
                a = audit.audit_task(args)
            self.assertEqual(a["status"], "completed", a.get("traceback"))
            self.assertTrue(a["checkpoint_unchanged"])
            summary = audit.summarize([p], [a], config)
            self.assertTrue(summary["complete"])
            p["precision_pass"] = False
            self.assertEqual(audit.summarize([p], [a], config)["status"], "inconclusive")
            with self.np.load(out/"audit.npz") as raw:
                self.assertTrue(self.np.allclose(raw["scores"][:, p["panel_indices"]], raw["components"].sum(axis=2)))
            # Changed artifact is rejected before deserialization/evaluation.
            p["checkpoint_sha256"] = "invalid"
            with patch.object(audit.json, "loads", return_value=p):
                failed = audit.audit_task(args)
            self.assertEqual(failed["status"], "failed")
            self.assertIn("checksum", failed["error"])


if __name__ == "__main__":
    unittest.main()
