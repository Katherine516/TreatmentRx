"""Backward aggregation, honest score fitting and immutable study contracts."""
from __future__ import annotations

import ast
from dataclasses import replace
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.estimation import terminal_precision as model
from treatmentrx.estimation.terminal_ensemble import LIBRARY, fit_learner
from treatmentrx.estimation.terminal_mechanism import MajorityPolicy, procedure_scores
from treatmentrx.feedback import terminal_precision as study
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(n) for n in ("numpy", "sklearn"))


class PrecisionContracts(unittest.TestCase):
    def test_distinct_streams(self):
        from treatmentrx.feedback.terminal_selection import seed as old
        new = {study.seed(p, w, i, r) for p in ("fixture", "diagnostic", "independent")
               for w in sim.WORLDS for i in range(2) for r in ("train", "composition", "fit", "evaluation")}
        prior = {old("independent", w, 1000, i, r) for w in sim.WORLDS for i in range(3)
                 for r in ("train", "fit", "evaluation")}
        self.assertEqual(len(new), 192)
        self.assertFalse(new & prior)
        with self.assertRaises(ValueError):
            study.seed("invalid", "shared", 0, "train")

    def test_no_truth_or_serving_imports(self):
        root = Path(__file__).resolve().parents[1]/"src/treatmentrx"
        tree = ast.parse((root/"estimation/terminal_precision.py").read_text())
        names = {alias.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for alias in n.names}
        self.assertFalse(names & {"generate", "transition", "increment", "Oracle", "tree_outcomes", "values"})
        for folder in ("agent", "decision", "safety", "data", "orchestrator"):
            for path in (root/folder).glob("*.py"):
                self.assertNotIn("terminal_precision", path.read_text())
        for file in ("service.py", "estimation/training.py"):
            self.assertNotIn("terminal_precision", (root/file).read_text())

    def test_requires_frozen_plan(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(FileNotFoundError):
            study.run(folder, "independent", 1)


@unittest.skipUnless(OPTIONAL, "Optional research dependencies required")
class PrecisionMath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = sim.target_for("shared")
        cls.train = sim.generate(201, 829114, cls.target)
        cls.heldout = sim.generate(51, 829115, cls.target)
        cls.learner = fit_learner(cls.train, LIBRARY[0], cls.target, 41)

    def test_ridge_translation_and_scaling(self):
        np = model.backend()
        x = np.arange(40.).reshape(20, 2)
        y = (x[:, :1]**2)
        first = model.ridge_predict(x, y, [x])[0]
        second = model.ridge_predict(x*7+3, y+19, [x*7+3])[0]
        np.testing.assert_allclose(first+19, second, atol=1e-10)

    def test_ridge_constants_and_validation(self):
        np = model.backend()
        pred = model.ridge_predict(np.ones((10, 4)), np.ones((10, 2))*4, [np.ones((3, 4))])[0]
        np.testing.assert_allclose(pred, 4)
        with self.assertRaises(ValueError):
            model.ridge_predict(np.ones((10, 4)), np.ones((10, 2)), [], penalty=0)

    def test_legacy_exact_equivalence(self):
        a = model.precision_scores(self.train, self.heldout, self.target, [self.learner], "legacy")
        b = procedure_scores(self.train, self.heldout, self.target, [self.learner])
        for x, y in zip(a, b):
            model.backend().testing.assert_array_equal(x, y)

    def test_overlap_and_policy_leak_rejected(self):
        with self.assertRaises(ValueError):
            model.precision_scores(self.train, self.train, self.target, [self.learner])
        contaminated = replace(self.learner, training_ids=frozenset([self.heldout[0].patient_id]))
        with self.assertRaises(ValueError):
            model.precision_scores(self.train, self.heldout, self.target, [contaminated])

    def test_heldout_endpoint_enters_only_dr_residual(self):
        np = model.backend()
        changed = tuple(replace(p, histories=p.histories[:-1]+(replace(p.histories[-1], biomarker=p.endpoint+3),))
                        for p in self.heldout)
        for method in model.SCORE_METHODS:
            before, paths = model.precision_scores(self.train, self.heldout, self.target, [self.learner], method)
            after, _ = model.precision_scores(self.train, changed, self.target, [self.learner], method)
            np.testing.assert_allclose(after-before, 3*paths, atol=1e-10)

    def test_identical_policies_have_zero_contrast(self):
        for method in model.SCORE_METHODS:
            scores, _ = model.precision_scores(self.train, self.heldout, self.target, [self.learner]*2, method)
            model.backend().testing.assert_array_equal(scores[:, 0], scores[:, 1])

    def test_score_does_not_use_generator(self):
        with patch.object(sim, "transition", side_effect=AssertionError("truth leak")), patch.object(sim, "increment", side_effect=AssertionError("truth leak")):
            scores, _ = model.precision_scores(self.train, self.heldout, self.target, [self.learner])
        self.assertTrue(model.backend().isfinite(scores).all())

    def test_design_rejects_invalid_actions_and_methods(self):
        hs = [p.histories[0] for p in self.train]
        with self.assertRaises(ValueError):
            model.value_design(hs, self.target, [2]*len(hs), "spline")
        with self.assertRaises(ValueError):
            model.value_design(hs, self.target, [0]*len(hs), "unknown")

    def test_failed_records_stay_in_denominator(self):
        config = dict(phase="diagnostic", replicates=1)
        row = dict(world="shared", replicate=0, status="failed", config_sha256=study.digest(config))
        result = study.summarize([row], config)
        self.assertEqual((result["expected"], result["attempted"], result["failed"]), (8, 1, 1))
        self.assertFalse(result["numerical_pass"])
        with self.assertRaises(ValueError):
            study.summarize([row, row], config)


@unittest.skipUnless(OPTIONAL, "Optional research dependencies required")
class AggregationIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = sim.target_for("stage_specialists")
        cls.cohort = sim.generate(201, 829116, cls.target)
        with patch.object(sim, "transition", side_effect=AssertionError("truth leak")), patch.object(sim, "increment", side_effect=AssertionError("truth leak")):
            cls.fit = model.fit_stabilized(cls.cohort, cls.target, 9171, random_draws=0)

    def test_member_seeds_and_actual_majority(self):
        np = model.backend()
        self.assertEqual(self.fit.audit["seeds"], [9171+i*model.FIT_SEED_STRIDE for i in range(3)])
        for t in range(4):
            hs = [p.histories[t] for p in self.cohort]
            expected = np.column_stack([f.policy.choose(hs, t) for f in self.fit.components]).sum(axis=1) >= 2
            np.testing.assert_array_equal(self.fit.policy.choose(hs, t), expected)

    def test_role_integrity_every_component(self):
        for fit in self.fit.components:
            for stage in fit.audit["stages"]:
                vi = set(stage["validation_ids"])
                for role in ("outcome_fit_ids", "continuation_tuning_ids", "anchor_ids"):
                    self.assertFalse(vi & set(stage[role]))
            self.assertFalse(fit.audit["refit_on_validation"])

    def test_aggregate_has_its_own_scores(self):
        heldout = sim.generate(51, 829117, self.target)
        scores, paths = model.precision_scores(self.cohort, heldout, self.target, [self.fit.policy])
        self.assertEqual(scores.shape, (51, 1))
        self.assertEqual(paths.shape, scores.shape)
        self.assertTrue(self.fit.audit["component_values_are_not_aggregate_value"])

    def test_recursive_aggregate_provenance(self):
        heldout = sim.generate(51, 829117, self.target)
        bad = replace(self.fit.components[0].policy, training_ids=frozenset([heldout[0].patient_id]))
        aggregate = MajorityPolicy((bad,)*3, self.target)
        with self.assertRaises(ValueError):
            model.precision_scores(self.cohort, heldout, self.target, [aggregate])
