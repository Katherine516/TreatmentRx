"""Small synthetic checks, no E1 fit or E4 study artifact required."""
from __future__ import annotations

import importlib.util
import unittest
from unittest.mock import patch

EXTRAS = all(importlib.util.find_spec(m) for m in ("numpy","scipy","sklearn"))
if EXTRAS:
    import numpy as np
    from e4 import belief, experiment, policy, simulation
    from followup import cohort, worlds


@unittest.skipUnless(EXTRAS, "Install terminal-research extras")
class Chronology(unittest.TestCase):
    def test_endpoint_delay_paths(self):
        for world,delay in (("S1",None),("S3",180)):
            for advised in (False,True):
                r = simulation.simulate(simulation.Draws(947,400),world,
                                        simulation.simple if advised else None,delay=delay)
                control = cohort.simulate(world,947,400,cohort.simple_policy if advised else None)
                for k, a in r.outcomes().items():
                    if k in control:
                        np.testing.assert_array_equal(a,control[k])
                np.testing.assert_array_equal(r.endpoint,control["endpoint"])
                for field in ("orders","received"):
                    np.testing.assert_array_equal(getattr(r.view,field),control["record"].orders)

    def test_reports_have_dates_and_prior_reconciliation_only(self):
        def check(view,t):
            self.assertEqual(len(view.reconciled), t)
            self.assertEqual(len(view.orders), t)
            self.assertEqual(len(view.received), t)
            self.assertFalse(hasattr(view,"truth") or hasattr(view,"trait"))
            self.assertTrue((view.assessed[t] <= view.issued[t]).all())
            self.assertTrue((view.issued[t] <= t*180).all())
            self.assertTrue((view.ages[t][view.missing[t]] == 180).all())
            return simulation.simple(view,t)
        run = simulation.simulate(simulation.Draws(504,500),"S3",check)
        self.assertTrue(np.any(run.view.missing))
        for t,e in enumerate(run.events):
            advanced = run.truth[t] == 2
            self.assertTrue((run.view.reports[t][advanced] == 2).all())
            self.assertTrue((e["advice"][advanced] == -1).all())
            self.assertTrue((e["received"][advanced] == 0).all())

    def test_transition_day_and_missing_fallback(self):
        report, age, missing, assessed, issued = simulation.observe(
            1,np.array([1,1,1,2]),np.zeros(4,int),np.full(4,7),
            np.array([False,False,True,True]),np.array([173,174,10,180]))
        np.testing.assert_array_equal(report,[1,0,0,2])
        np.testing.assert_array_equal(age,[7,7,180,0])
        np.testing.assert_array_equal(missing,[False,False,True,False])
        np.testing.assert_array_equal(assessed,[173,173,0,180])
        np.testing.assert_array_equal(issued,[180,180,1,180])

    def test_choice_records_receipt(self):
        a = simulation.simulate(simulation.Draws(342,1000),"S3",simulation.simple,mode="F3")
        self.assertTrue(np.any(np.array(a.view.orders)!=np.array(a.view.received)))
        np.testing.assert_array_equal(a.view.features(3,None,False)[:,3],a.view.received[2])

    def test_s5_matches_exact(self):
        a = simulation.simulate(simulation.Draws(342,20000),"S5",simulation.simple)
        target = worlds.screen("S5")["arms"]["simple"]
        for k in ("value","function","advanced"):
            x = a.outcomes()[k]
            self.assertLess(abs(x.mean()-target[k]),4*x.std()/np.sqrt(len(x)))


@unittest.skipUnless(EXTRAS, "Install terminal-research extras")
class Estimation(unittest.TestCase):
    def setUp(self):
        self.run = simulation.simulate(simulation.Draws(88,300),"S3")
        self.view = self.run.view

    def test_known_posterior_uses_likelihood(self):
        v = self.view
        v.ages[1][:] = 90
        v.reconciled[0][:] = 0
        v.received[0][:] = 0
        v.reports[1][:] = 0
        # Relapse prior .2, probability still seeing controlled after relapse .5.
        np.testing.assert_allclose(belief.probability(v,1,"known"),.1/.9)
        v.reports[1][:] = 1
        np.testing.assert_allclose(belief.probability(v,1,"known"),1.)

    def test_excludes_held_patients_and_own_transitions(self):
        v = self.view
        idx = np.arange(200)
        filt = belief.Learned(v,idx)
        for i in (2,33,87):
            independent = belief.Learned(v,idx[idx!=i])
            np.testing.assert_array_equal(independent.prior(v,2)[i],filt.prior(v,2,True)[i])
        original = filt.counts.copy()
        for d in v.reconciled:
            d[200:] = 2
        np.testing.assert_array_equal(belief.Learned(v,idx).counts,original)

    def test_no_persona_or_future_leak(self):
        v = self.view
        est = belief.Learned(v,np.arange(200))
        x = policy.matrix(v,est,False)[1].copy()
        v.persona.fill(0.)
        v.reconciled[2][:] = 2
        v.received[1][:] = 0
        v.functions[3][:] = 0
        # The deliberately corrupted future is not a valid record for t=3.
        # Evaluate only the current visit, as the online selector does.
        np.testing.assert_array_equal(v.features(1,belief.probability(v,1,est),False),x)

    def test_no_information_loss_on_timely_controls(self):
        for world in ("S1","S5"):
            v = simulation.simulate(simulation.Draws(842,300),world).view
            original = policy.matrix(v,None,True)
            for est in (belief.Learned(v,np.arange(300)), "known"):
                np.testing.assert_array_equal(policy.matrix(v,est,True),original)

    def test_guard_handles_both_directions(self):
        q = np.array([[[.1,2],[.2,2.5]], [[.2,2],[.1,1.9]], [[.2,2],[.1,2]], [[.1,2],[.2,2]]])
        base = np.array([False,False,True,True])
        a, veto = policy.Guard.restrict(q,base,~base)
        np.testing.assert_array_equal(veto,[True,True,True,False])
        np.testing.assert_array_equal(a,[False,False,True,False])

    def test_integrated_results_and_zero_regret_bound(self):
        class Dummy:
            def choose(self,view,t):
                return view.reports[t]==1

            def __call__(self,view,t):
                return simulation.simple(view,t)
        with patch.object(experiment,"fit",return_value=(Dummy(),{})):
            r = experiment.block("S3",87,300,500)
        self.assertEqual(set(r["arms"]),set(experiment.ARMS))
        self.assertEqual(sum(r["classes"]),500)
        self.assertEqual(r["arms"]["H"]["gain"],0)
        self.assertEqual(r["arms"]["H"]["veto"],0)
        self.assertGreaterEqual(r["arms"]["H"]["regret_per_offer"],0)
        self.assertEqual(r["delays"]["0"]["A"]["value"],r["arms"]["G"]["value"])
        self.assertEqual(r["delays"]["0"]["filters"]["learned_all"]["brier"],0)
        self.assertEqual(set(r["choice"]),{"F1","F2","F3"})
