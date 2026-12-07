"""Required tests for the non-randomized study.

Listed in `docs/TERMINAL_CONFOUNDING_PROTOCOL_20261207.md`. The new code must
equal the frozen code at probability 0.5, remove the bias that 0.5 causes under
severity-based assignment, never use a probability from a model that saw the
patient, and stop or launch only by the prespecified rules.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import math
from pathlib import Path
import random
import statistics
import subprocess
import sys
import tempfile
import unittest

from treatmentrx.simulation import terminal_benefit as old
from treatmentrx.simulation import terminal_confounding as draws
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))
SRC = Path(__file__).resolve().parents[1] / "src" / "treatmentrx"
SMALL = dict(n=300, assessment_n=40, draws=4, repeats=1, folds=2, inner_folds=5, passes=2, lambdas=[0., .1, "inf"])


def records_of(cohort):
    return tuple(draws.Record(p.patient_id, p.histories, p.actions) for p in cohort)


def half(records, target):
    from treatmentrx.estimation.terminal_confounding import Known
    return Known(.5)


class AssignmentTests(unittest.TestCase):
    def test_sicker_patients_are_intensified_and_overlap_is_as_designed(self):
        target = sim.target_for("nonlinear")
        p = {s: [v for row in draws.generate(3000, 1, target, s).probability for v in row] for s in draws.SCENARIOS}
        self.assertEqual(set(p["randomized"]), {.5})
        self.assertTrue(all(.1 < v < .9 for v in p["moderate"]))
        self.assertGreater(statistics.mean(not .1 < v < .9 for v in p["poor_overlap"]), .1)
        sick, well = (old.History(b, x, .5, z, 0) for b, x, z in ((-2., -1., -1), (2., 1., 1)))
        self.assertGreater(draws.severity(sick, 0), draws.severity(well, 0))
        self.assertGreater(draws.severity(old.History(0., .5, .5, 1, 1), 2), draws.severity(old.History(0., .5, .5, 1, 0), 2))

    def test_the_hidden_confounder_misleads_without_changing_the_noise(self):
        d = draws.generate(6000, 2, sim.target_for("shared"), "hidden")
        noise = [e for row in d.noise for e in row]
        self.assertLess(abs(statistics.mean(noise)), .015)
        self.assertLess(abs(statistics.pstdev(noise) - .5), .01)
        arms = {a: statistics.mean(e for r, row in zip(d.records, d.noise) for b, e in zip(r.actions, row) if b == a)
                for a in (0, 1)}
        self.assertLess(arms[1] - arms[0], -.15)
        clean = draws.generate(6000, 2, sim.target_for("shared"), "moderate")
        arms = {a: statistics.mean(e for r, row in zip(clean.records, clean.noise) for b, e in zip(r.actions, row) if b == a)
                for a in (0, 1)}
        self.assertLess(abs(arms[1] - arms[0]), .03)

    def test_scenarios_share_patients_and_records_carry_no_probability(self):
        target = sim.target_for("delayed")
        cohorts = [draws.generate(50, 3, target, s) for s in draws.SCENARIOS]
        self.assertEqual(len({tuple(r.histories[0] for r in c.records) for c in cohorts}), 1)
        self.assertEqual(len({c.hidden for c in cohorts}), 1)
        self.assertEqual(set(draws.Record.__dataclass_fields__), {"patient_id", "histories", "actions"})
        with self.assertRaises(ValueError):
            draws.generate(10, 1, target, "unknown")


class BoundaryTests(unittest.TestCase):
    def test_learning_side_cannot_reach_simulator_truth(self):
        tree = ast.parse((SRC / "estimation" / "terminal_confounding.py").read_text())
        imports = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        self.assertFalse([n.module for n in imports if n.module.startswith("treatmentrx.feedback")
                          or n.module in ("treatmentrx.simulation.terminal_confounding",
                                          "treatmentrx.simulation.terminal_revision", "treatmentrx.simulation")])
        attributes = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        self.assertFalse(attributes & {"hidden", "noise", "probability"})

    def test_imports_are_lazy(self):
        code = ("import sys; import treatmentrx.feedback.terminal_confounding; "
                "assert 'numpy' not in sys.modules; assert 'sklearn' not in sys.modules")
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)

    def test_seeds(self):
        from treatmentrx.feedback import terminal_confounding as study
        from treatmentrx.feedback import terminal_loss_stack as randomized

        def seeds(module, phases):
            return {module.seed(p, w, r, role) for p in phases for w in sim.WORLDS for r in range(3) for role in module.ROLES}
        fixture, development, gate = (seeds(study, (p,)) for p in ("fixture", "development", "gate"))
        self.assertEqual(seeds(study, ("stress",)), gate)
        self.assertEqual(len(fixture | development | gate), 3*8*3*len(study.ROLES))
        self.assertFalse((fixture | development | gate) & seeds(randomized, randomized.PHASES))


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class EstimationTests(unittest.TestCase):
    def test_probability_half_reproduces_the_frozen_code(self):
        from treatmentrx.estimation import terminal_confounding as tc
        from treatmentrx.estimation import terminal_loss_stack as ls
        from treatmentrx.estimation import terminal_stack as stack
        target = sim.target_for("complementary")
        cohort, trace = sim.generate(300, 3, target), {}
        frozen = stack.fit_stack(cohort, target, 11, 12, 13, repeats=1, folds=2, draws=6, trace=trace)
        loss = ls.fit_loss_stack(cohort, target, frozen, trace, 14)
        shared = tc.fit_folds(records_of(cohort), target, 11, 12, 1, 2)
        fit, _ = tc.fit_methods(shared, half, 13, 14, draws=6, families=("stack_11", "vote_11", "vote_7"))
        self.assertEqual(fit.audit["learner_cv_scores"], frozen.audit["learner_cv_scores"])
        for name in stack.POLICIES:
            self.assertEqual(fit.selected[name]["weights"], frozen.selected[name]["weights"])
            self.assertEqual(fit.selected[name]["cv_score"], frozen.selected[name]["cv_score"])
        self.assertEqual(fit.selected["loss_stack_11"]["weights"], loss.selected["loss_stack_11"]["weights"])
        hs = [p.histories[1] for p in cohort]
        self.assertTrue((fit.models["dr_forest"].values(hs, 1) == frozen.models["dr_forest"].values(hs, 1)).all())

    def test_logistic_regression_recovers_its_coefficients(self):
        from treatmentrx.estimation.terminal_confounding import logistic
        rng, truth = random.Random(5), (.3, -1., .5)
        x = [[1., rng.gauss(0, 1), rng.choice((-1., 1.))] for _ in range(40000)]
        a = [int(rng.random() < draws.expit(sum(b*v for b, v in zip(truth, row)))) for row in x]
        for b, expected in zip(logistic(x, a), truth):
            self.assertLess(abs(b - expected), .05)
        # Perfect separation stays finite because the slopes are penalized.
        self.assertTrue(all(map(math.isfinite, logistic([[1., v] for v in (-2., -1., 1., 2.)], [0, 0, 1, 1]))))
        with self.assertRaises(ValueError):
            logistic(x[:5], [1]*5)

    def test_probabilities_never_come_from_a_model_that_saw_the_patient(self):
        from treatmentrx.estimation import terminal_confounding as tc
        target = sim.target_for("shared")
        records = draws.generate(300, 6, target, "poor_overlap").records
        model = tc.estimated(records[:200], target)
        p = tc.probabilities(model, records[200:])
        self.assertTrue(((p >= tc.CLIP) & (p <= 1 - tc.CLIP)).all())
        with self.assertRaises(ValueError):
            tc.probabilities(model, records[199:])
        shared = tc.fit_folds(records, target, 1, 2, 1, 2)
        leaky = tc.estimated(records, target)
        with self.assertRaises(ValueError):
            tc.fit_methods(shared, lambda r, t: leaky, 3, 4, draws=2)

    def test_adjustment_removes_the_bias_that_one_half_causes(self):
        """With the outcome model blanked out, only the probabilities can remove confounding."""
        import numpy as np
        from treatmentrx.estimation import terminal_confounding as tc
        target = sim.target_for("near_ties")  # the true effects are about 0.02
        d = draws.generate(40000, 7, target, "moderate")
        a = np.asarray([r.actions[3] for r in d.records], dtype=float)
        y = np.asarray([r.endpoint for r in d.records])
        zero = np.zeros(len(y))
        true = np.asarray([p[3] for p in d.probability])
        fitted = tc.estimated(d.records[:20000], target).treated(d.records, 3)
        biased, known, estimated = (float(tc.aipw(zero, zero, a, y, p).mean()) for p in (zero + .5, true, fitted))
        self.assertLess(biased, -.5)
        self.assertLess(abs(known), .06)
        # The logistic model omits the rule's tanh curve, so without an outcome model some bias stays.
        self.assertLess(abs(estimated), .15*abs(biased))


def development_summary(gain=.02, sd=.02, stack=1., loss=.9):
    cell = dict(difference_from_cv_single={m: dict(mean=gain, sd=sd) for m in ("stack_11", "loss_stack_11")},
                policy_values=dict(stack_11=stack, loss_stack_11=loss))
    return dict(integrity=dict(passed=True), attempted=320, expected=320, groups=dict(moderate={w: cell for w in sim.WORLDS}))


def reference_summary(gain=.02):
    cell = dict(difference_from_cv_single={m: dict(mean=gain) for m in ("stack_11", "loss_stack_11")})
    return dict(integrity=dict(passed=True), attempted=1295, expected=1295, groups={w: cell for w in sim.WORLDS})


class PlanTests(unittest.TestCase):
    def test_order_comes_from_development_and_gains_from_the_randomized_study(self):
        from treatmentrx.feedback import terminal_confounding as study
        plan = study.plan(development_summary(gain=.5), reference_summary(.02))
        self.assertEqual(plan["order"], ["stack_11", "loss_stack_11"])
        self.assertAlmostEqual(plan["effects"]["nonlinear"], .01)
        self.assertGreaterEqual(plan["joint_power"], .9)
        self.assertGreaterEqual(min(plan["replicates"].values()), study.FLOOR)
        self.assertEqual(study.plan(development_summary(loss=1.1), reference_summary())["order"][0], "loss_stack_11")
        wider = study.plan(development_summary(sd=.035), reference_summary())
        self.assertGreater(wider["total"], plan["total"])

    def test_every_stop_rule(self):
        from treatmentrx.feedback import terminal_confounding as study
        cases = dict(no_development_gain=(development_summary(gain=0.), reference_summary()),
                     nothing_to_plan_on=(development_summary(), reference_summary(0.)),
                     too_large=(development_summary(sd=.2), reference_summary()),
                     incomplete=(dict(development_summary(), attempted=319), reference_summary()),
                     failed_integrity=(development_summary(), dict(reference_summary(), integrity=dict(passed=False))))
        for name, inputs in cases.items():
            with self.subTest(name), self.assertRaises(study.StudyStopped):
                study.plan(*inputs)

    def test_freeze_and_launch_lock(self):
        from treatmentrx.feedback import terminal_confounding as study
        from treatmentrx.feedback import terminal_loss_stack as randomized
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest, out, dev = root / "manifest.json", root / "out", root / "dev"
            with self.assertRaises(PermissionError):
                study.run(out, "gate", launch=True, manifest=manifest)
            dev.mkdir()
            (root / study.REFERENCE).parent.mkdir(parents=True)
            (root / study.REFERENCE).write_text(json.dumps(
                dict(reference_summary(), version=randomized.VERSION, config=randomized.STUDY)))
            (dev / "summary.json").write_text(json.dumps(
                dict(development_summary(), phase="development", config=study.configuration("development"))))
            (dev / "protocol.json").write_text(json.dumps(dict(source_sha256="older")))
            with self.assertRaises(ValueError):
                study.freeze(dev, root, manifest)
            (dev / "protocol.json").write_text(json.dumps(study.identity()))
            frozen = study.freeze(dev, root, manifest)
            with self.assertRaises(FileExistsError):
                study.freeze(dev, root, manifest)
            for phase in study.LAUNCHED:
                with self.assertRaises(PermissionError):
                    study.run(out, phase, manifest=manifest)
                with self.assertRaises(ValueError):
                    study.run(out, phase, study.configuration("fixture"), launch=True, manifest=manifest)
            config = study.launch_configuration("gate", manifest, launch=True)
            self.assertEqual(config["replicates"], frozen["plan"]["replicates"])
            self.assertEqual((config["margin"], config["alpha"], config["scenarios"]), (.01, .05, ["moderate"]))
            self.assertEqual(sum(study.configuration("stress")["replicates"].values())*3, 960)
            frozen["plan"]["replicates"]["shared"] += 1
            manifest.write_text(json.dumps(frozen))
            with self.assertRaises(ValueError):
                study.run(out, "gate", launch=True, manifest=manifest)
            self.assertFalse(out.exists())


def record(config, phase, scenario, world, r, gains, learner=-.03, shift=0.):
    from treatmentrx.estimation import terminal_headroom as lib
    from treatmentrx.feedback.terminal_study import digest
    base = 1 + .001*(r % 3) + shift
    policies = dict(single=base, **{m: base + g[world] + .001*(r % 2) for m, g in gains.items()})
    ablation = {m: dict(policies={k: v - .01 for k, v in policies.items()}) for m in ("half", "true")}
    return dict(world=world, scenario=scenario, replicate=r, phase=phase, status="completed", config_sha256=digest(config),
                learner_values={n: base + learner for n in lib.NAMES}, policy_values=policies, learner_failures={},
                ablation=ablation if scenario == "moderate" else {}, usual_care_value=0., loss_fallbacks=0,
                assignment=dict(clipped_share=0., rmse=0., mean_error=0., matching_patients=20.),
                numerical=dict(reference_z=0., direct_passed=True), elapsed_seconds=1.)


def gains(value, **changes):
    from treatmentrx.feedback.terminal_stack import GO_WORLDS
    return dict({w: value if w in GO_WORLDS else 0. for w in sim.WORLDS}, **changes)


@unittest.skipUnless(OPTIONAL, "Optional terminal-research extras required")
class StudyTests(unittest.TestCase):
    def test_the_gate_follows_the_frozen_order(self):
        from treatmentrx.feedback import terminal_confounding as study
        config = study.configuration("gate", {w: 12 for w in sim.WORLDS}, ["loss_stack_11", "stack_11"])

        def verdict(stack, loss, drop=0, **changes):
            rows = [record(config, "gate", s, w, r, dict(stack_11=stack, loss_stack_11=loss), **changes)
                    for _, s, w, r, _ in study.tasks("gate", config)]
            return study.summarize(rows[drop:], config, "gate")["verdict"]
        good, bad = gains(.03), gains(.03, nonlinear=-.01)
        self.assertEqual(verdict(good, good), dict(loss_stack_11="passed", stack_11="passed"))
        self.assertEqual(verdict(good, bad), dict(loss_stack_11="failed", stack_11="not_tested"))
        self.assertEqual(verdict(bad, good), dict(loss_stack_11="passed", stack_11="failed"))
        self.assertEqual(verdict(good, good, learner=.05)["loss_stack_11"], "failed")
        self.assertEqual(verdict(good, good, drop=1)["loss_stack_11"], "inconclusive")

    def test_predictions_use_paired_datasets(self):
        from treatmentrx.feedback import terminal_confounding as study
        config = study.configuration("stress")
        methods = dict(stack_11=gains(.02), loss_stack_11=gains(.03))
        gate = [record(config, "gate", "moderate", w, r, methods) for w in sim.WORLDS for r in range(4)]
        shifts = dict(randomized=.02, poor_overlap=-.02, hidden=-.1)
        stress = [record(config, "stress", s, w, r, methods, shift=v) for s, v in shifts.items()
                  for w in sim.WORLDS for r in range(4)]
        out = study.report(gate, stress[1:])
        self.assertEqual(out["datasets"], dict({w: 4 for w in sim.WORLDS}, shared=3))
        self.assertEqual(list(out["predictions"].values()), [True, True, False, True])
        self.assertAlmostEqual(out["value_lost_against_moderate"]["hidden"]["q_boost"]["mean"], .1)
        self.assertFalse(study.report(gate, [])["evaluable"])

    def test_small_run_end_to_end_is_deterministic_and_resumes(self):
        from treatmentrx.feedback import terminal_confounding as study
        config = study.configuration("fixture", **SMALL)
        config.update(worlds=["complementary"], replicates=dict(complementary=1))
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "run"
            summary = study.run(out, "fixture", config)
            self.assertEqual((summary["attempted"], summary["failed"]), (4, 0))
            records = {r["scenario"]: r for r in study.load(out)}
            self.assertEqual(set(records["moderate"]["ablation"]), {"half", "true"})
            self.assertTrue(all(r["numerical"]["direct_passed"] for r in records.values()))
            again = study.run_dataset("fixture", "hidden", "complementary", 0, config)
            self.assertEqual({k: again[k] for k in ("policy_values", "learner_values", "selected")},
                             {k: records["hidden"][k] for k in ("policy_values", "learner_values", "selected")})
            with self.assertRaises(FileExistsError):
                study.run(out, "fixture", config)
            self.assertEqual(study.run(out, "fixture", config, resume=True), summary)


if __name__ == "__main__":
    unittest.main()
