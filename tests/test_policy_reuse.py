from __future__ import annotations

from treatmentrx.feedback.study_seeds import FIXTURE_BLOCKS

from copy import deepcopy
from dataclasses import replace
import unittest

from treatmentrx.estimation.integrated_continuation import ConditionalTransition
from treatmentrx.estimation.censoring import CensoringModel
from treatmentrx.simulation import retention_worlds

from treatmentrx.feedback import policy_reuse as pr
from treatmentrx.feedback import stage_inference as si


class PolicyReuseDesignTests(unittest.TestCase):
    def test_designs_share_or_split_the_cohort_as_declared(self):
        config = pr.protocol(sizes=(800,), datasets=2, audit_datasets=1, blocks={800: FIXTURE_BLOCKS["reuse_v1"]})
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
        self.assertEqual(seed, config["blocks"]["800"]+10)

    def test_protocol_protects_blocks(self):
        config = pr.protocol()
        self.assertEqual(config["sizes"], [800, 1600])
        for block in (205010091, 205010091+15000, 203010081):
            with self.assertRaises(ValueError):
                pr.protocol(blocks={**pr.BLOCKS, 800: block})


class PriorTnfRuleTests(unittest.TestCase):
    """Next prior-TNF status comes from its definition; observed cells must agree with it."""

    def test_rule_matches_every_observed_cell_and_fills_an_empty_one(self):
        full = retention_worlds.cohort(400, 1601, "baseline")
        dropped = [p for p in full if not (len(p.stages) > 1 and p.stages[0].arm == "TNF-inhibitor"
                                           and p.stages[0].features["prior_tnf"] == 1)]
        transition = ConditionalTransition(dropped, 0, CensoringModel(dropped))
        self.assertIsNone(transition.binary[("TNF-inhibitor", 1)])
        self.assertEqual(transition.binary_empty_cells, ["TNF-inhibitor|prior=1"])
        features = dict(next(p for p in dropped if p.stages[0].features["prior_tnf"] == 1).stages[0].features)
        self.assertEqual(transition.distribution(features, "TNF-inhibitor", .6)[1], 1.0)
        reference = ConditionalTransition(full, 0, CensoringModel(full))
        self.assertEqual(reference.binary_empty_cells, [])
        # The per-cell estimate the rule replaced is exactly the rule wherever a cell has data.
        self.assertEqual(reference.resolved_binary, reference.binary)
        for (arm, prior), value in reference.resolved_binary.items():
            self.assertEqual(value, 1.0 if prior or arm == "TNF-inhibitor" else 0.0)
            self.assertIs(type(value), float)

    def test_a_cohort_whose_exposure_reverts_is_rejected(self):
        full = retention_worlds.cohort(400, 1601, "baseline")
        index = next(i for i, p in enumerate(full) if len(p.stages) > 1 and p.stages[0].features["prior_tnf"] == 1)
        patient = full[index]
        reverted = replace(patient.stages[1], features={**patient.stages[1].features, "prior_tnf": 0.0})
        broken = full[:index]+[replace(patient, stages=(patient.stages[0], reverted)+patient.stages[2:])]+full[index+1:]
        with self.assertRaisesRegex(ValueError, "cumulative exposure"):
            ConditionalTransition(broken, 0, CensoringModel(broken))


class PolicyReuseVersionTwoTests(unittest.TestCase):
    def test_replication_protocol_and_smoke_run(self):
        frozen = pr.protocol_v2()
        self.assertEqual((frozen["stages"], frozen["sizes"], frozen["datasets"]), ([1], [800], 100))
        with self.assertRaises(ValueError):
            pr.protocol(version=pr.VERSION_2, sizes=(800,), stages=(1,), blocks={800: 205030091})
        config = pr.protocol(version=pr.VERSION_2, sizes=(800,), datasets=2, bootstrap_replicates=2,
                             blocks={800: FIXTURE_BLOCKS["reuse_v2"]},
                             panel_patients=2, reference_draws=20, stages=(1,), integration_nodes=16)
        records = [{"key": list(key), **pr._run(key, config)} for key in pr.keys(config)]
        self.assertFalse([r["failure"] for r in records if r["failure"]])
        result = records[0]["result"]
        self.assertIn("draws_with_fallback_eligible_cells", result)
        self.assertEqual(len(result["point"]["integrated_complete"]), 2*len(si.PAIRS))
        summary = pr.summarise(records, config)
        self.assertEqual(set(summary["predictions"]), {"Q1", "Q2", "Q3", "Q4", "Q5"})
        self.assertEqual(summary["cells"]["800/split/integrated_complete/stage1"]["intervals_available"], 2)


class PolicyReuseVersionThreeTests(unittest.TestCase):
    def test_stage_zero_protocol_and_smoke_run(self):
        frozen = pr.protocol_v3()
        self.assertEqual((frozen["stages"], frozen["designs"], frozen["datasets"], frozen["audit_datasets"]),
                         ([0, 1], ["independent", "same_data"], 100, 5))
        self.assertEqual(frozen["prior_tnf_transition"], "cumulative_exposure_rule")
        for block in (205070091, 205030091):
            with self.assertRaises(ValueError):
                pr.protocol(version=pr.VERSION_3, sizes=(800,), blocks={800: block})
        with self.assertRaises(ValueError):
            pr.protocol(version=pr.VERSION_3, designs=("same_data", "independent"))
        config = pr.protocol(version=pr.VERSION_3, sizes=(800,), datasets=2, bootstrap_replicates=2,
                             blocks={800: FIXTURE_BLOCKS["reuse_v3"]},
                             panel_patients=2, reference_draws=20, joint_paths=32, audit_paths=64,
                             audit_datasets=1, integration_nodes=16, designs=("independent", "same_data"))
        self.assertEqual({key[2] for key in pr.keys(config)}, {"independent", "same_data"})
        records = [{"key": list(key), **pr._run(key, config)} for key in pr.keys(config)]
        self.assertFalse([r["failure"] for r in records if r["failure"]])
        summary = pr.summarise(records, config)
        self.assertEqual(set(summary["predictions"]), {"S1", "S2", "S3", "S4", "S5"})
        self.assertIsNotNone(summary["predictions"]["S3"])
        self.assertEqual(set(summary["paired"]), {f"800/same_data_minus_independent/{m}/stage{s}"
                                                  for m in pr.METHODS for s in (0, 1)})


class PolicyReuseSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = pr.protocol(sizes=(800,), datasets=2, bootstrap_replicates=2, panel_patients=2,
                                 blocks={800: FIXTURE_BLOCKS["reuse_v1"]},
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
