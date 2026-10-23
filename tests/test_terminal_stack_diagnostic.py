"""Quantity-based regression checks for status, target semantics and diagnostics."""
from __future__ import annotations

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from test_terminal_stack import SMALL, synthetic_records, truth_library
from treatmentrx.feedback import terminal_stack as study
from treatmentrx.feedback import terminal_stack_diagnostic as diag
from treatmentrx.simulation import terminal_sharing as sharing
from treatmentrx.simulation import terminal_benefit as old
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(n) for n in ("numpy", "sklearn"))


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.config = dict(SMALL, replicates=12)
        gains = {w: (.03 if w in study.GO_WORLDS else 0.) for w in sim.WORLDS}
        self.records = synthetic_records(self.config, gains)

    def test_missing_records_never_pass_overall(self):
        s = study.summarize([r for r in self.records if r["replicate"] < 6], self.config)
        self.assertTrue(s["statistical_gate"]["passed"])
        self.assertFalse(s["gate"]["passed"])
        self.assertEqual(s["overall_status"], "inconclusive")
        self.assertEqual(s["integrity"]["missing_records"], 48)

    def test_numerical_flag_and_missing_check_block_overall(self):
        for flag in (False, None):
            rows = deepcopy(self.records)
            if flag is None:
                del rows[0]["numerical"]["passed"]
            else:
                rows[0]["numerical"]["passed"] = flag
            s = study.summarize(rows, self.config)
            self.assertTrue(s["statistical_gate"]["passed"])
            self.assertFalse(s["gate"]["passed"])
            self.assertEqual(s["overall_status"], "inconclusive")

    def test_library_loss_requires_review(self):
        rows = deepcopy(self.records)
        del rows[0]["learner_values"]["a"]
        s = study.summarize(rows, self.config)
        self.assertTrue(s["integrity"]["comparator_review_required"])
        self.assertFalse(s["gate"]["passed"])

    def test_even_consistent_fit_failure_is_not_silent_redefinition(self):
        rows = deepcopy(self.records)
        for r in rows:
            r["learner_failures"] = {"missing": ["failed"]}
        self.assertFalse(study.summarize(rows, self.config)["gate"]["passed"])

    def test_complete_valid_study_can_pass_or_fail(self):
        s = study.summarize(self.records, self.config)
        self.assertEqual(s["overall_status"], "passed")
        for r in self.records:
            r["policy_values"]["stack_11"] -= .2
        s = study.summarize(self.records, self.config)
        self.assertEqual(s["overall_status"], "failed")
        self.assertTrue(s["integrity"]["passed"])

    def test_original_failure_tolerance_is_preserved(self):
        config = dict(SMALL, replicates=100)
        gains = {w: (.03 if w in study.GO_WORLDS else 0.) for w in sim.WORLDS}
        rows = synthetic_records(config, gains, failures={("shared", 0)})
        s = study.summarize(rows, config)
        self.assertFalse(s["complete"])
        self.assertTrue(s["integrity"]["all_records_present"])
        self.assertEqual(s["failed"], 1)
        self.assertEqual(s["overall_status"], "passed")
        rows = synthetic_records(config, gains, failures={("shared", 0), ("shared", 1)})
        self.assertEqual(study.summarize(rows, config)["overall_status"], "inconclusive")


class TargetTests(unittest.TestCase):
    def test_shared_increment_is_not_shared_q_contrast(self):
        target = sharing.SharingTarget()
        h = old.History(0., -1, -1, -1, 0)
        immediate = [sharing.increment(target, h, t, 1)-sharing.increment(target, h, t, 0) for t in range(4)]
        q = [sharing._next(target, t, -1, -1, -1, 0, 1, lambda *args: sharing.optimal_intercept(target, *args))
             - sharing._next(target, t, -1, -1, -1, 0, 0, lambda *args: sharing.optimal_intercept(target, *args)) for t in range(4)]
        for v in immediate:
            self.assertAlmostEqual(v, -.45)
        for actual, expected in zip(q, [-.399054, -.4031, -.415, -.45]):
            self.assertAlmostEqual(actual, expected)
        self.assertGreater(max(q)-min(q), .05)

    def test_decomposition_sign_distinguishes_improvement(self):
        d = diag.decomposition(.1, .04, .07)
        self.assertAlmostEqual(d["score_error"], .06)
        self.assertAlmostEqual(d["refit_shift"], .03)
        self.assertAlmostEqual(d["score_minus_full"], .03)
        with self.assertRaises(ValueError):
            diag.decomposition(float("nan"), 0., 0.)

    def test_seeds_are_disjoint(self):
        seeds = [diag.seed(p, w, r, role) for p in ("fixture", "development")
                 for w in diag.CONFIG["worlds"] for r in range(2) for role in diag.ROLES]
        self.assertEqual(len(seeds), len(set(seeds)))
        old_seeds = {study.seed("study", w, r, role) for w in diag.CONFIG["worlds"] for r in range(2) for role in study.ROLES}
        self.assertFalse(set(seeds) & old_seeds)

    def test_output_root_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileExistsError):
                diag.launch(directory)

    def test_empty_diagnostic_is_inconclusive(self):
        s = diag.summarize([], diag.CONFIG)
        self.assertFalse(s["complete"])
        self.assertEqual(s["status"], "inconclusive")
        self.assertEqual(s["expected"], 8)


@unittest.skipUnless(OPTIONAL, "Pinned research extras required")
class TraceTests(unittest.TestCase):
    def test_trace_does_not_change_fit_or_selection(self):
        from treatmentrx.estimation import terminal_stack as stack
        target = sim.target_for("shared")
        cohort = sim.generate(200, 172, target)
        args = dict(fit=truth_library, names=("truth", "reverse"), repeats=1, folds=2, draws=4)
        plain = stack.fit_stack(cohort, target, 1, 2, 3, **args)
        trace = {}
        retained = stack.fit_stack(cohort, target, 1, 2, 3, trace=trace, **args)
        self.assertEqual(plain.audit, retained.audit)
        self.assertEqual(plain.selected, retained.selected)
        for m in diag.METHODS:
            self.assertAlmostEqual(float(trace["scores"].mean(axis=0)[:, trace["chosen"][m]].mean()), retained.selected[m]["cv_score"])
        for train, held, models in trace["fits"]:
            ids = set(p.patient_id for p in held)
            self.assertFalse(ids & set(p.patient_id for p in train))
            self.assertTrue(all(not ids & m.training_ids for m in models.values()))

    def test_small_fixture_raw_arrays_reconstruct(self):
        np = diag.backend()
        config = dict(diag.CONFIG, n=200, repeats=1, folds=2, draws=4, assessment_n=80, profiles_n=32)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"raw.npz"
            r = diag.run_dataset("fixture", "shared", 0, config, path)
            with np.load(path) as raw:
                self.assertTrue(np.allclose(raw["weighted_fold_outcomes"].sum(axis=0), raw["fold_mixture_outcomes"]))
                for j, m in enumerate(diag.METHODS):
                    self.assertAlmostEqual(float(raw["scores"].mean(axis=0)[:, r["selected_indices"][m]].mean()), r["methods"][m]["cv_score"])
                    self.assertAlmostEqual(float(raw["full_outcomes"][:, j].mean()), r["methods"][m]["full_value"])
                    self.assertAlmostEqual(float(raw["fold_mixture_outcomes"][:, j].mean()), r["methods"][m]["fold_value"])
            self.assertTrue(all(r["numerical"]["direct_equals_vectorized"].values()))
            self.assertEqual(r["status"], "completed")
            for m in diag.METHODS:
                d = r["methods"][m]
                self.assertAlmostEqual(d["score_minus_full"], d["score_error"]-d["refit_shift"])


if __name__ == "__main__":
    unittest.main()
