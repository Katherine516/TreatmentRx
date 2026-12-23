from __future__ import annotations

import copy
import json
import math
import unittest

from treatmentrx.simulation.population import demographics as dg
from treatmentrx.simulation.population import streams

TABLE = "illustrative_adult_age_sex_v1.json"


def _document() -> dict:
    return copy.deepcopy(dg.load_packaged(TABLE).raw)


class StreamTests(unittest.TestCase):
    def test_a_key_always_gives_the_same_stream(self):
        a = streams.stream("w1", 7, 3, "population").random()
        b = streams.stream("w1", 7, 3, "population").random()
        self.assertEqual(a, b)

    def test_every_field_of_the_key_matters(self):
        base = ("w1", 7, 3, "population", 0, "demographics", 0)
        seeds = {streams.stream_seed(*base)}
        variants = [
            ("w2", 7, 3, "population", 0, "demographics", 0),
            ("w1", 8, 3, "population", 0, "demographics", 0),
            ("w1", 7, 4, "population", 0, "demographics", 0),
            ("w1", 7, 3, "baseline", 0, "demographics", 0),
            ("w1", 7, 3, "population", 1, "demographics", 0),
            ("w1", 7, 3, "population", 0, "age", 0),
            ("w1", 7, 3, "population", 0, "demographics", 1),
        ]
        for key in variants:
            seeds.add(streams.stream_seed(*key))
        self.assertEqual(len(seeds), len(variants) + 1)

    def test_it_is_not_salted_per_process(self):
        # A pinned value: `hash()` would differ between interpreter runs.
        self.assertEqual(streams.canonical_seed("w1", 7, 3), 13674293246684162259)

    def test_ambiguous_or_mistyped_keys_are_refused(self):
        for bad in (
            ("", 7, 3, "population"),
            ("w1", 7.0, 3, "population"),
            ("w1", -1, 3, "population"),
            ("w1", 7, -3, "population"),
            ("w1", 7, 3, "not_a_layer"),
            ("w1", 7, True, "population"),
        ):
            with self.assertRaises(ValueError, msg=bad):
                streams.stream_seed(*bad)
        with self.assertRaises(ValueError):
            streams.stream_seed("w1", 7, 3, "population", stage=1.0)
        self.assertNotEqual(streams.canonical_seed("a:b", "c"), streams.canonical_seed("a", "b:c"))


class TableValidationTests(unittest.TestCase):
    def test_the_packaged_table_loads_and_says_what_it_is(self):
        table = dg.load_packaged(TABLE)
        self.assertEqual(table.evidence_status, "illustrative")
        self.assertEqual(table.approved_use, "software_testing_only")
        self.assertAlmostEqual(sum(c.mass for c in table.cells), 1.0, places=12)

    def test_an_illustrative_table_cannot_claim_a_real_use(self):
        document = _document()
        document["approved_use"] = "calibrated_ra_population"
        with self.assertRaises(dg.DemographicTableError):
            dg.validate(document)

    def test_bad_masses_are_refused(self):
        for bad in (-0.01, float("nan"), float("inf"), "0.1", True):
            document = _document()
            document["cells"][0]["mass"] = bad
            with self.assertRaises(dg.DemographicTableError, msg=repr(bad)):
                dg.validate(document)

    def test_metadata_must_identify_the_target_and_supported_units(self):
        for section, key, value in (
            ("population", "index_time", ""),
            ("source", "citation", None),
            ("governance", "review_status", True),
            ("variables", "age", {"unit": "months", "bands": "[age_lower, age_upper)"}),
            ("variables", "sex", {"categories": ["female", "male"]}),
        ):
            document = _document()
            document[section][key] = value
            with self.assertRaises(dg.DemographicTableError, msg=(section, key)):
                dg.validate(document)

    def test_malformed_nested_objects_fail_as_contract_errors(self):
        for key, value in (("cells", [None]), ("unknown_mass", [])):
            document = _document()
            document[key] = value
            with self.assertRaises(dg.DemographicTableError):
                dg.validate(document)

    def test_a_boolean_is_not_structural_zero_mass(self):
        document = _document()
        document["cells"][0].update(status="structural_zero", mass=False)
        with self.assertRaises(dg.DemographicTableError):
            dg.validate(document)

    def test_an_unexplained_total_is_refused(self):
        document = _document()
        document["cells"][0]["mass"] += 0.01
        with self.assertRaises(dg.DemographicTableError):
            dg.validate(document)

    def test_overlapping_or_duplicate_bands_are_refused(self):
        document = _document()
        document["cells"][1]["age_lower"] = 25  # inside [18, 30)
        with self.assertRaises(dg.DemographicTableError):
            dg.validate(document)
        document = _document()
        document["cells"].append(dict(document["cells"][0]))
        with self.assertRaises(dg.DemographicTableError):
            dg.validate(document)

    def test_an_open_band_needs_a_stated_top_code(self):
        document = _document()
        del document["assumptions"]["open_band_width_years"]
        with self.assertRaises(dg.DemographicTableError):
            dg.validate(document)

    def test_suppressed_and_unknown_cells_never_become_zero(self):
        document = _document()
        suppressed = document["cells"][0]["mass"]
        document["cells"][0]["status"] = "suppressed"
        document["cells"][0]["mass"] = 0.0
        with self.assertRaises(dg.DemographicTableError, msg="a suppressed cell with a zero mass"):
            dg.validate(document)
        document["cells"][0]["mass"] = None
        with self.assertRaises(dg.DemographicTableError, msg="enabled for sampling with a suppressed cell"):
            dg.validate(document)
        document["sampling_status"] = "disabled"
        table = dg.validate(document)  # recordable, not sampleable
        with self.assertRaises(dg.DemographicTableError):
            dg.sample(table, 10, seed=1, world_version="w1")
        self.assertGreater(suppressed, 0.0)

    def test_excluding_unknown_mass_must_say_how_the_target_changes(self):
        document = _document()
        document["cells"][0]["mass"] -= 0.02
        document["unknown_mass"] = {"status": "excluded", "mass": 0.02}
        with self.assertRaises(dg.DemographicTableError):
            dg.validate(document)
        document["unknown_mass"]["target_change"] = "conditional on recorded age and sex"
        table = dg.validate(document)
        self.assertEqual(table.unknown_mass, 0.02)

    def test_a_structural_zero_is_a_state_not_a_missing_value(self):
        document = _document()
        moved = document["cells"][0]["mass"]
        document["cells"][0]["status"] = "structural_zero"
        document["cells"][0]["mass"] = 0.0
        document["cells"][1]["mass"] += moved
        table = dg.validate(document)
        draws = dg.sample(table, 2000, seed=3, world_version="w1")
        self.assertNotIn(0, {d.cell_index for d in draws})


class SamplerTests(unittest.TestCase):
    def setUp(self):
        self.table = dg.load_packaged(TABLE)

    def test_patients_do_not_depend_on_cohort_size(self):
        small = dg.sample(self.table, 50, seed=11, world_version="w1")
        large = dg.sample(self.table, 500, seed=11, world_version="w1")
        self.assertEqual(small, large[:50])

    def test_ages_stay_in_their_band_and_the_open_band_uses_its_top_code(self):
        draws = dg.sample(self.table, 4000, seed=12, world_version="w1")
        oldest = [d.age_years for d in draws if self.table.cells[d.cell_index].age_upper is None]
        self.assertTrue(oldest)
        self.assertTrue(all(80 <= age < 95 for age in oldest))
        for draw in draws:
            cell = self.table.cells[draw.cell_index]
            self.assertEqual(draw.sex, cell.sex)

    def test_the_sampler_reproduces_the_table_and_the_audit_is_calibrated(self):
        """Judged over many seeds, because one seed is a 1% coin.

        The audit's family alpha is 0.01, so a correct sampler fails it on about
        one seed in a hundred, and a fixed seed fails forever: seed 13 at
        n=20,000 reads max |z| 3.62 against a 3.38 threshold. Picking another
        seed until one passes would be choosing the answer. Over 300 seeds the
        pooled cell z read mean 0.006 and SD 0.998, with 5 family failures
        against about 3 expected. This test asks the same question on 40 seeds.
        """
        failures, pooled = 0, []
        for seed in range(2000, 2040):
            report = dg.audit(self.table, dg.sample(self.table, 2000, seed=seed, world_version="w1"))
            self.assertEqual(report["cells_assessed"], len(self.table.cells))
            failures += not report["passed"]
            pooled.extend(cell["z"] for cell in report["cells"])
        mean = sum(pooled) / len(pooled)
        sd = math.sqrt(sum((z - mean) ** 2 for z in pooled) / (len(pooled) - 1))
        self.assertLess(abs(mean), 0.15)
        self.assertLess(abs(sd - 1.0), 0.12)
        # P(at least 4 failures of 40 at 1% each) is under 0.1%.
        self.assertLessEqual(failures, 3)

    def test_the_audit_catches_a_wrong_sampler(self):
        # Draws from a different table must fail the audit against this one.
        document = copy.deepcopy(self.table.raw)
        for cell in document["cells"]:
            cell["mass"] = 1.0 / len(document["cells"])
        uniform = dg.validate(document)
        draws = dg.sample(uniform, 20_000, seed=14, world_version="w1")
        self.assertFalse(dg.audit(self.table, draws)["passed"])

    def test_rare_cells_are_reported_not_judged(self):
        draws = dg.sample(self.table, 60, seed=15, world_version="w1")
        report = dg.audit(self.table, draws)
        rare = [cell for cell in report["cells"] if cell["z"] is None]
        self.assertTrue(rare)
        self.assertTrue(all("not judged" in cell["note"] for cell in rare))

    def test_no_assessable_cells_is_not_a_passing_audit(self):
        for n in (0, 1):
            report = dg.audit(self.table, dg.sample(self.table, n, seed=15, world_version="w1"))
            self.assertEqual(report["status"], "not_assessable")
            self.assertIsNone(report["passed"])

    def test_near_unit_mass_requires_an_adequate_complement(self):
        document = _document()
        for cell in document["cells"]:
            cell["mass"] = 0.0
        document["cells"][0]["mass"] = 0.999
        document["cells"][1]["mass"] = 0.001
        table = dg.validate(document)
        report = dg.audit(table, dg.sample(table, 100, seed=15, world_version="w1"))
        self.assertEqual(report["cells_assessed"], 0)
        self.assertIsNone(report["passed"])

    def test_audit_refuses_duplicate_patients_and_invalid_alpha(self):
        draws = dg.sample(self.table, 2, seed=15, world_version="w1")
        with self.assertRaises(ValueError):
            dg.audit(self.table, [draws[0], draws[0]])
        for alpha in (0, 1, -0.1, True, float("nan"), "0.01"):
            with self.assertRaises(ValueError):
                dg.audit(self.table, draws, alpha)

    def test_empty_sampling_still_checks_the_random_stream_key(self):
        with self.assertRaises(ValueError):
            dg.sample(self.table, 0, seed=-1, world_version="w1")
        with self.assertRaises(ValueError):
            dg.sample(self.table, 0, seed=1, world_version="")

    def test_the_table_is_json_on_disk_not_python_constants(self):
        from importlib import resources

        text = resources.files("treatmentrx.simulation.population").joinpath("tables").joinpath(TABLE).read_text("utf-8")
        self.assertEqual(json.loads(text)["schema_version"], dg.SCHEMA_VERSION)
        self.assertTrue(math.isclose(sum(c["mass"] for c in json.loads(text)["cells"]), 1.0))


if __name__ == "__main__":
    unittest.main()
