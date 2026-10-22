"""Stage identities, own-continuation integration, cache and study boundaries."""
from __future__ import annotations

import ast
from dataclasses import dataclass, replace
import importlib.util
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.estimation import terminal_precision as precision
from treatmentrx.estimation.terminal_ensemble import LIBRARY, FixedPolicy, fit_learner
from treatmentrx.feedback import terminal_stage_fold as study
from treatmentrx.feedback import terminal_stage_reference as ref
from treatmentrx.feedback.terminal_revision import particle_tree, tree_outcomes
from treatmentrx.simulation import terminal_revision as sim
from treatmentrx.simulation.terminal_benefit import History, state_probability

OPTIONAL = all(importlib.util.find_spec(n) for n in ("numpy", "sklearn"))


@dataclass(frozen=True)
class StatePolicy:
    target: object

    def choose(self, histories, stage):
        return [int(h.state > 0) for h in histories]


@dataclass(frozen=True)
class ThresholdPolicy:
    target: object

    def choose(self, histories, stage):
        return [int(h.biomarker > 0) for h in histories]


def enumerate_value(target, policy, h, t, action):
    """Independent binary-state recursion; only for B-independent test policies."""
    value = h.biomarker+sim.increment(target, h, t, action)
    if t == 3:
        return value
    probability = state_probability(target, h, action)
    result = 0.
    for state, p in ((1, probability), (-1, 1-probability)):
        next_h = History(value, h.x, h.y, state, action)
        a = int(policy.choose([next_h], t+1)[0])
        result += p*enumerate_value(target, policy, next_h, t+1, a)
    return result


class StageContracts(unittest.TestCase):
    def test_new_seed_namespace(self):
        from treatmentrx.feedback.terminal_crossfit import seed as old
        values = {study.seed(p, w, i, r) for p in ("fixture", "development")
                  for w in study.WORLDS for i in range(2) for r in study.ROLES}
        self.assertEqual(len(values), 32)
        self.assertNotIn(old("screen", "shared", 0, "train"), values)
        with self.assertRaises(ValueError):
            study.seed("independent", "shared", 0, "train")

    def test_prespecified_comparison_and_scope(self):
        c = study.configuration("development")
        self.assertEqual((c["outer_folds"], c["n"], c["repeats"], c["replicates"]), ([3, 5], 1000, 2, 2))
        self.assertEqual(c["worlds"], ["shared", "stage_specialists"])
        self.assertNotEqual(c, study.configuration("fixture"))

    def test_no_truth_in_estimation_or_serving_import(self):
        root = Path(__file__).resolve().parents[1]/"src/treatmentrx"
        for name in ("terminal_precision.py", "terminal_crossfit.py"):
            tree = ast.parse((root/"estimation"/name).read_text())
            names = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
            self.assertFalse(names & {"conditional_bank", "increment", "transition", "Oracle"})
        for folder in ("agent", "decision", "safety", "data", "orchestrator"):
            for path in (root/folder).glob("*.py"):
                self.assertNotIn("terminal_stage_", path.read_text())

    def test_confirmation_gate_stays_closed(self):
        self.assertFalse(ref.confirmation_requirements()["ready_for_sizing"])
        ready = ref.confirmation_requirements(objective="mean_terminal_value_gain_vs_selected_single",
            loss_margin=.01, loss_rate=.05, independent_pilot=True, nondegenerate_variance=True)
        self.assertTrue(ready["ready_for_sizing"])
        self.assertFalse(ready["confirmation_authorized"])
        self.assertFalse(ready["clinical_release"])

    def test_invalid_loss_tradeoff_rejected(self):
        for magnitude, rate in ((float("nan"), .05), (.1, 1.), (-1., .05), (.1, float("inf"))):
            gate = ref.confirmation_requirements(objective="mean_terminal_value_gain_vs_selected_single",
                loss_margin=magnitude, loss_rate=rate, independent_pilot=True, nondegenerate_variance=True)
            self.assertFalse(gate["ready_for_sizing"])

    def test_run_requires_frozen_plan(self):
        with tempfile.TemporaryDirectory() as path, self.assertRaises(FileNotFoundError):
            study.run(path, 1)


@unittest.skipUnless(OPTIONAL, "Optional terminal research dependencies required")
class StageMath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = sim.target_for("stage_specialists")
        cls.train = sim.generate(201, 849123, cls.target)
        cls.held = sim.generate(51, 849124, cls.target)
        cls.model = fit_learner(cls.train, LIBRARY[0], cls.target, 41)
        cls.scores, cls.paths, cls.trace = precision.precision_scores(
            cls.train, cls.held, cls.target, [cls.model]*2, return_trace=True)
        cls.q, cls.actions = study.trace_arrays(cls.trace)

    def test_trace_is_exactly_observational(self):
        scores, paths = precision.precision_scores(self.train, self.held, self.target, [self.model]*2)
        precision.backend().testing.assert_array_equal(scores, self.scores)
        precision.backend().testing.assert_array_equal(paths, self.paths)
        with self.assertRaises(ValueError):
            precision.precision_scores(self.train, self.held, self.target, [self.model],
                                       "legacy", return_trace=True)

    def test_telescoping_identity_and_path_weights(self):
        np = precision.backend()
        terms, weights = ref.dr_terms(self.held, self.q, self.actions)
        np.testing.assert_allclose(terms.sum(axis=0), self.scores, atol=1e-12)
        np.testing.assert_array_equal(weights[-1], self.paths)
        self.assertTrue(set(weights[-1].ravel()) <= {0., 16.})

    def test_heldout_outcome_does_not_fit_q(self):
        changed = tuple(replace(p, histories=p.histories[:-1]+(
            replace(p.histories[-1], biomarker=p.endpoint+7),)) for p in self.held)
        scores, _, trace = precision.precision_scores(self.train, changed, self.target,
                                                     [self.model]*2, return_trace=True)
        np = precision.backend()
        np.testing.assert_array_equal(study.trace_arrays(trace)[0], self.q)
        np.testing.assert_allclose(scores-self.scores, 7*self.paths, atol=1e-12)

    def test_terminal_reference_exact(self):
        np = precision.backend()
        hs = [p.histories[3] for p in self.held[:3]]
        result = ref.conditional_bank(self.target, [self.model], hs, 3, 8, 91)
        for a in (0, 1):
            expected = [h.biomarker+sim.increment(self.target, h, 3, a) for h in hs]
            np.testing.assert_array_equal(result[:, 0, a, 0], expected)
        np.testing.assert_array_equal(result[..., 0], result[..., -1])

    def test_own_policy_not_optimal_continuation(self):
        np = precision.backend()
        h = History(0., 1., 1., 1, 0)
        policies = [FixedPolicy(a, self.target) for a in (0, 1)]
        for policy in policies+[StatePolicy(self.target)]:
            samples = ref.conditional_samples(self.target, policy, [h], 0, 0, 32768, 841)
            exact = enumerate_value(self.target, policy, h, 0, 0)
            self.assertLess(abs(samples.mean()-exact), 6*samples.std(ddof=1)/len(samples[0])**.5)
        self.assertGreater(abs(enumerate_value(self.target, policies[0], h, 0, 0)
                               -sim.values(self.target, h, 0)[0]), .1)

    def test_biomarker_switching_integrates_noise(self):
        target, policy = self.target, ThresholdPolicy(self.target)
        h = History(-.2, 1., .5, -1, 0)
        mu = h.biomarker+sim.increment(target, h, 2, 0)
        prob_positive = .5*(1+math.erf(mu/(.5*2**.5)))
        state_p = state_probability(target, h, 0)
        exact = mu
        for z, p in ((1, state_p), (-1, 1-state_p)):
            nxt = History(mu, h.x, h.y, z, 0)
            exact += p*(sim.increment(target, nxt, 3, 0)
                        +prob_positive*(sim.increment(target, nxt, 3, 1)-sim.increment(target, nxt, 3, 0)))
        samples = ref.conditional_samples(target, policy, [h], 2, 0, 32768, 131)
        self.assertLess(abs(samples.mean()-exact), 6*samples.std(ddof=1)/32768**.5)

    def test_conditional_reproducibility_and_rejections(self):
        hs = [self.held[0].histories[1]]
        a = ref.conditional_samples(self.target, self.model, hs, 1, 0, 32, 98)
        b = ref.conditional_samples(self.target, self.model, hs, 1, 0, 32, 98)
        precision.backend().testing.assert_array_equal(a, b)
        with self.assertRaises(ValueError):
            ref.conditional_samples(self.target, self.model, hs, 4, 0, 32, 98)
        with self.assertRaises(ValueError):
            ref.conditional_samples(self.target, self.model, hs, 1, 2, 32, 98)

    def test_covariance_and_disagreement_partition(self):
        np = precision.backend()
        terms, weights = ref.dr_terms(self.held, self.q, self.actions)
        altered = terms.copy()
        altered[:, :, 1] += np.arange(5)[:, None]*np.arange(len(self.held))[None, :]/100
        actions = self.actions.copy()
        actions[:, ::2, 1] = 1-actions[:, ::2, 1]
        summary = ref.term_summary(altered, actions, weights)[0]
        self.assertAlmostEqual(sum(map(sum, summary["covariance_of_mean"])), summary["empirical_se"]**2)
        for g in summary["groups"]:
            self.assertAlmostEqual(g["agreement_contribution"]+g["disagreement_contribution"],
                                   summary["term_means"][g["stage"]+1])

    def test_identical_policies_cancel_truth_controls(self):
        c = dict(conditional_n=4, conditional_draws=16)
        audit = study.conditional_audit(self.held, self.target, [self.model]*2, self.q,
                                         self.actions, c, 812)
        metrics = study.conditional_metrics(audit)
        row = metrics["sampled_profile_controls"][0]
        self.assertEqual(row["control"]["mean"], 0.)
        self.assertEqual(row["integration_mcse"], 0.)
        self.assertEqual(row["augmentation"]["mean"], 0.)
        self.assertEqual(metrics["stages"][3]["max_two_mcse"], 0.)

    def test_cache_equivalence_copy_and_refit_isolation(self):
        np = precision.backend()
        tree = particle_tree(self.target, 64, 981)
        cache = ref.OutcomeCache(tree)
        first = cache.evaluate(self.model)
        np.testing.assert_array_equal(first, tree_outcomes(tree, self.model))
        first[:] = -1000
        np.testing.assert_array_equal(cache.evaluate(self.model), tree_outcomes(tree, self.model))
        cache.evaluate(replace(self.model))
        self.assertEqual((cache.hits, cache.misses), (1, 2))

    def test_failed_records_count_and_duplicates_rejected(self):
        c = study.configuration("development")
        row = dict(world="shared", replicate=0, status="failed", config_sha256=study.digest(c))
        summary = study.summarize([row], c)
        self.assertEqual((summary["expected"], summary["attempted"], summary["failed"]), (4, 1, 1))
        self.assertFalse(summary["numerical_pass"])
        with self.assertRaises(ValueError):
            study.summarize([row, row], c)

    def test_malformed_stage_tensor_rejected(self):
        with self.assertRaises(ValueError):
            ref.dr_terms(self.held, self.q[:3], self.actions[:3])

    def test_trace_truth_functions_never_called(self):
        with patch.object(sim, "increment", side_effect=AssertionError("truth leak")), patch.object(
                sim, "transition", side_effect=AssertionError("truth leak")):
            precision.precision_scores(self.train, self.held, self.target, [self.model], return_trace=True)


if __name__ == "__main__":
    unittest.main()
