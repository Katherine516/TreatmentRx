"""The retention-multiplier diagnosis: a logistic retention fit and the v3 study.

The retained-benefit target is the only one that multiplies future value by an
estimated P(return), so it is the only one a wrong retention model can bias
directly. These tests pin that the substitution touches only that multiplier,
that the oracle stays inside the feedback study, and that the logistic fit is
an ordinary converged observed-data estimate.
"""

from __future__ import annotations

import math
import unittest

from treatmentrx.estimation.censoring import CensoringModel, LogisticRetentionModel
from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel
from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.simulation import ra_cohort as rc


class LogisticRetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = rc.generate_ra_cohort(800, 4242)
        cls.model = LogisticRetentionModel(cls.cohort)

    def test_it_converges_and_returns_probabilities(self):
        self.assertLess(self.model.iterations, LogisticRetentionModel.MAX_ITERATIONS)
        for arm in rc.TREATMENT_ARMS:
            for outcome in (0.2, 0.5, 0.8):
                p = self.model.continuation_probability(REFERENCE_FEATURES, outcome, arm)
                self.assertTrue(0.0 < p <= 1.0)

    def test_it_solves_its_own_score_equation(self):
        # The logistic MLE sets sum x (y - p) to zero, up to the small ridge.
        score = [0.0] * len(self.model._coefficients)
        for trajectory in self.cohort:
            for position, stage in enumerate(trajectory.stages):
                if position + 1 >= self.model.n_stages:
                    continue
                row = self.model._row(stage.features, stage.outcome, stage.arm)
                eta = sum(a * b for a, b in zip(row, self.model._coefficients))
                p = 1.0 / (1.0 + math.exp(-eta))
                returned = 1.0 if position + 1 < trajectory.n_observed else 0.0
                score = [s + x * (returned - p) for s, x in zip(score, row)]
        self.assertLess(max(abs(s) for s in score), 0.05)

    def test_burden_arm_retention_falls_faster_with_poor_response(self):
        # The generator's defining feature; the fit should recover its direction.
        drop = lambda arm: (self.model.continuation_probability(REFERENCE_FEATURES, 0.8, arm)
                            - self.model.continuation_probability(REFERENCE_FEATURES, 0.5, arm))
        self.assertGreater(drop("rituximab"), drop("methotrexate-optimization"))

    def test_weights_are_unchanged_by_the_choice_of_retention(self):
        policy = lambda features, stage: "continue-current"
        linear = IntegratedContinuationModel(self.cohort, policy, "p", target="retained", integration_nodes=8)
        logistic = IntegratedContinuationModel(self.cohort, policy, "p", target="retained", integration_nodes=8,
                                               retention="logistic")
        self.assertEqual(linear.censoring._coefficients, logistic.censoring._coefficients)
        self.assertIsInstance(logistic.retention, LogisticRetentionModel)
        self.assertIs(linear.retention, linear.censoring)
        # The terminal stage has no future value for retention to multiply.
        self.assertEqual(linear.raw_q(REFERENCE_FEATURES, "rituximab", 2),
                         logistic.raw_q(REFERENCE_FEATURES, "rituximab", 2))
        with self.assertRaises(ValueError):
            IntegratedContinuationModel(self.cohort, policy, "p", retention="probit")


class RetentionStudyTests(unittest.TestCase):
    def test_v3_refuses_used_seed_blocks_and_records_the_oracle_boundary(self):
        for seed in (study.BASE_SEED, 203010081, 202930081, 203110081):
            with self.assertRaises(ValueError):
                study.protocol(base_seed=seed, version="v3")
        config = study.protocol(base_seed=study.RETENTION_BASE_SEED, version="v3")
        self.assertEqual(config["methods"], list(study.RETENTION_METHODS))
        self.assertIn("never_an_estimator_input", config["oracle_use"])

    def test_the_oracle_is_the_generators_return_probability(self):
        oracle = study.GeneratorRetention()
        for arm in ("rituximab", "TNF-inhibitor"):
            self.assertAlmostEqual(oracle.continuation_probability(REFERENCE_FEATURES, 0.4, arm),
                                   1.0 - rc.dropout_probability(REFERENCE_FEATURES, 0.4, arm))

    def test_a_small_v3_worker_runs_every_variant_on_paired_resamples(self):
        config = study.protocol(replications=1, cohort_size=400, patients=1, bootstrap_replicates=2,
                                reference_draws=20, base_seed=909, version="v3")
        config["integration_nodes"], config["integration_audit_nodes"] = 16, 32
        result = study.worker(909, config)
        self.assertEqual(result["fit_failures"], {})
        terminal = {row["method"]: [p["estimate"] for p in row["pairs"]]
                    for row in result["rows"] if row["stage"] == 2}
        # Retention never touches the final stage, so all retained variants agree there.
        self.assertEqual(terminal["integrated_retained"], terminal["integrated_retained_logistic"])
        self.assertEqual(terminal["integrated_retained"], terminal["integrated_retained_oracle_retention"])
        report = study.summarise([result], [], dict(config, replications=1))
        self.assertIn("integrated_retained_oracle_retention_vs_integrated_retained_stage_1", report["paired_coverage"])
        self.assertIsNotNone(report["methods"]["integrated_retained"]["standardized_error"]["1"])


if __name__ == "__main__":
    unittest.main()
