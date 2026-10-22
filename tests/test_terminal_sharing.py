"""Heterogeneity-dial world, pooling-dial learners and the phase-diagram study."""
from __future__ import annotations

import hashlib
import importlib.util
import itertools
import math
from pathlib import Path
import random
import statistics
import tempfile
import unittest

from treatmentrx.simulation import terminal_benefit as original
from treatmentrx.simulation import terminal_sharing as world

OPTIONAL = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))


def simulated_value(target, table, n, seed, weights_x=world.UNIFORM, weights_y=world.UNIFORM):
    """Independent Monte Carlo check of the exact recursion, by forward simulation."""
    rng = random.Random(seed)
    outcomes = []
    for _ in range(n):
        h = original.History(rng.gauss(0, 1), rng.choices(original.BASELINE, weights_x)[0],
                             rng.choices(original.BASELINE, weights_y)[0], rng.choice((-1, 1)), 0)
        for t in range(4):
            a = table[t][(h.x, h.y, h.state, h.previous)]
            h = world.transition(target, h, t, a, rng.random(), rng.gauss(0, .5))
        outcomes.append(h.biomarker)
    return statistics.mean(outcomes), statistics.stdev(outcomes)/math.sqrt(n)


def constant_table(action):
    return tuple({s: action for s in world.STATES} for _ in range(4))


class SharingWorldTests(unittest.TestCase):
    def test_dial_bounds(self):
        for bad in (-.1, 2.5, float("nan"), True):
            with self.assertRaises(ValueError):
                world.SharingTarget(kappa=bad)
        with self.assertRaises(ValueError):
            world.SharingTarget(n_actions=3)

    def test_kappa_zero_shares_the_effect_exactly(self):
        h = original.History(0., .5, -1., 1, 0)
        shared = world.SharingTarget(0.)
        effects = [world.increment(shared, h, t, 1) - world.increment(shared, h, t, 0) for t in range(4)]
        self.assertTrue(all(math.isclose(e, effects[0]) for e in effects))
        varied = world.SharingTarget(1.)
        effects = [world.increment(varied, h, t, 1) - world.increment(varied, h, t, 0) for t in range(4)]
        self.assertNotAlmostEqual(effects[0], effects[3])

    def test_exact_value_matches_forward_simulation(self):
        target = world.SharingTarget(.5, .6)
        for table, weights in ((constant_table(1), {}), (world.oracle_table(target), {}),
                               (world.oracle_table(target), dict(weights_x=world.SHIFTED_X, weights_y=world.SHIFTED_Y))):
            exact = world.policy_value(target, table, **weights)
            mc, se = simulated_value(target, table, 20000, 7, **weights)
            self.assertLess(abs(exact - mc), 4*se)

    def test_oracle_table_attains_and_dominates(self):
        target = world.SharingTarget(1., .6)
        best = world.optimal_value(target)
        self.assertAlmostEqual(world.policy_value(target, world.oracle_table(target)), best, places=12)
        rng = random.Random(3)
        for _ in range(50):
            table = tuple({s: rng.randrange(2) for s in world.STATES} for _ in range(4))
            self.assertLessEqual(world.policy_value(target, table), best + 1e-12)

    def test_invalid_population_and_table(self):
        target = world.SharingTarget()
        with self.assertRaises(ValueError):
            world.optimal_value(target, weights_x=(.5, .5, 0, .1))
        bad = constant_table(1)
        bad[0][world.STATES[0]] = 2
        with self.assertRaises(ValueError):
            world.policy_value(target, bad)

    def test_modifier_shapes(self):
        h = original.History(0., 1., 1., 1, 0)
        def effect(target, t):
            return world.increment(target, h, t, 1) - world.increment(target, h, t, 0)
        constant, varying = (world.SharingTarget(0., .6, modifier=m) for m in ("constant", "stage_varying"))
        none = world.SharingTarget(0., 0.)
        self.assertAlmostEqual(effect(constant, 0) - effect(none, 0), .6)
        self.assertAlmostEqual(effect(constant, 3) - effect(none, 3), .6)
        self.assertAlmostEqual(effect(varying, 3) - effect(none, 3), -.6)
        with self.assertRaises(ValueError):
            world.SharingTarget(modifier="other")

    def test_deterministic_cohort(self):
        target = world.SharingTarget(.25)
        self.assertEqual(world.generate(5, 1, target), world.generate(5, 1, target))
        self.assertNotEqual(world.generate(5, 1, target), world.generate(5, 2, target))


@unittest.skipUnless(OPTIONAL, "terminal-research extra not installed")
class PoolingDialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.estimation import terminal_sharing as dial
        cls.dial = dial
        cls.target = world.SharingTarget(.5)
        cls.cohort = world.generate(240, 11, cls.target)

    def test_default_penalty_is_unchanged(self):
        from treatmentrx.estimation.terminal_ensemble import Spec, fit_learner
        spec = Spec("q_pooled_Y", "pooled", "Y")
        old = fit_learner(self.cohort, spec, self.target)
        explicit = fit_learner(self.cohort, spec, self.target, deviation_penalty=50.0)
        self.assertEqual(old.coefficients[0].tolist(), explicit.coefficients[0].tolist())
        with self.assertRaises(ValueError):
            fit_learner(self.cohort, spec, self.target, deviation_penalty=0.)

    def test_dial_endpoints(self):
        import numpy as np
        from treatmentrx.estimation.terminal_ensemble import Spec, fit_learner
        shared = self.dial.fit_dial_member(self.cohort, self.target, "shared")
        nearly = fit_learner(self.cohort, Spec("p", "pooled", "Y"), self.target, deviation_penalty=1e9)
        histories = world.canonical_histories()
        for t in range(4):
            self.assertTrue(np.allclose(shared.values(histories, t), nearly.values(histories, t), atol=1e-5))
        loose = self.dial.fit_dial_member(self.cohort, self.target, "pool_0.1")
        early, late = (loose.values(histories, t)[:, 1] - loose.values(histories, t)[:, 0] for t in (0, 3))
        self.assertGreater(float(np.abs(early - late).max()), .05)
        early, late = (shared.values(histories, t)[:, 1] - shared.values(histories, t)[:, 0] for t in (0, 3))
        self.assertTrue(np.allclose(early, late))

    def test_choices_ignore_the_biomarker(self):
        rng = random.Random(5)
        histories = world.canonical_histories()
        moved = [original.History(rng.gauss(0, 3), h.x, h.y, h.state, h.previous) for h in histories]
        for name in ("pool_1", "shared", "stage"):
            model = self.dial.fit_dial_member(self.cohort, self.target, name)
            for t in range(4):
                self.assertEqual(list(model.choose(histories, t)), list(model.choose(moved, t)))

    def test_selection_rules(self):
        tie = self.dial.select([[1., 1.], [2., 2.]])
        self.assertEqual((tie["argmax"], tie["one_se"]), (1, 1))  # ties go toward more pooling
        noisy_gain = [[1., 0.], [-1., 0.]] * 20 + [[.2, 0.]]
        chosen = self.dial.select(noisy_gain)
        self.assertEqual((chosen["argmax"], chosen["one_se"]), (0, 1))
        clear_gain = [[1., 0.], [1.1, 0.]] * 20
        self.assertEqual(self.dial.select(clear_gain)["one_se"], 0)

    def test_cross_validation_is_patient_disjoint(self):
        scores, models = self.dial.cross_validate(self.cohort, self.target, 1, folds=2, names=("pool_1", "shared"))
        self.assertEqual(scores.shape, (240, 2))
        ids = [m[0].training_ids for m in models]
        self.assertEqual(len(ids[0] | ids[1]), 240)
        self.assertEqual(len(ids[0] & ids[1]), 0)


@unittest.skipUnless(OPTIONAL, "terminal-research extra not installed")
class SharingStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.feedback import terminal_sharing as study
        cls.study = study
        cls.records = [study._task(("fixture", k, 0.0, 200, r, 2)) for k in (0.0, 1.0) for r in range(2)]

    def test_seed_namespaces(self):
        seeds = {self.study.seed(p, k, o, n, r, role) for p in self.study.PHASES for k in (0., 1.)
                 for o in (0., .6) for n in (300, 1000) for r in range(3) for role in ("train", "folds")}
        self.assertEqual(len(seeds), len(self.study.PHASES)*2*2*2*3*2)
        # Adding modifier shapes must not move the completed development seeds.
        key = f"{world.VERSION}/development/0.5/0.6/300/4/train"
        self.assertEqual(self.study.seed("development", .5, .6, 300, 4, "train"),
                         int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big"))
        self.assertNotEqual(self.study.seed("probe", .5, .6, 300, 4, "train"),
                            self.study.seed("probe", .5, .6, 300, 4, "train", "stage_varying"))
        with self.assertRaises(ValueError):
            self.study.seed("pilot", 0., 0., 300, 0, "train")

    def test_fixture_datasets_are_exact_and_consistent(self):
        from treatmentrx.estimation.terminal_sharing import DIAL
        for record in self.records:
            self.assertIsNone(record["error"])
            r = record["result"]
            values = [r["candidates"][name]["value"] for name in DIAL]
            self.assertEqual(r["candidates"][r["picks"]["oracle_lambda"]]["value"], max(values))
            for c in r["candidates"].values():
                self.assertLessEqual(c["value"], r["oracle"]["value"] + 1e-12)
                self.assertLessEqual(c["shifted_value"], r["oracle"]["shifted_value"] + 1e-12)
                self.assertEqual(c["biomarker_mismatches"], 0)
            self.assertEqual(len(r["fold_values"]), len(DIAL))

    def test_summary_and_predictions(self):
        failed = dict(result=None, error="ValueError: injected", key=[1.0, 0.0, 200, 9])
        summary = self.study.summarize(self.records + [failed], {})
        self.assertEqual(summary["attempted"], 5)
        self.assertEqual(summary["failures"], 1)
        cell = next(c for c in summary["cells"] if c["kappa"] == 1.0)
        self.assertEqual((cell["attempted"], cell["completed"]), (3, 2))
        self.assertEqual(cell["training_population"]["shared"]["versus_shared"]["mean"], 0)
        for value in summary["predictions"].values():
            self.assertIn(value, (True, False, None))
        self.assertFalse(summary["confirmatory"])

    def test_completed_output_is_immutable(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                self.study.run(Path(tmp), "fixture", dict(kappas=[0.], omitted=[0.], sizes=[200], replicates=1, folds=2))


@unittest.skipUnless(OPTIONAL, "terminal-research extra not installed")
class SharingProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.feedback import terminal_sharing as study
        from treatmentrx.feedback import terminal_sharing_probe as probe
        cls.study, cls.probe = study, probe

    def test_large_limit_records_and_interaction(self):
        from unittest.mock import patch
        with patch.dict(self.probe.LARGE, n=400):
            records = [self.probe.large_task(args) for args in
                       ((1.0, 0.0, "constant", 0), (1.0, 0.6, "constant", 0), (1.0, 0.6, "stage_varying", 0))]
        self.assertTrue(all(r["error"] is None for r in records))
        cells = self.probe.analyze_large(records + [dict(key=[1.0, 0.9, "constant", 0], result=None, error="X")])
        self.assertEqual(len(cells), 3)
        base = next(c for c in cells if c["omitted"] == 0)
        self.assertEqual(base["interaction"], 0)
        self.assertEqual(base["table_agreement_with_omitted_zero"]["shared"], 1)
        for c in cells:
            self.assertTrue(all(v >= -1e-12 for v in c["regret"].values()))

    def test_replication_tasks_cover_the_grid(self):
        tasks = self.probe.replication_tasks(self.probe.REPLICATION)
        self.assertEqual(len(tasks), 3*4*2*20)
        self.assertEqual(len(set(tasks)), len(tasks))
        self.assertTrue(all(t[0] == "probe" for t in tasks))

    def test_confirmation_plan_is_planning_only(self):
        records = [self.study._task(("fixture", k, 0.0, 200, r, 2)) for k in (0.0, 1.0) for r in range(3)]
        plan = self.probe.confirmation_plan(records)
        self.assertFalse(plan["launched"])
        self.assertEqual(plan["cells"], 24)
        self.assertTrue(any(r["reason"] == "no planning data" for r in plan["not_sizable"]))
        for row in plan["hypotheses"]:
            self.assertTrue(row["required"] is None or row["required"] >= 1)


class SharingConfirmationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.feedback import terminal_sharing_confirmation as confirmation
        cls.c = confirmation

    def test_frozen_allocation(self):
        tasks = self.c.tasks()
        self.assertEqual(len(tasks), 4540)
        self.assertEqual(len(set(tasks)), 4540)
        self.assertEqual(len(self.c.cells()), 24)
        self.assertIn(self.c.EXPECTED_H3_FAILURE, self.c.cells())
        self.assertEqual(self.c.replicates(self.c.EXPECTED_H3_FAILURE), 1820)

    def test_exact_statistics(self):
        self.assertAlmostEqual(self.c.t_upper_p(2.093, 19), .025, places=4)
        self.assertAlmostEqual(self.c.t_upper_p(-2.093, 19), .975, places=4)
        exact = sum(math.comb(30, i) * .25**i * .75**(30-i) for i in range(6))
        self.assertAlmostEqual(self.c.binomial_cdf(5, 30, .25), exact, places=12)
        self.assertAlmostEqual(self.c.clopper_pearson_upper(0, 20), 1 - .05**(1/20), places=9)
        self.assertEqual(self.c.holm({"a": .001, "b": .02, "c": .04}), {"a": True, "b": True, "c": True})
        self.assertEqual(self.c.holm({"a": .001, "b": .03, "c": .04}), {"a": True, "b": False, "c": False})

    def _records(self, drop=0, fail_in=None):
        rng = random.Random(1)
        records = []
        for shape, k, o, n in self.c.cells():
            for r in range(self.c.replicates((shape, k, o, n))):
                cell = (shape, k, o, n)
                if cell == self.c.EXPECTED_H3_FAILURE:
                    value = -.05 if r % 10 < 3 else .01
                elif k >= .5:
                    value = .1 + rng.gauss(0, .02)
                elif k == 0 and o == 0:
                    value = -.002 + rng.gauss(0, .004)
                else:
                    value = -.05 if r % 10 == 0 else .0
                result = dict(candidates=dict(chosen=dict(value=value), shared=dict(value=0.)),
                              picks=dict(cv_argmax="chosen", shared="shared"))
                failed = cell == fail_in and r == 1  # a dataset that would not have been a loss
                records.append(dict(key=[k, o, n, r], modifier=shape, result=None if failed else result,
                                    error="ValueError: injected" if failed else None))
        return records[drop:]

    def test_hypotheses_and_prespecified_failure(self):
        summary = self.c.analyze(self._records())
        self.assertEqual(summary["status"], "complete")
        self.assertTrue(summary["families"]["H1"])
        self.assertTrue(summary["families"]["H2"])
        self.assertFalse(summary["families"]["H3_all_cells"])
        self.assertTrue(summary["families"]["H3_excluding_prespecified_likely_failure"])
        flagged = [r for r in summary["cells"] if r.get("h3", {}).get("prespecified_likely_failure")]
        self.assertEqual(len(flagged), 1)
        self.assertFalse(flagged[0]["h3"]["confirmed"])

    def test_missing_records_and_failures(self):
        self.assertEqual(self.c.analyze(self._records(drop=1))["status"], "inconclusive")
        cell = ("constant", 0.25, 0.0, 300)
        summary = self.c.analyze(self._records(fail_in=cell))
        row = next(r for r in summary["cells"] if (r["modifier"], r["kappa"], r["omitted"], r["n"]) == cell)
        self.assertEqual(row["h3"]["losses"], 46)  # 45 observed losses plus the failed dataset
        self.assertEqual(summary["failed"], 1)

    def test_launch_needs_matching_manifest_and_flag(self):
        from treatmentrx.feedback.terminal_study import source_identity
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text('{"source_identity": "not-this-source"}')
            with self.assertRaises(ValueError):
                self.c.run(Path(tmp) / "out", manifest)
            manifest.write_text('{"source_identity": "%s"}' % source_identity()["sha256"])
            with self.assertRaises(PermissionError):
                self.c.run(Path(tmp) / "out", manifest)
            self.assertFalse((Path(tmp) / "out").exists())


if __name__ == "__main__":
    unittest.main()
