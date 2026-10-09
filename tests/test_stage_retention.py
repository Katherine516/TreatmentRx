from __future__ import annotations

from dataclasses import replace
import math
import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treatmentrx.estimation.retention_precision import PrecisionRetentionModel, logistic_objective, fit_logistic
from treatmentrx.estimation.stage_retention import TargetCalibratedRetentionModel, StageObservationWeights, return_probability
from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel
from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.feedback import stage_retention_study as stage_study
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.feedback.stage_zero_numerics import joint_path_value
from treatmentrx.simulation import ra_cohort as rc, retention_worlds


class StageRetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = retention_worlds.cohort(800,1111,"stage_shift")
        cls.model = PrecisionRetentionModel(cls.cohort,stage_terms="intercept",window_id="test-v1")

    def test_offsets_derivatives_and_logit_intercept_recovery(self):
        beta,x,y,p,offsets = [.3,-.7],[[1.,-.2],[1.,.8],[1.,1.2]],[0,1,1],[.0001,.1],[-2.,.1,3.]
        _,g,h = logistic_objective(beta,x,y,p,offsets=offsets)
        for i in range(2):
            plus,minus = list(beta),list(beta)
            plus[i]+=1e-5
            minus[i]-=1e-5
            high,gh,_ = logistic_objective(plus,x,y,p,offsets=offsets)
            low,gl,_ = logistic_objective(minus,x,y,p,offsets=offsets)
            self.assertAlmostEqual(g[i],(high-low)/2e-5,places=8)
            for j in range(2):
                self.assertAlmostEqual(h[j][i],(gh[j]-gl[j])/2e-5,places=8)
        fitted,_ = fit_logistic([[1.]]*100,[1]*80+[0]*20,[1e-4],offsets=[-2.]*100)
        self.assertAlmostEqual(fitted[0],math.log(4)+2,places=4)

    def test_solver_rejects_misaligned_and_nonfinite_inputs(self):
        for offsets in ([0.], [0.,float("nan")]):
            with self.assertRaises(ValueError):
                fit_logistic([[1.],[1.]],[0,1],[1e-4],offsets=offsets)
        with self.assertRaises(ValueError):
            fit_logistic([[1.]],[.5],[1e-4])

    def test_stage_terms_require_explicit_window_and_risk_stage(self):
        with self.assertRaises(ValueError):
            PrecisionRetentionModel(self.cohort,stage_terms="intercept")
        for stage in (None,-1,2,True):
            with self.assertRaises(ValueError):
                self.model.continuation_probability(REFERENCE_FEATURES,.5,"rituximab",stage)
        self.assertEqual(len(self.model.beta),18)

    def test_stage_shift_recovered_without_truth_input(self):
        with patch.object(retention_worlds,"dropout_probability",side_effect=AssertionError("truth")):
            model = PrecisionRetentionModel(self.cohort,stage_terms="intercept",window_id="test-v1")
        self.assertLess(model.continuation_probability(REFERENCE_FEATURES,.5,"rituximab",1),
                        model.continuation_probability(REFERENCE_FEATURES,.5,"rituximab",0))
        self.assertAlmostEqual(model.beta[-1],-1.4,delta=.4)
        self.assertFalse(model.diagnostics["pooled_over_stages"])

    def test_stage_response_design_only_adds_declared_interaction(self):
        model = PrecisionRetentionModel(self.cohort,stage_terms="response",window_id="test-v1")
        self.assertEqual(len(model.beta),19)
        self.assertEqual(model.row(REFERENCE_FEATURES,.8,"rituximab",0)[-2:],[0.,0.])
        self.assertAlmostEqual(model.row(REFERENCE_FEATURES,.8,"rituximab",1)[-1],.3)
        self.assertEqual(model.diagnostics["stage_penalty"],.1)

    def test_stage_without_return_or_loss_fails(self):
        complete = rc.generate_ra_cohort(100,1112,dropout=False)
        with self.assertRaises(ValueError):
            PrecisionRetentionModel(complete,stage_terms="intercept",window_id="test-v1")

    def test_misordered_records_and_mismatched_external_horizon_fail(self):
        bad = [replace(p,stages=tuple(replace(r,stage=9) for r in p.stages)) for p in self.cohort]
        for factory in (lambda:PrecisionRetentionModel(bad,stage_terms="intercept",window_id="test-v1"),
                        lambda:TargetCalibratedRetentionModel(self.model,bad,"test-v1"),
                        lambda:StageObservationWeights(bad,self.model)):
            with self.assertRaises(ValueError):
                factory()
        with self.assertRaises(ValueError):
            IntegratedContinuationModel(self.cohort,lambda f,j:"rituximab","test",n_stages=4,retention_model=self.model)

    def test_calibration_fits_empirical_stage_rates_using_unfloored_offsets(self):
        source = SimpleNamespace(n_stages=3,window_id="test-v1",diagnostics={},
            predict_logit=lambda *a,**kw:-8.,continuation_probability=lambda *a,**kw:.05)
        model = TargetCalibratedRetentionModel(source,self.cohort,"test-v1")
        for stage in (0,1):
            risk = [p for p in self.cohort if len(p.stages)>stage]
            empirical = sum(len(p.stages)>stage+1 for p in risk)/len(risk)
            self.assertAlmostEqual(model.continuation_probability(REFERENCE_FEATURES,.5,"rituximab",stage),empirical,places=4)
            self.assertGreater(model.beta[stage],7.)

    def test_calibration_requires_horizon_window_and_event_support(self):
        for kwargs in ({"window_id":"wrong"},{"window_id":"test-v1","n_stages":4}):
            with self.assertRaises(ValueError):
                TargetCalibratedRetentionModel(self.model,self.cohort,**kwargs)
        with self.assertRaises(ValueError):
            TargetCalibratedRetentionModel(self.model,self.cohort[:1]*100,"test-v1")
        with self.assertRaises(ValueError):
            TargetCalibratedRetentionModel(self.model,rc.generate_ra_cohort(40,1,dropout=False),"test-v1")

    def test_calibration_needs_stage_and_ignores_future_truth_fields(self):
        polluted = [replace(t,censoring_reason="future",stages=tuple(replace(s,
            propensity=float("nan"),uncensored_probability=float("nan"),event="future") for s in t.stages)) for t in self.cohort]
        model = TargetCalibratedRetentionModel(self.model,self.cohort,"test-v1")
        self.assertEqual(model.beta,TargetCalibratedRetentionModel(self.model,polluted,"test-v1").beta)
        with self.assertRaises(ValueError):
            model.continuation_probability(REFERENCE_FEATURES,.5,"rituximab")

    def test_stage_dispatch_preserves_legacy_and_never_swallows_type_errors(self):
        self.assertEqual(return_probability(SimpleNamespace(continuation_probability=lambda f,y,a:.4),{},.5,"x",0),.4)
        staged = SimpleNamespace(continuation_probability_at_stage=lambda f,y,a,j:.2+j*.2,
            continuation_probability=lambda *a: (_ for _ in ()).throw(AssertionError("pooled")))
        self.assertEqual(return_probability(staged,{},.5,"x",1),.4)
        with self.assertRaises(TypeError):
            return_probability(SimpleNamespace(continuation_probability_at_stage=lambda:0.),{},.5,"x",0)
        with self.assertRaises(ValueError):
            return_probability(SimpleNamespace(continuation_probability=lambda *a:float("nan")),{},.5,"x",0)

    def test_weights_use_cumulative_stage_probabilities_and_bootstrap_multiplicity(self):
        full = next(p for p in self.cohort if len(p.stages)==3)
        lost = replace(full,patient_index=-1,stages=full.stages[:1],censored=True)
        source = SimpleNamespace(n_stages=3,diagnostics={},continuation_probability_at_stage=lambda f,y,a,j:.5 if j==0 else .25)
        weights = StageObservationWeights([full,full,lost],source)
        self.assertEqual(weights.survival_probabilities(full),[1.,.5,.125])
        self.assertAlmostEqual(weights.row_weight(full,0,True),(2/3)/.5)
        self.assertAlmostEqual(weights.row_weight(full,1,True),(2/3)/.125)
        self.assertEqual(weights.row_weight(full,1,False),weights.row_weight(full,0,True))
        with self.assertRaises(ValueError):
            weights.row_weight(lost,0,True)

    def test_weights_floor_and_cap_remain_explicit(self):
        full = next(p for p in self.cohort if len(p.stages)==3)
        source = SimpleNamespace(n_stages=3,diagnostics={},continuation_probability_at_stage=lambda *a:.001)
        weights = StageObservationWeights([full],source)
        self.assertEqual(weights.weights(full),[1.,10.,10.])

    def test_integration_and_joint_path_pass_actual_risk_stage(self):
        visited = set()
        def probability(f,y,a,j):
            visited.add(j)
            return .5 if j==0 else .8
        source = SimpleNamespace(continuation_probability_at_stage=probability,
            continuation_probability=lambda *a: (_ for _ in ()).throw(AssertionError("missing stage")))
        model = IntegratedContinuationModel(self.cohort,lambda f,j:"rituximab","test",target="retained",
            retention_model=source,integration_nodes=8,bounded_solver="newton")
        model.raw_q(REFERENCE_FEATURES,"rituximab",0)
        self.assertEqual(visited,{0,1})
        visited.clear()
        joint_path_value(model,REFERENCE_FEATURES,"rituximab",0,16)
        self.assertEqual(visited,{0,1})


class StageStudyTests(unittest.TestCase):
    def test_protected_seed_blocks_and_no_grouped_candidate(self):
        for seed in (203010091,203410091,203510091,203610091,203710091,203810091,203910091):
            with self.assertRaises(ValueError):
                study.protocol(base_seed=seed,version="v6")
        config = study.protocol(base_seed=204010091,version="v6",cohort_size=800)
        self.assertEqual(config["target_calibration_small_patients"],200)
        self.assertEqual(config["auxiliary_retention_patients"],3200)
        self.assertEqual(config["retention_probability_audit_stages"],[0,1])
        self.assertEqual(config["observation_window_id"],"synthetic_ra_next_decision_variable_intervals_v1")
        self.assertNotIn("integrated_retained_grouped",config["methods"])
        with self.assertRaises(ValueError):
            study.protocol(base_seed=1000,version="v6",scenario="group_violation")

    def test_nested_target_resample_preserves_joint_patient_identity(self):
        original = [SimpleNamespace(patient_index=j) for j in range(800)]
        sample = stage_study.joint_resample(original,200,random.Random(9))
        self.assertEqual(len(sample),800)
        self.assertTrue(all(p.patient_index<200 for p in sample[:200]))
        self.assertTrue(all(p.patient_index>=200 for p in sample[200:]))
        self.assertTrue(all(p is original[p.patient_index] for p in sample))
        with self.assertRaises(ValueError):
            stage_study.joint_resample(original,800,random.Random(9))

    def test_batch_shares_source_and_backbone_but_isolates_weights(self):
        config = study.protocol(base_seed=1113,version="v6",cohort_size=800)
        cohort = rc.generate_ra_cohort(800,1113)
        auxiliary = rc.generate_ra_cohort(800,1114)
        policy = study.qr.FrozenContinuation("constant",lambda f,j:"rituximab")
        models,failures = stage_study.batch(cohort,auxiliary,policy,config)
        self.assertFalse(failures)
        base = models["integrated_complete"]
        for name,model in models.items():
            if name=="integrated_retained_stage_weights":
                self.assertIsNot(model.terminal,base.terminal)
                self.assertIs(model.censoring.retention,models["integrated_retained_stage"].retention)
            else:
                self.assertIs(model.terminal,base.terminal)
                self.assertIs(model.censoring,base.censoring)
        for name in ("integrated_retained_aux_calibrated","integrated_retained_aux_calibrated_small"):
            self.assertIs(models[name].retention.source,models["integrated_retained_aux_stage"].retention)
        self.assertEqual(models["integrated_retained_aux_calibrated_small"].retention.diagnostics["independent_patients"],200)

    def test_small_worker_has_both_stage_probes_and_complete_accounting(self):
        config = study.protocol(replications=1,cohort_size=400,patients=1,bootstrap_replicates=2,
            reference_draws=8,base_seed=1115,version="v6")
        config["integration_nodes"],config["integration_audit_nodes"] = 16,32
        result = study.worker(1115,config)
        self.assertFalse(result["fit_failures"])
        for counts in result["bootstrap_accounting"].values():
            self.assertEqual(counts["requested"],counts["completed"]+counts["failed"]+counts["not_attempted"])
        for probes in result["retention_probability_audit"].values():
            self.assertEqual({p["stage"] for p in probes},{0,1})
        terminal = [r for r in result["rows"] if r["stage"]==2 and r["method"]!="integrated_retained_stage_weights"]
        self.assertTrue(all([p["estimate"] for p in r["pairs"]]==[p["estimate"] for p in terminal[0]["pairs"]] for r in terminal))

    def test_failed_workers_stay_in_all_denominators(self):
        config = study.protocol(replications=2,base_seed=1116,version="v6")
        result = study.summarise([],[{"seed":1116},{"seed":1126}],config)
        for cell in result["methods"].values():
            self.assertEqual(cell["by_stage"]["1"]["point_reference_coverage_operational"],0.)
            self.assertEqual(cell["bootstrap_counts"]["not_attempted"],160)


if __name__=="__main__":
    unittest.main()
