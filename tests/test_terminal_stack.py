"""Contracts, leakage boundaries, sizing and the gate for the learned-weight study.

The required tests are listed in `docs/TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md`.
They assert on decisions and values: a one-learner stack is that learner, a
perfect learner is what cross-validation picks, the sizing table is reproduced
from its pinned inputs, and the gate needs every prespecified hypothesis.
"""
from __future__ import annotations

import ast
from contextlib import redirect_stderr
import hashlib
import importlib.util
import io
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

from treatmentrx.simulation import terminal_benefit as old
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "treatmentrx"
INPUTS_PRESENT = all((ROOT / p).exists() for p in (
    "artifacts/terminal-headroom-v1/summary.json",
    "artifacts/terminal_revision_20261017/study/independent/summary.json",
    "artifacts/terminal_confirmation_20261017/summary.json"))
# SHA-256 of the frozen terminal and headroom modules at the protocol commit (a413dd5).
FROZEN = {
    "estimation/terminal_ensemble.py": "06f60639a7dbb812464171f933ad3899d03b8247d1bc67ca9a424aa5cb065e7f",
    "estimation/terminal_revision.py": "67e9c776f465eda51ac698e5d60e2ef07e17336c0ec39a262e95e698d719398d",
    "feedback/terminal_revision.py": "6625327fa9ed68cf7630a79ffb7a6d8a8d0a3ec71c0fb884314c5658d3506026",
    "feedback/terminal_study.py": "3d409fd05ae62acaf3de1e85c9e43e6f532e32b6d605b935c3e595b738b62d6f",
    "simulation/terminal_benefit.py": "be5514061def3840099eeb84a81a478a11f6293a5a1300e5c728743aa41b9207",
    "simulation/terminal_revision.py": "38b912a6aae9915cd678cba21e5e963191e8be9befde01875bb60108274d3148",
    "estimation/terminal_headroom.py": "ed414c4247fa58e3df6fddb115bbf4426eacccda17a7a14843d6d0ee9cc5ef54",
    "feedback/terminal_headroom.py": "644be9e619e5b268fce6efc7e4696786e53994ef93d1741798fc4abdb6d20b1f",
}
SMALL = dict(worlds=list(sim.WORLDS), replicates=1, n=300, selection_n=40, assessment_n=40, draws=4,
             repeats=1, folds=2, margin=.01, alpha=.05, max_failure_rate=.01, loss_margins=[.02, .05])


class TruthLearner:
    """Test-only stand-in for a perfect learner: values from the exact recursion.

    `sign=-1` swaps the two actions, giving the worst possible learner.
    """

    def __init__(self, target, ids, sign=1):
        self.target, self.training_ids, self.sign = target, ids, sign

    def values(self, histories, stage):
        from treatmentrx.estimation.terminal_ensemble import backend
        v = backend().asarray([sim.values(self.target, h, stage) for h in histories])
        return v if self.sign > 0 else v[:, ::-1]

    def choose(self, histories, stage):
        return self.values(histories, stage).argmax(axis=1)


def truth_library(train, target, seed):
    ids = frozenset(p.patient_id for p in train)
    return {"truth": TruthLearner(target, ids), "reverse": TruthLearner(target, ids, -1)}, {}


def synthetic_records(config, gains, failures=()):
    """Completed records where Stack-11 beats the best learner by `gains[world]`."""
    from treatmentrx.feedback.terminal_study import digest
    rng = random.Random(4)
    records = []
    for world in config["worlds"]:
        for r in range(config["replicates"]):
            if (world, r) in failures:
                records.append(dict(world=world, replicate=r, phase="fixture", status="failed", error="injected",
                                    config_sha256=digest(config)))
                continue
            base = 1 + rng.gauss(0, .01)
            stack_value = base + gains[world] + rng.gauss(0, .002)
            policies = {name: base for name in ("stack_11_one_se", "single", "equal_stack", "vote_11", "vote_7")}
            policies["stack_11"] = stack_value
            records.append(dict(
                world=world, replicate=r, phase="fixture", status="completed", config_sha256=digest(config),
                learner_values={"a": base, "b": base - .05}, policy_values=policies,
                reference=dict(simulator_stack_11=stack_value + .001, simulator_best_single=base),
                exact_optimal_value=base + .1, learner_failures={}, numerical=dict(passed=True), elapsed_seconds=1.,
                selected=dict(stack_11=dict(cv_score=stack_value + .01, assessment_value=stack_value, is_vertex=False,
                                            concentration=dict(active=2, entropy=.6), weights=dict(a=.6, b=.4)))))
    return records


class BoundaryTests(unittest.TestCase):
    def test_frozen_modules_are_unchanged(self):
        for path, expected in FROZEN.items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((SRC / path).read_bytes()).hexdigest(), expected)

    def test_learning_side_cannot_reach_simulator_truth(self):
        tree = ast.parse((SRC / "estimation" / "terminal_stack.py").read_text())
        imports = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        modules = {node.module for node in imports}
        names = {alias.name for node in imports for alias in node.names}
        self.assertFalse({m for m in modules if m.startswith(("treatmentrx.feedback", "treatmentrx.simulation.terminal_revision"))})
        forbidden = {"generate", "transition", "increment", "oracle_values", "rollout", "values", "intercept",
                     "particle_tree", "tree_outcomes", "exact_value", "exact_optimal_value", "Oracle", "seed"}
        self.assertFalse(names & forbidden)
        self.assertNotIn("terminal-stack-learning-v1", (SRC / "estimation" / "terminal_stack.py").read_text())

    def test_imports_are_lazy(self):
        code = ("import sys; import treatmentrx.estimation.terminal_stack; import treatmentrx.feedback.terminal_stack; "
                "assert 'numpy' not in sys.modules; assert 'sklearn' not in sys.modules")
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)

    def test_namespaces_are_disjoint_from_the_screen_and_earlier_studies(self):
        from treatmentrx.feedback import terminal_headroom as screen
        from treatmentrx.feedback import terminal_stack as study
        seeds = {study.seed(p, w, r, role) for p in study.PHASES for w in sim.WORLDS for r in range(3)
                 for role in study.ROLES}
        self.assertEqual(len(seeds), len(study.PHASES)*len(sim.WORLDS)*3*len(study.ROLES))
        earlier = {screen.seed(p, w, r, role) for p in screen.PHASES for w in sim.WORLDS for r in range(3)
                   for role in screen.ROLES}
        earlier |= {sim.seed(p, w, 1000, r, role) for p in ("fixture", "development", "sensitivity", "independent")
                    for w in sim.WORLDS for r in range(3)
                    for role in ("train", "fit", "backward", "headroom", "evaluation", "profiles")}
        earlier |= {old.stream_seed(p, w, r, role) for p in old.STREAMS for w in old.WORLDS for r in range(3)
                    for role in ("train", "evaluation", "folds", "search", "forest")}
        self.assertFalse(seeds & earlier)

    def test_study_configuration_is_fixed(self):
        from treatmentrx.feedback import terminal_stack as study
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            study.main(["--output-dir", "unused", "--replicates", "3"])
        self.assertEqual((study.STUDY["replicates"], study.STUDY["n"], study.STUDY["repeats"], study.STUDY["folds"]),
                         (210, 1000, 2, 5))
        self.assertEqual(set(study.GO_WORLDS) | set(study.NO_HARM_WORLDS), set(sim.WORLDS))

    def test_t_tail_matches_the_critical_value(self):
        from treatmentrx.estimation.inference import student_t_critical_value
        from treatmentrx.feedback.terminal_stack import t_upper_tail
        for nu in (9, 40, 209):
            critical = student_t_critical_value(.10, nu)
            self.assertAlmostEqual(t_upper_tail(critical, nu), .05, places=6)
            self.assertAlmostEqual(t_upper_tail(-critical, nu), .95, places=6)

    def test_holm_steps_down_and_stops(self):
        from treatmentrx.feedback.terminal_stack import holm
        self.assertEqual(holm(dict(a=.001, b=.02, c=.04), .05), dict(a=True, b=True, c=True))
        self.assertEqual(holm(dict(a=.001, b=.03, c=.04), .05), dict(a=True, b=False, c=False))
        self.assertEqual(holm(dict(a=.2, b=.001), .05), dict(a=False, b=True))

    def test_too_many_failures_block_rejection(self):
        from treatmentrx.feedback.terminal_stack import STUDY, hypothesis
        strong = [.05 + .001*i for i in range(207)]
        blocked = hypothesis(strong, "nonlinear", 210, STUDY)
        self.assertTrue(blocked["failure_rule_triggered"])
        self.assertEqual(blocked["p"], 1.)
        allowed = hypothesis(strong[:208] + [.05, .051], "nonlinear", 210, STUDY)
        self.assertFalse(allowed["failure_rule_triggered"])
        self.assertLess(allowed["p"], 1e-6)
        self.assertEqual(hypothesis([-.002]*30 + [-.001]*30, "shared", 60, STUDY)["kind"], "non_inferiority")

    def test_the_gate_needs_every_hypothesis(self):
        from treatmentrx.feedback.terminal_stack import GO_WORLDS, summarize
        config = dict(SMALL, replicates=12)
        gains = {w: (.03 if w in GO_WORLDS else 0.) for w in sim.WORLDS}
        passing = summarize(synthetic_records(config, gains), config)
        self.assertTrue(passing["gate"]["passed"])
        self.assertEqual(passing["gate"]["rejected"], 8)
        flat = dict(gains, nonlinear=0.)
        self.assertFalse(summarize(synthetic_records(config, flat), config)["gate"]["passed"])
        harmful = dict(gains, shared=-.03)
        self.assertFalse(summarize(synthetic_records(config, harmful), config)["gate"]["passed"])

    def test_failures_stay_in_the_denominator(self):
        from treatmentrx.feedback.terminal_stack import GO_WORLDS, summarize
        config = dict(SMALL, replicates=12)
        gains = {w: (.03 if w in GO_WORLDS else 0.) for w in sim.WORLDS}
        summary = summarize(synthetic_records(config, gains, failures={("complementary", 3)}), config)
        self.assertEqual((summary["attempted"], summary["failed"], summary["complete"]), (96, 1, False))
        self.assertTrue(summary["groups"]["complementary"]["hypothesis"]["failure_rule_triggered"])
        self.assertFalse(summary["gate"]["passed"])
        with self.assertRaises(ValueError):
            summarize([dict(r, config_sha256="foreign") for r in synthetic_records(config, gains)], config)


@unittest.skipUnless(INPUTS_PRESENT, "Pinned sizing inputs are not in this checkout")
class SizingTests(unittest.TestCase):
    def test_plan_sizes_reproduces_the_protocol_table(self):
        from treatmentrx.feedback import terminal_stack as study
        plan = study.check_sizing(ROOT)
        self.assertEqual({w: r["n"] for w, r in plan["rows"].items()}, study.PROTOCOL_SIZES)
        self.assertEqual(plan["required"], 203)
        self.assertLessEqual(plan["required"], study.STUDY["replicates"])
        self.assertAlmostEqual(plan["joint_power"], .9078, places=4)
        self.assertAlmostEqual(plan["z"], 3.7793, places=4)

    def test_a_changed_input_refuses_to_size(self):
        from treatmentrx.feedback import terminal_stack as study
        with tempfile.TemporaryDirectory() as directory:
            for path in study.SIZING_INPUTS:
                target = Path(directory) / path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, target)
            study.check_sizing(directory)
            first = Path(directory) / next(iter(study.SIZING_INPUTS))
            first.write_bytes(first.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                study.check_sizing(directory)


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class LearningTests(unittest.TestCase):
    def test_a_one_learner_stack_is_that_learner(self):
        from treatmentrx.estimation import terminal_stack as stack
        from treatmentrx.estimation.terminal_ensemble import LIBRARY, fit_learner
        target = old.Target("shared")
        cohort = old.generate(240, 71, target)

        def one(train, target, seed):
            return {"q_stage_Y": fit_learner(train, LIBRARY[2], target, seed)}, {}
        fit = stack.fit_stack(cohort, target, 1, 2, 3, fit=one, names=("q_stage_Y",), repeats=1, folds=2, draws=4)
        for name in ("stack_11", "stack_11_one_se", "single", "vote_11", "vote_7", "equal_stack"):
            for t in range(4):
                hs = [p.histories[t] for p in cohort]
                with self.subTest(policy=name, stage=t):
                    self.assertEqual(list(fit.policy(name).choose(hs, t)), list(fit.models["q_stage_Y"].choose(hs, t)))

    def test_cross_validation_picks_a_perfect_learner(self):
        from treatmentrx.estimation import terminal_stack as stack
        from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
        from treatmentrx.estimation.terminal_ensemble import backend
        target = sim.target_for("stage_specialists")
        cohort = sim.generate(300, 72, target)
        fit = stack.fit_stack(cohort, target, 1, 2, 3, fit=truth_library, names=("truth", "reverse"),
                              repeats=1, folds=3, draws=8)
        self.assertNotIn("vote_7", fit.selected)
        self.assertGreater(fit.selected["stack_11"]["weights"][0], fit.selected["stack_11"]["weights"][1])
        tree = particle_tree(target, 200, 73)
        best = tree_outcomes(tree, sim.Oracle(target))
        self.assertTrue(backend().array_equal(tree_outcomes(tree, fit.policy("stack_11")), best))

    def test_held_out_scoring_is_patient_disjoint(self):
        from treatmentrx.estimation import terminal_stack as stack
        from treatmentrx.estimation.terminal_revision import score_actions
        target = sim.target_for("shared")
        cohort = sim.generate(200, 74, target)

        def leaky(train, target, seed):
            everyone = frozenset(p.patient_id for p in cohort)
            return {"truth": TruthLearner(target, everyone)}, {}
        with self.assertRaises(ValueError):
            stack.fit_stack(cohort, target, 1, 2, 3, fit=leaky, names=("truth",), repeats=1, folds=2, draws=2)
        models, _ = truth_library(cohort, target, 0)
        banks = [dict(family="stack_11", rule="stack", columns=[0, 1], weights=[[1., 0.]])]
        actions = stack.candidate_actions(models, ("truth", "reverse"), cohort, banks)
        with self.assertRaises(ValueError):
            score_actions(cohort, cohort[:50], target, actions, [a[:50] for a in actions])

    def test_one_se_keeps_the_single_learner_unless_a_stack_clears_it(self):
        from treatmentrx.estimation import terminal_headroom as lib
        from treatmentrx.estimation import terminal_stack as stack
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        rng = np.random.default_rng(5)
        bank = lib.weight_bank(2, 1, draws=2)
        banks = [dict(family="stack_11", rule="stack", columns=[0, 1], weights=bank)]
        base = rng.normal(0, 1, 400)
        noisy = np.column_stack([base] + [base + .001 + rng.normal(0, 1, 400) for _ in range(len(bank) - 1)])
        chosen, _, detail = stack.select(noisy, banks)
        self.assertTrue(detail["kept_single"])
        self.assertEqual(chosen["stack_11_one_se"], chosen["single"])
        clear = noisy.copy()
        clear[:, 2] = base + .2 + rng.normal(0, .01, 400)
        chosen, _, detail = stack.select(clear, banks)
        self.assertFalse(detail["kept_single"])
        self.assertEqual(chosen["stack_11_one_se"], 2)


@unittest.skipUnless(OPTIONAL and INPUTS_PRESENT, "Optional extras and pinned inputs required")
class StudyTests(unittest.TestCase):
    def test_one_small_dataset_completes_with_passing_checks(self):
        from treatmentrx.estimation import terminal_stack as stack
        from treatmentrx.feedback import terminal_stack as study
        record = study.run_dataset("fixture", "region_specialists", 0, SMALL)
        self.assertEqual(record["status"], "completed")
        self.assertEqual(set(record["policy_values"]), set(stack.POLICIES))
        self.assertTrue(all(record["numerical"]["direct_equals_vectorized"].values()))
        self.assertEqual(record["learner_failures"], {})
        for policy in record["selected"].values():
            self.assertAlmostEqual(sum(policy["weights"].values()), 1.)
        self.assertFalse(record["deployable"])

    def test_completed_output_is_never_overwritten(self):
        from treatmentrx.feedback import terminal_stack as study
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileExistsError):
                study.run(directory, "fixture", SMALL)


if __name__ == "__main__":
    unittest.main()
