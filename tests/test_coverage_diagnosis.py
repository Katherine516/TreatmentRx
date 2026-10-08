from __future__ import annotations

import unittest

from treatmentrx.feedback import coverage_diagnosis as cd
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.feedback.pipeline_validation import REFERENCE_NAMES


def _pair(arm, comparator, difference, se, reference, covered=True):
    references = {name: reference for name in REFERENCE_NAMES}
    return {"arm": arm, "comparator": comparator, "difference": difference, "standard_error": se,
            "conservative": False, "references": references,
            "covered_by_reference": {name: covered for name in REFERENCE_NAMES}}


def _row(index, stage, pairs, status="equipoise"):
    return {"patient_index": index, "stage_index": stage, "status": status,
            "false_recommendation": False, "features": dict(REFERENCE_FEATURES),
            "pairs": pairs,
            "all_pairs_covered_by_reference": {
                name: all(p["covered_by_reference"][name] for p in pairs) for name in REFERENCE_NAMES}}


class DiagnosisArithmeticTests(unittest.TestCase):
    def test_z_separates_bias_from_width(self):
        # Centres 2 SE above the reference on every pair: a shifted z, not a wide one.
        rows = [_row(i, 1, [_pair("a", "b", 0.2, 0.1, 0.0, covered=False)]) for i in range(4)]
        summary = cd.summarise_variant([{"training_seed": 1, "rows": rows}], alpha=0.05)
        cell = summary["by_stage"]["1"]
        self.assertAlmostEqual(cell["z_vs_complete_followup"]["mean"], 2.0)
        self.assertAlmostEqual(cell["z_vs_complete_followup"]["sd"], 0.0)
        self.assertEqual(cell["single_pair_normal_from_reported_se_complete_followup"], 0.0)

    def test_the_fit_is_the_monte_carlo_unit(self):
        covered = [_row(i, 2, [_pair("a", "b", 0.0, 0.1, 0.0)]) for i in range(3)]
        missed = [_row(i, 2, [_pair("a", "b", 0.0, 0.1, 0.0, covered=False)]) for i in range(3)]
        summary = cd.summarise_variant(
            [{"training_seed": 1, "rows": covered}, {"training_seed": 3, "rows": missed}], alpha=0.05)
        rate = summary["all_pairs_covered_by_reference"][qr.COMPLETE_FOLLOWUP]
        self.assertEqual(rate["fits"], 2)
        self.assertAlmostEqual(rate["mean"], 0.5)
        self.assertAlmostEqual(rate["monte_carlo_se"], 0.5)

    def test_failed_patient_rows_keep_the_requested_denominator(self):
        covered = [_row(0, 2, [_pair("a", "b", 0.0, 0.1, 0.0)])]
        result = {"training_seed":1,"rows":covered,"assessment_requested":4,
                  "failures":[{"patient_index":i} for i in (1,2,3)]}
        report = cd.summarise_variant([result],alpha=.05)
        self.assertEqual(report["patient_failures"],3)
        self.assertEqual(report["all_pairs_covered_by_reference"][qr.COMPLETE_FOLLOWUP]["mean"],.25)

    def test_failed_fit_stays_in_the_operational_denominator(self):
        from unittest.mock import patch
        with patch.object(cd,"_run_one",return_value=("baseline",7,None,{"training_seed":7,"error":"support"})):
            report = cd.run(variants=("baseline",),replications=1,patients=4,base_seed=7)
        entry = report["variants"]["baseline"]
        self.assertEqual(entry["assessment_requested"],4)
        self.assertEqual(entry["operational_all_pairs_coverage"][qr.COMPLETE_FOLLOWUP],0)
        self.assertEqual(len(report["fit_failures"]["baseline"]),1)

    def test_standard_error_ratio_pairs_the_same_fit_patient_and_pair(self):
        base = {"training_seed": 7, "rows": [_row(0, 1, [_pair("a", "b", 0.0, 0.1, 0.0)])]}
        wider = {"training_seed": 7, "rows": [_row(0, 1, [_pair("a", "b", 0.0, 0.15, 0.0)])]}
        unrelated = {"training_seed": 9, "rows": [_row(0, 1, [_pair("a", "b", 0.0, 9.0, 0.0)])]}
        ratio = cd.standard_error_ratio({"baseline": [base], "bootstrap": [wider, unrelated]}, "bootstrap")
        self.assertEqual(ratio["1"]["pairs"], 1)
        self.assertAlmostEqual(ratio["1"]["median"], 1.5)

    def test_clamp_probability_is_where_the_bounds_bite(self):
        middle = dict(REFERENCE_FEATURES)
        self.assertLess(cd.clamp_probability(middle, "continue-current"), 1e-6)
        # Push the latent mean onto the ceiling: about half the noise is clipped.
        low_activity = dict(REFERENCE_FEATURES, das28=1.6, crp=2.0)
        self.assertGreater(max(cd.clamp_probability(low_activity, arm) for arm in qr.rc.TREATMENT_ARMS), 0.4)

    def test_requests_are_validated(self):
        with self.assertRaises(ValueError):
            cd.run(variants=("not_a_variant",), replications=1)
        with self.assertRaises(ValueError):
            cd.run(replications=0)
        with self.assertRaises(ValueError):
            cd._apply_variant("not_a_variant", 10)


class DiagnosisRunTests(unittest.TestCase):
    def test_each_variant_runs_the_real_workflow_on_paired_seeds(self):
        variants = ("baseline", "bootstrap", "pooling_ridge_10", "true_censoring", "no_dropout_training")
        report = cd.run(variants=variants, replications=1, patients=2, reference_draws=20,
                        bootstrap_replicates=6, jobs=5)
        self.assertEqual(report["fit_failures"], {})
        self.assertFalse(report["clinical_release"])
        for variant in variants:
            self.assertEqual(report["variants"][variant]["patients"], 2, variant)
        # A non-baseline variant scored the same fit and patients, so every pair
        # found its baseline partner.
        for variant in variants[1:]:
            pairs = sum(cell["pairs"] for cell in report["standard_error_ratio_vs_baseline"][variant].values())
            self.assertEqual(pairs, 30, variant)


if __name__ == "__main__":
    unittest.main()
