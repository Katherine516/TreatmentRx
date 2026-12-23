"""Honest complexity selection, overlap auditing, and resumable v3 pipeline."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.inference_selection import select_inference_specification, design_diagnostics
from treatmentrx.estimation.policy_evaluation import FrozenPolicy, fit_policy_evaluation
from treatmentrx.estimation.regimen_study import fit_propensities
from treatmentrx.feedback.uncertainty_validation import (
    ValidationProtocol, _replication, probe_support, probes, split_patients,
)
from treatmentrx.feedback.uncertainty_v3 import V3Protocol, run_v3, _overlap_dataset, _summarize_overlap
from treatmentrx.simulation.dose_cohort import A_LOW, A_HIGH, B
from treatmentrx.simulation.uncertainty_scenarios import Scenario


class LeanModifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort=Scenario('omitted_modifier').cohort(600,331)

    def test_lean_basis_has_essential_modifier_and_eight_terms(self):
        design=InferenceDesign.fit(self.cohort,'linear_modifier')
        self.assertEqual(len(design.free_names),8)
        self.assertIn('modifier',design.free_names)
        self.assertNotIn('activity_squared',design.free_names)
        self.assertIn('modifier',design.support_names)
        with self.assertRaisesRegex(ValueError,'modifier'):
            design.free(dict(probes()[0][1],modifier=None))

    def test_lean_basis_recovers_recorded_terminal_effect(self):
        scenario=Scenario('omitted_modifier')
        patients=[replace(p,stages=tuple(replace(s,outcome=scenario.reward(s.features,s.arm))
                 for s in p.stages)) for p in self.cohort]
        model=fit_policy_evaluation(patients,FrozenPolicy({}, {'fixed:'+A_LOW:1.}),
                                    inference_spec='linear_modifier')
        features=probes()[0][1]
        other=dict(features,modifier=-1.)
        contrast=lambda f: model.values(f,1)[B]-model.values(f,1)[A_LOW]
        self.assertAlmostEqual(contrast(features)-contrast(other),.36,places=5)

    def test_selection_uses_development_patients_and_reported_losses(self):
        development,inference,_=split_patients(self.cohort,9)
        selected,record=select_inference_specification(development)
        self.assertIn(selected,('linear_modifier','nonlinear_modifier'))
        self.assertEqual(record['patients'],len(development))
        self.assertTrue(record['selection_support_passed'])
        self.assertTrue(all(x is not None for x in record['mean_loss'].values()))
        self.assertFalse(record['clinical_release'])
        # Outcomes outside development do not enter this function or its score.
        changed=[replace(p,stages=tuple(replace(s,outcome=1000.) for s in p.stages)) for p in inference]
        self.assertTrue(changed)
        self.assertEqual((selected,record),select_inference_specification(development))

    def test_each_action_and_stage_has_count_and_condition_diagnostic(self):
        rows=design_diagnostics(self.cohort,'linear_modifier')
        self.assertEqual(len(rows),6)
        self.assertTrue(all(row['terms']==8 and row['count']>8 for row in rows.values()))
        self.assertTrue(all('gram_condition_inf' in row for row in rows.values()))

    def test_selected_basis_is_recorded_without_clinical_release(self):
        protocol=ValidationProtocol(patients=120,replications=2,bootstrap=19,seed=8501,
                                    scenarios=('baseline',),inference_spec='selected_modifier',
                                    overlap_rule='wilson_local')
        row=_replication(protocol,'baseline',0)
        self.assertIn(row['selected_inference_spec'],('linear_modifier','nonlinear_modifier'))
        self.assertIn('inference_design_diagnostics',row)
        self.assertFalse(row.get('clinical_release',False))


class OverlapAuditTests(unittest.TestCase):
    def test_wilson_screen_can_only_reduce_raw_clearance(self):
        cohort=Scenario('baseline',high_dose_multiplier=.1).cohort(600,29)
        _,inference,_=split_patients(cohort,36)
        props=fit_propensities(inference)
        model=type('ProbeModel',(),{'design':InferenceDesign.fit(inference,'linear_modifier')})()
        for _,features,stage in probes():
            raw=probe_support(inference,props,model,features,stage,'raw')
            wilson=probe_support(inference,props,model,features,stage,'wilson_local')
            self.assertTrue(all(not passed or raw[a] for a,passed in wilson.items()))

    def test_false_clearance_is_counted_per_dataset(self):
        protocol=V3Protocol(pilot_replications=2,pilot_bootstrap=19,
                            overlap_replications=2,locked_replications=2,locked_bootstrap=19)
        rows=[_overlap_dataset((protocol,6000,.1,i)) for i in range(2)]
        result=_summarize_overlap(rows)
        for rule in ('raw','wilson_local'):
            self.assertEqual(result['rules'][rule]['any_false_clear']['n'],2)
        self.assertLessEqual(result['rules']['wilson_local']['any_false_clear']['events'],
                             result['rules']['raw']['any_false_clear']['events'])
        self.assertFalse(result['clinical_release'])


class V3ProtocolTests(unittest.TestCase):
    def test_protocol_is_data_free_and_seeds_are_disjoint(self):
        with patch.object(Scenario,'cohort',side_effect=AssertionError('data before protocol')):
            manifest=V3Protocol().manifest()
        self.assertEqual(manifest['locked_minimum'],
                         '200 datasets/scenario and 499 trajectory bootstrap draws per available dataset')
        for change in ({'pilot_seed':20261001},{'locked_seed':20261117},
                       {'overlap_seed':20270123},{'pilot_sizes':(600,600)}):
            with self.assertRaises(ValueError):
                V3Protocol(**change)

    def test_small_complete_run_and_resume_guard(self):
        protocol=V3Protocol(pilot_scenarios=('baseline',),pilot_sizes=(600,),
            pilot_replications=2,pilot_bootstrap=19,overlap_sizes=(600,),
            overlap_multipliers=(.1,),overlap_replications=2,
            locked_scenarios=('baseline',),locked_replications=2,locked_bootstrap=19)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'v3.html'
            result=run_v3(protocol,path,workers=1)
            self.assertEqual(result['status'],'completed')
            self.assertFalse(result['assessment_sized'])
            self.assertFalse(result['clinical_release'])
            self.assertEqual(len(result['pilot']['baseline:n=600']['replications']),2)
            self.assertEqual(len(result['locked']['baseline']['replications']),2)
            self.assertTrue(path.exists())
            saved=json.loads(path.with_suffix('.protocol.json').read_text())
            self.assertIn('source_hashes',saved)
            with self.assertRaises(ValueError):
                run_v3(protocol,path,workers=1,resume=True)
