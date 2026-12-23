from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from treatmentrx.estimation.assignment_calibration import AssignmentSpec
from treatmentrx.estimation.policy_evaluation import FrozenPolicy, fit_policy_evaluation
from treatmentrx.estimation.sequential_selection import contrast_loss, contrast_pseudo_values, select_sequential_specification
from treatmentrx.feedback.continuation_diagnostics import COMPONENTS, decompose_at, diagnose_boundary
from treatmentrx.feedback.contrast_revision import ContrastProtocol, run_revision, _paired
from treatmentrx.feedback.uncertainty_validation import ValidationProtocol, probes
from treatmentrx.simulation.dose_cohort import A_LOW, A_HIGH, B
from treatmentrx.simulation.uncertainty_scenarios import Scenario, TRANSITIONS


class ContrastScoreTests(unittest.TestCase):
    def setUp(self):
        self.p={A_LOW:.2,A_HIGH:.3,B:.5}
        self.q={A_LOW:.4,A_HIGH:.8,B:1.}
        self.m={A_LOW:.6,A_HIGH:.6,B:.6}

    def test_correct_assignment_recovers_every_action_with_wrong_working_mean(self):
        scores={a:contrast_pseudo_values(self.q[a],a,self.p,self.m) for a in self.p}
        for action in self.p:
            self.assertAlmostEqual(sum(self.p[a]*scores[a][action] for a in self.p),self.q[action])

    def test_correct_mean_recovers_values_with_wrong_assignment(self):
        wrong={A_LOW:.4,A_HIGH:.4,B:.2}
        for a in self.p:
            self.assertEqual(contrast_pseudo_values(self.q[a],a,wrong,self.q),self.q)

    def test_expected_risk_difference_is_true_contrast_risk_difference(self):
        other={a:q+.2*(a==B) for a,q in self.q.items()}
        expected=sum(self.p[a]*(contrast_loss(other,contrast_pseudo_values(self.q[a],a,self.p,self.m))-
            contrast_loss(self.q,contrast_pseudo_values(self.q[a],a,self.p,self.m))) for a in self.p)
        self.assertAlmostEqual(expected,contrast_loss(other,self.q))

    def test_common_shifts_do_not_change_contrast_risk(self):
        target=contrast_pseudo_values(self.q[B],B,self.p,self.m)
        shifted=contrast_pseudo_values(self.q[B]+7,B,self.p,{a:x+7 for a,x in self.m.items()})
        self.assertAlmostEqual(contrast_loss(self.q,target),contrast_loss({a:x-19 for a,x in self.q.items()},shifted))

    def test_unsupported_missing_nonfinite_and_mismatched_menus_rejected(self):
        for p in ({A_LOW:.01,A_HIGH:.49,B:.5},{A_LOW:.2,B:.8},{**self.p,B:float('nan')},{**self.p,B:.6}):
            with self.assertRaises(ValueError): contrast_pseudo_values(.8,B,p,self.m)
        with self.assertRaises(ValueError): contrast_loss(self.q,{B:1.})
        with self.assertRaises(ValueError): contrast_loss({**self.q,B:float('nan')},self.q)


class ContrastSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=Scenario('baseline').cohort(600,748771)
        cls.policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        cls.specs=(AssignmentSpec(.25,1.5),AssignmentSpec(.25,1.5))

    def test_selector_is_honest_and_cannot_read_oracle(self):
        changed=[replace(p,stages=tuple(replace(s,propensity=float('nan')) for s in p.stages)) for p in self.rows]
        with patch.object(Scenario,'reward',side_effect=AssertionError('oracle')), \
             patch.object(Scenario,'transition',side_effect=AssertionError('oracle')):
            selected,report=select_sequential_specification(changed,self.policy,mode='contrast',assignment_specs=self.specs)
        self.assertEqual(report['objective'],'dose_contrast')
        self.assertTrue(report['selection_support_passed'])
        self.assertIn(selected,report['candidates'])
        self.assertEqual(set(report['mean_loss']),set(report['mean_value_loss']))
        for fold in report['folds']:
            self.assertEqual(fold['contrast_nuisance']['training_ids'],fold['training_ids'])
            self.assertEqual(fold['boundary_transition_training_ids'],fold['training_ids'])
            self.assertFalse(set(fold['training_ids'])&set(fold['heldout_ids']))
            for inner in fold['nuisance_folds']:
                self.assertLessEqual(set(inner['training_ids']+inner['heldout_ids']),set(fold['training_ids']))

    def test_failed_contrast_folds_are_retained(self):
        with patch('treatmentrx.estimation.sequential_selection.cross_fitted_targets',side_effect=ValueError('no support')):
            _,report=select_sequential_specification(self.rows,self.policy,mode='contrast',assignment_specs=self.specs)
        self.assertFalse(report['selection_support_passed'])
        self.assertTrue(all(len(f)==3 for f in report['failures'].values()))
        self.assertTrue(all(x is None for x in report['mean_loss'].values()))

    def test_existing_value_mode_objective_is_unchanged(self):
        _,report=select_sequential_specification(self.rows,self.policy,mode='boundary',assignment_specs=self.specs)
        self.assertEqual(report['objective'],'action_balanced_value')
        self.assertEqual(report['mean_loss'],report['mean_value_loss'])
        self.assertTrue(all('contrast_nuisance' not in f for f in report['folds']))


class DiagnosisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario=Scenario('baseline')
        cls.rows=cls.scenario.cohort(600,748771)
        cls.policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        cls.model=fit_policy_evaluation(cls.rows,cls.policy,inference_spec='switching_continuation',
            assignment_specs=(AssignmentSpec(.25,1.5),AssignmentSpec(.25,1.5)))

    def test_factorial_components_close_for_every_probe_contrast(self):
        for _,x,j in probes():
            if j: continue
            truth=self.scenario.true_values(self.policy,x,0)
            estimates=self.model.values(x,0)
            for row in decompose_at(self.model.component,self.scenario,x):
                errors=row['errors']; a,b=row['action'],row['comparator']
                self.assertAlmostEqual(sum(errors[k] for k in COMPONENTS[:-1]),errors['total'])
                self.assertAlmostEqual(errors['total'],(estimates[a]-estimates[b])/2-(truth[a]-truth[b]))

    def test_exact_oracle_components_have_zero_error(self):
        scenario=self.scenario; policy=self.policy; x=probes()[0][1]
        terminal=SimpleNamespace(values=lambda h:{a:scenario.reward(h,a) for a in (A_LOW,A_HIGH,B)})
        transition=SimpleNamespace(histories=lambda h,a:[(w,scenario.transition(h,a,z)) for z,w in TRANSITIONS])
        component=SimpleNamespace(transition=transition,terminal=terminal,policy=policy,
            design=SimpleNamespace(free=lambda h:[1.]),parameters={a:[scenario.reward(x,a)] for a in (A_LOW,A_HIGH,B)},
            values=lambda h:{a:2*v for a,v in scenario.true_values(policy,h,0).items()})
        component.continuation=lambda h,a:sum(w*scenario.reward(v,policy(v,1)) for w,v in transition.histories(h,a))
        for row in decompose_at(component,scenario,x):
            self.assertTrue(all(abs(v)<1e-12 for v in row['errors'].values()))

    def test_diagnostic_disjointness_and_failure_accounting(self):
        with self.assertRaisesRegex(ValueError,'independent'):
            diagnose_boundary(self.model,self.scenario,self.rows,probes())
        patients=[replace(p,patient_index=900000+i) for i,p in enumerate(self.rows[:12])]
        report=diagnose_boundary(self.model,self.scenario,patients,probes())
        self.assertEqual(report['overall']['attempted_patients'],12)
        self.assertEqual(report['overall']['available_patients']+len(report['overall']['failures']),12)
        self.assertFalse(report['clinical_release'])
        with patch('treatmentrx.feedback.continuation_diagnostics.decompose_at',side_effect=ValueError('unsupported')):
            failed=diagnose_boundary(self.model,self.scenario,patients,probes())
        self.assertEqual(len(failed['overall']['failures']),12)
        self.assertIsNone(failed['overall']['rms_error']['total'])


class ContrastProtocolTests(unittest.TestCase):
    def protocol(self):
        return ContrastProtocol(61440,'test-protocol','test-result',True)

    def test_opt_in_and_independent_seed_schedules(self):
        self.assertEqual(ValidationProtocol().inference_spec,'linear')
        self.assertTrue(ValidationProtocol(inference_spec='selected_contrast',profile_checks=True).profile_checks)
        self.assertFalse(self.protocol().manifest()['clinical_release'])
        with self.assertRaisesRegex(ValueError,'overlap'):
            replace(self.protocol(),audit_seed=self.protocol().seed+100003).manifest()

    def test_protocol_and_snapshot_precede_data_and_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'contrast.html'
            def stop(*args,**kwargs):
                report=json.loads(path.with_suffix('.protocol.json').read_text())
                self.assertIn('estimation/sequential_selection.py',report['source_hashes'])
                self.assertTrue(path.with_suffix('.source.tar.gz').exists())
                raise RuntimeError('before data')
            with patch('treatmentrx.feedback.contrast_revision.ProcessPoolExecutor',side_effect=stop):
                with self.assertRaisesRegex(RuntimeError,'before data'): run_revision(self.protocol(),path)
            with self.assertRaisesRegex(ValueError,'fresh'): run_revision(self.protocol(),path)

    def test_paired_procedures_share_data_and_oracle_diagnosis_runs_last(self):
        patients=Scenario('baseline').cohort(3,1717)
        prepared=([patients[0]],[patients[1]],[patients[2]],None,None,None,None,object(),None)
        events=[]
        def evaluate(config,scenario,index,shared,*,audit_override):
            self.assertIs(shared,prepared)
            self.assertEqual(len(audit_override),3)
            self.assertTrue(all(p.patient_index>=40000000 for p in audit_override))
            events.append(config.inference_spec)
            return dict(assignment_specifications=[dict(ridge=.25,temperature=1.)]*2)
        def diagnose(model,scenario,final,probe,*,forbidden_ids):
            self.assertEqual(events,['selected_boundary','selected_contrast'])
            self.assertEqual(final,[patients[2]])
            self.assertIn(patients[0].patient_index,forbidden_ids)
            self.assertIn(40000000,forbidden_ids)
            return dict(status='test')
        with patch('treatmentrx.feedback.contrast_revision.prepare_replication',return_value=prepared) as prepare, \
             patch.object(Scenario,'cohort',return_value=patients), \
             patch('treatmentrx.feedback.contrast_revision._replication',side_effect=evaluate) as evaluate_mock, \
             patch('treatmentrx.feedback.contrast_revision.fit_policy_evaluation',return_value=object()), \
             patch('treatmentrx.feedback.contrast_revision.diagnose_boundary',side_effect=diagnose):
            result=_paired((self.protocol(),'baseline',0))
        self.assertEqual(prepare.call_count,1)
        self.assertIs(evaluate_mock.call_args_list[0].kwargs['audit_override'],evaluate_mock.call_args_list[1].kwargs['audit_override'])
        self.assertEqual(result['diagnosis']['status'],'test')


if __name__=='__main__':
    unittest.main()
