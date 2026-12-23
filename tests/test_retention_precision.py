from __future__ import annotations

from dataclasses import replace
import math
import unittest
from unittest.mock import patch

from treatmentrx.estimation.censoring import LogisticRetentionModel
from treatmentrx.estimation.retention_precision import PrecisionRetentionModel, logistic_objective, sigmoid
from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel
from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.simulation import ra_cohort as rc


class RetentionPrecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = rc.generate_ra_cohort(800,1001)

    def test_unpooled_probability_agrees_with_legacy_identified_fit(self):
        current = LogisticRetentionModel(self.cohort)
        new = PrecisionRetentionModel(self.cohort,probability_floor=.05)
        for arm in rc.TREATMENT_ARMS:
            for y in (.3,.5,.7,.9):
                self.assertAlmostEqual(new.continuation_probability(REFERENCE_FEATURES,y,arm),
                                       current.continuation_probability(REFERENCE_FEATURES,y,arm),places=6)

    def test_derivatives_match_finite_differences(self):
        beta,x,y,penalty = [.3,-.7],[[1.,-.2],[1.,.8],[1.,1.2]],[0,1,1],[.0001,.1]
        _,gradient,hessian = logistic_objective(beta,x,y,penalty)
        step = 1e-5
        for i in range(2):
            plus,minus = list(beta),list(beta)
            plus[i]+=step
            minus[i]-=step
            high,gh,_ = logistic_objective(plus,x,y,penalty)
            low,gl,_ = logistic_objective(minus,x,y,penalty)
            self.assertAlmostEqual(gradient[i],(high-low)/(2*step),places=8)
            for j in range(2):
                self.assertAlmostEqual(hessian[j][i],(gh[j]-gl[j])/(2*step),places=8)

    def test_shrinkage_reduces_arm_deviation_norm(self):
        full = PrecisionRetentionModel(self.cohort)
        shrunk = PrecisionRetentionModel(self.cohort,arm_penalty=.1)
        self.assertLess(sum(b*b for b in shrunk.beta[7:]),sum(b*b for b in full.beta[7:]))
        history = shrunk.diagnostics["objective_history"]
        self.assertTrue(all(b<=a+1e-10 for a,b in zip(history,history[1:])))

    def test_grouping_is_explicit_and_exactly_shares_only_named_groups(self):
        with self.assertRaises(ValueError):
            PrecisionRetentionModel(self.cohort,arm_groups=study.SIMULATION_RETENTION_GROUPS)
        grouped = PrecisionRetentionModel(self.cohort,arm_groups=study.SIMULATION_RETENTION_GROUPS,grouping_id="test_only_v1")
        self.assertEqual(len(grouped.beta),9)
        self.assertEqual(grouped.continuation_probability(REFERENCE_FEATURES,.5,"rituximab"),
                         grouped.continuation_probability(REFERENCE_FEATURES,.5,"IL-6 inhibitor"))
        self.assertNotEqual(grouped.row(REFERENCE_FEATURES,.5,"rituximab"),grouped.row(REFERENCE_FEATURES,.5,"TNF-inhibitor"))

    def test_truth_fields_and_future_reason_labels_are_not_inputs(self):
        polluted = [replace(t,censoring_reason="future_label",stages=tuple(replace(s,propensity=float("nan"),
            uncensored_probability=float("nan"),event="future_label") for s in t.stages)) for t in self.cohort]
        expected = PrecisionRetentionModel(self.cohort).beta
        with patch.object(rc,"dropout_probability",side_effect=AssertionError("oracle")):
            self.assertEqual(PrecisionRetentionModel(polluted).beta,expected)

    def test_sparse_and_ambiguous_histories_fail_without_assuming_certain_return(self):
        with self.assertRaises(ValueError):
            LogisticRetentionModel([])
        with self.assertRaises(ValueError):
            PrecisionRetentionModel(self.cohort[:3]*100)
        partial = [replace(p,stages=p.stages[:1],censored=False) for p in self.cohort]
        with self.assertRaisesRegex(ValueError,"Unclassified"):
            PrecisionRetentionModel(partial)

    def test_bad_predictions_and_iteration_exhaustion_fail(self):
        model = PrecisionRetentionModel(self.cohort)
        with self.assertRaises(ValueError):
            model.continuation_probability(REFERENCE_FEATURES,float("nan"),"rituximab")
        with self.assertRaises(ValueError):
            model.continuation_probability(REFERENCE_FEATURES,.5,"unknown")
        with self.assertRaisesRegex(ValueError,"did not converge"):
            PrecisionRetentionModel(self.cohort,max_iterations=1)
        self.assertEqual(sigmoid(-1000),0.)
        self.assertEqual(sigmoid(1000),1.)

    def test_integration_rejects_invalid_external_probability(self):
        class Invalid:
            def continuation_probability(self,*args):
                return 1.2
        model = IntegratedContinuationModel(self.cohort,lambda f,j:"rituximab","test",target="retained",
            retention_model=Invalid(),integration_nodes=8,bounded_solver="newton")
        with self.assertRaisesRegex(ValueError,"invalid probability"):
            model.raw_q(REFERENCE_FEATURES,"rituximab",1)


class PrecisionStudyTests(unittest.TestCase):
    def test_reserved_overlap_and_used_blocks_are_refused(self):
        for seed in (203010091,203210091,203010080):
            with self.assertRaises(ValueError):
                study.protocol(base_seed=seed,version="v4")
        config = study.protocol(base_seed=study.PRECISION_BASE_SEED,version="v4")
        self.assertEqual(config["integration_nodes"],256)
        self.assertEqual(config["auxiliary_retention_patients"],1600)
        self.assertNotIn("integrated_retained_oracle_retention",config["methods"])

    def test_shared_backbone_keeps_weights_terminal_and_targets_identical(self):
        cohort = rc.generate_ra_cohort(400,1002)
        config = study.protocol(base_seed=1002,version="v4",cohort_size=400)
        policy = study.qr.FrozenContinuation("constant",lambda f,j:"rituximab")
        models,failed = study._precision_batch(cohort,cohort,cohort,policy,config)
        self.assertFalse(failed)
        first = models["integrated_retained_full"]
        for name,model in models.items():
            self.assertIs(model.censoring,first.censoring)
            self.assertIs(model.terminal,first.terminal)
            self.assertIsNot(model._cache,first._cache) if name!="integrated_retained_full" else None
            if "retained" in name:
                model.score_target(1).assert_compatible(first.score_target(1))

    def test_small_worker_preserves_all_draws_auxiliary_identity_and_probability_audit(self):
        config = study.protocol(replications=1,cohort_size=400,patients=1,bootstrap_replicates=2,
            reference_draws=8,base_seed=1003,version="v4")
        config["integration_nodes"],config["integration_audit_nodes"] = 16,32
        result = study.worker(1003,config)
        self.assertFalse(result["fit_failures"])
        self.assertEqual(result["auxiliary_retention_seed"],1006)
        self.assertEqual(len(result["retention_probability_audit"]),6)
        for counts in result["bootstrap_accounting"].values():
            self.assertEqual(counts["requested"],counts["completed"]+counts["failed"]+counts["not_attempted"])
        terminal = [r["pairs"] for r in result["rows"] if r["stage"]==2]
        self.assertTrue(all([p["estimate"] for p in r]==[p["estimate"] for p in terminal[0]] for r in terminal))

    def test_failed_workers_count_in_each_comparison(self):
        config = study.protocol(replications=2,base_seed=1007,version="v4")
        result = study.summarise([],[{"seed":1007},{"seed":1017}],config)
        self.assertEqual(len(result["methods"]),7)
        for cell in result["methods"].values():
            self.assertEqual(cell["by_stage"]["1"]["point_reference_coverage_operational"],0.)
            self.assertEqual(cell["bootstrap_counts"]["not_attempted"],160)


if __name__ == "__main__":
    unittest.main()
