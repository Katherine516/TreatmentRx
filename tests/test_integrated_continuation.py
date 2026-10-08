from __future__ import annotations

from dataclasses import replace
import math
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treatmentrx.estimation.integrated_continuation import (
    IntegratedContinuationModel, normal_nodes, transition_row)
from treatmentrx.estimation.bounded_continuation import FixedContinuationModel
from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.simulation import ra_cohort as rc


class IntegrationModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = rc.generate_ra_cohort(400, 601)
        cls.policy = staticmethod(lambda f,j: "continue-current")
        cls.model = IntegratedContinuationModel(cls.cohort, cls.policy, "constant_test")

    def test_no_oracle_fields_or_functions_enter_fit_or_prediction(self):
        data = [replace(t,stages=tuple(replace(s,propensity=float("nan"),
                         uncensored_probability=float("nan")) for s in t.stages)) for t in self.cohort]
        with patch.object(rc,"transition",side_effect=AssertionError("oracle transition")), \
                patch.object(rc,"dropout_probability",side_effect=AssertionError("oracle retention")), \
                patch.object(rc,"true_blip",side_effect=AssertionError("oracle effect")), \
                patch.object(rc,"assignment_probabilities",side_effect=AssertionError("oracle assignment")):
            fitted = IntegratedContinuationModel(data,self.policy,"constant_test")
            self.assertEqual(fitted.raw_q(REFERENCE_FEATURES,"rituximab",1),
                             self.model.raw_q(REFERENCE_FEATURES,"rituximab",1))

    def test_terminal_is_identical_to_bounded_comparator(self):
        comparator = FixedContinuationModel(self.cohort,self.policy,"constant_test")
        for arm in self.model.arms:
            self.assertEqual(comparator.raw_q(REFERENCE_FEATURES,arm,2),self.model.raw_q(REFERENCE_FEATURES,arm,2))
        comparator.score_target(1).assert_compatible(self.model.score_target(1))

    def test_retained_and_complete_targets_differ_only_before_terminal(self):
        retained = IntegratedContinuationModel(self.cohort,self.policy,"constant_test",target="retained")
        self.assertNotEqual(retained.score_target(1).fingerprint,self.model.score_target(1).fingerprint)
        retained.score_target(2).assert_compatible(self.model.score_target(2))
        for arm in self.model.arms:
            self.assertLessEqual(retained.raw_q(REFERENCE_FEATURES,arm,1),self.model.raw_q(REFERENCE_FEATURES,arm,1))

    def test_raw_alt_retains_subthreshold_transition_information(self):
        low, high = dict(REFERENCE_FEATURES,alt=15.), dict(REFERENCE_FEATURES,alt=35.)
        self.assertNotEqual(transition_row(low,"JAK-inhibitor",.5),transition_row(high,"JAK-inhibitor",.5))
        self.assertNotEqual(self.model.raw_q(low,"JAK-inhibitor",1),self.model.raw_q(high,"JAK-inhibitor",1))

    def test_bootstrap_duplicates_do_not_create_independent_action_support(self):
        selected = []
        for arm in self.model.arms:
            selected.append(next(t for t in self.cohort if t.stages[0].arm==arm))
        with self.assertRaisesRegex(ValueError,"independent reward support"):
            IntegratedContinuationModel(selected*30,self.policy,"constant_test")

    def test_invalid_profiles_and_policies_fail_explicitly(self):
        for features in (dict(REFERENCE_FEATURES,alt=float("nan")),dict(REFERENCE_FEATURES,prior_tnf=.5)):
            with self.assertRaises(ValueError):
                self.model.raw_q(features,"rituximab",1)
        for stage in (-1,3,1.5):
            with self.assertRaises(ValueError):
                self.model.raw_q(REFERENCE_FEATURES,"rituximab",stage)
        bad = IntegratedContinuationModel(self.cohort,lambda f,j:"unknown","bad_policy")
        with self.assertRaisesRegex(ValueError,"unknown action"):
            bad.raw_q(REFERENCE_FEATURES,"rituximab",1)

    def test_stage_zero_uses_finite_bounded_recursive_value(self):
        value = self.model.raw_q(REFERENCE_FEATURES,"continue-current",0)
        self.assertTrue(0 <= value <= 3)
        self.assertEqual(value,self.model.raw_q(REFERENCE_FEATURES,"continue-current",0))

    def test_antithetic_nodes_have_zero_mean(self):
        nodes = normal_nodes(32)
        for dimension in range(5):
            self.assertAlmostEqual(sum(row[dimension] for row in nodes),0.,places=12)
        with self.assertRaises(ValueError):
            normal_nodes(1)

    def test_policy_is_evaluated_at_each_successor_before_averaging(self):
        # A known normal transition crosses a policy switch with probability 1/2.
        # Expected terminal reward is .6; reward at the mean-state action is 1.
        class TinyModel(IntegratedContinuationModel):
            def raw_q(self,features,arm,stage):
                if stage == 1:
                    return 1. if arm == "rituximab" else .2
                return super().raw_q(features,arm,stage)
        class TinyTransition:
            def distribution(self,*args):
                return {},0.
            def successor(self,features,means,errors,prior):
                return dict(features,alt=50.+errors[3])
        model = TinyModel.__new__(TinyModel)
        model.n_stages, model.arms, model.target = 2,rc.TREATMENT_ARMS,"complete_followup"
        model._cache, model.nodes = {},normal_nodes(32)
        model.policy = lambda f,j:"rituximab" if f["alt"]>=50 else "continue-current"
        model.rewards = {0:SimpleNamespace(predict=lambda row:.1,beta=[.1]+[0.]*25,sd=.01)}
        model.transitions = {0:TinyTransition()}
        self.assertAlmostEqual(model.raw_q(REFERENCE_FEATURES,"continue-current",0),.7,places=12)


class IntegrationStudyTests(unittest.TestCase):
    def test_protocol_has_fresh_seeds_and_explicit_integration_budget(self):
        config = study.protocol()
        self.assertEqual(config["base_seed"],202920081)
        self.assertNotEqual(config["base_seed"],203010081)
        self.assertEqual(config["integration_nodes"],64)
        self.assertEqual(config["reference_draws"],3200)

    def test_failed_workers_remain_in_all_denominators(self):
        config = study.protocol(replications=2,patients=3,bootstrap_replicates=2)
        result = study.summarise([], [{"seed":1},{"seed":2}],config)
        for method in result["methods"].values():
            self.assertEqual(method["assessment_requested"],12)
            self.assertEqual(method["bootstrap_counts"]["not_attempted"],4)
            self.assertEqual(method["by_stage"]["1"]["point_reference_coverage_operational"],0.)

    def test_real_small_worker_retains_draws_and_numerical_audit(self):
        config = study.protocol(replications=1,patients=1,bootstrap_replicates=2,reference_draws=8,base_seed=603)
        result = study.worker(603,config)
        self.assertFalse(result["fit_failures"])
        self.assertEqual(set(result["integration_audit"]),{"integrated_complete","integrated_retained"})
        for counts in result["bootstrap_accounting"].values():
            self.assertEqual(counts["requested"],counts["completed"]+counts["failed"]+counts["not_attempted"])
        for method,rows in result["integration_audit"].items():
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[1]["maximum_absolute_contrast_change"],0.)


if __name__ == "__main__":
    unittest.main()
