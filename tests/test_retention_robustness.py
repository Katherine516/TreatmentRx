from __future__ import annotations

import math
import unittest
from unittest.mock import patch

from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.simulation import ra_cohort as rc, retention_worlds as worlds


class RetentionRobustnessTests(unittest.TestCase):
    def test_baseline_cohort_is_bitwise_preserved(self):
        self.assertEqual(rc.generate_ra_cohort(100,765), worlds.cohort(100,765))

    def test_declared_log_odds_changes(self):
        f, y = REFERENCE_FEATURES, .7
        for scenario in worlds.SCENARIOS:
            for auxiliary in (False,True):
                for stage in (0,1):
                    for arm in rc.TREATMENT_ARMS:
                        p = rc.dropout_probability(f,y,arm)
                        delta = 0.
                        if scenario=="group_violation":
                            delta = worlds.ARM_OFFSETS[arm]*1.4
                        elif scenario=="stage_shift":
                            delta = -.7 if stage==0 else .7
                        elif scenario=="auxiliary_followup" and auxiliary:
                            delta = .8
                        elif scenario=="auxiliary_response_slope" and auxiliary:
                            delta = worlds.SOURCE_RESPONSE_SLOPE*(y-.5)
                        elif scenario in worlds.SOURCE_BURDEN_SHIFTS and auxiliary:
                            delta = worlds.SOURCE_BURDEN_SHIFTS[scenario] if arm in rc.HIGH_BURDEN_ARMS else 0.
                        odds = p/(1-p)*math.exp(delta)
                        self.assertAlmostEqual(worlds.dropout_probability(f,y,arm,stage,scenario,auxiliary),odds/(1+odds))

    def test_high_burden_group_is_actually_broken(self):
        p = [worlds.dropout_probability(REFERENCE_FEATURES,.7,a,1,"group_violation")
             for a in ("IL-6 inhibitor","rituximab")]
        self.assertAlmostEqual(math.log(p[0]/(1-p[0]))-math.log(p[1]/(1-p[1])),1.68)

    def test_auxiliary_shift_never_changes_target_cohort(self):
        base = worlds.cohort(100,987)
        for scenario in ("auxiliary_case_mix","auxiliary_followup"):
            self.assertEqual(base,worlds.cohort(100,987,scenario))
            self.assertNotEqual(base,worlds.cohort(100,987,scenario,True))

    def test_hook_records_declared_survival_and_rejects_invalid_values(self):
        cohort = rc.generate_ra_cohort(50,765,dropout_fn=lambda f,y,a,j:.2)
        for p in cohort:
            for j,s in enumerate(p.stages):
                self.assertEqual(s.uncensored_probability,round(.8**j,6))
        with self.assertRaises(ValueError):
            rc.generate_ra_cohort(1,dropout_fn=lambda *args:float("nan"))

    def test_reference_uses_stage_and_target_not_auxiliary_probability(self):
        policy = qr.FrozenContinuation("constant_test",lambda f,j:"rituximab")
        # Constant rewards isolate the retention recursion from transition noise.
        with patch.object(qr,"latent_mean",return_value=.5), patch.object(qr,"terminal_value",return_value=.5), \
                patch.object(rc,"_OUTCOME_NOISE_SD",0.), patch.object(rc,"dropout_probability",return_value=.2):
            for scenario in ("stage_shift","auxiliary_followup"):
                world = qr.World(retention_scenario=scenario)
                value = qr.action_value(REFERENCE_FEATURES,"rituximab",0,target=qr.RETAINED,
                                        draws=2,world=world,continuation=policy).value
                p0 = .2 if scenario=="auxiliary_followup" else (.25*math.exp(-.7))/(1+.25*math.exp(-.7))
                p1 = .2 if scenario=="auxiliary_followup" else (.25*math.exp(.7))/(1+.25*math.exp(.7))
                self.assertAlmostEqual(value,.5+(1-p0)*.5+(1-p0)*(1-p1)*.5)

    def test_protocol_protects_v4_and_confirmation_ranges(self):
        for seed in (203010080,203010091,203310081,203310091):
            with self.assertRaises(ValueError):
                study.protocol(base_seed=seed,version="v5")
        for world in worlds.SCENARIOS:
            config = study.protocol(base_seed=203410081,version="v5",scenario=world)
            self.assertEqual(config["retention_scenario"],world)
            self.assertEqual(config["methods"],list(study.PRECISION_METHODS))

    def test_stress_worker_keeps_target_reference_and_failure_accounting(self):
        config = study.protocol(replications=1,cohort_size=400,patients=1,bootstrap_replicates=2,
            reference_draws=8,base_seed=1234,version="v5",scenario="stage_shift")
        config.update(integration_nodes=16,integration_audit_nodes=32)
        result = study.worker(1234,config)
        self.assertFalse(result["fit_failures"])
        features = next(r["features"] for r in result["rows"] if r["stage"]==1)
        for probes in result["retention_probability_audit"].values():
            for probe in probes:
                self.assertAlmostEqual(probe["truth"],1-worlds.dropout_probability(features,
                    probe["response"],probe["arm"],1,"stage_shift"))
        for counts in result["bootstrap_accounting"].values():
            self.assertEqual(counts["requested"],counts["completed"]+counts["failed"]+counts["not_attempted"])
        terminal = [[p["estimate"] for p in r["pairs"]] for r in result["rows"] if r["stage"]==2]
        self.assertTrue(all(v==terminal[0] for v in terminal))


if __name__ == "__main__":
    unittest.main()
