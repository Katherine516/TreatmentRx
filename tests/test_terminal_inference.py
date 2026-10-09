from __future__ import annotations

import math
import random
import unittest

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation import linalg
from treatmentrx.estimation.bounded_continuation import (_bounded_objective, action_row, bounded_mean_gradient,
                                                         bounded_normal_mean, bounded_row_scores,
                                                         bounded_sandwich_covariance)
from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel
from treatmentrx.feedback import integrated_continuation_study as continuation_study
from treatmentrx.feedback import terminal_inference as ti
from treatmentrx.simulation import retention_worlds


class TerminalEstimatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = retention_worlds.cohort(800, 1131, "baseline")
        cls.profiles = [dict(t.stages[2].features) for t in retention_worlds.cohort(3, 1132, dropout=False)]
        cls.model, cls.support, cls.data = ti.terminal_fit(cls.cohort)

    def test_terminal_fit_is_the_integrated_models_terminal_regression(self):
        """Shared code, so identical contrasts; a reimplementation could drift."""
        integrated = IntegratedContinuationModel(self.cohort, lambda f, s: TREATMENT_ARMS[0], "fixed-test",
                                                 bounded_solver="newton")
        expected = [integrated.raw_q(f, a, 2)-integrated.raw_q(f, b, 2) for f in self.profiles for a, b in ti.PAIRS]
        self.assertEqual(ti.contrasts(self.model, self.profiles), expected)
        self.assertEqual(ti.PAIRS, continuation_study.PAIRS)
        self.assertEqual(self.support, integrated.support["2"])

    def test_row_scores_sum_to_the_objective_gradient(self):
        rng = random.Random(5)
        design, outcomes, weights = self.data
        parameters = [b/self.model.sd+rng.gauss(0, .3) for b in self.model.beta]+[1/self.model.sd*1.1]
        ridge = 1e-6
        _, gradient, _ = _bounded_objective(parameters, design, outcomes, weights, ridge)
        scores = bounded_row_scores(parameters, design, outcomes, weights)
        for i in range(len(parameters)):
            total = sum(s[i] for s in scores)+(ridge*parameters[i] if i < len(parameters)-1 else 0.)
            self.assertAlmostEqual(total, gradient[i], delta=1e-8*(1+abs(gradient[i])))
        self.assertTrue(any(y in (0, 1) for y in outcomes), "fixture must exercise the censored branches")

    def test_mean_gradient_matches_finite_differences(self):
        theta = [b/self.model.sd for b in self.model.beta]
        precision = 1/self.model.sd
        for f in self.profiles:
            for arm in TREATMENT_ARMS:
                row = action_row(f, arm)
                mean = lambda t, p: bounded_normal_mean(linalg.dot(row, t)/p, 1/p)
                gradient = bounded_mean_gradient(self.model, row)
                for i in [k for k, v in enumerate(row) if v][:4]:
                    up, down = list(theta), list(theta)
                    up[i] += 1e-6
                    down[i] -= 1e-6
                    self.assertAlmostEqual(gradient[i], (mean(up, precision)-mean(down, precision))/2e-6, places=6)
                step = 1e-4*precision
                self.assertAlmostEqual(gradient[-1], (mean(theta, precision+step)-mean(theta, precision-step))/(2*step),
                                       places=6)

    def test_sandwich_agrees_with_model_based_variance_under_correct_specification(self):
        """Correctly specified and lightly weighted: the two should nearly agree."""
        design, outcomes, weights = self.data
        sandwich = bounded_sandwich_covariance(self.model, design, outcomes, weights)
        parameters = [b/self.model.sd for b in self.model.beta]+[1/self.model.sd]
        model_based = linalg.inverse(_bounded_objective(parameters, design, outcomes, weights, 1e-6)[2])
        ratios = sorted(math.sqrt(sandwich[i][i]/model_based[i][i]) for i in range(len(parameters)))
        self.assertTrue(.75 < ratios[len(ratios)//2] < 1.33, ratios)
        errors = ti.sandwich_errors(self.model, self.data, self.profiles)
        self.assertEqual(len(errors), len(self.profiles)*len(ti.PAIRS))
        self.assertTrue(all(e > 0 and math.isfinite(e) for e in errors))


class TerminalProtocolTests(unittest.TestCase):
    def test_protocol_protects_consumed_blocks_and_the_seed_layout(self):
        config = ti.protocol()
        self.assertEqual(config["sizes"], [800, 400])
        self.assertEqual(config["bootstrap_prefixes"], [40, 80, 400])
        self.assertGreater(config["t_critical"]["40"], config["t_critical"]["400"])
        self.assertGreater(config["t_critical"]["400"], config["normal_critical"])
        with self.assertRaises(ValueError):
            ti.protocol(blocks={800: 204110091, 400: 204410091})
        with self.assertRaises(ValueError):
            ti.protocol(blocks={800: 203010081+5, 400: 204410091})
        with self.assertRaises(ValueError):
            ti.protocol(datasets=501)
        with self.assertRaises(ValueError):
            ti.protocol(prefixes=(40, 80))
        with self.assertRaises(ValueError):
            ti.protocol(sizes=(600,))
        self.assertTrue(all(abs(ti.BLOCKS[a]-ti.BLOCKS[b]) >= 20000 for a in ti.BLOCKS for b in ti.BLOCKS if a != b))

    def test_workers_are_deterministic_and_record_their_seeds(self):
        config = ti.protocol(sizes=(800,), datasets=2, bootstrap_replicates=3, oracle_datasets=2,
                             panel_patients=2, prefixes=(2, 3))
        first = ti.bootstrap_worker(800, 1, config)
        self.assertEqual(first, ti.bootstrap_worker(800, 1, config))
        self.assertEqual(first["seed"], ti.BLOCKS[800]+10)
        self.assertEqual(len(first["point"]), 2*len(ti.PAIRS))
        self.assertEqual(set(first["bootstrap_sd"]), {"2", "3"})
        oracle = ti.oracle_worker(800, 0, config)
        self.assertEqual([f["seed"] for f in oracle["fits"]],
                         [ti.BLOCKS[800]+ti.ORACLE_OFFSET+1, ti.BLOCKS[800]+ti.ORACLE_OFFSET+11])


class TerminalSummaryTests(unittest.TestCase):
    """Synthetic records with known standard errors exercise the accounting."""

    @classmethod
    def setUpClass(cls):
        cls.config = ti.protocol(sizes=(800,), datasets=4, bootstrap_replicates=3, oracle_datasets=40,
                                 panel_patients=2, prefixes=(2, 3))
        cls.truth = ti.references(ti.panel(cls.config))

    def _records(self):
        rng = random.Random(7)
        width = len(self.truth)
        oracle = {"kind": "oracle", "size": 800, "failure": None, "result": {"fits": [
            {"point": [t+rng.gauss(0, .01) for t in self.truth]} for _ in range(40)]}}
        exact = [t+.001 for t in self.truth]
        boot = lambda index, sds: {"kind": "bootstrap", "size": 800, "failure": None, "result": {
            "index": index, "point": exact, "sandwich_se": [.01]*width, "bootstrap_sd": sds,
            "bootstrap_failures": [], "support": {a: 9 for a in TREATMENT_ARMS}, "endpoints": 3}}
        return [oracle,
                boot(0, {"2": [.01]*width, "3": [.01]*width}),
                boot(1, {"2": None, "3": [.01]*width}),
                # A tiny SE excludes the truth for every pair.
                boot(2, {"2": [1e-6]*width, "3": [1e-6]*width}),
                {"kind": "bootstrap", "size": 800, "result": None, "failure": {"key": ["bootstrap", 800, 3]}}]

    def test_failures_and_unavailable_intervals_stay_in_the_denominator(self):
        config = dict(self.config, intervals=list(ti.INTERVALS))
        records = self._records()
        # The summary reads named prefixes; map this fixture's onto them.
        for r in records:
            if r["kind"] == "bootstrap" and r["result"]:
                sds = r["result"]["bootstrap_sd"]
                r["result"]["bootstrap_sd"] = {"40": sds["2"], "80": sds["3"], "400": sds["3"]}
        config["t_critical"] = {"40": config["t_critical"]["2"], "80": config["t_critical"]["3"],
                                "400": config["t_critical"]["3"]}
        summary = ti.summarise_size(800, records, config, ti.panel(config), self.truth)
        coverage = {m: v["family_coverage"] for m, v in summary["coverage"].items()}
        self.assertEqual(summary["datasets_completed"], 3)
        self.assertAlmostEqual(coverage["bootstrap_40_normal"], 1/4)
        self.assertAlmostEqual(coverage["bootstrap_400_normal"], 2/4)
        self.assertAlmostEqual(coverage["sandwich_normal"], 3/4)
        self.assertEqual(summary["oracle_fits_completed"], 40)
        self.assertLess(summary["se_ratio_to_oracle_sd"]["sandwich_normal"]["median"], 1.5)
        self.assertIn("P1", ti.predictions({"800": summary}, config)["800"])


if __name__ == "__main__":
    unittest.main()
