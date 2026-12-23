from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from treatmentrx.estimation.assignment_calibration import AssignmentSpec
from treatmentrx.estimation.policy_evaluation import FrozenPolicy, simultaneous_intervals
from treatmentrx.estimation.sequential_selection import select_sequential_specification
from treatmentrx.feedback.uncertainty_validation import ValidationProtocol, _run_replication, probes
from treatmentrx.feedback.switching_revision import from_sizing, SwitchingProtocol
from treatmentrx.simulation.dose_cohort import A_LOW
from treatmentrx.simulation.uncertainty_scenarios import Scenario


class BoundaryIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=Scenario('baseline').cohort(600,748771)
        cls.policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        cls.specs=(AssignmentSpec(.25,1.5),AssignmentSpec(.25,1.5))

    def test_bootstrap_refits_transition_and_preserves_frozen_policy(self):
        import treatmentrx.estimation.switching_continuation as module
        with patch.object(module,'fit_transition',wraps=module.fit_transition) as fit:
            model,bands=simultaneous_intervals(self.rows,self.policy,probes(),replicates=19,seed=948718,
                inference_spec='switching_continuation',assignment_specs=self.specs)
        self.assertEqual(model.target['inference_basis'],'switching_continuation')
        self.assertEqual(model.policy_fingerprint,self.policy.fingerprint)
        # A failed terminal/target fit can stop a resample before transition
        # learning. Every completed resample must have rebuilt its transition.
        self.assertGreaterEqual(fit.call_count,1+bands['completed'])
        self.assertLessEqual(fit.call_count,20)
        self.assertGreater(fit.call_count,1)
        self.assertGreater(len(set(len({p.patient_index for p in call.args[0]}) for call in fit.call_args_list)),1)
        self.assertEqual(bands['completed']+len(bands['failures']),19)

    def test_transition_learning_stays_inside_selection_folds(self):
        import treatmentrx.estimation.switching_continuation as module
        with patch.object(module,'fit_transition',wraps=module.fit_transition) as fit:
            selected,report=select_sequential_specification(self.rows,self.policy,mode='boundary',assignment_specs=self.specs)
        self.assertIn('switching_continuation',report['candidates'])
        self.assertIn(selected,report['candidates'])
        self.assertEqual(fit.call_count,3)
        for call,fold in zip(fit.call_args_list,report['folds']):
            ids={p.patient_index for p in call.args[0]}
            self.assertEqual(ids,set(fold['training_ids']))
            self.assertFalse(ids & set(fold['heldout_ids']))

    def test_external_audits_cannot_reuse_any_training_or_final_patient(self):
        config=ValidationProtocol(patients=240,replications=2,bootstrap=19,inference_spec='selected_stable',profile_checks=True)
        prepared=(self.rows[:120],self.rows[120:192],self.rows[192:240],None,None,None,None,None,None)
        for patient in (self.rows[0],self.rows[121],self.rows[200]):
            with self.assertRaisesRegex(ValueError,'Independent audit'):
                _run_replication(config,'baseline',0,prepared,audit_override=[patient])
        with self.assertRaisesRegex(ValueError,'Independent audit'):
            _run_replication(config,'baseline',0,prepared,audit_override=[self.rows[300]]*2)

    def test_completed_sizing_provenance_is_required(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'sizing.json'
            path.write_text(json.dumps({'status':'running'}))
            with self.assertRaisesRegex(ValueError,'complete'):
                from_sizing(path)
            manifest={'config':{'sizes':[240,960]}}
            manifest['protocol_hash']=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
            report=dict(status='completed_prospective_sizing_diagnostic',protocol=manifest,
                scenarios={'baseline':{'summary':{'selected_audit_size':None}}})
            path.write_text(json.dumps(report))
            protocol=from_sizing(path)
            self.assertEqual(protocol.audit_patients,960)
            self.assertFalse(protocol.audit_size_control_qualified)
            self.assertEqual(protocol.sizing_result_sha256,hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertFalse(protocol.manifest()['clinical_release'])

    def test_new_modes_remain_opt_in(self):
        self.assertEqual(ValidationProtocol().inference_spec,'linear')
        for name in ('selected_boundary','switching_continuation'):
            self.assertTrue(ValidationProtocol(inference_spec=name,profile_checks=True).profile_checks)
        selected,report=select_sequential_specification(self.rows,self.policy,mode='boundary_only',assignment_specs=self.specs)
        self.assertEqual(selected,'switching_continuation')
        self.assertEqual(report['candidates'],['switching_continuation'])
        self.assertEqual(len(report['folds']),3)


if __name__=='__main__':
    unittest.main()
