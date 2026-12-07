"""Required tests for the loss-fitted Stack-11 study (LS-11).

Listed in `docs/TERMINAL_LOSS_STACK_PROTOCOL_20261116.md`. They
assert on decisions and values: one learner is reproduced, an infinite penalty is
the equal stack, the solver matches enumeration, an oracle contrast column
attracts the weight as N grows, level-one rows never come from a model that saw
the patient, and `fit_stack` is bit-identical with and without the new module.
"""
from __future__ import annotations

import ast
from contextlib import redirect_stderr
import hashlib
import importlib.util
from itertools import combinations
import io
import json
import math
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
    "artifacts/terminal-stack-learning-v1/summary.json", "artifacts/terminal-headroom-v1/summary.json"))
# Modules LS-11 builds on; it may read them and must not change them.
FROZEN = {
    "estimation/terminal_ensemble.py": "06f60639a7dbb812464171f933ad3899d03b8247d1bc67ca9a424aa5cb065e7f",
    "estimation/terminal_revision.py": "67e9c776f465eda51ac698e5d60e2ef07e17336c0ec39a262e95e698d719398d",
    "feedback/terminal_revision.py": "6625327fa9ed68cf7630a79ffb7a6d8a8d0a3ec71c0fb884314c5658d3506026",
    "feedback/terminal_study.py": "3d409fd05ae62acaf3de1e85c9e43e6f532e32b6d605b935c3e595b738b62d6f",
    "simulation/terminal_benefit.py": "be5514061def3840099eeb84a81a478a11f6293a5a1300e5c728743aa41b9207",
    "simulation/terminal_revision.py": "38b912a6aae9915cd678cba21e5e963191e8be9befde01875bb60108274d3148",
    "estimation/terminal_headroom.py": "ed414c4247fa58e3df6fddb115bbf4426eacccda17a7a14843d6d0ee9cc5ef54",
    "feedback/terminal_headroom.py": "644be9e619e5b268fce6efc7e4696786e53994ef93d1741798fc4abdb6d20b1f",
    "estimation/terminal_stack.py": "d1d0b2699fcaea5a05f42a8b560d46eecc3eadabefcbcca09efec9d3766d055f",
    "feedback/terminal_stack.py": "bc70b1d7968b63e0d942ec6a7ddc862002b98538c636c70496e955bd0cd4b7bd",
}
SMALL = dict(worlds=list(sim.WORLDS), replicates={w: 1 for w in sim.WORLDS}, n=300, assessment_n=40, draws=4,
             repeats=1, folds=2, inner_folds=3, passes=2, lambdas=[0., .1, 1., "inf"], margin=.01, alpha=.05,
             max_failure_rate=.01, loss_margins=[.02, .05], reference_flag_mcse=3., reference_fail_mcse=5.,
             reference_flag_rate=.0027, reference_flag_quantile=.999)


class OracleLearner:
    """Test-only learner built from the exact recursion; `kind` degrades it.

    truth: the exact Q; reverse: actions swapped; flat: a constant contrast;
    half: half the true contrast shifted down. Only tests may hold such a thing.
    """

    def __init__(self, target, ids, kind="truth"):
        self.target, self.training_ids, self.kind = target, ids, kind

    def values(self, histories, stage):
        from treatmentrx.estimation.terminal_ensemble import backend
        np = backend()
        v = np.asarray([sim.values(self.target, h, stage) for h in histories])
        if self.kind == "reverse":
            return v[:, ::-1]
        if self.kind == "flat":
            return np.column_stack((v[:, 0], v[:, 0] + .3))
        if self.kind == "half":
            return np.column_stack((v[:, 0], v[:, 0] + .5*(v[:, 1] - v[:, 0]) - .2))
        return v

    def choose(self, histories, stage):
        return self.values(histories, stage).argmax(axis=1)


ORACLE_NAMES = ("truth", "flat", "half", "reverse")


def oracle_library(train, target, seed):
    ids = frozenset(p.patient_id for p in train)
    return {name: OracleLearner(target, ids, name) for name in ORACLE_NAMES}, {}


def synthetic_records(config, stack_gains, loss_gains=None, failures=(), z=0., best_learner=-.03, drop=None):
    """Completed records where each method beats the CV-chosen learner by `gains[world]`.

    Every fixed learner sits `best_learner` from the CV-chosen one; `drop` removes
    one (world, learner) from that world's first record.
    """
    from treatmentrx.estimation import terminal_headroom as lib
    from treatmentrx.estimation import terminal_loss_stack as ls
    from treatmentrx.estimation import terminal_stack as stack
    from treatmentrx.feedback.terminal_study import digest
    loss_gains = stack_gains if loss_gains is None else loss_gains
    rng = random.Random(4)
    records = []
    for world in config["worlds"]:
        for r in range(config["replicates"][world]):
            if (world, r) in failures:
                records.append(dict(world=world, replicate=r, phase="fixture", status="failed", error="injected",
                                    config_sha256=digest(config)))
                continue
            base = 1 + rng.gauss(0, .01)
            policies = {name: base for name in stack.POLICIES + ls.POLICIES}
            policies["stack_11"] = base + stack_gains[world] + rng.gauss(0, .002)
            policies["loss_stack_11"] = base + loss_gains[world] + rng.gauss(0, .002)
            learners = {name: base + best_learner for name in lib.NAMES if r or (world, name) != drop}
            spec = dict(near_single=False, active=2, weights=dict(q_stage_X=.6, q_boost=.4), lambda0=.1)
            records.append(dict(
                world=world, replicate=r, phase="fixture", status="completed", config_sha256=digest(config),
                learner_values=learners, policy_values=policies,
                exact_optimal_value=base + .1, learner_failures={}, elapsed_seconds=1.,
                numerical=dict(reference_z=z, direct_passed=True),
                loss_audit=dict(loss_stack_last_change=0., fallbacks=0),
                selected=dict(stack_11=spec, loss_stack_11=spec, nnls_11=dict(spec, lambda0=0.),
                              loss_single=dict(spec, learner="q_boost"))))
    return records


def go_gains(value):
    from treatmentrx.feedback.terminal_stack import GO_WORLDS
    return {w: (value if w in GO_WORLDS else 0.) for w in sim.WORLDS}


class BoundaryTests(unittest.TestCase):
    def test_frozen_modules_are_unchanged(self):
        for path, expected in FROZEN.items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((SRC / path).read_bytes()).hexdigest(), expected)

    def test_learning_side_cannot_reach_simulator_truth(self):
        source = (SRC / "estimation" / "terminal_loss_stack.py").read_text()
        imports = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)]
        modules = {node.module for node in imports}
        names = {alias.name for node in imports for alias in node.names}
        self.assertFalse({m for m in modules if m.startswith(("treatmentrx.feedback", "treatmentrx.simulation.terminal_revision"))})
        forbidden = {"generate", "transition", "increment", "oracle_values", "rollout", "values", "intercept",
                     "particle_tree", "tree_outcomes", "exact_value", "exact_optimal_value", "Oracle", "seed"}
        self.assertFalse(names & forbidden)
        self.assertNotIn("terminal-loss-stack-v1", source)

    def test_imports_are_lazy(self):
        code = ("import sys; import treatmentrx.estimation.terminal_loss_stack; "
                "import treatmentrx.feedback.terminal_loss_stack; "
                "assert 'numpy' not in sys.modules; assert 'sklearn' not in sys.modules")
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)

    def test_namespaces_are_disjoint_from_every_earlier_study(self):
        from treatmentrx.feedback import terminal_headroom as screen
        from treatmentrx.feedback import terminal_loss_stack as study
        from treatmentrx.feedback import terminal_stack as learned
        seeds = {study.seed(p, w, r, role) for p in study.PHASES for w in sim.WORLDS for r in range(3)
                 for role in study.ROLES}
        self.assertEqual(len(seeds), len(study.PHASES)*len(sim.WORLDS)*3*len(study.ROLES))
        earlier = {learned.seed(p, w, r, role) for p in learned.PHASES for w in sim.WORLDS for r in range(3)
                   for role in learned.ROLES}
        earlier |= {screen.seed(p, w, r, role) for p in screen.PHASES for w in sim.WORLDS for r in range(3)
                    for role in screen.ROLES}
        earlier |= {sim.seed(p, w, 1000, r, role) for p in ("fixture", "development", "sensitivity", "independent")
                    for w in sim.WORLDS for r in range(3)
                    for role in ("train", "fit", "backward", "headroom", "evaluation", "profiles")}
        earlier |= {old.stream_seed(p, w, r, role) for p in old.STREAMS for w in old.WORLDS for r in range(3)
                    for role in ("train", "evaluation", "folds", "search", "forest")}
        self.assertFalse(seeds & earlier)

    def test_the_study_needs_a_matching_manifest_and_an_explicit_launch(self):
        from treatmentrx.feedback import terminal_loss_stack as study
        with tempfile.TemporaryDirectory() as directory:
            out, manifest = Path(directory) / "out", Path(directory) / "manifest.json"
            with self.assertRaises(PermissionError):
                study.run(out, "study", study.STUDY, launch=True, manifest=manifest)
            manifest.write_text(json.dumps(study.identity()))
            with self.assertRaises(PermissionError):
                study.run(out, "study", study.STUDY, manifest=manifest)
            with self.assertRaises(ValueError):
                study.run(out, "study", dict(study.STUDY, margin=.02), launch=True, manifest=manifest)
            study.check_launch(study.STUDY, manifest, launch=True)
            for key in ("source_sha256", "protocol_sha256", "config_sha256"):
                manifest.write_text(json.dumps(dict(study.identity(), **{key: "changed"})))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    study.run(out, "study", study.STUDY, launch=True, manifest=manifest)
            self.assertFalse(out.exists())
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            study.main(["--output-dir", "unused", "--phase", "study", "--replicates", "3"])

    def test_study_configuration_matches_the_protocol(self):
        from treatmentrx.estimation import terminal_loss_stack as ls
        from treatmentrx.feedback import terminal_loss_stack as study
        config = study.STUDY
        self.assertEqual(config["replicates"], study.PROTOCOL_SIZES)
        self.assertEqual(sum(config["replicates"].values()), 1295)
        self.assertEqual((config["alpha"], config["margin"]), (.05, .01))
        self.assertEqual(study.METHODS, ("stack_11", "loss_stack_11"))
        self.assertEqual((config["n"], config["assessment_n"], config["repeats"], config["folds"],
                          config["inner_folds"], config["passes"], config["draws"]), (1000, 8000, 2, 5, 5, 3, 512))
        self.assertEqual(study.lambdas(config), ls.LAMBDAS)
        self.assertEqual(ls.LAMBDAS, (0., .01, .03, .1, .3, 1., 3., 10., math.inf))
        json.dumps(config, allow_nan=False)

    def test_binomial_flag_rule(self):
        from treatmentrx.feedback import terminal_loss_stack as study
        self.assertEqual(study.binomial_quantile(1295, .0027, .999), 10)
        self.assertEqual(study.binomial_quantile(10, .5, .5), 5)
        quiet = [0.]*1285
        self.assertTrue(study.reference_disposition(quiet + [3.5]*10, study.STUDY)["passed"])
        self.assertFalse(study.reference_disposition(quiet[:-1] + [3.5]*11, study.STUDY)["passed"])
        self.assertFalse(study.reference_disposition(quiet + [5.1], study.STUDY)["passed"])
        self.assertFalse(study.reference_disposition([], study.STUDY)["passed"])

    def test_ties_choose_the_larger_penalty(self):
        from treatmentrx.estimation.terminal_loss_stack import choose_lambda
        grid = (0., .1, 1., math.inf)
        self.assertEqual(choose_lambda([2., 1., 1., 3.], grid), 1.)
        self.assertEqual(choose_lambda([1., 1. + 1e-14, 2., 1.], grid), math.inf)
        self.assertEqual(choose_lambda([1., 1. + 1e-9, 2., 3.], grid), 0.)
        with self.assertRaises(ValueError):
            choose_lambda([1., float("nan"), 1., 1.], grid)

    def test_inner_folds_keep_each_patients_rows_together(self):
        from treatmentrx.estimation.terminal_loss_stack import inner_folds
        assignment = inner_folds(103, 7, 5)
        self.assertEqual(assignment, inner_folds(103, 7, 5))
        self.assertEqual(sorted(assignment.count(f) for f in range(5)), [20, 20, 21, 21, 21])
        self.assertNotEqual(assignment, inner_folds(103, 8, 5))

    def test_stratified_test_weights_worlds_equally_and_holds_its_level(self):
        from treatmentrx.estimation.inference import student_t_critical_value
        from treatmentrx.feedback.terminal_loss_stack import stratified_p
        uneven = stratified_p([[1., 3.], [-1., 1., -1., 1., 0., 0.]])
        self.assertAlmostEqual(uneven["mean"], 1.)  # (2 + 0)/2, not pooled over eight rows
        self.assertAlmostEqual(uneven["se"], math.sqrt(2/2 + .8/6)/2)
        one = stratified_p([[0., 2., 4., 6., 8.]])  # a single stratum is the one-sample t-test
        self.assertAlmostEqual(one["df"], 4.)
        self.assertGreater(one["mean"]/one["se"], student_t_critical_value(.10, 4))
        self.assertLess(one["p"], .05)
        self.assertEqual(stratified_p([[1.], [2., 3.]])["p"], 1.)
        rng = random.Random(6)
        rejected = sum(stratified_p([[rng.gauss(0, sd) for _ in range(n)] for n, sd in ((10, 1), (40, 3), (20, .1))])["p"]
                       <= .05 for _ in range(2000))
        self.assertLess(abs(rejected/2000 - .05), .015)

    def test_both_parts_must_pass(self):
        from treatmentrx.feedback import terminal_loss_stack as study
        config = dict(SMALL, replicates={w: 12 for w in sim.WORLDS})
        passing = study.summarize(synthetic_records(config, go_gains(.03)), config)
        self.assertEqual(passing["verdict"], dict(stack_11="passed", loss_stack_11="passed"))
        self.assertEqual((len(passing["gates"]["stack_11"]["part1"]), len(passing["gates"]["stack_11"]["part2"])), (11, 8))
        for world, gain in (("nonlinear", 0.), ("shared", -.03)):
            with self.subTest(world=world):
                gate = study.summarize(synthetic_records(config, dict(go_gains(.03), **{world: gain})), config)
                self.assertTrue(gate["gates"]["stack_11"]["part1_passed"])
                self.assertFalse(gate["gates"]["stack_11"]["part2_passed"])
                self.assertEqual(gate["overall_status"], "failed")
        # Beating the CV-chosen learner is not enough when a fixed algorithm is better on average.
        beaten = study.summarize(synthetic_records(config, go_gains(.03), best_learner=.05), config)
        self.assertTrue(beaten["gates"]["stack_11"]["part2_passed"])
        self.assertFalse(beaten["gates"]["stack_11"]["part1_passed"])
        self.assertEqual(beaten["overall_status"], "failed")

    def test_loss_stack_is_tested_only_after_stack_11_passes(self):
        from treatmentrx.feedback import terminal_loss_stack as study
        config = dict(SMALL, replicates={w: 12 for w in sim.WORLDS})
        good, bad = go_gains(.03), dict(go_gains(.03), nonlinear=-.01)
        first = study.summarize(synthetic_records(config, bad, good), config)
        self.assertTrue(first["gates"]["loss_stack_11"]["passed"])
        self.assertEqual(first["verdict"], dict(stack_11="failed", loss_stack_11="not_tested"))
        second = study.summarize(synthetic_records(config, good, bad), config)
        self.assertEqual(second["verdict"], dict(stack_11="passed", loss_stack_11="failed"))

    def test_failures_missing_learners_and_flags_block_a_pass(self):
        from treatmentrx.feedback import terminal_loss_stack as study
        config = dict(SMALL, replicates={w: 12 for w in sim.WORLDS})
        failed = study.summarize(synthetic_records(config, go_gains(.03), failures={("complementary", 3)}), config)
        self.assertEqual((failed["attempted"], failed["failed"]), (96, 1))
        self.assertFalse(failed["gates"]["stack_11"]["part1_passed"])
        self.assertEqual(failed["verdict"], dict(stack_11="inconclusive", loss_stack_11="not_tested"))
        dropped = study.summarize(synthetic_records(config, go_gains(.03), drop=("shared", "q_boost")), config)
        self.assertFalse(dropped["gates"]["stack_11"]["part1"]["q_boost"]["rejected"])
        self.assertFalse(dropped["gates"]["stack_11"]["passed"])
        flagged = study.summarize(synthetic_records(config, go_gains(.03), z=5.5), config)
        self.assertTrue(flagged["gates"]["stack_11"]["passed"])
        self.assertEqual(flagged["overall_status"], "inconclusive")
        missing = study.summarize(synthetic_records(config, go_gains(.03))[:-1], config)
        self.assertEqual(missing["overall_status"], "inconclusive")
        with self.assertRaises(ValueError):
            study.summarize([dict(r, config_sha256="foreign") for r in synthetic_records(config, go_gains(.03))], config)


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class SolverTests(unittest.TestCase):
    def test_nnls_matches_active_set_enumeration(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        from treatmentrx.estimation.terminal_loss_stack import nnls
        np = backend()
        rng = np.random.default_rng(11)
        for _ in range(200):
            m, k = int(rng.integers(4, 25)), int(rng.integers(1, 6))
            a, y = rng.normal(size=(m, k)), rng.normal(size=m)
            b = nnls(a, y)
            self.assertTrue((b >= 0).all())
            best = None
            for size in range(k + 1):
                for subset in combinations(range(k), size):
                    z = np.zeros(k)
                    if subset:
                        z[list(subset)] = np.linalg.lstsq(a[:, list(subset)], y, rcond=None)[0]
                    if (z >= 0).all():
                        loss = float(((a @ z - y)**2).sum())
                        best = (loss, z) if best is None or loss < best[0] else best
            self.assertAlmostEqual(float(((a @ b - y)**2).sum()), best[0], places=9)
            self.assertLess(float(np.abs(b - best[1]).max()), 1e-8)

    def test_infinite_penalty_is_equal_weights_and_a_large_one_approaches_it(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        from treatmentrx.estimation.terminal_loss_stack import fit_weights
        np = backend()
        rng = np.random.default_rng(12)
        tau = rng.normal(size=(400, 4))
        gamma = tau @ np.asarray([1., 0., .2, 0.]) + rng.normal(0, .1, 400)
        flat = fit_weights(tau, gamma, math.inf)
        self.assertEqual(len(set(flat.tolist())), 1)
        free, heavy = fit_weights(tau, gamma, 0.), fit_weights(tau, gamma, 1e6)
        self.assertGreater(free[0], .9)
        self.assertLess(float(np.ptp(heavy/heavy.sum())), 1e-3)


@unittest.skipUnless(INPUTS_PRESENT, "Pinned sizing inputs are not in this checkout")
class SizingTests(unittest.TestCase):
    def test_plan_sizes_reproduces_the_protocol_table(self):
        from treatmentrx.feedback import terminal_loss_stack as study
        plan = study.check_sizing(ROOT)
        self.assertEqual(plan["sizes"], study.PROTOCOL_SIZES)
        self.assertEqual(plan["total"], 1295)
        self.assertAlmostEqual(plan["joint_power"], .901, places=3)
        self.assertEqual(plan["per_test_power"], .971)
        n90 = {w: r["n_at_90"] for w, r in plan["rows"].items()}
        self.assertEqual(n90, dict(nonlinear=271, complementary=35, stage_specialists=173, region_specialists=54,
                                   shared=37, delayed=100, near_ties=6, stage_varying=50))

    def test_a_changed_input_refuses_to_size(self):
        from treatmentrx.feedback import terminal_loss_stack as study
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
    def _oracle_fit(self, n, seed, world="stage_specialists"):
        from treatmentrx.estimation import terminal_stack as stack
        target = sim.target_for(world)
        cohort = sim.generate(n, seed, target)
        trace = {}
        fit = stack.fit_stack(cohort, target, 1, 2, 3, fit=oracle_library, names=ORACLE_NAMES, repeats=1, folds=2,
                              draws=4, trace=trace)
        return target, cohort, fit, trace

    def test_one_learner_is_reproduced(self):
        from treatmentrx.estimation import terminal_loss_stack as ls
        from treatmentrx.estimation import terminal_stack as stack
        from treatmentrx.estimation.terminal_ensemble import LIBRARY, fit_learner
        target = old.Target("shared")
        cohort = old.generate(240, 71, target)

        def one(train, target, seed):
            return {"q_stage_Y": fit_learner(train, LIBRARY[2], target, seed)}, {}
        trace = {}
        fit = stack.fit_stack(cohort, target, 1, 2, 3, fit=one, names=("q_stage_Y",), repeats=1, folds=2, draws=4,
                              trace=trace)
        loss = ls.fit_loss_stack(cohort, target, fit, trace, 9, passes=2, folds=3)
        for name in ls.POLICIES:
            self.assertEqual(loss.selected[name]["weights"], [1.])
            for t in range(4):
                hs = [p.histories[t] for p in cohort]
                with self.subTest(policy=name, stage=t):
                    self.assertEqual(list(loss.policy(name).choose(hs, t)), list(fit.models["q_stage_Y"].choose(hs, t)))

    def test_an_infinite_penalty_reproduces_the_equal_stack(self):
        from treatmentrx.estimation import terminal_loss_stack as ls
        target, cohort, fit, trace = self._oracle_fit(300, 75)
        loss = ls.fit_loss_stack(cohort, target, fit, trace, 9, lambdas=(math.inf,), passes=2, folds=3)
        self.assertEqual(loss.selected["loss_stack_11"]["weights"], fit.selected["equal_stack"]["weights"])
        for t in range(4):
            hs = [p.histories[t] for p in cohort]
            self.assertEqual(list(loss.policy("loss_stack_11").choose(hs, t)),
                             list(fit.policy("equal_stack").choose(hs, t)))

    def test_weight_concentrates_on_the_oracle_contrast_as_n_grows(self):
        from treatmentrx.estimation import terminal_loss_stack as ls
        weights = {}
        for n in (200, 2400):
            target, cohort, fit, trace = self._oracle_fit(n, 76 + n)
            loss = ls.fit_loss_stack(cohort, target, fit, trace, 9)
            weights[n] = loss.selected["loss_stack_11"]["weights"][0]
            self.assertEqual(loss.selected["loss_single"]["learner"], "truth")
        self.assertGreater(weights[2400], .9)
        self.assertGreater(weights[2400], weights[200])

    def test_level_one_rows_never_come_from_a_model_that_saw_the_patient(self):
        from treatmentrx.estimation import terminal_loss_stack as ls
        target, cohort, fit, trace = self._oracle_fit(200, 77)
        ls.level_one(cohort, target, trace, fit.names)
        everyone = frozenset(p.patient_id for p in cohort)
        train, heldout, models = trace["fits"][0]
        leaked = dict(models, truth=OracleLearner(target, everyone))
        corrupted = dict(trace, fits=[(train, heldout, leaked)] + list(trace["fits"][1:]))
        with self.assertRaises(ValueError):
            ls.level_one(cohort, target, corrupted, fit.names)
        mixed = dict(trace, fits=[(train + heldout[:1], heldout, models)] + list(trace["fits"][1:]))
        with self.assertRaises(ValueError):
            ls.level_one(cohort, target, mixed, fit.names)
        dropped = dict(trace, splits=trace["splits"][:1], fits=trace["fits"][:1])
        with self.assertRaises(ValueError):
            ls.level_one(cohort, target, dropped, fit.names)

    def test_fit_stack_is_bit_identical_with_and_without_the_new_module(self):
        from treatmentrx.estimation import terminal_loss_stack as ls
        from treatmentrx.estimation import terminal_stack as stack
        target = sim.target_for("region_specialists")
        cohort = sim.generate(240, 78, target)
        plain = stack.fit_stack(cohort, target, 1, 2, 3, repeats=1, folds=2, draws=4)
        trace = {}
        traced = stack.fit_stack(cohort, target, 1, 2, 3, repeats=1, folds=2, draws=4, trace=trace)
        before = hashlib.sha256(trace["scores"].tobytes()).hexdigest()
        ls.fit_loss_stack(cohort, target, traced, trace, 9, passes=2, folds=3)
        self.assertEqual(hashlib.sha256(trace["scores"].tobytes()).hexdigest(), before)
        self.assertEqual(json.dumps(plain.selected, sort_keys=True), json.dumps(traced.selected, sort_keys=True))
        self.assertEqual(plain.audit["patient_scores_sha256"], traced.audit["patient_scores_sha256"])
        self.assertEqual(plain.audit["learner_cv_scores"], traced.audit["learner_cv_scores"])


@unittest.skipUnless(OPTIONAL and INPUTS_PRESENT, "Optional extras and pinned inputs required")
class StudyTests(unittest.TestCase):
    def test_one_small_dataset_completes_with_passing_checks(self):
        from treatmentrx.estimation import terminal_loss_stack as ls
        from treatmentrx.estimation import terminal_stack as stack
        from treatmentrx.feedback import terminal_loss_stack as study
        record = study.run_dataset("fixture", "region_specialists", 0, SMALL)
        self.assertEqual(record["status"], "completed")
        self.assertEqual(set(record["policy_values"]), set(stack.POLICIES + ls.POLICIES))
        self.assertTrue(record["numerical"]["direct_passed"])
        self.assertIn("loss_stack_11", record["numerical"]["direct_equals_vectorized"])
        for policy in record["selected"].values():
            self.assertAlmostEqual(sum(policy["weights"].values()), 1.)
        self.assertFalse(record["deployable"])
        json.dumps(record, allow_nan=False)

    def test_completed_output_is_never_overwritten(self):
        from treatmentrx.feedback import terminal_loss_stack as study
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileExistsError):
                study.run(directory, "fixture", SMALL)


if __name__ == "__main__":
    unittest.main()
