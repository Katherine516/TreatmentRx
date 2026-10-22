"""Integrity checks for the one-shot independent-study coordinator."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.feedback.terminal_study import atomic_json, digest, summarize

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/terminal_followthrough.py"
SPEC = importlib.util.spec_from_file_location("terminal_followthrough_test_helper", SCRIPT)
HELPER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HELPER)


class TerminalFollowthroughTests(unittest.TestCase):
    def fixture(self, directory):
        config = dict(phase="fixture", replicates_by_world={"shared": 1})
        record = dict(world="shared", replicate=0, status="failed", error="deliberate failure",
                      elapsed_seconds=0, config_sha256=digest(config))
        (directory / "workers").mkdir()
        atomic_json(directory / "workers/shared_0000.json", record)
        atomic_json(directory / "manifest.json", dict(config=config, source={"test": 1}, environment={"test": 2}))
        summary = summarize([record], config)
        atomic_json(directory / "summary.json", summary)
        files = [directory / "manifest.json", directory / "summary.json", directory / "workers/shared_0000.json"]
        atomic_json(directory / "checksums.json", {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
        return summary

    def test_resummarization_preserves_failures(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(HELPER, "source_identity", return_value={"test": 1}), \
                patch.object(HELPER, "environment", return_value={"test": 2}):
            directory = Path(tmp)
            summary = self.fixture(directory)
            self.assertEqual(HELPER.verify_study(directory), summary)
            self.assertFalse(summary["numerical_pass"])

    def test_corrupt_record_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.fixture(directory)
            atomic_json(directory / "workers/shared_0000.json", {"corrupt": True})
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                HELPER.verify_study(directory)

    def test_missing_worker_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.fixture(directory)
            (directory / "workers/shared_0000.json").unlink()
            with self.assertRaisesRegex(ValueError, "Incomplete/extra"):
                HELPER.verify_study(directory)

    def test_report_does_not_promote_failed_study(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.fixture(Path(tmp))
            report = HELPER.report(result)
            self.assertIn("failed: 1", report)
            self.assertIn("unavailable", report)
            self.assertIn("no clinical promotion", report)
            self.assertFalse(HELPER.precision_result(result, .02)["passed"])
            complete = dict(all_complete=True, worlds={"shared": dict(ensemble_differences={
                "selected_single": dict(mcse=.01), "oracle": dict(mcse=.5)})})
            self.assertTrue(HELPER.precision_result(complete, .02)["passed"])
