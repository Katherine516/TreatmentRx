"""Active patient agents: synthetic records only, no MSK-CHORD data.

Needs `real_data` on the path (it sits beside this package):

    PYTHONPATH=src:breast_patient_agent python3 -m unittest tests.test_active_patients
"""
from __future__ import annotations

import math
import random
import statistics
import unittest

try:
    from real_data import agent as ag
    from real_data import survival as sv
    from real_data import world as wd
    HAVE_REAL_DATA = True
except ImportError:  # pragma: no cover - the package is local to the main checkout until it is committed
    HAVE_REAL_DATA = False

if HAVE_REAL_DATA:
    from active_patients import assumptions as asm
    from active_patients import behaviour as bh
    from active_patients import loop
    from active_patients import multistate as ms
    from active_patients import world as aw
    from agent_loop import protocol

NEEDS = unittest.skipUnless(HAVE_REAL_DATA, "real_data is not importable")


def toy_rows(n, seed):
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        r = dict(key="toy{:04d}".format(i), ecog=rng.choice(["0", "1", "2+", "missing"]),
                 visceral=int(rng.random() < .5), liver=int(rng.random() < .3), cns=int(rng.random() < .1),
                 log_ca153=None if rng.random() < .2 else math.log(rng.uniform(10, 200)),
                 cdk_months=rng.uniform(1, 30), progression=int(rng.random() < .8), de_novo=int(rng.random() < .3),
                 prior_chemo=int(rng.random() < .4), prior_endocrine=int(rng.random() < .5),
                 outside=rng.choice(["yes", "no", "unknown"]), age=rng.uniform(35, 80))
        r["a"] = int(rng.random() < (.7 if r["visceral"] else .3))
        r["time"] = rng.expovariate(1 / (18.0 if r["a"] else 24.0))
        r["event"] = int(rng.random() < .8)
        rows.append(r)
    return rows


def toy_behaviour(stop=.03, switch=.02, progression=.08, pause=.01, miss=.02, chemo_stop=.3):
    """Constant baselines; chemotherapy raises early stopping by exp(chemo_stop)."""
    covs = len(bh.COVARIATE_NAMES)

    def beta(rate, pieces, arm=0.0):
        return tuple([math.log(rate)] * pieces + [arm] + [0.0] * (covs - 1))
    coefficients = {"progression_end": beta(progression, 4), "stop_early": beta(stop, 4, chemo_stop),
                    "switch": beta(switch, 4), "pause": beta(pause, 1), "miss_follow_up": beta(miss, 1)}
    return bh.BehaviourModel(bh.CUTS, coefficients, {"paused": 1.0, "lost": .6, "stopped": .1})


@NEEDS
class MultiState(unittest.TestCase):
    def process(self, theta, leave=None):
        cuts = (0.0, 3.0, 6.0, 12.0, 18.0)
        death = (.02, .03, .04, .05, .06)
        leave = leave or {"pause": .02, "miss_follow_up": .03, "stop_early": .05, "switch": .02,
                          "progression_end": .1}
        return ms.Process(cuts, death, tuple(dict(leave) for _ in cuts), {"paused": 1., "lost": .5, "stopped": .2},
                          theta)

    def test_without_an_off_therapy_penalty_behaviour_cannot_move_survival(self):
        exact = sv.piecewise_rmst([.02, .03, .04, .05, .06], (0.0, 3.0, 6.0, 12.0, 18.0, 24.0), 24.0)
        self.assertAlmostEqual(ms.rmst(self.process(0.0), 1.0, 24.0), exact, places=8)

    def test_an_off_therapy_penalty_lowers_rmst_and_scales_with_time_off(self):
        base = ms.rmst(self.process(math.log(2)), 1.0, 24.0)
        more_off = ms.rmst(self.process(math.log(2), {"pause": .02, "miss_follow_up": .03, "stop_early": .2,
                                                      "switch": .02, "progression_end": .1}), 1.0, 24.0)
        self.assertLess(base, ms.rmst(self.process(0.0), 1.0, 24.0))
        self.assertLess(more_off, base)

    def test_occupancy_probabilities_sum_to_survival(self):
        area, p = ms.occupancy(self.process(math.log(1.5)), 1.0, 24.0)
        self.assertGreater(area, 0)
        self.assertTrue(all(v >= -1e-12 for v in p.values()))
        self.assertLess(sum(p.values()), 1.0)

    def test_the_sampler_agrees_with_the_exact_rmst(self):
        proc = self.process(math.log(2))
        rng = random.Random(3)
        draws = []
        for _ in range(6000):
            death, _ = ms.sample(proc, 1.0, rng, 24.0)
            draws.append(24.0 if death is None else death)
        se = statistics.stdev(draws) / math.sqrt(len(draws))
        self.assertLess(abs(statistics.mean(draws) - ms.rmst(proc, 1.0, 24.0)), 4 * se)

    def test_a_patient_who_never_starts_begins_off_therapy(self):
        proc = self.process(math.log(2))
        self.assertLess(ms.rmst(proc, 1.0, 24.0, {"stopped": 1.0}), ms.rmst(proc, 1.0, 24.0))


@NEEDS
class Extraction(unittest.TestCase):
    """A hand-built timeline: CDK4/6 course, then a fulvestrant line with a pause, a contact gap and a switch."""

    def timeline(self):
        def rec(start, stop, agent, subtype):
            return {"START_DATE": str(start), "STOP_DATE": str(stop), "AGENT": agent, "SUBTYPE": subtype}
        return [rec(-400, -10, "PALBOCICLIB", "Targeted"), rec(0, 60, "FULVESTRANT", "Hormone"),
                rec(90, 200, "FULVESTRANT", "Hormone"), rec(230, 400, "CAPECITABINE", "Chemo")]

    def test_pause_gap_and_switch_are_read_in_order(self):
        r = dict(key="p1", time=600 / 30.4375, a=0)
        contacts = {0, 30, 60, 90, 150, 200, 230}
        states, exit_ = bh.episode(r, self.timeline(), progression=[], contacts=contacts)
        names = [s for s, *_ in states]
        self.assertEqual(exit_, "switch")
        self.assertEqual(names, ["on", "paused", "on"])
        self.assertEqual(states[0][3], "paused")
        self.assertEqual(states[-1][3], "switched")

    def test_progression_before_the_stop_makes_it_a_progression_end(self):
        r = dict(key="p1", time=600 / 30.4375, a=0)
        _, exit_ = bh.episode(r, self.timeline(), progression=[180], contacts={0, 60, 90, 180, 200})
        self.assertEqual(exit_, "progression_end")

    def test_a_long_contact_gap_is_missed_follow_up(self):
        r = dict(key="p1", time=600 / 30.4375, a=0)
        tl = self.timeline()[:2] + [{"START_DATE": "61", "STOP_DATE": "300", "AGENT": "FULVESTRANT",
                                     "SUBTYPE": "Hormone"}]
        states, _ = bh.episode(r, tl, progression=[], contacts={0, 30, 61, 250})
        self.assertIn("lost", [s for s, *_ in states])

    def test_still_on_the_line_at_the_end_of_follow_up_is_censored(self):
        r = dict(key="p1", time=150 / 30.4375, a=0)
        states, exit_ = bh.episode(r, self.timeline(), progression=[], contacts={0, 60, 90, 140})
        self.assertIsNone(exit_)
        self.assertIsNone(states[-1][3])

    def test_the_fit_recovers_a_constant_rate(self):
        rows = toy_rows(400, 1)
        rng = random.Random(2)
        episodes = []
        for r in rows:
            t = rng.expovariate(.05)
            end = min(t, 24.0)
            episodes.append(dict(key=r["key"], exit="stop_early" if t < 24 else None,
                                 states=[("on", 0.0, end, "stopped" if t < 24 else None)]))
        model = bh.fit(rows, episodes)
        rate = statistics.mean(model.leave_on(r, r["a"])[1]["stop_early"] for r in rows)
        self.assertLess(abs(rate - .05), .012)


@NEEDS
class World(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = toy_rows(300, 7)
        cls.base, _ = wd.fit_world(cls.rows, 1e6)
        cls.model = toy_behaviour()
        cls.world = aw.ActiveWorld(cls.base, cls.model, math.log(2))

    def test_calibration_reproduces_msk1_under_observed_behaviour(self):
        for r in self.rows[:40]:
            for a in (0, 1):
                self.assertAlmostEqual(self.world.itt(r, a), self.base.truth(r, a), places=7)

    def test_with_no_off_therapy_penalty_nothing_is_recalibrated(self):
        flat = aw.ActiveWorld(self.base, self.model, 0.0)
        r = self.rows[0]
        self.assertEqual(flat.c(r, 1), 1.0)
        self.assertAlmostEqual(flat.itt(r, 1, 4.0), flat.pp(r, 1), places=8)

    def test_less_persistence_is_worse_and_per_protocol_is_best(self):
        r = self.rows[3]
        values = [self.world.itt(r, 1, s) for s in (0.0, 1.0, 2.0, 4.0)]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertAlmostEqual(values[0], self.world.pp(r, 1), places=12)
        self.assertLess(self.world.itt(r, 1, 1.0, 1.0, .2), self.world.itt(r, 1))

    def test_ipcw_per_protocol_outcome_is_unbiased_for_the_per_protocol_value(self):
        data = self.world.draw(3000, 11, scale=2.0, pi=.1)
        y = self.world.ipcw_outcome(data, scale=2.0, pi=.1)
        truth = statistics.mean(self.world.pp(r, r["a"]) for r in data)
        se = statistics.stdev(y) / math.sqrt(len(y))
        self.assertLess(abs(statistics.mean(y) - truth), 4 * se)
        itt = statistics.mean(self.world.itt(r, r["a"], 2.0, 1.0, .1) for r in data)
        self.assertGreater(truth, itt)  # the per-protocol target is not the intention-to-treat one

    def test_draw_records_the_order_and_the_first_deviation(self):
        data = self.world.draw(200, 5, scale=1.0, pi=.5)
        self.assertTrue(all(r["a"] in (0, 1) for r in data))
        self.assertGreater(sum(r["deviation"] == 0.0 for r in data), 50)  # never started deviates at once


@NEEDS
class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = toy_rows(300, 7)
        base, _ = wd.fit_world(rows, 1e6)
        cls.world = aw.ActiveWorld(base, toy_behaviour(), math.log(1.5))
        data = cls.world.draw(300, 3)
        y = [min(1.0, r["time"] / ag.TAU) if (r["event"] or r["time"] >= ag.TAU) else .7 for r in data]
        cls.agent = ag.RealDataAgent(ag.fit_agent(data, y, diagnostics=False), causal_gate=False)

    def test_the_persona_round_trip_is_lossless(self):
        r = self.world.rows[5]
        row = loop.intake(loop.observation("p", r))
        for k in loop.PERSONA:
            self.assertEqual(row[k], r[k])
        self.assertEqual([self.agent.model.q(row, a) for a in (0, 1)], [self.agent.model.q(r, a) for a in (0, 1)])

    def test_every_message_passes_its_check_and_none_carries_truth(self):
        log = []
        loop.run(self.world, self.agent, 30, 1, .5, 2.0, .2, log=log)
        kinds = {m["kind"] for m in log}
        self.assertEqual(kinds, {"observation", "recommendation", "order", "outcome", loop.KIND})
        with self.assertRaises(protocol.ProtocolError):
            loop.check_patient_action(dict(loop.patient_action("p", 0.0, "start", "on"), truth=1))
        with self.assertRaises(protocol.ProtocolError):
            loop.check_patient_action(loop.patient_action("p", 0.0, "teleport", "on"))

    def test_order_probabilities(self):
        for advised in (None, 0, 1):
            p = loop.order_probabilities(.3, advised, .6)
            self.assertAlmostEqual(sum(p.values()), 1.0)
        self.assertAlmostEqual(loop.order_probabilities(.3, 1, .6)[1], .3 + .7 * .6)

    def test_expected_value_reduces_to_its_two_ends(self):
        w, r = self.world, self.world.rows[2]
        self.assertAlmostEqual(loop.expected(w, r, 1, 1.0, 1.0, 0.0), w.itt(r, 1))
        e = w.ps(r)
        usual = e * w.itt(r, 1) + (1 - e) * w.itt(r, 0)
        self.assertAlmostEqual(loop.expected(w, r, None, .5, 2.0, 0.0), usual)
        self.assertAlmostEqual(loop.expected(w, r, 1, 0.0, 1.0, 0.0), usual)  # nobody follows: usual care

    def test_the_sampled_loop_agrees_with_the_exact_value(self):
        out = loop.run(self.world, self.agent, 3000, 9, .6, 2.0, .1)
        exact = statistics.mean(loop.expected(self.world, b, adv, .6, 2.0, .1) for b, adv, _, _ in out)
        sampled = [real for *_, real in out]
        se = statistics.stdev(sampled) / math.sqrt(len(sampled))
        self.assertLess(abs(statistics.mean(sampled) - exact), 4 * se)


@NEEDS
class Assumptions(unittest.TestCase):
    def test_defaults_are_inside_their_sweeps(self):
        self.assertIn(asm.RHO_DEFAULT, asm.RHO_SWEEP)
        self.assertIn(asm.PI_DEFAULT, asm.PI_SWEEP)
        self.assertIn(asm.THETA_DEFAULT, asm.THETA_SWEEP)
        self.assertIn(asm.KAPPA_DEFAULT, asm.KAPPA_SWEEP)
        self.assertIn(asm.SCALE_OBSERVED, asm.SCALE_SWEEP)

    def test_nothing_assumed_is_fitted(self):
        """The behaviour model holds fitted hazards only; advice-following and the never-start share and
        the off-therapy penalty are not among its fields."""
        names = set(toy_behaviour().coefficients) | set(toy_behaviour().returns)
        self.assertFalse(names & {"rho", "pi", "theta", "kappa", "follow_advice", "not_start"})


if __name__ == "__main__":
    unittest.main()
