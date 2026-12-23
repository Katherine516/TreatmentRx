"""Fast structural checks for the isolated post-E1 development adapters."""
from __future__ import annotations

import importlib.util
import unittest

OPTIONAL = all(importlib.util.find_spec(k) for k in ("numpy", "scipy", "sklearn"))
if OPTIONAL:
    import numpy as np
    from agent_loop import clinicians
    from followup import choice, cohort, stack, timing, worlds
    from patient_agents import sequential as seq
    from patient_agents.world import TRAIT_CELLS
    from treatmentrx.estimation import terminal_headroom


@unittest.skipUnless(OPTIONAL, "requires terminal-research")
class Timing(unittest.TestCase):
    def test_boundary_and_support(self):
        q = timing.allocate(np.array([.1,.2,.3,.1]), np.array([0,1,1,2]), .3)
        np.testing.assert_allclose(q, [1.,.4,.4,0.])
        with self.assertRaises(ValueError):
            timing.allocate(np.array([.1]), np.array([0]), .2)
        self.assertEqual(timing.allocate(np.array([]), np.array([]), 0.).size, 0)

    def test_order(self):
        a = dict(disease="active", function=3)
        b = dict(disease="controlled", function=2)
        c = dict(disease="active", function=1)
        self.assertEqual([timing.priority(hist) for hist in ([a],[a,b],[b,c])], [0,1,2])


@unittest.skipUnless(OPTIONAL, "requires terminal-research")
class Worlds(unittest.TestCase):
    def test_diagnostics(self):
        report = worlds.reports
        self.assertEqual(list(report("S3", (1,3), 0, 3, 0))[0][0].disease, 0)
        self.assertEqual(list(report("S3", (2,3), 1, 3, 0))[0][0].disease, 2)
        for f in range(4):
            out = list(report("S2", (1,f)))
            self.assertAlmostEqual(sum(p for obs,p in out if obs.function != f), .2)
            self.assertTrue(all(0 <= o.function <= 3 for o,_ in out))
        self.assertEqual({o.previous:p for o,p in report("S6",(1,2),1,3,1)}, {1:.7,-1:.3})

    def test_exact_and_ablations(self):
        a = worlds.screen("S1")
        self.assertAlmostEqual(a["arms"]["simple"]["value"], .6328254, places=7)
        self.assertAlmostEqual(a["arms"]["usual"]["value"], .5989704, places=7)
        b = worlds.screen("S4")
        self.assertAlmostEqual(b["arms"]["history"]["value"], a["arms"]["history"]["value"])
        self.assertLess(b["arms"]["persona"]["value"], a["arms"]["persona"]["value"])
        self.assertAlmostEqual(worlds.screen("S6")["arms"]["simple"]["value"], a["arms"]["simple"]["value"])
        for w in worlds.WORLDS:
            for s in worlds.screen(w)["one_visit"]:
                self.assertGreaterEqual(s["history"]["gain"], -1e-12)
                self.assertGreaterEqual(s["persona"]["gain"]+1e-12, s["history"]["gain"])

    def test_hidden_truth_cannot_choose_action(self):
        # Same observable record, opposite underlying treatment effects.
        mass = np.array([[[.2,.3]], [[.3,.2]]])
        delta = np.array([[1.,-1.]])
        record = np.array([0,0])
        blind, stats = worlds.optimize(mass, delta, record, np.zeros(2), False)
        np.testing.assert_array_equal(blind, 0)
        self.assertEqual(stats["gain"], 0.)
        informed, _ = worlds.optimize(mass, delta, record, np.zeros(2), True)
        np.testing.assert_array_equal(informed[:,0], [[0,0],[1,1]])

    def test_local_veto_uses_observable_risk(self):
        mass = np.array([[[.3,.7]]])
        delta = np.array([[.1,.1]])
        args = mass, delta, np.array([0,0]), np.zeros(2), False
        risk = np.array([[-.1,.1]])
        np.testing.assert_array_equal(worlds.optimize(*args, risk=risk)[0], 0)
        np.testing.assert_array_equal(worlds.optimize(*args, risk=-risk)[0], 1)
        self.assertEqual(worlds.screen("S3", veto=True)["arms"]["simple"],
                         worlds.screen("S3")["arms"]["simple"])

    def test_s5_only_alters_susceptible_intensified_paths(self):
        for trait in TRAIT_CELLS:
            for a, action in enumerate(seq.ACTIONS):
                paths = list(worlds.transition("S5", trait, (0,3), a))
                self.assertAlmostEqual(sum(p for _,p in paths), 1.)
                baseline = seq.transition("S1", trait, (0,3), action)
                if not a or trait.susceptibility == "low":
                    self.assertEqual(paths, list(baseline))
                else:
                    self.assertLess(sum(p*f for (_,f),p in paths), sum(p*f for (_,f),p in baseline))


@unittest.skipUnless(OPTIONAL, "requires terminal-research")
class Bridge(unittest.TestCase):
    def test_training_observations(self):
        sample = cohort.simulate("S3", 371, 100)
        records = sample["record"]
        usual = clinicians.UsualCare()
        for t in range(4):
            for i, o in enumerate(records.observations(t, "check")):
                self.assertNotIn("reporting", o["persona"])
                self.assertEqual(usual.probabilities(o).get("intensified", 0.), sample["p"][t,i])
                self.assertEqual(len(o["orders"]), t)
        a = records.features(0, False)
        records.orders[-1].fill(1)
        records.profiles[0]["fitness"] = "redacted"
        np.testing.assert_array_equal(a, records.features(0, False))

    def test_aipw(self):
        mu = np.array([[.25,.5],[.4,.6]])
        a = np.array([1,0])
        y = np.array([.7,.3])
        p = np.array([.15,.75])
        target = stack.aipw(mu,a,y,p)
        for i in range(2):
            self.assertAlmostEqual(target[i], terminal_headroom.aipw_contrast(*mu[i],a[i],y[i],p[i]))
        with self.assertRaises(ValueError):
            stack.aipw(mu,a,y,np.zeros(2))
        self.assertEqual(tuple(s.name for s in stack.SPECS + stack.TREE_SPECS), stack.NAMES)

    def test_forced_rows_excluded_from_loss(self):
        rng = np.random.default_rng(19)
        p = np.full((4,50), .35)
        p[-1,:5] = 0.
        q = rng.normal(size=(4,50,2,11))
        a = (rng.random(p.shape) < p).astype(int)
        y = rng.random(50)
        weights, audit = stack.weight_fit(q,a,y,p,122)
        self.assertEqual(audit["supported"],195)
        q[-1,:5] = 10000
        alt, _ = stack.weight_fit(q,a,y,p,122)
        for k, w in weights.items():
            self.assertAlmostEqual(w.sum(),1.)
            self.assertTrue((w >= 0).all())
            np.testing.assert_array_equal(w, alt[k])

    def test_simulation_matches_exact_values(self):
        for world in ("S1","S3"):
            for arm, pol in (("usual",None),("simple",cohort.simple_policy)):
                sample = cohort.simulate(world, 428, 20000, pol)
                values = sample["value"]
                target = worlds.screen(world)["arms"][arm]["value"]
                self.assertLess(abs(values.mean()-target), 4*values.std()/np.sqrt(len(values)))
                for t,e in enumerate(sample["events"]):
                    advanced = sample["record"].disease[t] == 2
                    self.assertTrue((e["advice"][advanced] == -1).all())
                    self.assertTrue((e["order"][advanced] == 0).all())


@unittest.skipUnless(OPTIONAL, "requires terminal-research")
class Choices(unittest.TestCase):
    def test_off_and_flow(self):
        result = choice.experiment(n=2500)
        for arms in result["policies"].values():
            self.assertEqual(arms["F0"]["gain"], 0.)
            for arm in arms.values():
                for v in arm["visits"]:
                    self.assertEqual(v["ordered_intensified"], v["received_intensified"] + v["declined_intensification"])
                    self.assertLessEqual(v["declined_after_fall"], v["declined_repeat"])

    def test_receipt_drives_outcomes(self):
        def decline(order, *args):
            return np.zeros_like(order)
        a = cohort.simulate("S1", 84, 500, cohort.simple_policy, decline)
        b = cohort.simulate("S1", 84, 500, None, decline)
        np.testing.assert_array_equal(a["value"],b["value"])
        self.assertTrue(any((e["received"] != e["order"]).any() for e in a["events"]))
        with self.assertRaises(ValueError):
            cohort.trajectories(a, "invalid")

    def test_burden_and_preference(self):
        args = np.ones(3,int), np.ones(3,int), np.array([0,1,1],bool), np.array([.2,.2,.8]), np.array([.75,.65,.65])
        np.testing.assert_array_equal(choice.receipt("F1")(*args), [1,1,1])
        np.testing.assert_array_equal(choice.receipt("F2")(*args), [1,0,0])
        np.testing.assert_array_equal(choice.receipt("F3")(*args), [1,0,1])
