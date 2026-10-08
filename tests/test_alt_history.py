"""The opt-in current-ALT history term and the v2 study that tests it.

The term exists to test one mechanism: a hepatotoxic arm's delayed cost depends
on current ALT, which the earlier-stage blip could not represent (its only ALT
term is `alt_excess`, zero below 40). These tests pin that the option is opt-in,
that the v1 study is untouched by it, and that the diagnostic that judges it can
tell a candidate that tracks ALT from one that does not.
"""

from __future__ import annotations

import unittest

from treatmentrx.estimation import bounded_continuation as bc
from treatmentrx.feedback import matched_continuation_study as study
from treatmentrx.feedback.coverage import REFERENCE_FEATURES
from treatmentrx.simulation.ra_cohort import TREATMENT_ARMS, generate_ra_cohort


class AltHistoryTermTests(unittest.TestCase):
    def test_the_term_is_opt_in_and_adds_one_column_per_non_reference_arm(self):
        plain = bc.action_row(REFERENCE_FEATURES, "rituximab", rich=True)
        self.assertEqual(plain, bc.action_row(REFERENCE_FEATURES, "rituximab", rich=True, alt_history=False))
        extended = bc.action_row(REFERENCE_FEATURES, "rituximab", rich=True, alt_history=True)
        self.assertEqual(len(extended) - len(plain), len(TREATMENT_ARMS) - 1)

    def test_it_varies_where_the_hinge_at_40_is_flat(self):
        # Two patients under 40: identical rich rows, different ALT-history rows.
        low = dict(REFERENCE_FEATURES, alt=15.0)
        high = dict(REFERENCE_FEATURES, alt=35.0)
        self.assertEqual(bc.action_row(low, "JAK-inhibitor", rich=True),
                         bc.action_row(high, "JAK-inhibitor", rich=True))
        self.assertNotEqual(bc.action_row(low, "JAK-inhibitor", rich=True, alt_history=True),
                            bc.action_row(high, "JAK-inhibitor", rich=True, alt_history=True))

    def test_the_terminal_stage_never_uses_it(self):
        cohort = generate_ra_cohort(300, 41)
        policy = lambda features, stage: "continue-current"
        plain = bc.FixedContinuationModel(cohort, policy, "test-policy", terminal_method="linear")
        extended = bc.FixedContinuationModel(cohort, policy, "test-policy", terminal_method="linear",
                                             alt_history=True)
        self.assertEqual(plain.coefficients[2], extended.coefficients[2])
        self.assertNotEqual(len(plain.coefficients[1]), len(extended.coefficients[1]))


class StudyVersionTests(unittest.TestCase):
    def test_v1_is_unchanged_and_v2_adds_the_paired_candidates(self):
        v1 = study.protocol()
        self.assertEqual(v1["version"], "matched-continuation-development-v1")
        self.assertEqual(v1["methods"], list(study.METHODS))
        self.assertNotIn("history_terms", v1)
        v2 = study.protocol(version="v2", base_seed=study.ALT_BASE_SEED)
        self.assertEqual(v2["methods"], list(study.METHODS + study.ALT_METHODS))
        self.assertIn("history_terms", v2)
        with self.assertRaises(ValueError):
            study.protocol(version="v3")

    def test_the_alt_candidates_fit_and_are_paired_with_v1_on_the_same_resamples(self):
        config = study.protocol(replications=1, cohort_size=300, patients=2, bootstrap_replicates=2,
                                reference_draws=20, base_seed=818, version="v2")
        result = study.worker(818, config)
        self.assertEqual(result["fit_failures"], {})
        self.assertEqual(len(result["rows"]), len(config["methods"]) * 4)
        # Terminal-stage contrasts are identical: the term only enters earlier stages.
        terminal = {row["method"]: [p["estimate"] for p in row["pairs"]]
                    for row in result["rows"] if row["stage"] == 2 and row["patient"] == 0}
        self.assertEqual(terminal["linear_complete"], terminal["linear_complete_alt"])
        self.assertEqual(terminal["bounded_complete"], terminal["bounded_complete_alt"])
        # And the v1 candidates' draws match what a v1 run produces on the same seed.
        v1_config = study.protocol(replications=1, cohort_size=300, patients=2, bootstrap_replicates=2,
                                   reference_draws=20, base_seed=818)
        v1 = study.worker(818, v1_config)
        self.assertEqual(v1["bootstrap_draws"]["linear_complete"], result["bootstrap_draws"]["linear_complete"])


class DiagnosticTests(unittest.TestCase):
    @staticmethod
    def _row(alt, error):
        return {"stage": 1, "features": {"alt": alt},
                "pairs": [{"arm": "JAK-inhibitor", "comparator": "rituximab", "estimation_error": error},
                          {"arm": "IL-6 inhibitor", "comparator": "rituximab", "estimation_error": 0.001 * (alt % 3)}]}

    def test_it_detects_an_error_that_tracks_alt(self):
        rows = [self._row(alt, 0.002 * (alt - 30)) for alt in (12, 20, 28, 36, 44, 52)]
        diagnostic = study.alt_history_diagnostic(rows, 1)
        self.assertGreater(diagnostic["corr_error_with_current_alt"], 0.99)
        self.assertEqual(diagnostic["hepatotoxic_vs_other_pairs"], 6)

    def test_it_orients_the_error_on_the_hepatotoxic_arm(self):
        # The same contrast written the other way round must give the same answer.
        forward = [self._row(alt, 0.002 * (alt - 30)) for alt in (12, 20, 28, 36, 44)]
        backward = [{"stage": 1, "features": {"alt": r["features"]["alt"]},
                     "pairs": [{"arm": "rituximab", "comparator": "JAK-inhibitor",
                                "estimation_error": -r["pairs"][0]["estimation_error"]}]} for r in forward]
        self.assertAlmostEqual(study.alt_history_diagnostic(forward, 1)["corr_error_with_current_alt"],
                               study.alt_history_diagnostic(backward, 1)["corr_error_with_current_alt"])

    def test_v1_rows_without_features_return_nothing(self):
        self.assertIsNone(study.alt_history_diagnostic([{"stage": 1, "pairs": []}], 1))


if __name__ == "__main__":
    unittest.main()
