"""Terminal target, policy-value selection, provenance and isolation regressions."""
from __future__ import annotations

from dataclasses import replace
import importlib.util
import math
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from treatmentrx.simulation.terminal_benefit import (
    History, Target, MONTHS, WORLDS, Oracle, generate, validate_cohort, stream_seed,
    oracle_values, exact_optimal_value, rollout, increment,
)

OPTIONAL = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))


class TerminalWorldTests(unittest.TestCase):
    def test_five_visits_four_actions(self):
        p = generate(1, 1)[0]
        self.assertEqual(p.months, MONTHS)
        self.assertEqual(len(p.histories), 5)
        self.assertEqual(len(p.actions), 4)
        self.assertEqual(p.endpoint, p.histories[4].biomarker)

    def test_no_terminal_decision(self):
        with self.assertRaises(ValueError):
            oracle_values(Target(), History(0, .5, -.5, 1, 0), 4)

    def test_deterministic_cohort(self):
        self.assertEqual(generate(10, 2), generate(10, 2))
        self.assertNotEqual(generate(10, 2), generate(10, 3))

    def test_disjoint_seed_namespaces(self):
        seeds = {stream_seed(p, w, r, role) for p in ("fixture", "pilot", "confirmation", "sensitivity")
                 for w in WORLDS for r in range(3) for role in ("train", "evaluation", "folds", "search", "forest")}
        self.assertEqual(len(seeds), 4*6*3*5)

    def test_terminal_contract(self):
        contract = Target().contract()
        self.assertEqual(contract["estimand"], "E[B24^pi]")
        self.assertFalse(contract["intermediate_rewards"])
        self.assertFalse(contract["death"])
        self.assertFalse(contract["clinical_release"])

    def test_corrupt_records_fail_closed(self):
        p = generate(1, 4)[0]
        corrupt = [replace(p, months=(0, 6, 12, 18, 30)), replace(p, histories=p.histories[:-1]),
                   replace(p, probabilities=(.1, .5, .5, .5)), replace(p, actions=(True, 0, 0, 0)),
                   replace(p, histories=(replace(p.histories[0], biomarker=math.nan),) + p.histories[1:])]
        for row in corrupt:
            with self.subTest(row=row), self.assertRaises(ValueError):
                validate_cohort((row,), Target())

    def test_duplicate_ids(self):
        p = generate(1, 4)[0]
        with self.assertRaises(ValueError):
            validate_cohort((p, p), Target())

    def test_independent_exhaustive_reference(self):
        def enumerate_value(x, y, z, stage, forced=None):
            if stage == 4:
                return 0.
            values = []
            for a in ((forced,) if forced is not None else (0, 1)):
                mean = .12*x + .08*y + .15*z + a*(.55*x + .25*z)
                prob = .5 + .12*z + .08*x + .10*a
                values.append(mean + prob*enumerate_value(x, y, 1, stage+1)
                              + (1-prob)*enumerate_value(x, y, -1, stage+1))
            return max(values)
        for x in (-1., .5):
            for z in (-1, 1):
                h = History(2.3, x, -.5, z, 0)
                for t in range(4):
                    for a in (0, 1):
                        self.assertAlmostEqual(oracle_values(Target(), h, t)[a],
                                               2.3 + enumerate_value(x, -.5, z, t, a), places=12)

    def test_reference_terminal_exact(self):
        for world in WORLDS:
            target = Target(world)
            h = History(.7, -.5, .5, -1, 1)
            for a in (0, 1):
                self.assertAlmostEqual(oracle_values(target, h, 3)[a], h.biomarker + increment(target, h, 3, a))

    def test_delayed_world_not_myopic(self):
        target, h = Target("delayed"), History(0., .5, .5, 1, 0)
        myopic = max(range(2), key=lambda a: increment(target, h, 0, a))
        self.assertNotEqual(myopic, Oracle(target).choose([h], 0)[0])

    def test_oracle_rollout_matches_exact(self):
        target = Target("nonlinear")
        values = rollout({"oracle": Oracle(target)}, target, 6000, 101)["oracle"]
        se = statistics.stdev(values)/math.sqrt(len(values))
        self.assertLess(abs(statistics.mean(values)-exact_optimal_value(target)), 5*se)

    def test_paired_rollout_identity(self):
        policy = Oracle(Target())
        out = rollout({"a": policy, "b": policy}, Target(), 30, 123)
        self.assertEqual(out["a"], out["b"])

    def test_three_actions(self):
        target = Target("delayed", 3)
        cohort = generate(100, 13, target)
        self.assertEqual({a for p in cohort for a in p.actions}, {0, 1, 2})
        self.assertTrue(math.isfinite(exact_optimal_value(target)))

    def test_optional_import_is_lazy(self):
        code = ("import sys; import treatmentrx.estimation.terminal_ensemble; "
                "assert 'numpy' not in sys.modules; assert 'sklearn' not in sys.modules")
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)

    def test_clinical_layers_do_not_import_terminal_research(self):
        import ast
        root = Path(__file__).resolve().parents[1] / "src/treatmentrx"
        paths = [root / "service.py", root / "estimation/training.py"]
        for directory in ("data", "decision", "safety", "agent", "orchestrator"):
            paths.extend((root / directory).rglob("*.py"))
        for path in paths:
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotIn("terminal_", node.module or "", str(path))
                    self.assertFalse(any("terminal_" in alias.name for alias in node.names), str(path))
                elif isinstance(node, ast.Import):
                    self.assertFalse(any("terminal_" in alias.name for alias in node.names), str(path))

    def test_invalid_policy_action_is_not_truncated(self):
        class BadPolicy:
            def choose(self, histories, stage):
                return [1.5]*len(histories)
        with self.assertRaises(ValueError):
            rollout({"bad": BadPolicy()}, Target(), 3, 1)


@unittest.skipUnless(OPTIONAL, "Optional terminal-research environment required")
class TerminalLearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.estimation.terminal_ensemble import LIBRARY, fit_ensemble
        cls.cohort = generate(220, 121)
        cls.result = fit_ensemble(cls.cohort, Target(), 12, 13, 14, folds=2,
                                  specs=LIBRARY, random_draws=2)

    def test_simplex(self):
        self.assertAlmostEqual(sum(self.result.policy.weights), 1.)
        self.assertTrue(all(w >= 0 for w in self.result.policy.weights))
        self.assertFalse(self.result.audit["selection_value_is_final_evidence"])

    def test_fold_provenance(self):
        heldout = []
        for fold in self.result.audit["folds"]:
            self.assertFalse(set(fold["heldout_ids"]) & set(fold["training_ids"]))
            heldout.extend(fold["heldout_ids"])
        self.assertEqual(sorted(heldout), sorted(p.patient_id for p in self.cohort))

    def test_convergence(self):
        self.assertTrue(all(m.residual < 1e-7 for m in self.result.models))

    def test_research_action_not_clinical(self):
        from treatmentrx.estimation.terminal_ensemble import example
        card = example(self.result, self.cohort[0].histories[0])
        self.assertIn(card["research_action"], (0, 1))
        self.assertIsNone(card["clinical_action"])
        self.assertFalse(card["clinical_release"])

    def test_search_includes_vertices(self):
        from treatmentrx.estimation.terminal_ensemble import weight_library
        w = weight_library(3, 7, 2)
        self.assertEqual(w[:3].tolist(), [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
        self.assertTrue(((w.sum(axis=1)-1)**2 < 1e-20).all())

    def test_vote_ties_and_bad_weights(self):
        from treatmentrx.estimation.terminal_ensemble import vote
        self.assertEqual(vote([[1, 0]], [[.5, .5]], 2).tolist(), [[0]])
        for w in ([[1., 1.]], [[-1., 2.]], [[math.nan, 0.]]):
            with self.assertRaises(ValueError):
                vote([[1, 0]], w, 2)

    def test_target_mismatch(self):
        from treatmentrx.estimation.terminal_ensemble import VotePolicy
        with self.assertRaises(ValueError):
            VotePolicy(self.result.models, self.result.policy.weights, Target("delayed"))

    def test_evaluation_overlap_rejected(self):
        from treatmentrx.estimation.terminal_ensemble import augmented_scores
        with self.assertRaises(ValueError):
            augmented_scores(self.cohort, self.cohort, self.result.models, [self.result.policy.weights], Target())

    def test_training_no_oracle_access(self):
        from treatmentrx.estimation.terminal_ensemble import fit_learner, LIBRARY
        with patch("treatmentrx.simulation.terminal_benefit.oracle_values", side_effect=AssertionError("oracle leak")), \
                patch("treatmentrx.simulation.terminal_benefit.increment", side_effect=AssertionError("generator leak")):
            model = fit_learner(self.cohort, LIBRARY[0], Target())
            self.assertEqual(len(model.choose([self.cohort[0].histories[0]], 0)), 1)

    def test_terminal_reward_not_repeated(self):
        from treatmentrx.estimation.terminal_ensemble import augmented_scores, fit_learner, LIBRARY
        cohort = tuple(replace(p, histories=p.histories[:4] + (replace(p.histories[4], biomarker=7.),))
                       for p in generate(2000, 97))
        train, heldout = cohort[:1000], cohort[1000:]
        model = fit_learner(train, LIBRARY[0], Target())
        scores, _ = augmented_scores(train, heldout, (model,), [[1.]], Target())
        self.assertAlmostEqual(float(scores.mean()), 7., delta=.05)

    def test_terminal_contrast_recovery(self):
        from treatmentrx.estimation.terminal_ensemble import fit_learner, LIBRARY
        model = fit_learner(generate(4000, 98), LIBRARY[0], Target())
        values = model.values([History(.2, 1., -.5, 1, 0)], 3)[0]
        self.assertAlmostEqual(float(values[1]-values[0]), .8, delta=.12)

    def test_augmented_value_matches_independent_policy_rollout(self):
        from treatmentrx.estimation.terminal_ensemble import augmented_scores, fit_learner, LIBRARY
        target = Target("nonlinear")
        train, heldout = generate(700, 310, target), generate(6000, 311, target)
        # Deliberately restricted linear tailoring in a nonlinear world: known
        # randomization, not a correctly specified nuisance, identifies value.
        model = fit_learner(train, LIBRARY[0], target)
        scores, _ = augmented_scores(train, heldout, (model,), [[1.]], target)
        reference = rollout({"policy": model}, target, 6000, 312)["policy"]
        se = math.sqrt(float(scores[:, 0].var(ddof=1))/len(heldout) + statistics.variance(reference)/len(reference))
        self.assertLess(abs(float(scores.mean())-statistics.mean(reference)), 5*se)


class TerminalStudyTests(unittest.TestCase):
    def test_failed_dataset_denominator(self):
        from treatmentrx.feedback.terminal_study import summarize, digest
        config = dict(phase="fixture", replicates_by_world={"shared": 2})
        row = dict(world="shared", replicate=0, status="failed", config_sha256=digest(config),
                   elapsed_seconds=0, error="injected failure")
        result = summarize([row], config)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["expected"], 2)
        self.assertFalse(result["all_complete"])
        self.assertFalse(result["numerical_pass"])

    def test_foreign_or_duplicate_worker_rejected(self):
        from treatmentrx.feedback.terminal_study import summarize, digest
        config = dict(phase="fixture", replicates_by_world={"shared": 2})
        row = dict(world="shared", replicate=0, status="failed", config_sha256=digest(config),
                   elapsed_seconds=0, error="injected failure")
        with self.assertRaises(ValueError):
            summarize([row, row], config)
        with self.assertRaises(ValueError):
            summarize([dict(row, config_sha256="wrong")], config)

    def test_confirmation_explicit_approval_required(self):
        from treatmentrx.feedback.terminal_study import run
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            run(directory, dict(phase="confirmation"))

    def test_confirmation_cannot_be_sized_from_fixture(self):
        from treatmentrx.feedback.terminal_study import confirmation_plan
        with self.assertRaises(ValueError):
            confirmation_plan(dict(config=dict(phase="fixture"), numerical_pass=True))

    def test_no_generator_calls_in_estimation(self):
        import ast
        source = Path(__file__).resolve().parents[1] / "src/treatmentrx/estimation/terminal_ensemble.py"
        tree = ast.parse(source.read_text())
        forbidden = {"generate", "increment", "oracle_values", "optimal_intercept", "rollout", "state_probability"}
        imported = {name.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for name in node.names}
        self.assertFalse(imported & forbidden)
