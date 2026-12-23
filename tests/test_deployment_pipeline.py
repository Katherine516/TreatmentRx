from __future__ import annotations

from copy import deepcopy
import unittest
from unittest.mock import patch

from treatmentrx.estimation import training
from treatmentrx.feedback import deployment_pipeline as dp
from treatmentrx.feedback.study_seeds import FIXTURE_BLOCKS


def tiny(**overrides):
    settings = dict(datasets=2, size=400, profiles_per_stage=2, assessment_pool=40, bootstrap_replicates=2,
                    reference_draws=20, joint_paths=32, audit_paths=64, audit_datasets=1, integration_nodes=16,
                    worlds=("baseline", "stage_shift"), block=FIXTURE_BLOCKS["deployment"], purpose="fixture")
    settings.update(overrides)
    return dp.protocol(**settings)


class DeploymentProtocolTests(unittest.TestCase):
    def test_protocol_freezes_worlds_and_protects_consumed_blocks(self):
        config = dp.protocol()
        self.assertEqual(config["worlds"], ["baseline", "stage_shift", "group_violation"])
        self.assertEqual((config["size"], config["datasets"], config["bootstrap_replicates"]), (800, 40, 40))
        self.assertAlmostEqual(config["t_critical"], 3.126868707352969)
        for block in (205090091, 205070091, 203010081, 205110091):
            with self.assertRaises(ValueError):
                dp.protocol(block=block)
        with self.assertRaises(ValueError):
            dp.protocol(worlds=("stage_shift", "baseline"))

    def test_fixture_namespace_cannot_consume_the_study_block(self):
        with self.assertRaises(ValueError):
            tiny(block=dp.BLOCK)
        with self.assertRaises(ValueError):
            dp.protocol(block=FIXTURE_BLOCKS["deployment"])

    def test_assessment_items_decide_at_their_declared_stages(self):
        config = tiny()
        items = dp.assessment("baseline", 0, config)
        self.assertEqual([stage for stage, _, _ in items], [0, 0, 1, 1, 2, 2])
        self.assertTrue(all(bundle is None for stage, _, bundle in items if stage == 0))
        self.assertTrue(all(bundle is not None for stage, _, bundle in items if stage))


class DeploymentSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = tiny()
        before = (training.COHORT_SIZE, training.COHORT_SEED, training.generate_ra_cohort)
        cls.records = [{"key": list(key), **dp._run(key, cls.config)} for key in dp.keys(cls.config)]
        cls.restored = before == (training.COHORT_SIZE, training.COHORT_SEED, training.generate_ra_cohort)

    def test_both_pipelines_are_scored_and_serving_globals_are_restored(self):
        self.assertTrue(self.restored)
        self.assertFalse([r["failure"] for r in self.records if r["failure"]])
        result = self.records[0]["result"]
        self.assertEqual(len(result["usable"]), 6)
        self.assertEqual(result["serving_training_patients"] < self.config["size"], True)
        for method in dp.METHODS:
            self.assertEqual(len(result["point"][method]), 6*len(dp.continuation.PAIRS))
        self.assertIsNone(result["references"]["optimal"]["complete_followup"][0])
        self.assertIsNotNone(result["integration_audit_max_change"]["integrated_complete"])
        summary = dp.summarise(self.records, self.config)
        self.assertEqual(set(summary["predictions"]), {"D1", "D2", "D3", "D4", "D5", "D7", "D8"})
        self.assertIn("stage_shift/integrated_retained_stage/stage0", summary["candidate"])
        self.assertIn("baseline/retained/matched/stage1", summary["serving"])
        self.assertEqual(summary["qualification"]["status"], "inconclusive")
        self.assertFalse(summary["qualification"]["whole_pipeline_qualified"])
        self.assertTrue(all(row["recommendations"] == 0 for row in summary["operational_candidate"].values()))

    def test_missing_or_failed_numerics_never_qualify_coverage(self):
        records = deepcopy(self.records)
        for row in records:
            row["result"]["integration_audit_max_change"] = None
        summary = dp.summarise(records, self.config)
        self.assertTrue(all(value is None for value in summary["predictions"].values()))
        self.assertEqual(summary["qualification"]["status"], "inconclusive")
        self.assertTrue(all(not c["audits_complete"] for c in summary["numerical_checks"].values()))

    def test_pipeline_failure_does_not_erase_candidate_assessments(self):
        with patch.object(dp, "serving", side_effect=ValueError("injected downstream failure")):
            result = dp.worker("baseline", 0, self.config)
        self.assertEqual(len(result["usable"]), 6)
        self.assertTrue(all(result["point"][m] is not None for m in dp.METHODS))
        self.assertIsNone(result["serving_policy_id"])
        self.assertTrue(all(row["error"] for row in result["serving"] if row))

    def test_zero_recommendations_is_not_a_zero_error_pass(self):
        summary = dp.summarise(self.records, self.config)
        for cell in summary["candidate"].values():
            cell["recommendations"] = 0
            cell["below_margin_recommendations"] = 0
        self.assertIsNone(dp.predictions(summary, self.config)["D8"])

    def test_duplicate_worker_cannot_replace_an_independent_dataset(self):
        with self.assertRaises(ValueError):
            dp.summarise(self.records+[self.records[0]], self.config)

    def test_an_item_that_fails_ingestion_counts_against_both_pipelines(self):
        records = deepcopy(self.records)
        result = records[0]["result"]
        item = result["usable"].index(2)
        result["usable"].pop(item)
        result["items"][2][1] = None
        result["serving"][2] = dict(result["serving"][2], features=None, pairs=[], error="forced")
        pairs = len(dp.continuation.PAIRS)
        for method in dp.METHODS:
            del result["point"][method][item*pairs:(item+1)*pairs]
            if result["bootstrap_sd"][method] is not None:
                del result["bootstrap_sd"][method][item*pairs:(item+1)*pairs]
        for kind in result["references"].values():
            for values in kind.values():
                values.pop(item)
        cell = dp._serving_cells(result, "complete_followup", "optimal")[1]
        self.assertEqual(cell["assessed"], 2)
        self.assertLessEqual(cell["covered"], 1)
        candidate = dp._candidate_cells(result, "integrated_complete", self.config)[1]
        self.assertLessEqual(candidate["covered"], 1)
        summary = dp.summarise(records, self.config)
        self.assertEqual(summary["serving_errors"], 1)
        self.assertEqual(summary["unusable_items"], 1)


if __name__ == "__main__":
    unittest.main()
