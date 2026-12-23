"""Specification, modifier integrity, pairing, and count-planning contracts."""
import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from treatmentrx.estimation.inference_design import InferenceDesign, INFERENCE_SPECS
from treatmentrx.estimation.model_registry import FeatureDesign
from treatmentrx.estimation.policy_evaluation import FrozenPolicy, fit_policy_evaluation, simultaneous_intervals
from treatmentrx.feedback.uncertainty_revision import (
    RevisionProtocol, minimum_binomial_n, paired_replication, run_revision, support_replication, summarize_support,
)
from treatmentrx.feedback.uncertainty_validation import probes
from treatmentrx.simulation.uncertainty_scenarios import Scenario
from treatmentrx.simulation.dose_cohort import A_LOW, A_HIGH, B


class InferenceBasisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=Scenario('baseline').cohort(300,7103)

    def test_legacy_linear_design_is_unchanged(self):
        old=FeatureDesign.fit(self.rows,'history')
        new=InferenceDesign.fit(self.rows,'linear')
        for _,x,_ in probes():
            self.assertEqual(old.free(x),new.free(x))

    def test_dimensions_and_target_are_explicit(self):
        for spec,width in zip(INFERENCE_SPECS,(7,11,13)):
            design=InferenceDesign.fit(self.rows,spec)
            self.assertEqual(len(design.free_names),width)
            self.assertEqual(len(design.free(probes()[0][1])),width)
        model=fit_policy_evaluation(self.rows,FrozenPolicy({}, {'fixed:'+A_LOW:1.}),inference_spec='nonlinear_modifier')
        self.assertEqual(model.target['inference_basis'],'nonlinear_modifier')
        self.assertEqual(len(model.target['inference_terms']),13)
        self.assertFalse(model.target['clinical_release'])

    def test_modifier_missing_nonfinite_or_boolean_is_rejected(self):
        design=InferenceDesign.fit(self.rows,'nonlinear_modifier')
        for invalid in (None,float('nan'),float('inf'),True,'1'):
            with self.assertRaisesRegex(ValueError,'modifier'):
                design.free(dict(probes()[0][1],modifier=invalid))

    def test_support_uses_covariates_not_polynomial_dimensions(self):
        for spec,dim in zip(INFERENCE_SPECS,(6,6,7)):
            d=InferenceDesign.fit(self.rows,spec)
            self.assertEqual(len(d.support_vector(probes()[0][1])),dim)
            self.assertEqual(len(d.support_names),dim)

    def test_noiseless_terminal_nonlinear_contrast_is_recovered(self):
        scenario=Scenario('nonlinear')
        rows=[replace(p,stages=tuple(replace(s,outcome=scenario.reward(s.features,s.arm)) for s in p.stages))
              for p in scenario.cohort(600,8801)]
        policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        fitted=fit_policy_evaluation(rows,policy,inference_spec='nonlinear')
        for _,x,j in probes():
            if j==1:
                truth=scenario.true_values(policy,x,j)
                values=fitted.values(x,j)
                for a in truth:
                    self.assertAlmostEqual(values[a]-values[A_LOW],truth[a]-truth[A_LOW],places=5)

    def test_recorded_modifier_effect_is_recovered(self):
        scenario=Scenario('omitted_modifier')
        rows=[replace(p,stages=tuple(replace(s,outcome=scenario.reward(s.features,s.arm)) for s in p.stages))
              for p in scenario.cohort(600,9901)]
        fitted=fit_policy_evaluation(rows,FrozenPolicy({}, {'fixed:'+A_LOW:1.}),inference_spec='nonlinear_modifier')
        x=probes()[0][1];other=dict(x,modifier=-x['modifier'])
        difference=(fitted.values(x,1)[B]-fitted.values(x,1)[A_LOW])-(fitted.values(other,1)[B]-fitted.values(other,1)[A_LOW])
        self.assertAlmostEqual(difference,.36,places=5)

    def test_bootstrap_refits_the_registered_specification(self):
        _,bands=simultaneous_intervals(self.rows,FrozenPolicy({}, {'fixed:'+A_LOW:1.}),probes(),
                                      replicates=19,seed=54,inference_spec='nonlinear_modifier')
        self.assertEqual(bands['target']['inference_basis'],'nonlinear_modifier')
        self.assertEqual(bands['completed']+len(bands['failures']),19)

    def test_unknown_inference_basis_fails(self):
        with self.assertRaises(ValueError):
            InferenceDesign.fit(self.rows,'choose_on_test')


class RevisionProtocolTests(unittest.TestCase):
    def test_fresh_schedules_cannot_reuse_previous_or_support_data(self):
        for kwargs in ({'seed':20261001},{'support_seed':20261117},{'seed':20261001+100003}):
            with self.assertRaisesRegex(ValueError,'fresh'):
                RevisionProtocol(**kwargs)

    def test_manifest_does_not_generate_a_cohort(self):
        with patch.object(Scenario,'cohort',side_effect=AssertionError('premature data')):
            m=RevisionProtocol().manifest()
        self.assertFalse(m['outcome_driven_selection'])
        self.assertEqual(m['primary_specification'],'nonlinear_modifier')
        self.assertEqual(len(m['inference_specifications']['nonlinear_modifier']),13)

    def test_identical_prepared_policy_is_used_for_every_variant(self):
        prepared=object()
        with patch('treatmentrx.feedback.uncertainty_revision.prepare_replication',return_value=prepared) as prepare:
            with patch('treatmentrx.feedback.uncertainty_revision._replication',return_value={}) as evaluate:
                paired_replication((RevisionProtocol(),'baseline',0))
        self.assertEqual(prepare.call_count,1)
        self.assertEqual([call.args[0].inference_spec for call in evaluate.call_args_list],list(INFERENCE_SPECS))
        self.assertTrue(all(call.args[3] is prepared for call in evaluate.call_args_list))

    def test_protocol_precedes_workers_and_overwrite_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'v2.html'
            def stop(*args,**kwargs):
                manifest=json.loads(path.with_suffix('.protocol.json').read_text())
                self.assertIn('source_hashes',manifest)
                raise RuntimeError('stop before data')
            with patch('treatmentrx.feedback.uncertainty_revision.ProcessPoolExecutor',side_effect=stop):
                with self.assertRaises(RuntimeError):
                    run_revision(RevisionProtocol(),path)
            with self.assertRaisesRegex(ValueError,'fresh output'):
                run_revision(RevisionProtocol(),path)


class DoseSupportTests(unittest.TestCase):
    def test_count_requirement_matches_exact_small_binomial(self):
        n=minimum_binomial_n(.2,target=5,confidence=.95)
        def success(n):
            return 1-sum(math.comb(n,k)*.2**k*.8**(n-k) for k in range(5))
        self.assertGreaterEqual(success(n),.95)
        self.assertLess(success(n-1),.95)

    def test_rarer_dose_requires_more_patients(self):
        self.assertGreater(minimum_binomial_n(.01),minimum_binomial_n(.1))
        self.assertEqual(minimum_binomial_n(1.),65)
        with self.assertRaises(ValueError):
            minimum_binomial_n(0.)

    def test_multiplier_preserves_safety_and_normalization(self):
        for m in (.02,.1,1.):
            s=Scenario('baseline',high_dose_multiplier=m)
            p=s.probabilities(probes()[2][1],0)
            self.assertEqual(p[A_HIGH],0.)
            self.assertAlmostEqual(sum(p.values()),1.)
        with self.assertRaises(ValueError):
            Scenario('baseline',high_dose_multiplier=0.)

    def test_rare_dose_counts_and_local_support_are_retained(self):
        protocol=RevisionProtocol(support_replications=2)
        rows=[support_replication((protocol,120,.02,i)) for i in range(2)]
        summary=summarize_support(rows)
        self.assertEqual(len(summary['counts']),6)
        self.assertEqual(len(summary['per_probe']),6)
        self.assertEqual(summary['point_fit_availability']['events'],0)
        self.assertFalse(summary['clinical_release'])
        action=summary['per_probe']['high_activity:stage-0']['actions'][A_HIGH]
        self.assertLess(action['true_propensity_diagnostic'],.05)
        self.assertEqual(action['support_rate']['events'],0)
