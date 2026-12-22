"""The eleven-learner trace: the pilot's fit is reproduced and the silence rule is the stated one."""
import importlib.util
import json
import unittest

READY = all(importlib.util.find_spec(k) for k in ("numpy", "sklearn", "scipy"))
if READY:
    import numpy as np
    from advice_tracing import eleven, known, trace as tr
    from worldscreen import learners as pilot, world as w
    STORED = known.PROJECT.parent / "artifacts/world-screen-v1/pilot"


@unittest.skipUnless(READY, "Requires the research extras")
class Eleven(unittest.TestCase):
    @unittest.skipUnless(READY and STORED.exists(), "Requires the stored pilot")
    def test_always_speaking_reproduces_a_stored_pilot_cohort(self):
        world = eleven.worlds()["Late B"]
        stored = json.loads((STORED / f"{world.name}_0000.json").read_text())
        lead, offer, audit = eleven.agent(world, pilot.seed("pilot", world, 0), draws=0)
        self.assertIsNone(offer)
        np.testing.assert_allclose(audit["weights"], stored["audit"]["weights"], atol=1e-12)
        found = tr.measure(world, lead, tr.blind(world, [1.]*4))
        for endpoint in w.ENDPOINTS:
            self.assertAlmostEqual(found[endpoint], stored["arms"]["ls11"][endpoint], places=10)

    def test_confident_uses_the_reflected_interval_for_the_preferred_treatment(self):
        draws = np.linspace(-.01, .01, 101)[:, None] + np.array([.10, .025, -.10, -.025])
        # half-width .0095, so the lower ends are .0905, .0155, .0905 and .0155
        self.assertEqual(eleven.confident(np.array([.10, .025, -.10, -.025]), draws).tolist(), [True, False, True, False])
        skew = np.concatenate((np.full(90, .05), np.full(11, .09)))[:, None]
        self.assertFalse(eleven.confident(np.array([.05]), skew)[0])   # 2(.05) - .09 = .01

    def test_support_counts_the_training_records(self):
        world = eleven.worlds()["Late A"]
        cohort = pilot.simulate(world, 5, 400)
        counts = eleven.support(world, cohort)
        for t, level in enumerate(w.tree(world)):
            for i in range(0, len(level.parent), max(1, len(level.parent)//20)):
                if level.choice[i]:
                    x = cohort.x[t][cohort.p[t] > 0]
                    same = ((x[:, 0] == (level.disease[i] == 1)) & (np.round(x[:, 1]*3) == level.function[i])
                            & (x[:, 2] == level.fell[i]))
                    self.assertEqual(counts[t][i], same.sum())

    def test_calibration_error(self):
        p = np.arange(100)/100
        self.assertAlmostEqual(eleven.calibration_error(p, p), 0.)
        self.assertAlmostEqual(eleven.calibration_error(p, p + .03), .03)

    def test_always_speaking_has_no_timing(self):
        world = eleven.worlds()["S1"]
        reference = eleven.reference_action(world)
        lead = [1 - r for r in reference]
        t = tr.trace(world, lead, tr.blind(world, [1.]*4), reference)
        self.assertAlmostEqual(t["b24"]["timing_skill"], 0., places=12)
        self.assertAlmostEqual(eleven.disagreement(world, lead, tr.blind(world, [1.]*4), reference), 1., places=12)

    def test_seeds_are_new(self):
        ours = {eleven.seed(n, r) for n, k in eleven.COHORTS.items() for r in range(k)}
        used = {pilot.seed("pilot", v, r) for v in eleven.worlds().values() for r in range(20)}
        self.assertEqual(len(ours), sum(eleven.COHORTS.values()))
        self.assertFalse(ours & used)


if __name__ == "__main__":
    unittest.main()
