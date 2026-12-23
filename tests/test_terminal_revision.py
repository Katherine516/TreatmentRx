"""Quantity, leakage, frozen-baseline and numerical checks for the revision."""
from __future__ import annotations

from dataclasses import replace
import ast
import importlib.util
from itertools import product
from pathlib import Path
import statistics
import subprocess
import sys
import unittest
from unittest.mock import patch

from treatmentrx.simulation import terminal_benefit as old
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))


class RevisionWorldTests(unittest.TestCase):
    def test_namespaces_do_not_overlap(self):
        seeds = {sim.seed(p, w, n, r, role) for p in ("fixture", "development", "sensitivity", "independent")
                 for w in sim.WORLDS for n in (500, 1000, 2000) for r in range(2)
                 for role in ("train", "fit", "backward", "headroom", "evaluation", "profiles")}
        self.assertEqual(len(seeds), 4*8*3*2*6)
        self.assertFalse(seeds & {old.stream_seed(p, w, r, role) for p in old.STREAMS for w in old.WORLDS
                                 for r in range(2) for role in ("train", "evaluation", "folds", "search", "forest")})

    def test_invalid_namespaces(self):
        for args in (("confirmation", "shared", 1000, 0, "train"),
                     ("fixture", "shared", 1000, -1, "train"),
                     ("fixture", "shared", 1000, 0, "oracle_fit")):
            with self.assertRaises(ValueError):
                sim.seed(*args)

    def test_original_worlds_identical(self):
        for w in old.WORLDS:
            target = sim.target_for(w)
            self.assertEqual(sim.generate(20, 19, target), old.generate(20, 19, target))
            self.assertAlmostEqual(sim.exact_value(target), old.exact_optimal_value(target), places=12)

    def test_stress_world_contracts(self):
        for w in sim.WORLDS[-2:]:
            t = sim.target_for(w)
            rows = sim.generate(30, 42, t)
            old.validate_cohort(rows, t)
            self.assertEqual(t.contract()["estimand"], "E[B24^pi]")
            self.assertFalse(t.contract()["clinical_release"])

    def test_stress_reference_against_independent_enumeration(self):
        def exhaustive(w, h, t):
            if t == 4:
                return 0.
            x, y, z = h.x, h.y, h.state
            if w == "stage_specialists":
                effect = .8*x+.3*z if t < 2 else 1.2*x*y+.6*(x*x-.625)-.2*z
            else:
                effect = -.9*y+.2*z if x < 0 else .9*y*z+.4*(abs(x)>.5)-.2
            returns = []
            for a in (0, 1):
                p = .5+.12*z+.08*x+.10*a
                returns.append(.12*x+.08*y+.15*z+a*effect +
                               p*exhaustive(w, replace(h, state=1, previous=a), t+1) +
                               (1-p)*exhaustive(w, replace(h, state=-1, previous=a), t+1))
            return max(returns)
        for w in sim.WORLDS[-2:]:
            for x, z in product(old.BASELINE, (-1, 1)):
                h = old.History(0., x, -.5, z, 0)
                self.assertAlmostEqual(sim.intercept(sim.target_for(w), 0, x, -.5, z, 0), exhaustive(w, h, 0), places=12)

    def test_estimation_has_no_generator_import(self):
        path = Path(__file__).resolve().parents[1]/"src/treatmentrx/estimation/terminal_revision.py"
        tree = ast.parse(path.read_text())
        forbidden = {"generate", "transition", "increment", "oracle_values", "rollout", "values", "intercept", "particle_tree"}
        names = {n.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for n in node.names}
        self.assertFalse(names & forbidden)

    def test_revision_import_is_lazy(self):
        subprocess.run([sys.executable, "-c", "import sys; import treatmentrx.estimation.terminal_revision; assert 'numpy' not in sys.modules; assert 'sklearn' not in sys.modules"], check=True)


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class RevisionLearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.estimation.terminal_revision import fit_global, fit_backward
        cls.target = old.Target()
        cls.cohort = old.generate(240, 834, cls.target)
        cls.fit = fit_global(cls.cohort, cls.target, 230, folds=2, repeats=2, random_draws=2)
        cls.backward, cls.backward_audit = fit_backward(cls.cohort, cls.target, 231, random_draws=2)
        cls.contrast, _ = fit_backward(cls.cohort, cls.target, 231, "contrast", random_draws=2)

    def test_exact_dedup_and_legacy_map(self):
        from treatmentrx.estimation.terminal_revision import vote_library, choices
        from treatmentrx.estimation.terminal_ensemble import weight_library, vote
        cube = list(product((0, 1), repeat=7))
        w, ties, mapping = vote_library(7, 8)
        signatures = choices(cube, w, ties)
        self.assertEqual(len({tuple(x) for x in signatures.T}), len(w))
        self.assertTrue((signatures[:, mapping] == vote(cube, weight_library(7, 8), 2)).all())
        self.assertLess(len(w), 206)

    def test_both_tie_directions(self):
        from treatmentrx.estimation.terminal_revision import choices
        self.assertEqual(choices([[1, 0], [0, 1]], [[.5, .5]]*2, [0, 1]).tolist(), [[0, 1], [0, 1]])

    def test_vertices_unchanged(self):
        from treatmentrx.estimation.terminal_revision import vote_library
        w, _, mapping = vote_library(7, 22)
        self.assertEqual(list(mapping[:7]), list(range(7)))
        self.assertEqual(w[:7].sum(axis=0).tolist(), [1.]*7)

    def test_legacy_comparator_matches_original_algorithm(self):
        from treatmentrx.estimation.terminal_ensemble import fit_ensemble
        result = fit_ensemble(self.cohort, self.target, 230, 231, 230, folds=2, random_draws=2)
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        scores = np.asarray(self.fit.audit["patient_scores"])[0].mean(axis=0)
        self.assertTrue(np.allclose(scores[list(self.fit.legacy_map)], result.audit["oof_values"], atol=1e-10, rtol=0))
        for t in range(4):
            hs = [p.histories[t] for p in self.cohort]
            self.assertEqual(self.fit.policies["legacy_vote"].choose(hs, t).tolist(), result.policy.choose(hs, t).tolist())

    def test_global_fold_patient_provenance(self):
        for repeat in (0, 1):
            seen = []
            for row in self.fit.audit["folds"]:
                if row["repeat"] != repeat:
                    continue
                self.assertFalse(set(row["training_ids"]) & set(row["validation_ids"]))
                seen.extend(row["validation_ids"])
            self.assertEqual(sorted(seen), sorted(p.patient_id for p in self.cohort))

    def test_backward_stage_validation_not_used_in_continuation(self):
        all_validation = []
        for row in self.backward_audit["stages"]:
            forbidden = set(row["outcome_fit_ids"] + row["continuation_tuning_ids"] + row["anchor_ids"])
            self.assertFalse(forbidden & set(row["validation_ids"]))
            all_validation += row["validation_ids"]
        self.assertEqual(len(set(all_validation)), 4*24)
        self.assertFalse(self.backward_audit["refit_on_validation"])

    def test_all_policies_return_single_feasible_action(self):
        policies = list(self.fit.policies.values()) + [self.backward, self.contrast]
        for policy in policies:
            for t in range(4):
                a = policy.choose([p.histories[t] for p in self.cohort[:10]], t)
                self.assertEqual(len(a), 10)
                self.assertTrue(all(v in (0, 1) for v in a))

    def test_scores_and_proposals_are_saved(self):
        a = self.fit.audit
        self.assertEqual(len(a["patient_scores"]), 2)
        self.assertEqual(len(a["patient_scores"][0]), 240)
        self.assertEqual(len(a["proposals"][0][0]), 4)
        self.assertFalse(a["selection"]["inference_valid"])

    def test_regularizer_preserves_identical_anchor(self):
        from treatmentrx.estimation.terminal_revision import stable_winner
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        idx, _ = stable_winner(np.ones((50, 4)), 2)
        self.assertEqual(idx, 2)
        scores = np.column_stack((np.zeros(50), np.ones(50)))
        self.assertEqual(stable_winner(scores, 0)[0], 1)

    def test_common_continuation_does_not_maximize_base_future(self):
        from treatmentrx.estimation.terminal_revision import fit_common
        from treatmentrx.estimation.terminal_ensemble import LIBRARY, backend
        np = backend()
        targets = [np.full(len(self.cohort), 3.) for _ in range(4)]
        model = fit_common(self.cohort, self.target, 0, targets, LIBRARY[0], 23)
        q = model.values([old.History(0, .5, .5, 1, 0)], 0)[0]
        self.assertLess(abs(float(q[1]-q[0])), .15)

    def test_particle_tree_matches_v1_rollout(self):
        from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
        tree = particle_tree(self.target, 100, 84)
        expected = old.rollout(self.fit.policies, self.target, 100, 84)
        for name, p in self.fit.policies.items():
            self.assertEqual(tree_outcomes(tree, p).tolist(), expected[name])

    def test_batched_bank_matches_individual_rollout(self):
        from treatmentrx.feedback.terminal_revision import particle_tree, bank_outcomes, tree_outcomes
        tree = particle_tree(self.target, 50, 85)
        outcomes = bank_outcomes(tree, self.fit)
        for i in range(len(self.fit.bank)):
            self.assertEqual(outcomes[:, i].tolist(), tree_outcomes(tree, self.fit.bank[i]).tolist())

    def test_constant_terminal_outcome_not_counted_four_times(self):
        from treatmentrx.estimation.terminal_revision import bank_scores
        from treatmentrx.estimation.terminal_ensemble import fit_learner, LIBRARY
        rows = tuple(replace(p, histories=p.histories[:4]+(replace(p.histories[4], biomarker=7.),)) for p in old.generate(1600, 82))
        train, heldout = rows[:800], rows[800:]
        model = fit_learner(train, LIBRARY[0], self.target)
        scores, _, _, _ = bank_scores(train, heldout, (model,), [[1.]], [0], self.target)
        self.assertAlmostEqual(float(scores.mean()), 7., delta=.06)

    def test_no_oracle_access_during_fitting(self):
        from treatmentrx.estimation.terminal_revision import fit_backward
        with patch.object(sim, "values", side_effect=AssertionError("truth leak")), \
                patch.object(old, "increment", side_effect=AssertionError("truth leak")):
            policy, _ = fit_backward(self.cohort, self.target, 232, random_draws=0)
            self.assertIn(policy.choose([self.cohort[0].histories[0]], 0)[0], (0, 1))

    def test_holdout_overlap_rejected(self):
        from treatmentrx.estimation.terminal_revision import bank_scores
        with self.assertRaises(ValueError):
            bank_scores(self.cohort, self.cohort, self.fit.models, [self.fit.bank[0].weights], [0], self.target)


class RevisionStudyTests(unittest.TestCase):
    def test_independent_requires_frozen_approval(self):
        from treatmentrx.feedback.terminal_revision import run
        import tempfile
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            run(directory, dict(phase="independent"))

    def test_failed_records_remain_in_denominator(self):
        from treatmentrx.feedback.terminal_revision import summarize, digest
        cfg = dict(worlds=["shared"], sizes=[1000], replicates=2)
        row = dict(world="shared", n=1000, replicate=0, status="failed", error="injected", config_sha256=digest(cfg))
        result = summarize([row], cfg)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["expected"], 2)
        self.assertFalse(result["numerical_pass"])

    def test_duplicate_or_foreign_records_rejected(self):
        from treatmentrx.feedback.terminal_revision import summarize, digest
        cfg = dict(worlds=["shared"], sizes=[1000], replicates=2)
        row = dict(world="shared", n=1000, replicate=0, status="failed", error="injected", config_sha256=digest(cfg))
        with self.assertRaises(ValueError):
            summarize([row, row], cfg)
        with self.assertRaises(ValueError):
            summarize([dict(row, n=500)], cfg)

    def test_power_plan_rejects_incomplete_results(self):
        from treatmentrx.feedback.terminal_revision import power_requirements
        with self.assertRaises(ValueError):
            power_requirements(dict(complete=False))

    def test_single_replication_cannot_supply_power_sd(self):
        from treatmentrx.feedback.terminal_revision import power_requirements
        summary = dict(complete=True, numerical_pass=True, config=dict(worlds=["shared"]),
                       groups={"shared/N1000": dict(differences=dict(regularized_vote=dict(sd=None)))})
        self.assertIsNone(power_requirements(summary)["required"]["shared/N1000"])
