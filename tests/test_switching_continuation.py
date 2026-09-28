from __future__ import annotations

import math
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from treatmentrx.estimation.sequential_value import fit_first_stage
from treatmentrx.estimation.switching_continuation import fit_transition, fit_boundary_first_stage, BoundaryFirstStage, LearnedTransition
from treatmentrx.feedback.uncertainty_validation import probes
from treatmentrx.simulation.dose_cohort import ARMS, A_LOW, A_HIGH, B
from treatmentrx.simulation.uncertainty_scenarios import Scenario


class SwitchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=Scenario('baseline').cohort(600,744729)

    def terminal(self,rows):
        return SimpleNamespace(patient_ids=frozenset(p.patient_index for p in rows),
            values=lambda x:{A_LOW:0.,A_HIGH:.3,B:1.},
            propensity=SimpleNamespace(probabilities=lambda x:{a:1/3 for a in ARMS}))

    def test_transition_fit_uses_observed_histories_not_rewards_or_oracle(self):
        changed=[replace(p,stages=tuple(replace(s,outcome=float('nan'),propensity=float('nan')) for s in p.stages)) for p in self.rows]
        with patch.object(Scenario,'reward',side_effect=AssertionError('oracle')), \
             patch.object(Scenario,'transition',side_effect=AssertionError('oracle')):
            first=fit_transition(self.rows)
            second=fit_transition(changed)
        self.assertEqual(first.coefficients,second.coefficients)
        self.assertEqual(first.residual_nodes,second.residual_nodes)
        for nodes in first.residual_nodes.values():
            self.assertEqual(len(nodes),9)
            self.assertAlmostEqual(sum(w for w,r in nodes),1.)

    def test_duplicate_patients_cannot_manufacture_transition_support(self):
        rare=[p for p in self.rows if p.stages[0].arm==A_HIGH][:10]
        rest=[p for p in self.rows if p.stages[0].arm!=A_HIGH]
        with self.assertRaisesRegex(ValueError,'independent transition'):
            fit_transition(rest+rare*20)

    def test_static_covariate_contract_is_explicit(self):
        changed=[replace(p,stages=(p.stages[0],replace(p.stages[1],features=dict(p.stages[1].features,renal=.1)))) for p in self.rows]
        with self.assertRaisesRegex(ValueError,'invariant'):
            fit_transition(changed)

    def test_quadrature_integrates_both_sides_of_switch_not_mean_or_max(self):
        x=probes()[0][1]
        design=SimpleNamespace(free=lambda x:[1.],support_names=tuple(x))
        coefficients={a:dict(activity=[.5],prior_response=[.35],toxicity=[.18]) for a in ARMS}
        nodes={a:((.5,(-.1,0.,0.)),(.5,(.1,0.,0.))) for a in ARMS}
        transition=LearnedTransition(design,coefficients,nodes,frozenset(),{})
        policy=lambda h,j:B if h['activity']>.5 else A_LOW
        model=BoundaryFirstStage(design,{}, {},transition,self.terminal([]),policy)
        self.assertAlmostEqual(model.continuation(x,A_LOW),.5)
        self.assertEqual(policy(dict(x,activity=.5),1),A_LOW)
        with self.assertRaisesRegex(ValueError,'infeasible first-stage'):
            model.continuation(dict(x,renal=.3),A_HIGH)

    def test_successor_support_failure_is_not_dropped_or_clipped(self):
        terminal=self.terminal(self.rows)
        terminal.propensity.probabilities=lambda x:{A_LOW:.495,A_HIGH:.495,B:.01}
        transition=fit_transition(self.rows)
        model=BoundaryFirstStage(transition.design,{}, {},transition,terminal,lambda h,j:B)
        with self.assertRaisesRegex(ValueError,'Unsupported integrated'):
            model.continuation(probes()[0][1],A_LOW)

    def test_boundary_offset_recovers_known_switching_target(self):
        policy=lambda h,j:B if h['activity']>.5 else A_LOW
        shifts={A_LOW:0.,A_HIGH:.1,B:.15}
        rows=[]
        for p in self.rows:
            x=dict(p.stages[0].features,activity=.2+.6*p.stages[0].features['activity'])
            h=dict(x,activity=x['activity']-shifts[p.stages[0].arm])
            rows.append(replace(p,stages=(replace(p.stages[0],features=x),replace(p.stages[1],features=h))))
        targets={p.patient_index:.3+.1*p.stages[0].features['activity']+float(policy(p.stages[1].features,1)==B) for p in rows}
        boundary=fit_boundary_first_stage(rows,policy,targets,self.terminal(rows))
        design,parameters,_=fit_first_stage(rows,'stable_interaction',targets)
        losses=[0.,0.]
        for action,shift in shifts.items():
            for activity in (.5+shift-.02,.5+shift+.02):
                x=dict(probes()[0][1],activity=activity)
                truth=.3+.1*activity+float(activity-shift>.5)
                losses[0]+=(sum(a*b for a,b in zip(design.free(x),parameters[action]))-truth)**2
                losses[1]+=(boundary.values(x)[action]-truth)**2
        self.assertLess(losses[1],.001*losses[0])

    def test_terminal_training_identity_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'identities'):
            fit_boundary_first_stage(self.rows,lambda x,j:A_LOW,{},self.terminal([]))


if __name__=='__main__':
    unittest.main()
