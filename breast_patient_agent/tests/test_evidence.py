from __future__ import annotations

import json
import unittest

from patient_agents.evidence import derive, fetch, matrix, metabric, registry


class KaplanMeierTests(unittest.TestCase):
    def test_hand_computed_curve(self):
        # At risk 5, 4, 2: S(1) = 4/5, S(2) = 4/5 * 3/4 (one event, one censoring at 2), S(3) = .6 * 1/2.
        out = metabric.kaplan_meier([1, 2, 2, 3, 4], [1, 1, 0, 1, 0], landmarks=(1, 2, 3, 5))
        self.assertAlmostEqual(out[0]["survival"], 0.8)
        self.assertAlmostEqual(out[1]["survival"], 0.6)
        self.assertAlmostEqual(out[2]["survival"], 0.3)
        self.assertEqual(out[1]["at_risk_after"], 2)
        self.assertIsNone(out[3]["survival"], "a landmark past the last time has no estimate")

    def test_interval_brackets_estimate(self):
        out = metabric.kaplan_meier(list(range(1, 101)), [i % 3 == 0 for i in range(1, 101)], landmarks=(50,))[0]
        self.assertLess(out["lower"], out["survival"])
        self.assertLess(out["survival"], out["upper"])

    def test_interval_rates_use_person_time(self):
        # Two people: one has an event at 6 months, one is censored at 12. Exposure in 0-12 is 18 months.
        rate = metabric.interval_rates([6, 12], [1, 0], intervals=((0, 12),))[0]
        self.assertEqual(rate["events"], 1)
        self.assertAlmostEqual(rate["person_years"], 1.5)
        self.assertAlmostEqual(rate["per_100_person_years"], 100 / 1.5)


class SettingTests(unittest.TestCase):
    def test_receptor_rules(self):
        def sample(er, pr, her2):
            return {"ER_STATUS": er, "PR_STATUS": pr, "HER2_STATUS": her2}
        self.assertEqual(metabric.setting(sample("Negative", "Negative", "Positive")), "K")
        self.assertEqual(metabric.setting(sample("Negative", "Negative", "Negative")), "C")
        self.assertIsNone(metabric.setting(sample("Positive", "Negative", "Negative")))
        self.assertIsNone(metabric.setting(sample("Negative", "", "Negative")), "missing PR is never imputed")
        self.assertIsNone(metabric.setting(sample("Negative", "Negative", "")))

    def test_bands_are_half_open(self):
        ages = metabric.counts(["39.9", "40", "49.99", "50", ""], metabric.AGE_BANDS)
        self.assertEqual((ages["<40"]["n"], ages["40-49"]["n"], ages["50-59"]["n"], ages["missing"]["n"]), (1, 2, 1, 1))
        nodes = metabric.counts(["0", "1", "3", "4", "10"], metabric.NODE_BANDS)
        self.assertEqual([nodes[k]["n"] for k in ("0", "1-3", "4-9", "10+")], [1, 2, 1, 1])


def study():
    """A minimal ClinicalTrials.gov v2 results record with two arms whose names share a prefix."""
    arms = [{"id": "OG000", "title": "Drug"}, {"id": "OG001", "title": "Drug Plus"}]
    return {
        "protocolSection": {"identificationModule": {"nctId": "NCT0", "briefTitle": "t"}},
        "resultsSection": {
            "participantFlowModule": {
                "groups": [{"id": "FG000", "title": "Drug"}, {"id": "FG001", "title": "Drug Plus"}],
                "periods": [{"title": "Overall", "milestones": [{"type": "STARTED", "achievements": [
                    {"groupId": "FG000", "numSubjects": "10"}, {"groupId": "FG001", "numSubjects": "12"}]}],
                    "dropWithdraws": [{"type": "Adverse Event", "reasons": [
                        {"groupId": "FG000", "numSubjects": "1"}, {"groupId": "FG001", "numSubjects": "3"}]}]}]},
            "outcomeMeasuresModule": {"outcomeMeasures": [{
                "type": "PRIMARY", "title": "Rate at 3 Years", "paramType": "NUMBER", "groups": arms,
                "denoms": [{"units": "Participants", "counts": [{"groupId": "OG000", "value": "10"},
                                                                {"groupId": "OG001", "value": "12"}]}],
                "classes": [{"categories": [{"measurements": [
                    {"groupId": "OG000", "value": "70.5", "lowerLimit": "60", "upperLimit": "80"},
                    {"groupId": "OG001", "value": "NA"}]}]}],
                "analyses": [{"groupIds": ["OG000", "OG001"], "paramType": "Hazard Ratio (HR)",
                              "paramValue": "0.5", "ciLowerLimit": "0.3", "ciUpperLimit": "0.9"}],
            }]},
            "adverseEventsModule": {
                "eventGroups": [{"id": "EG000", "title": "Drug"}, {"id": "EG001", "title": "Drug Plus"},
                                {"id": "EG002", "title": "Observation"}],
                "otherEvents": [{"term": "Rash", "stats": [
                    {"groupId": "EG000", "numAffected": 2, "numAtRisk": 10},
                    {"groupId": "EG001", "numAffected": 6, "numAtRisk": 12},
                    {"groupId": "EG002", "numAtRisk": 0}]}],
            },
        },
    }


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.table = registry.summary(study(), "test")

    def test_exact_arm_name_wins_over_prefix(self):
        self.assertEqual(registry.value(self.table, "Rate at 3", "Drug")["value"], 70.5)
        self.assertIsNone(registry.value(self.table, "Rate at 3", "Drug Plus")["value"], "non-numeric stays None")
        self.assertEqual(registry.events(self.table, "Rash", "Drug Plus")["proportion"], 0.5)

    def test_values_keep_interval_denominator_and_analysis(self):
        row = registry.value(self.table, "Rate at 3", "Drug")
        self.assertEqual((row["lower"], row["upper"], row["n"]), (60.0, 80.0, 10.0))
        analysis = registry.measure(self.table, "Rate")["analyses"][0]
        self.assertEqual((analysis["value"], analysis["lower"], analysis["upper"]), (0.5, 0.3, 0.9))

    def test_arms_with_no_one_at_risk_are_dropped(self):
        self.assertEqual({r["arm"] for r in self.table["adverse_events"]}, {"Drug", "Drug Plus"})

    def test_ambiguous_lookups_fail(self):
        with self.assertRaises(KeyError):
            registry.measure(self.table, "Missing")
        with self.assertRaises(KeyError):
            registry.value(self.table, "Rate", "Nobody")


class SnapshotTests(unittest.TestCase):
    """The tracked tables and the matrix document must agree with what the code produces."""

    def test_matrix_document_is_current(self):
        self.assertEqual(matrix.DOC.read_text(encoding="utf-8"), matrix.render(),
                         "regenerate with python3 -m patient_agents.evidence.matrix")

    def test_every_matrix_entry_has_a_known_status_and_a_source(self):
        items = matrix.entries()
        self.assertEqual(len({i["id"] for i in items}), len(items), "IDs are unique")
        for item in items:
            self.assertIn(item["status"], ("measured", "pending", "assumed", "missing"))
            self.assertTrue(item["source"])
            if item["status"] == "measured":
                self.assertTrue(item["value"], item["id"])

    def test_every_cited_reference_is_in_the_plan(self):
        import re
        plan = (matrix.DOC.parent / "BREAST_PATIENT_AGENT_EVIDENCE_AND_DATA_PLAN_20261112.md").read_text(encoding="utf-8")
        listed = set(re.findall(r"^\| ([A-H]\d+) \|", plan, flags=re.M))
        for item in matrix.entries():
            for ref in re.findall(r"\b([A-H]\d+)\b", item["source"]):
                self.assertIn(ref, listed, "{} cites {}".format(item["id"], ref))
        self.assertTrue(all(re.fullmatch(r"[KCS]-\d\d", i["id"]) for i in matrix.entries()))

    def test_derived_tables_rebuild_from_raw(self):
        base = fetch.root()
        if not (base / "raw").exists():
            self.skipTest("raw downloads are local only; run patient_agents.evidence.fetch")
        self.assertEqual(fetch.verify(), [])
        for name, value in derive.build().items():
            self.assertEqual((base / "derived" / (name + ".json")).read_text(encoding="utf-8"), derive.dumps(value), name)

    def test_derived_tables_hold_no_patient_identifiers(self):
        for path in (fetch.root() / "derived").glob("*.json"):
            self.assertNotIn("MB-", path.read_text(encoding="utf-8"), path.name)

    def test_manifest_records_a_hash_for_every_source(self):
        manifest = json.loads((fetch.root() / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["sources"]), set(fetch.SOURCES))
        for entry in manifest["sources"].values():
            self.assertEqual(len(entry["sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
