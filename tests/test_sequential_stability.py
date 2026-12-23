"""Intermediate interactions, partial pooling and independent comparisons."""
from __future__ import annotations

import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from treatmentrx.estimation.policy_evaluation import FrozenPolicy, simultaneous_intervals
from treatmentrx.estimation.sequential_selection import select_sequential_specification
from treatmentrx.estimation.sequential_value import ContinuationDesign, fit_first_stage, fit_terminal_nuisance
from treatmentrx.feedback.sequential_stability import StabilityProtocol, _ablation, run_stability, summarize_ablation
from treatmentrx.feedback.uncertainty_validation import failure_result, probes
from treatmentrx.simulation.dose_cohort import ARMS, A_LOW, A_HIGH, B
from treatmentrx.simulation.uncertainty_scenarios import Scenario


class StableRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = Scenario('omitted_modifier').cohort(600, 6013917)

    def test_candidate_dimensions_and_predecision_only_preprocessing(self):
        changed = [replace(p, stages=(p.stages[0], replace(p.stages[1],
            features=dict(p.stages[1].features, activity=999.)))) for p in self.rows]
        for spec, width in (('stable_linear', 8), ('stable_interaction', 14), ('stable_spline', 30)):
            design = ContinuationDesign.fit(self.rows, spec)
            self.assertEqual(design, ContinuationDesign.fit(changed, spec))
            self.assertEqual(len(design.free_names), width)
            self.assertEqual(len(design.free(probes()[0][1])), width)
            self.assertIn('modifier', design.free_names)
        names = ContinuationDesign.fit(self.rows, 'stable_interaction').free_names
        self.assertIn('activity_x_modifier', names)
        self.assertNotIn('activity_squared', names)

    def test_interaction_model_recovers_a_delayed_modifier_target(self):
        def target(p):
            s=p.stages[0]; x=s.features
            return 1. + (.6*x['activity']*x['modifier'] if s.arm == B else 0.)
        models = {}
        targets = {p.patient_index: target(p) for p in self.rows}
        for spec in ('stable_linear', 'stable_interaction'):
            design, parameters, _ = fit_first_stage(self.rows, spec, targets)
            models[spec] = (design, parameters)
        heldout = Scenario('baseline').cohort(300, 902771)
        losses = {}
        for spec, (design, parameters) in models.items():
            losses[spec] = sum((target(p)-sum(x*b for x,b in zip(
                design.free(p.stages[0].features), parameters[p.stages[0].arm])))**2 for p in heldout)/len(heldout)
        self.assertLess(losses['stable_interaction'], .05*losses['stable_linear'])

    def test_partial_pooling_can_fit_twelve_patients_in_one_dose(self):
        selected = []
        for action, n in zip(ARMS, (20,12,20)):
            selected.extend([p for p in self.rows if p.stages[1].arm==action][:n])
        with self.assertRaisesRegex(ValueError, 'Insufficient independent patients'):
            fit_terminal_nuisance(selected)
        fitted = fit_terminal_nuisance(selected, method='pooled')
        self.assertEqual(fitted.diagnostics['independent_counts'][A_HIGH], 12)
        self.assertEqual(fitted.diagnostics['total_coefficients'], 39)
        self.assertEqual(fitted.propensity.ridge, .25)
        self.assertTrue(all(math.isfinite(x) for x in fitted.values(probes()[0][1]).values()))

    def test_pooling_preserves_dose_intercepts_and_modifier_contrasts(self):
        def reward(s):
            return .5 + ({A_LOW:0., A_HIGH:.1, B:.2}[s.arm]) + (.18*s.features['modifier'] if s.arm==B else 0.)
        rows = [replace(p, stages=(p.stages[0], replace(p.stages[1], outcome=reward(p.stages[1])))) for p in self.rows]
        fitted = fit_terminal_nuisance(rows, method='pooled')
        x = probes()[0][1]
        high = fitted.values(dict(x,modifier=1.))
        low = fitted.values(dict(x,modifier=-1.))
        self.assertAlmostEqual(high[B]-high[A_LOW], .38, places=5)
        self.assertAlmostEqual(low[B]-low[A_LOW], .02, places=5)
        self.assertAlmostEqual(high[A_HIGH]-high[A_LOW], .1, places=5)

    def test_repeated_rare_patients_do_not_create_independent_support(self):
        rare = [p for p in self.rows if p.stages[1].arm==A_HIGH][:8]
        others = [p for p in self.rows if p.stages[1].arm!=A_HIGH]
        with self.assertRaisesRegex(ValueError, 'pooled terminal dose support'):
            fit_terminal_nuisance(others+rare*20, method='pooled')

    def test_missing_within_dose_modifier_variation_is_rejected(self):
        rows = [replace(p,stages=(p.stages[0],replace(p.stages[1],features=dict(p.stages[1].features,modifier=1.))))
                if p.stages[1].arm==A_HIGH else p for p in self.rows]
        with self.assertRaisesRegex(ValueError, 'within-dose modifier'):
            fit_terminal_nuisance(rows, method='pooled')

    def test_pooled_fit_does_not_use_oracle_rewards_or_propensities(self):
        changed = [replace(p,stages=tuple(replace(s,propensity=float('nan')) for s in p.stages)) for p in self.rows]
        with patch.object(Scenario,'reward',side_effect=AssertionError('oracle')):
            fit_terminal_nuisance(changed,method='pooled')

    def test_bootstrap_rebuilds_the_stabilized_nuisances(self):
        import treatmentrx.estimation.sequential_value as module
        policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        with patch.object(module,'fit_terminal_nuisance',wraps=module.fit_terminal_nuisance) as fit:
            _, bands=simultaneous_intervals(self.rows,policy,probes(),replicates=19,seed=190339,
                                            inference_spec='stable_interaction')
        self.assertGreaterEqual(fit.call_count,20)
        self.assertTrue(all(call.kwargs.get('method')=='pooled' for call in fit.call_args_list))
        self.assertEqual(bands['completed']+len(bands['failures']),19)
        self.assertFalse(bands['clinical_release'])


class StableSelectionTests(unittest.TestCase):
    def test_three_way_rule_prefers_intermediate_when_it_matches_rich(self):
        rows=Scenario('baseline').cohort(120,933117)
        policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        targets=lambda cohort,*args,**kwargs: ({p.patient_index:2. for p in cohort}, {})
        def fit(cohort,spec,target):
            value=0. if spec=='stable_linear' else 2.
            return SimpleNamespace(free=lambda x:[1.]),{a:[value] for a in ARMS},{}
        with patch('treatmentrx.estimation.sequential_selection.cross_fitted_targets',side_effect=targets), \
             patch('treatmentrx.estimation.sequential_selection.continuation_targets',side_effect=targets), \
             patch('treatmentrx.estimation.sequential_selection.fit_terminal_nuisance'), \
             patch('treatmentrx.estimation.sequential_selection.PropensityModel',return_value=SimpleNamespace(fit=SimpleNamespace(converged=True))), \
             patch('treatmentrx.estimation.sequential_selection.raw_probabilities',return_value={a:1/3 for a in ARMS}), \
             patch('treatmentrx.estimation.sequential_selection.fit_first_stage',side_effect=fit):
            selected, report=select_sequential_specification(rows,policy,mode='stable')
        self.assertEqual(selected,'stable_interaction')
        self.assertTrue(report['selection_support_passed'])
        self.assertEqual(report['nuisance_method'],'pooled')

    def test_stable_selection_retains_all_failed_folds(self):
        rows=Scenario('baseline').cohort(120,933117)
        with patch('treatmentrx.estimation.sequential_selection.cross_fitted_targets',side_effect=ValueError('support')):
            _,report=select_sequential_specification(rows,FrozenPolicy({}, {'fixed:'+A_LOW:1.}),mode='stable')
        self.assertFalse(report['selection_support_passed'])
        self.assertEqual(len(report['failures']),3)
        self.assertTrue(all(len(value)==3 for value in report['failures'].values()))


class StabilityProtocolTests(unittest.TestCase):
    def test_ablation_shares_policy_and_partitions(self):
        prepared=object()
        with patch('treatmentrx.feedback.sequential_stability.prepare_replication',return_value=prepared) as prepare, \
             patch('treatmentrx.feedback.sequential_stability._replication',return_value={}) as run:
            _ablation((StabilityProtocol(),600,'baseline',0))
        self.assertEqual(prepare.call_count,1)
        self.assertEqual(run.call_count,3)
        self.assertTrue(all(call.args[3] is prepared for call in run.call_args_list))

    def test_fresh_seeds_and_data_free_manifest(self):
        with patch.object(Scenario,'cohort',side_effect=AssertionError('data before protocol')):
            self.assertFalse(StabilityProtocol().manifest()['clinical_release'])
        for seed in (20330927,20330927+10000019,20270301):
            with self.assertRaisesRegex(ValueError,'Fresh'):
                StabilityProtocol(seed=seed).manifest()

    def test_manifest_precedes_workers_and_outputs_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/'study.html'
            def stop(*args,**kwargs):
                manifest=json.loads(output.with_suffix('.protocol.json').read_text())
                self.assertIn('estimation/stable_nuisance.py',manifest['source_hashes'])
                raise RuntimeError('before workers')
            with patch('treatmentrx.feedback.sequential_stability.ProcessPoolExecutor',side_effect=stop):
                with self.assertRaisesRegex(RuntimeError,'before workers'):
                    run_stability(StabilityProtocol(),output)
            with self.assertRaisesRegex(ValueError,'fresh'):
                run_stability(StabilityProtocol(),output)

    def test_failed_datasets_remain_in_denominators(self):
        config=StabilityProtocol().validation(600)
        failed=failure_result(config,0,ValueError('support'))
        result=summarize_ablation([{name:failed for name in ('previous','stabilized_pair','stabilized_library')}],config)
        self.assertEqual(result['common_point_fit_datasets'],0)
        for row in result['methods'].values():
            self.assertEqual(row['metrics']['split_bootstrap_max']['simultaneous_coverage']['n'],1)
            self.assertEqual(row['usable_inference'],0)


if __name__=='__main__':
    unittest.main()
