"""Independent timing examples and statistical decision boundaries."""
from __future__ import annotations

import importlib.util
import unittest
from e4_analysis.timestamps import audit


class Availability(unittest.TestCase):
    def test_as_of_join(self):
        reports = [dict(patient_key="x",report_key=str(i),assessment_day=d,available_day=u)
                   for i,(d,u) in enumerate([(1,3),(12,15),(24,""),(60,61)])]
        decisions = [dict(patient_key="x",decision_key=str(i),decision_day=d)
                     for i,d in enumerate([0,2,13,15,30])]
        r = audit(reports,decisions)
        self.assertEqual(r["counts"],dict(available=3,newer_pending=2,no_assessment=1,none_released=1))
        self.assertEqual(r["median_age_days"],12)
        self.assertEqual(r["median_release_lag_selected_days"],3)
        self.assertEqual(r["age_bins"]["to_30"],2)
        self.assertNotIn("patient_key",str(r))

    def test_invalid_dates(self):
        with self.assertRaisesRegex(ValueError,"predates"):
            audit([dict(patient_key="x",report_key="1",assessment_day=3,available_day="2")],[])


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("scipy","numpy","sklearn")), "extras")
class Criteria(unittest.TestCase):
    def test_all_requirements(self):
        from e4_analysis.report import ci, decision
        stats = dict(value=ci([.001]*20),advanced=ci([0.]*20),function=ci([-.04]*20))
        self.assertTrue(decision(stats,0.)["passes"])
        self.assertFalse(decision(stats,0.)["passes_zero_function"])
        self.assertFalse(decision(stats,-.01)["passes"])
        stats["advanced"] = ci([-.001,.001]*10)
        self.assertFalse(decision(stats,0.)["passes"])

    def test_launch_checks_and_sample_splitting(self):
        from e4_analysis.report import validate
        with self.assertRaisesRegex(ValueError,"Split"):
            validate(dict(world="S1",block=0,n=1000,assessment=10000,
                          training_seed=41212000,assessment_seed=41212000),"S1",0)
