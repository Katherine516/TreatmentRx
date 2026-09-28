"""Sequential estimand, leakage, overlap and resampling regression tests."""
from __future__ import annotations

import math
import json
import tempfile
import unittest
from dataclasses import replace
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from treatmentrx.estimation.policy_evaluation import FrozenPolicy, fit_policy_evaluation, simultaneous_intervals
from treatmentrx.estimation.sequential_selection import select_sequential_specification
from treatmentrx.estimation.sequential_value import (
    ContinuationDesign, continuation_targets, cross_fitted_targets, fit_terminal_nuisance,
)
from treatmentrx.feedback.uncertainty_validation import probes, sequential_development_split
from treatmentrx.feedback.sequential_revision import SequentialProtocol, run_sequential_revision, _paired
from treatmentrx.simulation.dose_cohort import A_LOW, A_HIGH, B, ARMS
from treatmentrx.simulation.uncertainty_scenarios import Scenario


class SequentialValueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = Scenario('baseline').cohort(600, 5100911)
        cls.policy = FrozenPolicy({}, {'fixed:'+A_LOW: 1.})

    def test_first_stage_preprocessing_cannot_see_future_measurements(self):
        changed = [replace(p, stages=(p.stages[0], replace(p.stages[1],
                   features=dict(p.stages[1].features, activity=1e9)))) for p in self.rows]
        for spec in ('sequential_linear', 'sequential_spline'):
            original = ContinuationDesign.fit(self.rows, spec)
            self.assertEqual(original, ContinuationDesign.fit(changed, spec))
            self.assertEqual(len(original.free_names), len(original.free(probes()[0][1])))
        self.assertEqual(len(ContinuationDesign.fit(self.rows, 'sequential_spline').free_names), 30)

    def test_continuation_correction_has_correct_expectation_with_wrong_outcome_model(self):
        patient = self.rows[0]
        probabilities = {A_LOW: .4, A_HIGH: .3, B: .3}
        nuisance = SimpleNamespace(patient_ids=frozenset(), propensity=object(),
                                   values=lambda x: {a: .1 for a in ARMS})
        total = 0.
        with patch('treatmentrx.estimation.sequential_value.raw_probabilities', return_value=probabilities):
            for action in ARMS:
                row = replace(patient, stages=(replace(patient.stages[0], outcome=.2),
                              replace(patient.stages[1], arm=action, outcome=.8)))
                targets, _ = continuation_targets([row], self.policy, nuisance)
                total += probabilities[action]*targets[row.patient_index]
        self.assertAlmostEqual(total, 1.)  # .2 immediate + .8 future

    def test_correct_terminal_mean_cancels_correction_even_with_wrong_propensity(self):
        patient = self.rows[0]
        nuisance = SimpleNamespace(patient_ids=frozenset(), propensity=object(),
                                   values=lambda x: {a: .8 for a in ARMS})
        row = replace(patient, stages=(replace(patient.stages[0], outcome=.2),
                      replace(patient.stages[1], arm=A_LOW, outcome=.8)))
        with patch('treatmentrx.estimation.sequential_value.raw_probabilities',
                   return_value={A_LOW: .2, A_HIGH: .4, B: .4}):
            targets, _ = continuation_targets([row], self.policy, nuisance)
        self.assertAlmostEqual(targets[row.patient_index], 1.)

    def test_nuisance_reuse_and_weak_continuation_fail_closed(self):
        nuisance = fit_terminal_nuisance(self.rows)
        with self.assertRaisesRegex(ValueError, 'out-of-fold'):
            continuation_targets(self.rows[:1], self.policy, nuisance)
        heldout = [replace(self.rows[0], patient_index=99999)]
        with patch('treatmentrx.estimation.sequential_value.raw_probabilities',
                   return_value={A_LOW: .001, A_HIGH: .499, B: .5}):
            with self.assertRaisesRegex(ValueError, 'Unsupported continuation'):
                continuation_targets(heldout, self.policy, nuisance)

    def test_bootstrap_copies_stay_in_one_crossfit_fold(self):
        cohort = self.rows + self.rows[:50]
        targets, audit = cross_fitted_targets(cohort, self.policy)
        self.assertEqual(set(targets), {p.patient_index for p in self.rows})
        heldout = []
        for fold in audit:
            self.assertFalse(set(fold['training_ids']) & set(fold['heldout_ids']))
            heldout.extend(fold['heldout_ids'])
        self.assertEqual(len(heldout), len(set(heldout)))

    def test_fit_never_reads_simulator_truth_or_recorded_propensities(self):
        changed = [replace(p, stages=tuple(replace(s, propensity=float('nan')) for s in p.stages))
                   for p in self.rows]
        with patch.object(Scenario, 'reward', side_effect=AssertionError('oracle reward')):
            with patch.object(Scenario, 'transition', side_effect=AssertionError('oracle transition')):
                model = fit_policy_evaluation(changed, self.policy, inference_spec='sequential_spline')
        self.assertTrue(all(math.isfinite(x) for x in model.values(probes()[0][1], 0).values()))
        self.assertFalse(model.target['clinical_release'])

    def test_inference_rejects_development_patient_reuse_and_unknown_stage(self):
        with self.assertRaisesRegex(ValueError, 'honest inference'):
            fit_policy_evaluation(self.rows, self.policy, [self.rows[0].patient_index],
                                  inference_spec='sequential_linear')
        model = fit_policy_evaluation(self.rows, self.policy, inference_spec='sequential_linear')
        with self.assertRaisesRegex(ValueError, 'stage'):
            model.values(probes()[0][1], True)

    def test_each_bootstrap_refits_sequential_nuisances(self):
        import treatmentrx.estimation.sequential_value as module
        with patch.object(module, 'cross_fitted_targets', wraps=module.cross_fitted_targets) as fit:
            _, result = simultaneous_intervals(self.rows, self.policy, probes(), replicates=19,
                seed=720015, inference_spec='sequential_linear')
        self.assertEqual(fit.call_count, 20)
        self.assertEqual(result['completed']+len(result['failures']), 19)
        self.assertEqual(result['target']['inference_basis'], 'sequential_linear')


class SequentialSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = Scenario('omitted_modifier').cohort(1200, 4800123)
        cls.policy = FrozenPolicy({}, {'fixed:'+A_LOW: 1.})

    def test_independent_policy_and_selection_partitions(self):
        policy_rows, selection_rows = sequential_development_split(self.rows)
        self.assertFalse({p.patient_index for p in policy_rows} & {p.patient_index for p in selection_rows})
        with self.assertRaisesRegex(ValueError, 'Policy-learning patients'):
            select_sequential_specification(selection_rows, self.policy,
                                            policy_patient_ids=[selection_rows[0].patient_index])

    def test_selection_scores_sequential_target_and_uses_disjoint_folds(self):
        spec, report = select_sequential_specification(self.rows, self.policy)
        self.assertTrue(report['selection_support_passed'])
        self.assertIn('Q0^pi', report['target'])
        self.assertIn(spec, report['candidates'])
        for fold in report['folds']:
            self.assertFalse(set(fold['training_ids']) & set(fold['heldout_ids']))
            for inner in fold['nuisance_folds']:
                self.assertLessEqual(set(inner['training_ids']+inner['heldout_ids']), set(fold['training_ids']))
        self.assertTrue(all(value is not None for value in report['mean_loss'].values()))

    def test_rich_model_wins_on_future_value_with_identical_immediate_rewards(self):
        # A controlled delayed-benefit problem: R0=0, total target=2. Candidates
        # predict 0 and 2. This would be invisible to immediate-reward CV.
        rows = [replace(p, stages=(replace(p.stages[0], outcome=0.), p.stages[1])) for p in self.rows]
        targets = lambda cohort, *args: ({p.patient_index: 2. for p in cohort}, {})
        def fit(cohort, specification, target):
            design = SimpleNamespace(free=lambda x: [1.])
            value = 2. if specification == 'sequential_spline' else 0.
            return design, {a: [value] for a in ARMS}, {}
        with patch('treatmentrx.estimation.sequential_selection.cross_fitted_targets', side_effect=targets), \
             patch('treatmentrx.estimation.sequential_selection.continuation_targets', side_effect=targets), \
             patch('treatmentrx.estimation.sequential_selection.fit_first_stage', side_effect=fit):
            spec, report = select_sequential_specification(rows, self.policy)
        self.assertEqual(spec, 'sequential_spline')
        self.assertEqual(report['mean_loss'][spec], 0.)

    def test_failed_folds_cannot_silently_win_or_disappear(self):
        with patch('treatmentrx.estimation.sequential_selection.cross_fitted_targets',
                   side_effect=ValueError('unsupported continuation')):
            _, report = select_sequential_specification(self.rows, self.policy)
        self.assertFalse(report['selection_support_passed'])
        self.assertTrue(all(len(failures) == 3 for failures in report['failures'].values()))
        self.assertTrue(all(loss is None for loss in report['mean_loss'].values()))


class SequentialProtocolTests(unittest.TestCase):
    def test_comparison_shares_policy_and_patient_partitions(self):
        prepared = object()
        with patch('treatmentrx.feedback.sequential_revision.prepare_replication', return_value=prepared) as prepare, \
             patch('treatmentrx.feedback.sequential_revision._replication', return_value={}) as evaluate:
            _paired((SequentialProtocol(), 600, 'baseline', 0))
        self.assertEqual(prepare.call_count, 1)
        self.assertEqual(evaluate.call_count, 2)
        self.assertTrue(all(call.args[3] is prepared for call in evaluate.call_args_list))

    def test_protocol_and_sources_are_written_before_data_and_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'sequential.html'
            def stop(*args, **kwargs):
                protocol = json.loads(path.with_suffix('.protocol.json').read_text())
                self.assertIn('estimation/sequential_value.py', protocol['source_hashes'])
                self.assertFalse(protocol['clinical_release'])
                raise RuntimeError('before data')
            with patch('treatmentrx.feedback.sequential_revision.ProcessPoolExecutor', side_effect=stop):
                with self.assertRaisesRegex(RuntimeError, 'before data'):
                    run_sequential_revision(SequentialProtocol(), path)
            with self.assertRaisesRegex(ValueError, 'fresh'):
                run_sequential_revision(SequentialProtocol(), path)


if __name__ == '__main__':
    unittest.main()
