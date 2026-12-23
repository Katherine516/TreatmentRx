"""Assignment-only selection, honest profile checks and fail-closed routing."""
from __future__ import annotations

import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from treatmentrx.estimation.assignment_calibration import (
    AssignmentSpec, fit_assignment, probability_scores, rescale_probabilities,
    select_assignment_specifications,
)
from treatmentrx.estimation.policy_evaluation import FrozenPolicy, simultaneous_intervals
from treatmentrx.estimation.profile_adequacy import ProfileCheckSpec, local_contrast_checks
from treatmentrx.feedback.assignment_profiles import AssignmentProfileProtocol, run_study
from treatmentrx.feedback.uncertainty_validation import (
    ValidationProtocol, _run_replication, assignment_diagnostics, probes,
)
from treatmentrx.simulation.dose_cohort import A_LOW, A_HIGH, B, ARMS
from treatmentrx.simulation.uncertainty_scenarios import Scenario


class AssignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=Scenario("baseline").cohort(240,718392)

    def test_scaling_preserves_structural_zeros_without_flooring(self):
        raw={A_LOW:.99,A_HIGH:.01,B:0.}
        scaled=rescale_probabilities(raw,1.5)
        self.assertEqual(scaled[B],0.)
        self.assertAlmostEqual(sum(scaled.values()),1.)
        self.assertLess(scaled[A_HIGH],.05)
        self.assertEqual(rescale_probabilities(raw,1.),raw)

    def test_spec_validation(self):
        for value in (0,-1,float('nan'),float('inf'),True):
            with self.assertRaises(ValueError):
                AssignmentSpec(temperature=value)

    def test_observed_label_scores(self):
        probabilities={a:1/3 for a in ARMS}
        scores=probability_scores([(1,A_LOW,probabilities)])
        self.assertAlmostEqual(scores['log_loss'],math.log(3))
        self.assertAlmostEqual(scores['brier'],2/3)
        self.assertEqual(sum(c['count'] for c in scores['reliability'][A_LOW]),1)

    def test_assignment_fit_ignores_rewards_and_oracle_probability(self):
        changed=[replace(p,stages=tuple(replace(s,outcome=float('nan'),propensity=float('nan')) for s in p.stages)) for p in self.rows]
        with patch.object(Scenario,'probabilities',side_effect=AssertionError('oracle')):
            first=fit_assignment(self.rows,0,AssignmentSpec())
            second=fit_assignment(changed,0,AssignmentSpec())
        self.assertEqual(first.probabilities(probes()[0][1]),second.probabilities(probes()[0][1]))

    def test_nested_selection_is_patient_disjoint_and_ignores_rewards(self):
        # Reduced grid tests the real nested fitting path without repeating all
        # nine settings in every unit-test run. The study uses the full grid.
        changed=[replace(p,stages=tuple(replace(s,outcome=float('nan'),propensity=float('nan')) for s in p.stages)) for p in self.rows]
        with patch('treatmentrx.estimation.assignment_calibration.RIDGES',(.25,)), patch('treatmentrx.estimation.assignment_calibration.TEMPERATURES',(1.,)):
            selected,report=select_assignment_specifications(changed)
        self.assertEqual(selected,(AssignmentSpec(),AssignmentSpec()))
        self.assertTrue(report['support_passed'])
        for stage in report['stages']:
            seen=[]
            for fold in stage['nested_folds']:
                self.assertFalse(set(fold['training_ids']) & set(fold['heldout_ids']))
                seen.extend(fold['heldout_ids'])
            self.assertEqual(sorted(seen),report['patients'])
            self.assertEqual(stage['nested_selected_scores']['patients'],len(self.rows))

    def test_missing_dose_retains_all_failed_folds(self):
        rows=[p for p in self.rows if all(s.arm != A_HIGH for s in p.stages)]
        _,report=select_assignment_specifications(rows)
        self.assertFalse(report['support_passed'])
        for stage in report['stages']:
            self.assertIsNone(stage['nested_selected_scores'])
            self.assertEqual(len(stage['failures']),3)
            self.assertTrue(all(len(c['failures'])==3 for c in stage['candidates']))

    def test_probability_audit_counts_both_false_clearance_and_rejection(self):
        rare=Scenario('rare_high_dose')
        models=[SimpleNamespace(probabilities=lambda x:{a:1/3 for a in ARMS})]*2
        audit=assignment_diagnostics(self.rows,models,rare)
        self.assertGreater(audit[0]['truly_low_pairs'],0)
        self.assertEqual(audit[0]['false_clear_pairs'],audit[0]['truly_low_pairs'])
        low=[SimpleNamespace(probabilities=lambda x:{A_LOW:.4995,A_HIGH:.001,B:.4995})]*2
        audit=assignment_diagnostics(self.rows,low,Scenario('baseline'))
        self.assertGreater(audit[0]['false_reject_pairs'],0)

    def test_bootstrap_freezes_hyperparameters_but_refits_coefficients(self):
        import treatmentrx.estimation.assignment_calibration as assignment
        policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        specs=(AssignmentSpec(1.,1.5),AssignmentSpec(1.,.75))
        rows=Scenario('baseline').cohort(600,902883)
        with patch.object(assignment,'fit_assignment',wraps=assignment.fit_assignment) as fit:
            model,bands=simultaneous_intervals(rows,policy,probes(),replicates=19,seed=779,
                inference_spec='stable_linear',assignment_specs=specs)
        self.assertIsNotNone(model)
        self.assertGreaterEqual(fit.call_count,20)
        self.assertTrue(all(call.args[2]==specs[1] for call in fit.call_args_list))
        unique_counts=[len({p.patient_index for p in call.args[0]}) for call in fit.call_args_list]
        self.assertGreater(len(set(unique_counts)),1)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.x=probes()[0][1]
        self.policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        self.models=[SimpleNamespace(patient_ids=frozenset(),probabilities=lambda x:{a:1/3 for a in ARMS})]*2
        self.model=SimpleNamespace(fitted_patient_ids=frozenset(),policy_fingerprint=self.policy.fingerprint,
            design=SimpleNamespace(support_names=tuple(self.x),support_vector=lambda x:list(x.values())),
            values=lambda x,j:{a:0. for a in ARMS})
        template=Scenario('baseline').cohort(1,7791)[0]
        self.rows=[replace(template,patient_index=i,stages=(
            replace(template.stages[0],features=dict(self.x),arm=ARMS[i//8],outcome=0.),
            replace(template.stages[1],features=dict(self.x),arm=A_LOW,outcome=0.))) for i in range(24)]

    def check(self,rows=None,**kwargs):
        return local_contrast_checks(self.model,self.policy,self.rows if rows is None else rows,
            self.models,[('profile',self.x,0)],**kwargs)['profiles']['profile']

    def test_precise_equivalent_contrasts_pass(self):
        result=self.check()
        self.assertEqual(result['status'],'passed')
        self.assertEqual(len(result['contrasts']),3)

    def test_detected_bias_requires_review(self):
        rows=[replace(p,stages=(replace(p.stages[0],outcome=.2 if p.stages[0].arm==B else 0.),p.stages[1])) for p in self.rows]
        result=self.check(rows)
        self.assertEqual(result['status'],'detected_bias')
        self.assertFalse(result['passed'])

    def test_nonsignificant_imprecise_contrasts_do_not_pass(self):
        rows=[replace(p,stages=(replace(p.stages[0],outcome=(-1.)**p.patient_index),p.stages[1])) for p in self.rows]
        result=self.check(rows)
        self.assertEqual(result['status'],'inconclusive')
        self.assertFalse(result['passed'])

    def test_missing_comparator_is_not_dropped(self):
        result=self.check(self.rows[:16])
        self.assertEqual(result['status'],'unsupported')
        self.assertEqual(result['required_comparators'],list(ARMS))
        self.assertEqual(result['actions'][B]['count'],0)

    def test_same_sex_modifier_and_menu_neighborhood(self):
        changed=[replace(p,stages=(replace(p.stages[0],features=dict(self.x,modifier=-1.)),p.stages[1])) for p in self.rows]
        self.assertEqual(self.check(changed)['nearby_patients'],0)

    def test_reused_patient_or_policy_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'overlap'):
            self.check(forbidden_ids=[0])
        self.model.fitted_patient_ids={0}
        with self.assertRaisesRegex(ValueError,'overlap'):
            self.check()
        self.model.fitted_patient_ids=set()
        self.models[0].patient_ids={0}
        with self.assertRaisesRegex(ValueError,'overlaps assignment'):
            self.check()
        self.models[0].patient_ids=set()
        self.model.policy_fingerprint='changed'
        with self.assertRaisesRegex(ValueError,'mismatch'):
            self.check()

    def test_no_dropping_unsupported_patient_in_neighborhood(self):
        self.models[0].probabilities=lambda x:{A_LOW:.495,A_HIGH:.01,B:.495}
        result=self.check()
        self.assertEqual(result['status'],'unsupported')
        self.assertIn('Unsupported propensity',result['reason'])


class ProtocolTests(unittest.TestCase):
    def test_profile_guard_first_stage_only_and_partitions_disjoint(self):
        config=ValidationProtocol(patients=240,replications=2,bootstrap=19,inference_spec='selected_stable',profile_checks=True)
        rows=Scenario('baseline').cohort(240,7765)
        policy=FrozenPolicy({}, {'fixed:'+A_LOW:1.})
        assignment=SimpleNamespace(patient_ids=frozenset(range(120,192)),probabilities=lambda x:{a:1/3 for a in ARMS})
        model=SimpleNamespace(values=lambda x,j:{a:0. for a in ARMS})
        prepared=(rows[:120],rows[120:192],rows[192:],'fixed:'+A_LOW,policy.weights,
            {'fixed:'+A_LOW:{'selection_support_passed':True}}, {},policy,[assignment]*2)
        audit=dict(profiles={n:dict(status='inconclusive',passed=False) for n,x,j in probes() if j==0})
        with patch('treatmentrx.estimation.assignment_calibration.fit_assignment',return_value=assignment), \
             patch('treatmentrx.estimation.sequential_selection.select_sequential_specification',return_value=('stable_linear',{'selection_support_passed':True})), \
             patch('treatmentrx.feedback.uncertainty_validation.simultaneous_intervals',return_value=(model,{'methods':{}})), \
             patch('treatmentrx.estimation.profile_adequacy.local_contrast_checks',return_value=audit), \
             patch('treatmentrx.feedback.uncertainty_validation.evaluate_policy',return_value={'scores':[],'path_weights':[]}), \
             patch('treatmentrx.feedback.uncertainty_validation.probe_support',return_value={a:True for a in ARMS}), \
             patch('treatmentrx.feedback.uncertainty_validation.minimum_benefit_rule',return_value=dict(status='research_recommend',candidate=A_LOW,clinical_authorization=False)):
            result=_run_replication(config,'baseline',0,prepared)
        partitions=list(result['partitions'].values())
        self.assertEqual(sum(map(len,partitions)),240)
        for i,ids in enumerate(partitions):
            self.assertTrue(all(not set(ids)&set(other) for other in partitions[:i]))
        self.assertEqual(len(result['partitions']['profile_audit']),24)
        for method in result['methods'].values():
            for p in method['probes']:
                self.assertEqual(p['decision']['status'],'review' if p['stage']==0 else 'research_recommend')
                self.assertEqual(p['decision_before_profile_check']['status'],'research_recommend')

    def test_protocol_rejects_historical_seeds_and_wrong_selectors(self):
        with self.assertRaisesRegex(ValueError,'Fresh seeds'):
            AssignmentProfileProtocol(seed=20341013).manifest()
        with self.assertRaisesRegex(ValueError,'stable sequential'):
            ValidationProtocol(profile_checks=True)
        manifest=AssignmentProfileProtocol().manifest()
        self.assertFalse(manifest['clinical_release'])
        self.assertIn('10% profile audit',manifest['validation']['split'])

    def test_existing_reports_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'report.html'
            path.write_text('preserve')
            with self.assertRaisesRegex(ValueError,'fresh'):
                run_study(AssignmentProfileProtocol(),path)
            self.assertEqual(path.read_text(),'preserve')


if __name__ == '__main__':
    unittest.main()
