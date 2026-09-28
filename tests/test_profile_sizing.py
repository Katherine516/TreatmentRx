from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.policy_evaluation import FrozenPolicy
from treatmentrx.feedback.profile_audit_sizing import AuditSizingProtocol, _sizing_replication, summarize_sizes, run_sizing
from treatmentrx.simulation.dose_cohort import A_LOW, B
from treatmentrx.simulation.uncertainty_scenarios import Scenario


class AuditSizingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows=Scenario('baseline').cohort(600,92741)
        cls.pilot=dict(policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.}),model=None,assignment=None,
            design=InferenceDesign.fit([replace(p,stages=(p.stages[0],)) for p in rows],'linear_modifier'),
            metadata={'model_failure':'pilot unavailable'})
        cls.protocol=AuditSizingProtocol(sizes=(240,3840),scenarios=('baseline',),replications=2,audit_seed=843718)
        cls.result=_sizing_replication((cls.protocol,'baseline',0,cls.pilot))

    def test_controls_shift_known_contrast_without_changing_precision(self):
        correct=self.result['sizes']['3840']['correct_oracle_control']
        biased=self.result['sizes']['3840']['biased_oracle_control']
        checked=0
        for name,profile in correct.items():
            for a,b in zip(profile['contrasts'],biased[name]['contrasts']):
                shift=self.protocol.bias_per_visit*((a['comparator']==B)-(a['action']==B))
                self.assertAlmostEqual(b['estimated_local_bias']-a['estimated_local_bias'],shift)
                self.assertAlmostEqual(b['interval'][1]-b['interval'][0],a['interval'][1]-a['interval'][0])
                checked+=1
        self.assertEqual(checked,7)

    def test_missing_operational_model_is_retained(self):
        for size in self.result['sizes'].values():
            self.assertTrue(all(p['status']=='unsupported' for p in size['fitted_agent'].values()))
        self.assertGreaterEqual(self.result['audit_id_range'][0],10000000)

    def test_nested_sizes_keep_counts_monotone(self):
        a=self.result['sizes']['240']['correct_oracle_control']
        b=self.result['sizes']['3840']['correct_oracle_control']
        for name in a:
            self.assertLessEqual(a[name]['nearby_patients'],b[name]['nearby_patients'])

    def test_rare_dose_true_overlap_cannot_be_fixed_with_more_patients(self):
        row=_sizing_replication((replace(self.protocol,sizes=(240,)),'rare_high_dose',0,self.pilot))
        profiles=row['sizes']['240']['correct_oracle_control']
        self.assertEqual(profiles['high_activity']['status'],'unsupported')
        self.assertEqual(profiles['low_activity']['status'],'unsupported')

    def test_underpowered_monte_carlo_cannot_select_size(self):
        summary=summarize_sizes([self.result,self.result],self.protocol)
        self.assertIsNone(summary['selected_audit_size'])

    def test_protocol_and_overwrite_guards(self):
        for sizes in ((240,240),(960,240),(0,),(1000001,)):
            with self.assertRaises(ValueError):
                replace(self.protocol,sizes=sizes).manifest()
        with self.assertRaises(ValueError):
            replace(self.protocol,bias_per_visit=.01).manifest()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'report.html'
            path.write_text('preserve')
            with self.assertRaises(ValueError):
                run_sizing(self.protocol,path)
            self.assertEqual(path.read_text(),'preserve')


if __name__=='__main__':
    unittest.main()
