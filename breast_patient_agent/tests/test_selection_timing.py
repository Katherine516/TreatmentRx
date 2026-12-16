"""Study E1 fixtures and structural checks. No fit or historical artifact required."""
import importlib.util
import unittest
from dataclasses import replace

from agent_loop import clinicians, protocol
from selection_timing.snapshots import Snapshot
from selection_timing.policies import ARMS, Policy, order

OPTIONAL = all(importlib.util.find_spec(k) for k in ("numpy", "scipy"))
BASE = Snapshot("recommend", "standard", "intensified", True, 50, True, .03, .08, .02)


class Interventions(unittest.TestCase):
    def setUp(self):
        self.obs = protocol.observation("P", 1, 6, {}, [
            dict(month=0, disease="active", function=3),
            dict(month=6, disease="active", function=2)], [dict(month=0, action="standard")])
        self.usual = clinicians.UsualCare()

    def test_switches(self):
        for status in ("recommend", "equipoise", "review", "blocked"):
            snap = replace(BASE, status=status)
            for s in "LS":
                for mode in "ARG":
                    candidate, q = Policy(s+mode, (.1,.2,.3,.4)).offer(snap,1)
                    if status in ("review","blocked"):
                        self.assertEqual((candidate,q),(None,0.))
                    else:
                        self.assertEqual(candidate, BASE.learned if s=="L" else BASE.simple)
                        self.assertEqual(q, {"A":1.,"R":.2,"G":float(status=="recommend")}[mode])
        self.assertEqual(Policy("S-full").offer(replace(BASE,status="review"),0), ("intensified",1))

    def test_absorbing(self):
        snap = replace(BASE, two=False, simple="standard")
        self.obs["history"][-1]["disease"] = "advanced"
        for arm in ARMS:
            msg, info = order(self.obs, snap, Policy(arm), self.usual, 0, 0, .8)
            self.assertFalse(info["offered"])
            self.assertEqual((msg["action"],msg["propensity"]), ("standard",1.))

    def test_marginal_vs_conditional(self):
        rule = Policy("SR", (.5,)*4)
        # Active after a fall has usual-care intensification probability .35.
        for offer_draw, accept_draw, offered, accepted in (
                (.6,.1,False,False), (.2,.95,True,False), (.2,.4,True,True)):
            msg, row = order(self.obs, BASE, rule, self.usual, offer_draw, accept_draw, .98)
            self.assertEqual((row["offered"],row["accepted"]), (offered,accepted))
            self.assertEqual(msg["action"], "intensified")
            self.assertAlmostEqual(row["marginal"], .55*.35+.45)
            self.assertAlmostEqual(row["conditional"], .935 if offered else .35)

    def test_invalid_probability_and_infeasible_orders(self):
        with self.assertRaises(ValueError):
            Policy("SR", (1.1,)*4)
        self.obs["history"][-1]["disease"] = "advanced"
        with self.assertRaises(ValueError):
            order(self.obs, BASE, Policy("SG"), self.usual, 0,0,0)

    def test_active_after_fall_is_simple_intensification(self):
        from selection_timing.snapshots import capture
        from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
        snap = capture(TreatmentRxResearchAgent(), self.obs)
        self.assertEqual(snap.simple, "intensified")
        self.assertFalse(snap.eligible)

    def test_acceptance_zero_and_silent_orders(self):
        for a in ARMS:
            msg, row = order(self.obs, BASE, Policy(a), self.usual, .2,.1,.5, acceptance=0.)
            self.assertEqual(msg, self.usual.order(self.obs,.5))
            self.assertFalse(row["accepted"])


@unittest.skipUnless(OPTIONAL, "Requires NumPy and SciPy")
class Analysis(unittest.TestCase):
    def test_sizing_cap_and_degenerate(self):
        from selection_timing.runner import paired, sizing
        for sd, cap in ((0.,False),(.01,True)):
            test = paired([-sd, sd]*10)
            plan = sizing(dict(selection=test,timing=test))
            self.assertEqual(plan["exceeds_cap"], cap)
            self.assertEqual(plan["structural_review"], sd == 0)
            self.assertGreaterEqual(plan["planned"],100)

    def test_paired_estimands(self):
        from selection_timing.evaluate import contrasts
        v = dict(U=.59, LG=.61, SG=.60, LR=.58, SR=.57, LA=.60, SA=.61)
        v["S-full"] = .63
        c = contrasts(v)
        self.assertAlmostEqual(c["selection"], .01)
        self.assertAlmostEqual(c["timing"], .03)
        self.assertAlmostEqual(c["interaction"], 0.)

    def test_tree_boundaries(self):
        from selection_timing.evaluate import Experiment
        from selection_timing.tree import Tree
        t = Tree()
        rows = []
        for obs in t.base.observations:
            a = "intensified" if obs["history"][-1]["disease"] == "active" else "standard"
            rows.append(replace(BASE, learned=a, simple=a))
        exp = Experiment(t,rows)
        c = exp.core()
        self.assertAlmostEqual(c["selection"],0.)
        self.assertAlmostEqual(c["timing"],0.)
        for k in ("S","L"):
            self.assertAlmostEqual(exp.stats[k+"R"]["value"],exp.stats[k+"A"]["value"])
        for status, acceptance in (("blocked",.9), ("recommend",0.)):
            exp = Experiment(t,[replace(r,status=status) for r in rows],acceptance)
            exp.core()
            for a in ARMS:
                if a != "S-full" or acceptance == 0:
                    self.assertAlmostEqual(exp.stats[a]["value"],exp.stats["U"]["value"])
                    self.assertAlmostEqual(exp.stats[a]["changed"],0.)
            if status == "blocked":
                self.assertTrue(all(exp.stats["LG"]["no_eligible"]))


if __name__ == "__main__":
    unittest.main()
