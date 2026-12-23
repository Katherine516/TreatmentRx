"""Advice tracing: identities and wiring. No planted agent's answer is read here."""
import importlib.util
import unittest

if importlib.util.find_spec("numpy"):
    import numpy as np
    from advice_tracing import known, trace as tr
    from worldscreen import world as w


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Requires NumPy")
class Tracing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s1, cls.late = w.World(), w.World(delay=1)

    def test_usual_care_and_full_advice_match_the_backward_evaluator(self):
        for world in (self.s1, self.late):
            _, weight = w.profiles(world)
            lead = [np.broadcast_to((l.disease == 1)[:, None].astype(float), m.shape)
                    for l, m in zip(w.tree(world), tr.masses(world))]
            for rate, choose in ((0., w.usual_care), (1., w.if_active)):
                found = tr.measure(world, lead, tr.blind(world, [rate]*4))
                np.testing.assert_allclose([found[e] for e in w.ENDPOINTS],
                                           w.solve(world, weight, choose).sum(axis=0), atol=1e-12)
                self.assertAlmostEqual(float((found["classes"]*found["share"]).sum()), found["b24"], places=12)
        self.assertAlmostEqual(tr.measure(self.s1, lead[:0] or [np.zeros(m.shape) for m in tr.masses(self.s1)],
                                          tr.blind(self.s1, [0.]*4))["b24"], 0.5989704189148398, places=10)

    def test_account_adds_up_and_separates_factors(self):
        a = tr.account(.60, .61, .58, .63, .64)  # U, RS, RL, GS, GL
        self.assertAlmostEqual(a["speaking"] + a["timing_share"] + a["action_share"], a["total"])
        self.assertAlmostEqual(a["timing_skill"], .06)
        self.assertAlmostEqual(a["action_skill"], .01)
        self.assertAlmostEqual(a["interaction"], .04)

    def test_top_covers_the_share_and_splits_ties(self):
        score, mass = np.array([[3., 1.], [1., 0.]]), np.array([[.1, .2], [.2, .5]])
        offer = known.top(score, mass, .3)
        self.assertAlmostEqual(float((offer*mass).sum()), .3)
        np.testing.assert_allclose(offer, [[1., .5], [.5, 0.]])
        np.testing.assert_allclose(known.top(score*0, mass, .25), .25)

    def test_rates_are_copied_per_visit(self):
        rates = [.1, .2, .3, .4]
        lead = [np.zeros(m.shape) for m in tr.masses(self.s1)]
        np.testing.assert_allclose(tr.measure(self.s1, lead, tr.blind(self.s1, rates))["rates"], rates, atol=1e-12)

    def test_no_offer_without_two_options(self):
        plant = known.Plant(self.late)
        for timing in known.TIMINGS:
            for level, offer in zip(w.tree(self.late), plant.offer(timing, plant.reference)):
                self.assertEqual(float(np.abs(offer[~level.choice]).sum()), 0.)

    def test_usual_mass_matches_the_measured_chances(self):
        found = tr.measure(self.late, [np.zeros(m.shape) for m in tr.masses(self.late)], tr.blind(self.late, [0.]*4))
        np.testing.assert_allclose([m.sum() for m in known.usual_mass(self.late)], found["chances"], atol=1e-12)

    def test_effect_is_the_one_visit_change(self):
        """Nudging one visit's orders changes B24 by the mass-weighted effect, with usual care elsewhere."""
        d, mass = known.effects(self.s1), known.usual_mass(self.s1)
        ones = [np.ones(m.shape) for m in mass]
        base = tr.measure(self.s1, ones, tr.blind(self.s1, [0.]*4))["b24"]
        for visit, level in enumerate(w.tree(self.s1)):
            rates = [0.]*4
            rates[visit] = .5
            found = tr.measure(self.s1, ones, tr.blind(self.s1, rates))["b24"] - base
            self.assertAlmostEqual(found, float((mass[visit]*.45*(1 - level.usual[:, None])*d[visit]).sum()), places=12)

    def test_checks_name_what_breaks(self):
        t = {e: tr.account(.6, .6, .6, .6, .6) for e in w.ENDPOINTS}
        r = dict(x=dict(delay=0, doses=dict(timing=[0., .1, .05]), agents={"good/reference": t}))
        out = known.checks(r, {"a": dict(U=1.)})
        self.assertEqual([k for k, v in out.items() if not v["passed"]], ["K3", "K5", "K7"])
        self.assertEqual(out["K3"]["broken"], ["x good/reference"])


if __name__ == "__main__":
    unittest.main()
