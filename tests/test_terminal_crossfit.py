"""Patient-level cross-fitting, persistent roles and immutable research artifacts."""
from __future__ import annotations

import ast
from dataclasses import replace
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.estimation import terminal_crossfit as model
from treatmentrx.estimation.terminal_ensemble import LIBRARY, fit_learner
from treatmentrx.estimation.terminal_mechanism import fit_backward_variant, split_roles
from treatmentrx.feedback import terminal_crossfit as study
from treatmentrx.simulation import terminal_revision as sim

OPTIONAL = all(importlib.util.find_spec(n) for n in ("numpy", "sklearn"))


class CrossfitContracts(unittest.TestCase):
    def test_role_key_validation_and_seed_change(self):
        with self.assertRaises(ValueError):
            model.patient_role("", 3)
        with self.assertRaises(ValueError):
            model.patient_role("patient", -1)
        a = [model.patient_role(str(i), 1) for i in range(100)]
        self.assertNotEqual(a, [model.patient_role(str(i), 2) for i in range(100)])

    def test_distinct_streams(self):
        from treatmentrx.feedback.terminal_precision import seed as prior
        current = {study.seed(p, w, i, r) for p in ("fixture", "screen")
                   for w in sim.WORLDS for i in range(2) for r in study.ROLES}
        old = {prior("independent", w, i, r) for w in sim.WORLDS for i in range(2)
               for r in ("train", "composition", "fit", "evaluation")}
        self.assertEqual(len(current), 128)
        self.assertFalse(current & old)
        with self.assertRaises(ValueError):
            study.seed("independent", "shared", 0, "train")

    def test_no_truth_or_serving_imports(self):
        root = Path(__file__).resolve().parents[1]/"src/treatmentrx"
        tree = ast.parse((root/"estimation/terminal_crossfit.py").read_text())
        names = {alias.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for alias in n.names}
        self.assertFalse(names & {"generate", "transition", "increment", "Oracle", "tree_outcomes", "values"})
        for folder in ("agent", "decision", "safety", "data", "orchestrator"):
            for path in (root/folder).glob("*.py"):
                self.assertNotIn("terminal_crossfit", path.read_text())
        for file in ("service.py", "estimation/training.py"):
            self.assertNotIn("terminal_crossfit", (root/file).read_text())

    def test_missing_frozen_plan_rejected(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(FileNotFoundError):
            study.run(folder)


@unittest.skipUnless(OPTIONAL, "Optional research dependencies required")
class CrossfitMath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = sim.target_for("shared")
        cls.cohort = sim.generate(600, 7319116, cls.target)

    def test_patient_role_is_persistent_and_order_independent(self):
        def mapping(rows):
            core, blocks = model.persistent_partition(rows, self.target, 38)
            return {p.patient_id: role for role, block in enumerate((core,)+blocks) for p in block}
        large, small = mapping(self.cohort), mapping(self.cohort[:400])
        self.assertEqual(small, {p: large[p] for p in small})
        self.assertEqual(large, mapping(tuple(reversed(self.cohort))))
        self.assertEqual(len(large), 600)

    def test_role_allocation_ignores_endpoints(self):
        changed = tuple(replace(p, histories=p.histories[:-1]+(replace(p.histories[-1], biomarker=p.endpoint+8),))
                        for p in self.cohort)
        def ids(rows):
            core, blocks = model.persistent_partition(rows, self.target, 38)
            return [[p.patient_id for p in group] for group in (core,)+blocks]
        self.assertEqual(ids(self.cohort), ids(changed))

    def test_support_failure_never_rebalances(self):
        with patch.object(model, "patient_role", return_value="core"), self.assertRaisesRegex(ValueError, "support"):
            model.persistent_partition(self.cohort, self.target, 38)

    def test_repeat_average_does_not_inflate_patient_n(self):
        np = model.backend()
        scores = np.zeros((1, 100, 3))
        scores[0, :, 1] = np.arange(100.)/100
        a, aa = model.select_scores(scores)
        b, bb = model.select_scores(np.repeat(scores, 2, axis=0))
        self.assertEqual(a, b)
        self.assertEqual(aa["rules"]["repeated"], bb["rules"]["repeated"])
        self.assertEqual(bb["patient_n"], 100)
        self.assertFalse(bb["inference_valid"])

    def test_consensus_excludes_repeat_sign_reversal(self):
        np = model.backend()
        scores = np.zeros((2, 20, 3))
        scores[0, :, 1], scores[1, :, 1] = 4., -1.
        chosen, _ = model.select_scores(scores)
        self.assertEqual(chosen["repeated"], 1)
        self.assertEqual(chosen["consensus"], 0)

    def test_invalid_scores_rejected(self):
        np = model.backend()
        for values in (np.zeros((2, 1, 3)), np.zeros((2, 5, 2)), np.full((2, 5, 3), float("nan"))):
            with self.assertRaises(ValueError):
                model.select_scores(values)

    def test_explicit_partition_rejects_duplicates_and_substitution(self):
        cohort = self.cohort[:201]
        core, blocks = split_roles(cohort, 15)
        with self.assertRaises(ValueError):
            fit_backward_variant(cohort, self.target, 15, role_partition=(core+core[:1], blocks))
        p = core[0]
        altered = replace(p, histories=p.histories[:-1]+(replace(p.histories[-1], biomarker=p.endpoint+1),))
        with self.assertRaises(ValueError):
            fit_backward_variant(cohort, self.target, 15, role_partition=((altered,)+core[1:], blocks))

    def test_default_backward_recipe_is_exactly_preserved(self):
        cohort = self.cohort[:201]
        a = fit_backward_variant(cohort, self.target, 15, nuisance="rich", random_draws=0)
        b = fit_backward_variant(cohort, self.target, 15, nuisance="rich", random_draws=0,
                                 role_partition=split_roles(cohort, 15))
        self.assertEqual(a.audit, b.audit)
        for t in range(4):
            histories = [p.histories[t] for p in cohort]
            model.backend().testing.assert_array_equal(a.policy.choose(histories, t), b.policy.choose(histories, t))

    def test_persistent_components_remain_honest(self):
        with patch.object(sim, "transition", side_effect=AssertionError("truth leak")):
            fitted = model.fit_persistent(self.cohort, self.target, 3191, random_draws=0)
        for component in fitted.audit["components"]:
            mapping = study.role_map(component)
            self.assertEqual(set(mapping), {p.patient_id for p in self.cohort})
            for stage in component["stages"]:
                held = set(stage["validation_ids"])
                for name in ("outcome_fit_ids", "anchor_ids", "continuation_tuning_ids"):
                    self.assertFalse(held & set(stage[name]))

    def test_whole_patient_oof_mapping_and_fixed_seeds(self):
        calls = []
        def cheap_menu(rows, target, seed, random_draws):
            calls.append((frozenset(p.patient_id for p in rows), seed))
            learner = fit_learner(rows, LIBRARY[0], target, seed)
            return model.MenuFit((learner,)*3, (learner,)*7, {})
        with patch.object(model, "fit_menu", side_effect=cheap_menu):
            fit = model.fit_crossfit(self.cohort[:301], self.target, 331, random_draws=0)
        self.assertEqual(len(calls), 7)
        self.assertEqual({s for _, s in calls}, {331})
        for repeat in range(2):
            vi = [i for f in fit.folds if f.repeat == repeat for i in f.validation_indices]
            self.assertEqual(sorted(vi), list(range(301)))
        for f, (training, _) in zip(fit.folds, calls):
            self.assertFalse(training & {self.cohort[i].patient_id for i in f.validation_indices})
        for method in model.METHODS:
            self.assertEqual(fit.scores[method].shape, (2, 301, 3))
            self.assertEqual(fit.selected[method]["consensus"], 0)

    def test_failures_stay_in_denominator(self):
        config = dict(replicates=2)
        row = dict(world="shared", replicate=0, status="failed", config_sha256=study.digest(config))
        summary = study.summarize([row], config)
        self.assertEqual((summary["expected"], summary["attempted"], summary["failed"]), (16, 1, 1))
        self.assertIsNone(summary["selection"]["spline"]["consensus"]["gain"]["mean"])
        self.assertFalse(summary["numerical_pass"])
        with self.assertRaises(ValueError):
            study.summarize([row, row], config)

    def test_stratified_mcse_excludes_between_world_variation(self):
        rows = [dict(world=w, x=100*j+i) for j, w in enumerate(sim.WORLDS) for i in range(2)]
        result = study.stratified(rows, lambda r: r["x"])
        self.assertAlmostEqual(result["mcse"], (.25/8)**.5)

    def test_precision_sizing_is_not_patient_n_or_superiority_power(self):
        rows = [dict(world=w, status="ok", metrics=dict(selection=dict(spline=dict(consensus=dict(mean=i*.2)))))
                for w in sim.WORLDS for i in range(2)]
        a = study.precision_sizing(rows, .02)
        b = study.precision_sizing(rows, .02, 2.)
        self.assertGreater(b["total"], a["total"])
        self.assertEqual(a["total"], 8*a["replicates_per_world"])
        self.assertFalse(a["superiority_power"])
        self.assertFalse(study.precision_sizing([], .02)["available"])
        with self.assertRaises(ValueError):
            study.precision_sizing(rows, 0.)

    def test_zero_switch_pilot_cannot_size_confirmation(self):
        rows = [dict(world=w, status="ok", metrics=dict(selection=dict(spline=dict(
            consensus=dict(mean=0., candidate="selected_single"))))) for w in sim.WORLDS for _ in range(2)]
        result = study.precision_sizing(rows, .01)
        self.assertFalse(result["available"])
        self.assertEqual(result["observed_primary_switches"], 0)
        self.assertNotIn("total", result)


if __name__ == "__main__":
    unittest.main()
