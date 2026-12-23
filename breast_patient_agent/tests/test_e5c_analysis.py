from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
import unittest

from scipy.stats import nct, t

from e5c_analysis import workflow
from e5c.experiment import block
from e5c_analysis.report import check, screen, size


class Decisions(unittest.TestCase):
    def test_full_record_and_corrupt_window(self):
        row = block(123)
        check(row, 123)
        row["scenarios"]["rolling"]["J"]["queues"][0][0]["quota"] += 1
        with self.assertRaises(ValueError):
            check(row, 123)

    def test_power(self):
        self.assertIsNone(size(-0.001, 0.003))
        self.assertIsNone(size(0.0, 0.003))
        n = size(0.001, 0.003)

        def power(k):
            return 1 - nct.cdf(t.ppf(0.975, k - 1), k - 1, k**0.5 / 3)

        self.assertGreaterEqual(power(n), 0.975)
        self.assertLess(power(n - 1), 0.975)
        self.assertGreater(size(0.0005, 0.003), n)

    def test_distinct_gates(self):
        stats = dict(
            advanced=dict(upper=-0.001),
            net=dict(lower=0.0011),
            value=dict(lower=0.001),
            function=dict(lower=-0.002),
        )
        self.assertFalse(screen(stats, 0.0)["passes"])
        self.assertTrue(screen(stats, 0.0, allowance=0.05)["passes"])
        stats["function"]["lower"] = 0
        self.assertTrue(screen(stats, 0.0)["passes"])
        self.assertFalse(screen(stats, -0.01)["passes"])
        stats["net"]["lower"] = 0.001
        self.assertFalse(screen(stats, 0.0)["passes"])
        self.assertTrue(screen(stats, 0.0, target=0.0005)["passes"])


class Workflow(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name) / "fixture"
        shutil.copytree(Path(workflow.__file__).with_name("example"), self.folder)

    def test_observable_and_missing(self):
        result = workflow.audit(self.folder)
        counts = result["counts"]
        self.assertEqual(counts["decisions"], 5)
        self.assertEqual(counts["in_window"], 3)
        self.assertEqual(counts["no_visible_report"], 2)
        self.assertEqual(counts["status_failed"], 1)
        self.assertEqual(counts["status_unknown"], 1)
        self.assertEqual(counts["excess_demand"], 1)
        self.assertEqual(counts["unused_if_all_eligible"], 1)
        self.assertEqual(
            result["minutes"]["visible_assessment_age"], dict(n=1, median=90)
        )
        self.assertFalse(result["calibration_approved"])

    def test_bad_links(self):
        p = self.folder / "decisions.csv"
        text = p.read_text()
        for old, new in (
            ("132,140", "132,129"),
            ("110,120", "110,109"),
            ("p5,v1", "p1,v1"),
            ("failed,100", "none,100"),
            ("p3,v1,b", "p3,v1,z"),
        ):
            with self.subTest(new=new):
                p.write_text(text.replace(old, new))
                with self.assertRaises(ValueError):
                    workflow.audit(self.folder)

    def test_report_before_collection(self):
        p = self.folder / "reports.csv"
        p.write_text(p.read_text().replace("80,101", "80,70"))
        with self.assertRaises(ValueError):
            workflow.audit(self.folder)
