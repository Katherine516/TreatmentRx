"""Contracts, leakage boundaries and numerical checks for the headroom screen.

The required tests are listed in `docs/TERMINAL_HEADROOM_PROTOCOL_20261021.md`.
They assert on decisions and values: a combination of one learner is that learner,
rescaling never moves a stacked decision, the vectorized evaluator agrees with a
direct one, and nothing on the learning side can reach simulator truth.
"""
from __future__ import annotations

import ast
from contextlib import redirect_stderr
import hashlib
import importlib.util
import io
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from treatmentrx.simulation import terminal_benefit as old
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))
SRC = Path(__file__).resolve().parents[1] / "src" / "treatmentrx"
# SHA-256 of the frozen terminal modules at the protocol commit (cb32796).
FROZEN = {
    "estimation/terminal_ensemble.py": "06f60639a7dbb812464171f933ad3899d03b8247d1bc67ca9a424aa5cb065e7f",
    "estimation/terminal_revision.py": "67e9c776f465eda51ac698e5d60e2ef07e17336c0ec39a262e95e698d719398d",
    "feedback/terminal_revision.py": "6625327fa9ed68cf7630a79ffb7a6d8a8d0a3ec71c0fb884314c5658d3506026",
    "feedback/terminal_study.py": "3d409fd05ae62acaf3de1e85c9e43e6f532e32b6d605b935c3e595b738b62d6f",
    "simulation/terminal_benefit.py": "be5514061def3840099eeb84a81a478a11f6293a5a1300e5c728743aa41b9207",
    "simulation/terminal_revision.py": "38b912a6aae9915cd678cba21e5e963191e8be9befde01875bb60108274d3148",
}
SMALL = dict(worlds=list(sim.WORLDS), replicates=1, n=300, selection_n=40, assessment_n=40,
             draws=4, passes=1, margin=.01, broad_worlds=3)


class BoundaryTests(unittest.TestCase):
    def test_frozen_terminal_modules_are_unchanged(self):
        for path, expected in FROZEN.items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((SRC / path).read_bytes()).hexdigest(), expected)

    def test_learning_side_cannot_reach_simulator_truth(self):
        tree = ast.parse((SRC / "estimation" / "terminal_headroom.py").read_text())
        imports = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        modules = {node.module for node in imports}
        names = {alias.name for node in imports for alias in node.names}
        self.assertFalse({m for m in modules if m.startswith(("treatmentrx.feedback", "treatmentrx.simulation.terminal_revision"))})
        forbidden = {"generate", "transition", "increment", "oracle_values", "rollout", "values", "intercept",
                     "particle_tree", "tree_outcomes", "exact_value", "exact_optimal_value", "Oracle", "seed"}
        self.assertFalse(names & forbidden)

    def test_selection_and_assessment_streams_live_only_in_feedback(self):
        from treatmentrx.feedback import terminal_headroom as study
        self.assertIn("selection", study.ROLES)
        self.assertIn("assessment", study.ROLES)
        source = (SRC / "estimation" / "terminal_headroom.py").read_text()
        self.assertNotIn("terminal-headroom-v1", source)

    def test_imports_are_lazy(self):
        code = ("import sys; import treatmentrx.estimation.terminal_headroom; import treatmentrx.feedback.terminal_headroom; "
                "assert 'numpy' not in sys.modules; assert 'sklearn' not in sys.modules")
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)

    def test_namespaces_are_disjoint_from_earlier_studies(self):
        from treatmentrx.feedback import terminal_headroom as study
        seeds = {study.seed(p, w, r, role) for p in study.PHASES for w in sim.WORLDS for r in range(3)
                 for role in study.ROLES}
        self.assertEqual(len(seeds), len(study.PHASES)*len(sim.WORLDS)*3*len(study.ROLES))
        earlier = {sim.seed(p, w, 1000, r, role) for p in ("fixture", "development", "sensitivity", "independent")
                   for w in sim.WORLDS for r in range(3)
                   for role in ("train", "fit", "backward", "headroom", "evaluation", "profiles")}
        earlier |= {old.stream_seed(p, w, r, role) for p in old.STREAMS for w in old.WORLDS for r in range(3)
                    for role in ("train", "evaluation", "folds", "search", "forest")}
        self.assertFalse(seeds & earlier)

    def test_invalid_namespaces(self):
        from treatmentrx.feedback import terminal_headroom as study
        for args in (("development", "shared", 0, "train"), ("fixture", "elsewhere", 0, "train"),
                     ("fixture", "shared", -1, "train"), ("fixture", "shared", 0, "oracle")):
            with self.assertRaises(ValueError):
                study.seed(*args)

    def test_bank_size_formula(self):
        from treatmentrx.estimation import terminal_headroom as lib
        self.assertEqual(lib.bank_size(11), 854)
        self.assertEqual(lib.bank_size(7), 618)

    def test_screen_configuration_is_fixed(self):
        from treatmentrx.feedback import terminal_headroom as study
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            study.main(["--output-dir", "unused", "--replicates", "3"])
        self.assertEqual(study.SCREEN["replicates"], 20)
        self.assertEqual((study.SCREEN["n"], study.SCREEN["selection_n"], study.SCREEN["assessment_n"]), (1000, 8000, 8000))

    def test_go_rule(self):
        from treatmentrx.feedback.terminal_headroom import go
        self.assertTrue(go(dict(n=20, mean=.02, mcse=.004), .01))
        self.assertFalse(go(dict(n=20, mean=.02, mcse=.011), .01))
        self.assertFalse(go(dict(n=20, mean=.009, mcse=.001), .01))
        self.assertFalse(go(dict(n=1, mean=.05, mcse=None), .01))

    def test_predictions_wait_for_every_world(self):
        from treatmentrx.feedback.terminal_headroom import predictions
        self.assertTrue(all(v is None for v in predictions({}, .01).values()))


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class CombinationTests(unittest.TestCase):
    def test_bank_lists_vertices_first_and_is_seeded(self):
        from treatmentrx.estimation import terminal_headroom as lib
        np = lib.backend()
        bank = lib.weight_bank(11, 5)
        self.assertEqual(bank.shape, (854, 11))
        self.assertTrue((bank[:11] == np.eye(11)).all())
        self.assertTrue(np.allclose(bank.sum(axis=1), 1) and (bank >= 0).all())
        self.assertTrue((bank == lib.weight_bank(11, 5)).all())
        self.assertFalse((bank[-512:] == lib.weight_bank(11, 6)[-512:]).all())
        self.assertTrue((bank[:-512] == lib.weight_bank(11, 6)[:-512]).all())

    def test_rescaling_never_changes_stacked_actions(self):
        from treatmentrx.estimation import terminal_headroom as lib
        rng = random.Random(3)
        contrasts = [[rng.gauss(0, 1) for _ in range(5)] for _ in range(400)]
        weights = lib.weight_bank(5, 9, draws=40)
        base = lib.stacked_actions(contrasts, weights)
        for scale in (1e-3, 3.7, 250.):
            self.assertTrue((lib.stacked_actions(contrasts, weights*scale) == base).all())

    def test_exact_ties_choose_the_reference_action(self):
        from treatmentrx.estimation import terminal_headroom as lib
        self.assertEqual(lib.stacked_actions([[1., -1.]], [[.5, .5]]).tolist(), [[0]])
        self.assertEqual(lib.voted_actions([[1, 0]], [[.5, .5]]).tolist(), [[0]])
        self.assertEqual(lib.voted_actions([[1, 0]], [[.6, .4]]).tolist(), [[1]])

    def test_invalid_weights_are_rejected(self):
        from treatmentrx.estimation import terminal_headroom as lib
        for bad in ([[-.1, 1.1]], [[0., 0.]], [[1., 0., 0.]], [[float("nan"), 1.]]):
            with self.assertRaises(ValueError):
                lib.stacked_actions([[1., 2.]], bad)
        with self.assertRaises(ValueError):
            lib.voted_actions([[2, 0]], [[.5, .5]])

    def test_aipw_contrast_is_unbiased_with_a_wrong_outcome_model(self):
        """With the known propensity, the pseudo-outcome's stratum means are the
        true contrast even when the outcome model is deliberately wrong."""
        from treatmentrx.estimation import terminal_headroom as lib
        np = lib.backend()
        rng = np.random.default_rng(11)
        n = 200000
        x = rng.choice([-1., 1.], n)
        a = rng.integers(0, 2, n)
        y = 1.5 + .4*x + a*(.3 + .5*x) + rng.normal(0, 1, n)
        phi = lib.aipw_contrast(np.full(n, -2.), np.full(n, 3.), a, y)
        for level, truth in ((-1., -.2), (1., .8)):
            stratum = phi[x == level]
            self.assertLess(abs(stratum.mean() - truth), 4*stratum.std()/np.sqrt(len(stratum)))


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class LearnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.estimation import terminal_headroom as lib
        cls.lib = lib
        cls.target = old.Target("shared")
        cls.cohort = old.generate(400, 91, cls.target)
        cls.models, cls.failures = lib.fit_library(cls.cohort, cls.target, 17)

    def test_every_learner_fits_in_protocol_order(self):
        self.assertEqual(self.failures, {})
        self.assertEqual(tuple(self.models), self.lib.NAMES)

    def test_a_combination_of_one_learner_is_that_learner(self):
        for name, model in self.models.items():
            for rule in ("stack", "vote"):
                policy = self.lib.CombinedPolicy((model,), ([1.],)*4, rule)
                for t in range(4):
                    hs = [p.histories[t] for p in self.cohort]
                    with self.subTest(learner=name, rule=rule, stage=t):
                        self.assertEqual(list(policy.choose(hs, t)), list(model.choose(hs, t)))

    def test_vertex_weights_in_the_full_library_select_one_learner(self):
        np = self.lib.backend()
        models = tuple(self.models.values())
        hs = [p.histories[2] for p in self.cohort]
        for i, model in enumerate(models):
            vertex = tuple(np.eye(len(models))[i] for _ in range(4))
            for rule in ("stack", "vote"):
                self.assertEqual(list(self.lib.CombinedPolicy(models, vertex, rule).choose(hs, 2)),
                                 list(model.choose(hs, 2)))

    def test_dr_forest_recovers_a_known_final_stage_contrast(self):
        """Stage 3 is the last decision, so its true contrast is the increment
        difference alone: a one-stage problem with known propensity 0.5."""
        cohort = old.generate(3000, 92, self.target)
        model = self.lib.fit_dr(cohort, self.target, 5)
        hs = [p.histories[3] for p in cohort]
        truth = [old.increment(self.target, h, 3, 1) - old.increment(self.target, h, 3, 0) for h in hs]
        chosen = model.choose(hs, 3)
        clear = [(c, t) for c, t in zip(chosen, truth) if abs(t) >= .3]
        agreement = sum(int(c) == int(t > 0) for c, t in clear)/len(clear)
        self.assertGreater(len(clear), 1000)
        self.assertGreaterEqual(agreement, .9)

    def test_boost_and_dr_values_agree_with_their_choices(self):
        hs = [p.histories[1] for p in self.cohort]
        for name in ("q_boost", "dr_forest"):
            values = self.models[name].values(hs, 1)
            self.assertEqual(values.shape, (len(hs), 2))
            self.assertEqual(list(values.argmax(axis=1)), list(self.models[name].choose(hs, 1)))


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.estimation import terminal_headroom as lib
        from treatmentrx.feedback import terminal_headroom as study
        from treatmentrx.feedback.terminal_revision import particle_tree
        cls.lib, cls.study = lib, study
        cls.target = sim.target_for("stage_specialists")
        cohort = sim.generate(400, 93, cls.target)
        cls.models, _ = lib.fit_library(cohort, cls.target, 23)
        cls.names = list(cls.models)
        cls.tree = particle_tree(cls.target, 60, 94)
        cls.data = study.tree_data(cls.tree, cls.models, cls.names)

    def test_particle_tree_equals_rollout_for_a_fixed_policy(self):
        from treatmentrx.estimation.terminal_ensemble import FixedPolicy
        from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
        target = old.Target("delayed")
        for action in (0, 1):
            policy = FixedPolicy(action, target)
            direct = old.rollout({"p": policy}, target, 50, 11)["p"]
            self.assertEqual(tree_outcomes(particle_tree(target, 50, 11), policy).tolist(), direct)

    def test_vectorized_evaluation_equals_direct_evaluation(self):
        from treatmentrx.feedback.terminal_revision import tree_outcomes
        np = self.lib.backend()
        k = len(self.names)
        columns = list(range(k))
        rng = random.Random(5)
        stage_weights = [np.asarray([[rng.random() for _ in range(k)]]) for _ in range(4)]
        for rule in ("stack", "vote"):
            for weights in ([stage_weights[0]]*4, stage_weights):
                policy = self.lib.CombinedPolicy(tuple(self.models.values()), tuple(w[0] for w in weights), rule)
                direct = tree_outcomes(self.tree, policy)
                vectorized = self.study.outcomes(self.data, weights, rule, columns)[:, 0]
                self.assertTrue(np.array_equal(direct, vectorized))
        for i, name in enumerate(self.names):
            vertex = np.eye(k)[i:i + 1]
            self.assertTrue(np.array_equal(tree_outcomes(self.tree, self.models[name]),
                                           self.study.outcomes(self.data, [vertex]*4, "stack", columns)[:, 0]))

    def test_candidates_are_evaluated_independently_in_chunks(self):
        np = self.lib.backend()
        bank = self.lib.weight_bank(len(self.names), 8, draws=150)
        columns = list(range(len(self.names)))
        together = self.study.outcomes(self.data, [bank]*4, "stack", columns)
        for c in (0, 63, 64, 200, len(bank) - 1):
            alone = self.study.outcomes(self.data, [bank[c:c + 1]]*4, "stack", columns)[:, 0]
            self.assertTrue(np.array_equal(together[:, c], alone))


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class StudyTests(unittest.TestCase):
    def test_one_small_dataset_completes_with_passing_checks(self):
        from treatmentrx.feedback import terminal_headroom as study
        record = study.run_dataset("fixture", "stage_specialists", 0, SMALL)
        self.assertEqual(record["status"], "completed")
        self.assertEqual(set(record["families"]), set(study.FAMILIES))
        self.assertTrue(all(record["numerical"]["direct_equals_vectorized"].values()))
        self.assertEqual(record["learner_failures"], {})
        for family in record["families"].values():
            for stage in family["weights"]:
                self.assertAlmostEqual(sum(stage.values()), 1.)
        self.assertFalse(record["deployable"])

    def test_failures_stay_in_the_denominator(self):
        from treatmentrx.feedback import terminal_headroom as study
        from treatmentrx.feedback.terminal_study import digest
        config = dict(SMALL, worlds=["shared"])
        row = dict(world="shared", replicate=0, phase="fixture", status="failed", error="injected",
                   config_sha256=digest(config))
        summary = study.summarize([row], config)
        self.assertEqual((summary["attempted"], summary["failed"], summary["complete"]), (1, 1, False))
        self.assertEqual(summary["verdicts"]["stack_11"]["verdict"], "no_go")
        with self.assertRaises(ValueError):
            study.summarize([dict(row, config_sha256="foreign")], config)

    def test_completed_output_is_never_overwritten(self):
        from treatmentrx.feedback import terminal_headroom as study
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileExistsError):
                study.run(directory, "fixture", SMALL)


if __name__ == "__main__":
    unittest.main()
