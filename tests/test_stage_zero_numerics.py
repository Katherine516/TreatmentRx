from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.feedback.stage_zero_numerics import joint_nodes, joint_path_value, fine_terminal_support
from treatmentrx.simulation import ra_cohort as rc
from treatmentrx.estimation.bounded_continuation import action_row


class StageZeroNumericsTests(unittest.TestCase):
    def test_nodes_are_deterministic_antithetic_and_step_specific(self):
        nodes = list(joint_nodes(32))
        self.assertEqual(nodes,list(joint_nodes(32)))
        self.assertEqual(nodes[1],tuple(-v for v in nodes[0]))
        self.assertNotEqual(nodes[0][:5],nodes[0][5:])
        self.assertNotEqual(nodes,list(joint_nodes(32,99)))
        with self.assertRaises(ValueError):
            list(joint_nodes(31))

    def test_exact_constant_world_and_no_simulator_truth_access(self):
        reward = SimpleNamespace(predict=lambda row:.5,beta=[0.]*len(action_row(REFERENCE_FEATURES,TREATMENT_ARMS[0])),sd=0.)
        transition = SimpleNamespace(distribution=lambda *args:({},.3),
            successor=lambda f,means,errors,prior:dict(f,prior_tnf=prior))
        model = SimpleNamespace(n_stages=3,arms=TREATMENT_ARMS,rewards={j:reward for j in range(3)},
            transitions={j:transition for j in (0,1)},target="retained",
            retention=SimpleNamespace(continuation_probability=lambda *args:.5),
            policy=lambda f,j:TREATMENT_ARMS[-1])
        with patch.object(rc,"dropout_probability",side_effect=AssertionError("truth")), \
                patch.object(rc,"transition",side_effect=AssertionError("truth")):
            for stage,expected in ((0,.875),(1,.75),(2,.5)):
                self.assertAlmostEqual(joint_path_value(model,REFERENCE_FEATURES,TREATMENT_ARMS[0],stage,16),expected)
            model.target="complete_followup"
            self.assertAlmostEqual(joint_path_value(model,REFERENCE_FEATURES,TREATMENT_ARMS[0],0,16),1.5)
            model.target="retained"
            model.retention.continuation_probability=lambda *args:1.2
            with self.assertRaises(ValueError):
                joint_path_value(model,REFERENCE_FEATURES,TREATMENT_ARMS[0],0,16)

    def test_support_deduplicates_and_distinguishes_empty_endpoint_cells(self):
        cohort = rc.generate_ra_cohort(80,222,dropout=False)
        support = fine_terminal_support(cohort)
        self.assertEqual(support,fine_terminal_support(cohort*3))
        clamped = [replace(p,stages=p.stages[:2]+(replace(p.stages[2],outcome=1.),)) for p in cohort]
        cells = fine_terminal_support(clamped)
        self.assertEqual(sum(c["independent_patients"] for c in cells),80)
        self.assertTrue(all(c["empty"]!=c["endpoint_only"] for c in cells))


if __name__=="__main__":
    unittest.main()
