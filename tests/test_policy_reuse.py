from __future__ import annotations

from copy import deepcopy
import unittest

from treatmentrx.estimation.integrated_continuation import ConditionalTransition
from treatmentrx.estimation.censoring import CensoringModel
from treatmentrx.simulation import retention_worlds

from treatmentrx.feedback import policy_reuse as pr
from treatmentrx.feedback import stage_inference as si


class PolicyReuseDesignTests(unittest.TestCase):
    def test_designs_share_or_split_the_cohort_as_declared(self):
        config = pr.protocol(sizes=(800,), datasets=2, audit_datasets=1)
        same_policy, same_estimation, seed = pr.cohorts(800, 1, "same_data", config)
        indep_policy, indep_estimation, _ = pr.cohorts(800, 1, "independent", config)
        split_policy, split_estimation, _ = pr.cohorts(800, 1, "split", config)
        self.assertIs(same_policy, same_estimation)
        self.assertEqual([p.patient_index for p in indep_estimation], [p.patient_index for p in same_estimation])
        self.assertNotEqual([p.stages[0].features for p in indep_policy[:5]],
                            [p.stages[0].features for p in same_policy[:5]])
        halves = [id(p) for p in split_policy], [id(p) for p in split_estimation]
        self.assertEqual(len(halves[0]), 400)
        self.assertEqual(len(halves[1]), 400)
        self.assertFalse(set(halves[0]) & set(halves[1]))
        self.assertEqual({p.patient_index for p in split_policy+split_estimation},
                         {p.patient_index for p in same_estimation})
        self.assertEqual(seed, pr.BLOCKS[800]+10)

    def test_protocol_protects_blocks(self):
        config = pr.protocol()
        self.assertEqual(config["sizes"], [800, 1600])
        for block in (205010091, 205010091+15000, 203010081):
            with self.assertRaises(ValueError):
                pr.protocol(blocks={**pr.BLOCKS, 800: block})


class EmptyCellFallbackTests(unittest.TestCase):
    """An omitted (arm, prior-TNF) cell borrows the same-prior pooled rate; full cells are untouched."""

    def test_empty_cell_uses_the_same_prior_pooled_rate_and_full_cells_are_unchanged(self):
        full = retention_worlds.cohort(400, 1601, "baseline")
        dropped = [p for p in full if not (len(p.stages) > 1 and p.stages[0].arm == "TNF-inhibitor"
                                           and p.stages[0].features["prior_tnf"] == 1)]
        transition = ConditionalTransition(dropped, 0, CensoringModel(dropped))
        self.assertIsNone(transition.binary[("TNF-inhibitor", 1)])
        self.assertEqual(transition.binary_fallback_cells, ["TNF-inhibitor|prior=1"])
        masses = [(sum(p.stages[1].features["prior_tnf"] for p in dropped if len(p.stages) > 1
                       and p.stages[0].arm == a and p.stages[0].features["prior_tnf"] == 1)) for a in pr.TREATMENT_ARMS]
        self.assertGreater(sum(masses), 0)
        features = dict(next(p for p in dropped if p.stages[0].features["prior_tnf"] == 1).stages[0].features)
        _, probability = transition.distribution(features, "TNF-inhibitor", .6)
        # Prior TNF exposure is history in this cohort, so the pooled prior=1 rate is exactly 1.
        self.assertEqual(probability, 1.0)
        for key, value in transition.binary.items():
            if value is not None:
                self.assertEqual(transition.resolved_binary[key], value)
        reference = ConditionalTransition(full, 0, CensoringModel(full))
        self.assertEqual(reference.binary_fallback_cells, [])
        self.assertEqual(reference.resolved_binary, reference.binary)


class PolicyReuseVersionTwoTests(unittest.TestCase):
    def test_replication_protocol_and_smoke_run(self):
        frozen = pr.protocol_v2()
        self.assertEqual((frozen["stages"], frozen["sizes"], frozen["datasets"]), ([1], [800], 100))
        with self.assertRaises(ValueError):
            pr.protocol(version=pr.VERSION_2, sizes=(800,), stages=(1,), blocks={800: 205030091})
        config = pr.protocol(version=pr.VERSION_2, sizes=(800,), datasets=2, bootstrap_replicates=2,
                             panel_patients=2, reference_draws=20, stages=(1,), integration_nodes=16)
        records = [{"key": list(key), **pr._run(key, config)} for key in pr.keys(config)]
        self.assertFalse([r["failure"] for r in records if r["failure"]])
        result = records[0]["result"]
        self.assertIn("draws_with_fallback_eligible_cells", result)
        self.assertEqual(len(result["point"]["integrated_complete"]), 2*len(si.PAIRS))
        summary = pr.summarise(records, config)
        self.assertEqual(set(summary["predictions"]), {"Q1", "Q2", "Q3", "Q4", "Q5"})
        self.assertEqual(summary["cells"]["800/split/integrated_complete/stage1"]["intervals_available"], 2)


class PolicyReuseSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = pr.protocol(sizes=(800,), datasets=2, bootstrap_replicates=2, panel_patients=2,
                                 reference_draws=20, joint_paths=32, audit_paths=64, audit_datasets=1,
                                 integration_nodes=16)
        cls.records = [{"key": list(key), **pr._run(key, cls.config)} for key in pr.keys(cls.config)]

    def test_workers_complete_with_own_policies_references_and_audit(self):
        self.assertFalse([r["failure"] for r in self.records if r["failure"]])
        results = {tuple(r["key"]): r["result"] for r in self.records}
        width = len(pr.panel(self.config))*len(si.PAIRS)
        for result in results.values():
            for m in pr.METHODS:
                self.assertEqual(len(result["point"][m]), width)
                self.assertEqual(len(result["references"][m]), width)
        self.assertEqual(results[(800, 0, "split")]["estimation_size"], 400)
        self.assertNotEqual(results[(800, 0, "same_data")]["policy_id"], results[(800, 0, "independent")]["policy_id"])
        self.assertIsNotNone(results[(800, 0, "same_data")]["integration_audit_max_change"])
        self.assertIsNone(results[(800, 1, "same_data")]["integration_audit_max_change"])
        self.assertEqual(pr.worker(800, 1, "split", self.config), results[(800, 1, "split")])

    def test_summary_counts_failed_workers_as_non_covering(self):
        records = deepcopy(self.records)
        summary = pr.summarise(records, self.config)
        self.assertIn("800/split/integrated_complete/stage0", summary["cells"])
        records = [r for r in records if r["key"] != [800, 1, "same_data"]]
        records.append({"key": [800, 1, "same_data"], "result": None, "failure": {"error": "forced"}})
        cell = pr.summarise(records, self.config)["cells"]["800/same_data/integrated_complete/stage1"]
        self.assertEqual(cell["datasets_completed"], 1)
        self.assertLessEqual(cell["family_coverage_t"], .5)


if __name__ == "__main__":
    unittest.main()
