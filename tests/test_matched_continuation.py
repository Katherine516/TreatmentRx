from __future__ import annotations

import math
import random
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.estimation.bounded_continuation import BoundedNormalRegression, bounded_normal_mean, latent_moments, FixedContinuationModel
from treatmentrx.estimation.inference import m_out_of_n_bootstrap, joint_bootstrap
from treatmentrx.estimation.q_learning import QLearningModel
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.simulation.ra_cohort import generate_ra_cohort


class FrozenReferenceTests(unittest.TestCase):
    def test_snapshot_actions_and_identity_survive_mutating_original_fit(self):
        model = QLearningModel(generate_ra_cohort(100, 810), compute_covariance=False)
        frozen = qr.freeze_q_policy(model)
        actions = [model.recommend(REFERENCE_FEATURES, j) for j in range(3)]
        identity = frozen.policy_id
        model._beta = [0.0] * len(model._beta)
        self.assertEqual([frozen(REFERENCE_FEATURES, j) for j in range(3)], actions)
        self.assertEqual(frozen.policy_id, identity)

    def test_wrong_menu_and_unidentified_policies_are_rejected(self):
        with self.assertRaises(ValueError):
            qr.FrozenContinuation("", lambda f, j: "continue-current")
        policy = qr.FrozenContinuation("bad", lambda f, j: "unknown")
        with self.assertRaises(ValueError):
            qr.action_value(REFERENCE_FEATURES, "rituximab", 1, continuation=policy)
        with self.assertRaises(ValueError):
            qr.action_value(REFERENCE_FEATURES, "unknown", 2)
        with self.assertRaises(ValueError):
            qr.action_value(REFERENCE_FEATURES, "rituximab", 1, continuation=lambda f, j: "rituximab")

    def test_finite_two_stage_enumeration_matches_the_fixed_policy_integrator(self):
        # Independently enumerate all states and rewards in a tiny world.
        a, b = "continue-current", "rituximab"
        means = {(0, a): .2, (0, b): .4, (1, a): .1, (1, b): .8,
                 (2, a): .6, (2, b): .3}
        policy = qr.FrozenContinuation("two_state_opposite_choices_v1",
                                       lambda f, j: b if f["s"] == 1 else a, (a, b))
        def transition(f, arm, outcome, rng):
            return {"s": 1 if rng.random() < (.25 if arm == a else .75) else 2}
        def reward(f, arm, world=qr.DEFAULT_WORLD):
            return means[(f["s"], arm)]
        with patch.object(qr, "latent_mean", reward), patch.object(qr.rc, "transition", transition), \
                patch.object(qr.rc, "_OUTCOME_NOISE_SD", 0.0), \
                patch.object(qr.rc, "dropout_probability", lambda *args: .2):
            for arm, chance in ((a, .25), (b, .75)):
                future = chance * .8 + (1-chance) * .6
                for target, retention in ((qr.COMPLETE_FOLLOWUP, 1), (qr.RETAINED, .8)):
                    exact = means[(0, arm)] + retention * future
                    estimate = qr.action_value({"s": 0}, arm, 0, 2, target, draws=12000, seed=311,
                                               continuation=policy)
                    self.assertLess(abs(estimate.value-exact), 5 * estimate.monte_carlo_se + 1e-12)
                    self.assertEqual(estimate.continuation_id, policy.policy_id)

    def test_stage_zero_frozen_paths_have_no_nested_maximum(self):
        policy = qr.FrozenContinuation("constant_v1", lambda f, j: "continue-current")
        estimate = qr.action_value(REFERENCE_FEATURES, "rituximab", 0, draws=10, seed=312, continuation=policy)
        self.assertEqual(estimate.method, "monte_carlo")
        terminal = qr.action_value(REFERENCE_FEATURES, "rituximab", 2, continuation=policy)
        self.assertEqual(terminal.monte_carlo_se, 0)
        self.assertEqual(terminal.value, qr.terminal_value(REFERENCE_FEATURES, "rituximab"))


class BoundedOutcomeTests(unittest.TestCase):
    def test_mean_integrates_noise_at_both_bounds(self):
        rng = random.Random(711)
        for mu in (-.1, .03, .5, .96, 1.08):
            draws = [min(1, max(0, rng.gauss(mu, .12))) for _ in range(20000)]
            empirical = sum(draws) / len(draws)
            variance = sum((y-empirical)**2 for y in draws)/(len(draws)-1)
            self.assertLess(abs(bounded_normal_mean(mu, .12)-empirical), 5*math.sqrt(variance/len(draws))+1e-12)

    def test_censored_latent_moments_lie_on_the_correct_side(self):
        for mu in (-2, .5, 3):
            lower, second = latent_moments(0, mu, .1)
            upper, upper_second = latent_moments(1, mu, .1)
            self.assertLessEqual(lower, 0)
            self.assertGreaterEqual(upper, 1)
            self.assertGreaterEqual(second+1e-12, lower*lower)
            self.assertGreaterEqual(upper_second+1e-12, upper*upper)

    def test_em_recovers_latent_effect_and_noise_with_endpoint_masses(self):
        rng = random.Random(712)
        x = [[1., -1+2*i/1199] for i in range(1200)]
        y = [min(1, max(0, .5+.72*r[1]+rng.gauss(0,.08))) for r in x]
        fitted = BoundedNormalRegression(x, y)
        self.assertGreater(fitted.endpoint_count, 200)
        self.assertLess(abs(fitted.beta[0]-.5), .015)
        self.assertLess(abs(fitted.beta[1]-.72), .025)
        self.assertLess(abs(fitted.sd-.08), .012)
        for r in x:
            self.assertTrue(0 <= fitted.predict(r) <= 1)

    def test_invalid_or_unidentified_fits_are_failures(self):
        with self.assertRaises(ValueError):
            BoundedNormalRegression([[1.]]*6, [0,0,0,1,1,1])
        with self.assertRaises(ValueError):
            BoundedNormalRegression([[1.]]*6, [.2,.3,.4,.5,.6,float("nan")])
        with self.assertRaises(ValueError):
            BoundedNormalRegression([[1.]]*6, [0,.1,.2,.3,.4,1], max_iterations=1)

    def test_backward_targets_declare_and_estimate_both_dropout_strategies(self):
        cohort = generate_ra_cohort(300, seed=713)
        policy = lambda f, j: "continue-current"
        complete = FixedContinuationModel(cohort, policy, "constant_v1", target="complete_followup")
        retained = FixedContinuationModel(cohort, policy, "constant_v1", target="retained")
        self.assertNotEqual(complete.score_target(1).fingerprint, retained.score_target(1).fingerprint)
        complete.score_target(2).assert_compatible(retained.score_target(2))
        self.assertEqual(complete.score_target(1).continuation_policy, "frozen_policy:constant_v1")
        self.assertTrue(math.isfinite(complete.contrast(REFERENCE_FEATURES, "rituximab", "continue-current", 1)))
        self.assertGreater(complete.terminal.sd, 0)
        self.assertEqual(set(complete.support), {"0", "1", "2"})


class BootstrapAccountingTests(unittest.TestCase):
    def test_failed_and_nonfinite_draws_stay_in_requested_counts(self):
        def refit(sample):
            index = refit.index
            refit.index += 1
            if index == 0:
                raise ValueError("missing_arm")
            return [float("nan")] if index == 1 else [float(sum(sample))]
        refit.index = 0
        result = m_out_of_n_bootstrap(refit, [1,2,3], [6.], 0., replicates=5)
        self.assertEqual((result.accounting()["requested"], result.replicates, len(result.failures)), (5,3,2))
        self.assertEqual([r["replicate"] for r in result.failures], [0,1])

    def test_all_failed_draws_cannot_produce_zero_width_intervals(self):
        def failed(sample):
            raise ValueError("missing_support")
        result = m_out_of_n_bootstrap(failed, [1,2], [1.], 0., replicates=3)
        self.assertEqual(len(result.failures), 3)
        with self.assertRaises(ValueError):
            result.interval([1.])
        with self.assertRaises(ValueError):
            result.standard_error([1.])
        joint = joint_bootstrap(failed, [1,2], {"a": [1.]}, 0., replicates=3)
        self.assertEqual(joint.accounting()["failed"], 3)


class DurableStudyTests(unittest.TestCase):
    def test_resume_preserves_failed_attempts_and_rejects_protocol_changes(self):
        with tempfile.TemporaryDirectory() as root:
            store = StudyStore(root, {"seeds": [1,2]})
            record = {"result": None, "failure": "missing_support"}
            store.save(("model", 1), record)
            self.assertEqual(StudyStore(root, {"seeds": [1,2]}).read(("model", 1)), record)
            with self.assertRaises(ValueError):
                StudyStore(root, {"seeds": [3,4]})
            with self.assertRaises(ValueError):
                store.save(("model", 1), {"result": "success"})


if __name__ == "__main__":
    unittest.main()
