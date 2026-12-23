"""Real-model/reference bridges, selection precision and failure boundaries."""
from dataclasses import replace
from fractions import Fraction as F
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treatmentrx.estimation.selection_precision import select_by_paired_risk
from treatmentrx.estimation.reference_bridge import (BridgeDesign, bridge_values,
    features, fit_bridge_models, frozen_continuation, observed_trajectories)
from treatmentrx.estimation.q_learning import QLearningModel
from treatmentrx.estimation.exact_policy import select, contrasts
from treatmentrx.feedback.priority_study import (PRECISION_WORLDS, precision_plan,
    precision_selector, bridge_record, run)
from treatmentrx.feedback.exact_policy_study import Config
from treatmentrx.simulation.exact_two_stage import World, cohort, enumerated_values, bellman_values


class FixedContinuationBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = cohort(World("deterministic", stochastic=False), 800, 912014, "test")
        cls.data, _ = observed_trajectories(cls.rows)
        cls.models = fit_bridge_models(cls.rows)

    def test_actual_model_classes_not_proxy_reimplementations(self):
        from treatmentrx.estimation.dwols import DWOLSModel
        self.assertIsInstance(self.models["saturated"], QLearningModel)
        self.assertIsInstance(self.models["dwols_terminal"], DWOLSModel)

    def test_all_actions_both_stages_against_literal_exact_world(self):
        truth = enumerated_values(World("deterministic", stochastic=False))
        for key, value in bridge_values(self.models["saturated"]).items():
            self.assertAlmostEqual(value, float(truth[key]), places=6)

    def test_dwols_has_no_invented_baseline_value(self):
        values = bridge_values(self.models["dwols_terminal"])
        self.assertEqual(len(values), 8)
        self.assertTrue(all(k[0] == 1 for k in values))

    def test_fixed_policy_is_not_greedy_optimum(self):
        fixed = self.models["saturated"]
        greedy = QLearningModel(self.data, share_blip=False, blip_ridge=1e-6,
            arms=("A", "B"), reference_arm="A", use_ipcw=False,
            compute_covariance=False, feature_design=BridgeDesign())
        self.assertGreater(greedy.raw_q(features(0), "A", 0), fixed.raw_q(features(0), "A", 0)+.09)

    def test_refit_keeps_policy_and_identity(self):
        model = self.models["saturated"]
        beta = model.refit(self.data)
        self.assertEqual(beta, model._beta)
        self.assertEqual(model.continuation_id, "fixed_terminal_action_equals_state_v1")

    def test_infeasible_policy_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "infeasible"):
            QLearningModel(self.data, arms=("A", "B"), reference_arm="A", use_ipcw=False,
                feature_design=BridgeDesign(), continuation_policy=lambda f,s: "C", continuation_id="bad-v1")

    def test_unversioned_policy_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "both"):
            QLearningModel(self.data, continuation_policy=frozen_continuation)

    def test_loss_is_not_death_or_imputed_zero(self):
        with self.assertRaisesRegex(ValueError, "loss_not_validated"):
            fit_bridge_models(cohort(World("loss", loss=True), 800, 812111, "test"))

    def test_death_adapter_preserves_total_utility(self):
        rows = cohort(World("death", death=True), 1200, 912122, "test")
        trajectories, terminal = observed_trajectories(rows)
        self.assertLess(len(terminal), len(rows))
        for row, trajectory in zip(rows, trajectories):
            if row.dead:
                self.assertAlmostEqual(trajectory.total_reward, row.immediate-1)
                self.assertEqual(trajectory.stages[1].features["dead"], 1)
                self.assertEqual(frozen_continuation(trajectory.stages[1].features, 1), "A")

    def test_bridge_never_reads_oracle(self):
        with patch("treatmentrx.simulation.exact_two_stage.enumerated_values", side_effect=AssertionError("leak")), patch.object(World, "baseline_probability", side_effect=AssertionError("leak")):
            fit_bridge_models(self.rows)

    def test_absorbing_death_removes_living_prognosis_and_blips(self):
        design = BridgeDesign()
        for h in (0, 1):
            for s in (0, 1):
                f = features(h, s, dead=True)
                self.assertEqual(design.free(f), [0., 0., 0., 0., 1.])
                self.assertEqual(design.blip(f), [0., 0., 0., 0.])

    def test_fitted_dead_value_is_constant_minus_one(self):
        model = fit_bridge_models(cohort(World("death", death=True), 1200, 912123, "death-test"))["saturated"]
        for h in (0, 1):
            for arm in ("A", "B"):
                self.assertAlmostEqual(model.raw_q(features(h, dead=True), arm, 1), -1., places=6)


class SelectionPrecisionTests(unittest.TestCase):
    def test_noisy_small_improvement_keeps_reference(self):
        losses = {"lean": [2., 2., 2., 2.], "complex": [0., 3.8, 0., 3.8]}
        self.assertEqual(select_by_paired_risk(losses, "lean")[0], "complex")
        self.assertEqual(select_by_paired_risk(losses, "lean", "one_se")[0], "lean")

    def test_clear_improvement_switches(self):
        winner, info = select_by_paired_risk({"lean": [2., 2.], "complex": [1., 1.]}, "lean", "one_se")
        self.assertEqual(winner, "complex")
        self.assertFalse(info["inferential_significance_claim"])

    def test_pairing_and_finiteness_enforced(self):
        for losses in ({"a": [1.]}, {"a": [1., 2.], "b": [1.]}, {"a": [math.nan, 1.]}):
            with self.assertRaises(ValueError):
                select_by_paired_risk(losses, "a")

    def test_select_does_not_mutate_baseline_candidates(self):
        w = World("test")
        train, valid = cohort(w, 800, 112211, "train"), cohort(w, 400, 112212, "select")
        baseline, _ = select(train, valid)
        revised, info = precision_selector(train, valid)
        self.assertEqual(baseline["g_computation"], revised["g_computation"])
        self.assertEqual(baseline["selected"], revised["selected"])
        self.assertEqual(info["one_se"]["selection_precision"]["rule"], "one_se")


class NewWorldAndPlanningTests(unittest.TestCase):
    def test_all_extended_worlds_have_exact_independent_reference(self):
        for w in PRECISION_WORLDS:
            self.assertEqual(enumerated_values(w), bellman_values(w))

    def test_rare_action_really_is_beneficial(self):
        w = next(w for w in PRECISION_WORLDS if w.name == "rare_beneficial")
        truth = contrasts(enumerated_values(w))
        self.assertEqual(w.baseline_probability(1), F(1, 50))
        self.assertGreater(min(truth[:2]), .02)

    def test_later_support_independent_of_baseline(self):
        w = next(w for w in PRECISION_WORLDS if w.name == "later_stage_rare")
        self.assertEqual(w.baseline_probability(1), F(1, 2))
        self.assertEqual(w.terminal_b_per1000, 20)

    def test_informative_loss_does_not_change_complete_target(self):
        w = World("test")
        self.assertEqual(enumerated_values(w), enumerated_values(replace(w, state_dependent_loss=True)))

    def test_switching_terminal_contrast_sign(self):
        truth = enumerated_values(World("switch", switching=True))
        for h in (0, 1):
            self.assertLess(truth[(1,h,0,1)]-truth[(1,h,0,0)], 0)
            self.assertGreater(truth[(1,h,1,1)]-truth[(1,h,1,0)], 0)

    def test_precision_sizing_not_total_patient_rule(self):
        plan = precision_plan()
        self.assertEqual(plan["outer_datasets_normal_approximation"], 1825)
        self.assertEqual(plan["zero_event_required_datasets"], 299)
        rows = plan["count_design"]["allocations"]
        self.assertGreater(rows[1]["patients_for_count_requirement"], rows[0]["patients_for_count_requirement"])
        self.assertTrue(all(r["per_cell_failure_probability"] <= .05/8 for r in rows))

    def test_invalid_planning_inputs_rejected(self):
        for kwargs in ({"half_width": 0}, {"coverage": math.nan}, {"minimum_count": 0}):
            with self.assertRaises(ValueError):
                precision_plan(**kwargs)

    def test_failure_records_retained(self):
        row = bridge_record(World("loss", loss=True), 400, 124466)
        self.assertEqual(row["status"], "fit_failed")
        self.assertEqual(row["methods"], [])

    def test_protocol_freeze_and_no_overwrite(self):
        with TemporaryDirectory() as folder:
            output = Path(folder)/"plan.json"
            report = run("plan", output, Config(training_n=80, selection_n=40, replications=2, bootstrap_draws=2))
            self.assertFalse(report["clinical_release"])
            self.assertTrue(output.with_suffix(".protocol.json").exists())
            with self.assertRaises(ValueError):
                run("plan", output, Config())


class ThreeStageReferenceAndBoundaryTests(unittest.TestCase):
    def test_rollout_horizon_and_absorbing_death_at_every_stage(self):
        from treatmentrx.feedback.patient_benefit_reference import rollout
        # A completely independent literal process qualifies CONTROL FLOW of
        # the real evaluator. It does not verify the clinical simulation kernel.
        policy = SimpleNamespace(choose=lambda state, stage: "A")
        for start in (0, 1, 2):
            for death_at in (None, start):
                calls = []
                def step(state, action, stage, rng):
                    calls.append(stage)
                    dead = stage == death_at
                    return SimpleNamespace(utility=-1. if dead else float(stage+1),
                        next_state=None if dead or stage == 2 else state, events=())
                with patch("treatmentrx.feedback.patient_benefit_reference.clinical_step", step), patch("treatmentrx.feedback.patient_benefit_reference.observation_probability", return_value=0.):
                    full, retained = rollout(object(), "A", start, policy, 12, 13, .25)
                self.assertEqual(full, -1. if death_at is not None else sum(range(start+1, 4)))
                self.assertEqual(retained, -1. if death_at is not None else start+1.)
                self.assertEqual(calls, [start] if death_at is not None else list(range(start, 3)))

    def test_stochastic_rollout_matches_independent_literal_expectation(self):
        from treatmentrx.feedback.patient_benefit_reference import rollout
        policy = SimpleNamespace(choose=lambda state, stage: "A")
        def step(state, action, stage, rng):
            dead = stage == 1 and rng.random() < .5
            return SimpleNamespace(utility=-1. if dead else .5,
                next_state=None if dead or stage == 2 else state, events=())
        with patch("treatmentrx.feedback.patient_benefit_reference.clinical_step", step), patch("treatmentrx.feedback.patient_benefit_reference.observation_probability", return_value=.2):
            values = [rollout(object(), "A", 0, policy, i, i+100000, .25)[0] for i in range(4000)]
        # .5 + .5*(-1) + .5*(.5+.5) = .5, independent of loss.
        self.assertLess(abs(sum(values)/len(values)-.5), .04)

    def test_boundary_terms_never_read_unobserved_next_state(self):
        from treatmentrx.estimation.benefit_continuation import bridge_design
        from treatmentrx.estimation.patient_benefit import FrozenPolicy
        from treatmentrx.patient_benefit import BenefitState
        from treatmentrx.arms import TREATMENT_ARMS
        policy = FrozenPolicy(tuple(tuple(tuple([float(i)]+[0.]*17) for i in range(len(TREATMENT_ARMS))) for _ in range(3)), ())
        state = BenefitState((5.,30.,0.,0.,80.,40.), discontinued_arms=(TREATMENT_ARMS[0],))
        class Visit:
            stage = 0
            action = TREATMENT_ARMS[1]
            utility = .5
            events = ()
            @property
            def next_state(self):
                raise AssertionError("Future leaked")
        visit = Visit()
        visit.state = state
        self.assertEqual(len(bridge_design(visit)), 32)
        self.assertEqual(len(bridge_design(visit, policy)), 44)

    def test_augmentation_expectation_identity(self):
        from treatmentrx.estimation.benefit_continuation import augmentation
        r, prediction, truth, p = .3, .8, .4, .2
        expected = p*augmentation(r,prediction,truth,p)+(1-p)*augmentation(r,prediction,None,p)
        self.assertAlmostEqual(expected, r+truth)
        self.assertEqual(augmentation(-1,prediction,truth,p,terminal=True), -1)


if __name__ == "__main__":
    unittest.main()
