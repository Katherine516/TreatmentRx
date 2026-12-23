from __future__ import annotations

import math
import random
import unittest

from treatmentrx.estimation.bounded_continuation import (
    BoundedNormalRegression, _bounded_objective, _log_cdf_mills, action_row)
from treatmentrx.estimation.censoring import CensoringModel
from treatmentrx.feedback.continuation_support import support_plan
from treatmentrx.feedback.qualified_reference import substream_seed
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.simulation.ra_cohort import generate_ra_cohort


class StableLikelihoodTests(unittest.TestCase):
    def test_gradient_and_hessian_match_independent_finite_differences(self):
        x = [[1., -.4], [1., .7], [1., 1.2]]
        y, w, p, step = [0., .4, 1.], [1., 2., .8], [.8, .5, 2.], 1e-5
        value, gradient, hessian = _bounded_objective(p,x,y,w,1e-6)
        for i in range(3):
            plus, minus = list(p), list(p)
            plus[i] += step
            minus[i] -= step
            high, gh, _ = _bounded_objective(plus,x,y,w,1e-6)
            low, gl, _ = _bounded_objective(minus,x,y,w,1e-6)
            self.assertAlmostEqual(gradient[i],(high-low)/(2*step),places=7)
            for j in range(3):
                self.assertAlmostEqual(hessian[j][i],(gh[j]-gl[j])/(2*step),places=7)

    def test_log_tail_matches_erfc_and_stays_finite(self):
        for z in (-8.001,-10.,-20.,-30.):
            logcdf, mills = _log_cdf_mills(z)
            self.assertAlmostEqual(logcdf,math.log(.5*math.erfc(-z/math.sqrt(2))),places=11)
            self.assertGreater(mills+z,0)
        self.assertTrue(math.isfinite(_log_cdf_mills(-1000)[0]))

    def test_historical_failed_terminal_resamples_now_converge(self):
        cohort = generate_ra_cohort(400,202920172)
        rng = random.Random(substream_seed(202920171,"conditional-bootstrap"))
        for b in range(11):
            sample = [cohort[rng.randrange(400)] for _ in cohort]
            if b not in (8,10):
                continue
            censor = CensoringModel(sample)
            patients = [p for p in sample if len(p.stages)>2]
            records = [p.stages[2] for p in patients]
            fitted = BoundedNormalRegression([action_row(s.features,s.arm) for s in records],
                [s.outcome for s in records],[censor.row_weight(p,2,False) for p in patients],solver="newton")
            self.assertLess(fitted.iterations,30)
            self.assertTrue(.035<fitted.sd<.055)
            history = fitted.diagnostics["objective_history"]
            self.assertTrue(all(b<=a+1e-10 for a,b in zip(history,history[1:])))

    def test_regularization_stabilizes_separated_cell_without_claiming_identification(self):
        rng = random.Random(911)
        design = [[1.,0.]]*200+[[1.,1.]]*3
        outcomes = [.4+rng.gauss(0,.04) for _ in range(200)]+[1.]*3
        fit = BoundedNormalRegression(design,outcomes,solver="newton")
        self.assertGreater(fit.predict([1.,1.]),.999)
        self.assertLess(abs(fit.beta[0]-.4),.01)
        self.assertIn("ridge_on_standardized_mean",fit.diagnostics)

    def test_newton_agrees_with_well_identified_em_and_refuses_exhaustion(self):
        rng = random.Random(912)
        design = [[1.,rng.uniform(-1,1)] for _ in range(500)]
        outcomes = [min(1,max(0,.5+.7*x[1]+rng.gauss(0,.08))) for x in design]
        em, new = (BoundedNormalRegression(design,outcomes,solver=s) for s in ("em","newton"))
        self.assertLess(max(abs(em.predict(x)-new.predict(x)) for x in design),1e-5)
        with self.assertRaisesRegex(ValueError,"did not converge"):
            BoundedNormalRegression(design,outcomes,solver="newton",max_iterations=1)


class SupportPlanningTests(unittest.TestCase):
    def test_duplicates_do_not_improve_planning_support(self):
        cohort = generate_ra_cohort(400,202920102)
        report = support_plan(cohort)
        self.assertEqual(report,support_plan(cohort*3))
        cell = next(c for c in report["cells"] if c["stage"]==1 and c["arm"]=="TNF-inhibitor" and c["prior_tnf"]==1)
        self.assertEqual(cell["independent_patients"],7)
        self.assertAlmostEqual(cell["empirical_single_draw_omission_probability"],(393/400)**400)
        self.assertGreater(report["planning_entry_n"],400)

    def test_missing_cell_has_no_finite_sample_size_claim(self):
        self.assertIsNone(support_plan(generate_ra_cohort(1,913))["planning_entry_n"])
        with self.assertRaises(ValueError):
            support_plan([])


class StabilityProtocolTests(unittest.TestCase):
    def test_reserved_and_old_seeds_are_refused(self):
        for seed in (202920081,203010081):
            with self.assertRaises(ValueError):
                study.protocol(base_seed=seed,version="v2")

    def test_v2_pairs_alt_candidates_and_integration_on_both_targets(self):
        config = study.protocol(base_seed=914,version="v2")
        self.assertEqual(len(config["methods"]),6)
        self.assertEqual(config["bounded_solver"],"newton")
        self.assertEqual(config["integration_nodes"],128)
        self.assertFalse(config["optimal_reference_computed"])

    def test_stress_world_changes_only_transition_and_zero_preserves_generator(self):
        cohort = generate_ra_cohort(30,915)
        self.assertEqual(cohort,generate_ra_cohort(30,915,transition_fn=qr.world_transition))
        features = dict(REFERENCE_FEATURES,alt=80.)
        plain = qr.world_transition(features,"JAK-inhibitor",.5,random.Random(916))
        stress = qr.world_transition(features,"JAK-inhibitor",.5,random.Random(916),qr.World(transition_alt_curve=20.))
        self.assertAlmostEqual(stress["alt"]-plain["alt"],20.)
        self.assertEqual(qr.terminal_value(features,"JAK-inhibitor"),
                         qr.terminal_value(features,"JAK-inhibitor",qr.World(transition_alt_curve=20.)))

    def test_stress_reference_does_not_compute_a_nested_optimal_target(self):
        config = study.protocol(base_seed=917,version="v2",scenario="nonlinear_transition")
        policy = qr.FrozenContinuation("constant",lambda f,j:"JAK-inhibitor")
        _, pairs = study._references(REFERENCE_FEATURES,0,policy,qr.COMPLETE_FOLLOWUP,918,8,config)
        self.assertTrue(all(v["optimal"] is None and v["policy_contrast_gap"] is None for v in pairs.values()))
        self.assertTrue(all(v["matched"]["method"]=="monte_carlo" for v in pairs.values()))

    def test_failed_stress_workers_count_at_every_stage(self):
        config = study.protocol(replications=2,patients=1,base_seed=919,version="v2",scenario="weak_support")
        report = study.summarise([],[{"seed":919},{"seed":929}],config)
        for values in report["methods"].values():
            self.assertEqual(values["assessment_requested"],6)
            self.assertEqual(values["bootstrap_counts"]["not_attempted"],160)
            self.assertEqual(set(values["by_stage"]),{"0","1","2"})


if __name__ == "__main__":
    unittest.main()
