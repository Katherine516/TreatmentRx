"""Archiving public brain data must preserve bytes and fail on unrelated paths."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("archive_nonbreast_data", ROOT/"scripts/archive_nonbreast_data.py")
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


class DataRetirementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.root, self.external = base/"snapshot", base/"archive"
        self.root.mkdir()
        entries = []
        for relative in ("raw/gdc/TCGA-GBM_cases_00000.json", "derived/tcga_brca_cases.csv"):
            path = self.root/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"public test fixture\n")
            entries.append(dict(path=relative, bytes=path.stat().st_size,
                                sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        (self.root/"manifest.json").write_text(json.dumps(dict(files=entries)))

    def test_dry_run_changes_nothing(self):
        report = archive.retire(self.root, self.external)
        self.assertEqual(report["files"], 1)
        self.assertFalse(report["applied"])
        self.assertFalse(self.external.exists())
        self.assertTrue((self.root/report["retired_files"][0]["path"]).exists())

    def test_archive_and_restore_are_lossless(self):
        before = (self.root/"manifest.json").read_bytes()
        report = archive.retire(self.root, self.external, apply=True)
        relative = report["retired_files"][0]["path"]
        self.assertFalse((self.root/relative).exists())
        self.assertEqual(archive.resolve_file(self.root, relative).read_bytes(), b"public test fixture\n")
        self.assertTrue((self.root/"derived/tcga_brca_cases.csv").exists())
        archive.restore(self.root)
        self.assertEqual((self.root/relative).read_bytes(), b"public test fixture\n")
        self.assertEqual((self.root/"manifest.json").read_bytes(), before)

    def test_modified_original_is_not_removed(self):
        changed = self.root/"raw/gdc/TCGA-GBM_cases_00000.json"
        changed.write_bytes(b"user edit")
        with self.assertRaises(ValueError):
            archive.retire(self.root, self.external, apply=True)
        self.assertEqual(changed.read_bytes(), b"user edit")

    def test_corrupt_archive_is_not_accepted(self):
        report = archive.retire(self.root, self.external, apply=True)
        relative = report["retired_files"][0]["path"]
        (Path(report["archive_root"])/relative).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            archive.resolve_file(self.root, relative)

    def test_missing_breast_data_is_not_an_allowed_omission(self):
        archive.retire(self.root, self.external, apply=True)
        (self.root/"derived/tcga_brca_cases.csv").unlink()
        with self.assertRaises(FileNotFoundError):
            archive.resolve_file(self.root, "derived/tcga_brca_cases.csv")

    def test_path_traversal_and_unrelated_files_are_excluded(self):
        for name in ("../raw/gdc/TCGA-GBM_cases.json", "/raw/cbtrus/report", "derived/tcga_brca_cases.csv",
                     "src/simulation/brain.py", "manifest.json"):
            self.assertFalse(archive.nonbreast(name))
        with self.assertRaises(ValueError):
            archive.resolve_file(self.root, "../private")

    def test_no_duplicate_retirement_or_internal_archive(self):
        with self.assertRaises(ValueError):
            archive.retire(self.root, self.root/"archive", apply=True)
        archive.retire(self.root, self.external, apply=True)
        with self.assertRaises(FileExistsError):
            archive.retire(self.root, self.external, apply=True)

    def test_downloader_defaults_to_breast_and_imports_without_optional_packages(self):
        import subprocess
        result = subprocess.run([sys.executable, str(ROOT/"scripts/download_public_oncology.py"), "--help"],
                                capture_output=True, text=True, check=True)
        self.assertIn("--include-nonbreast", result.stdout)
        # Inspect module through its normal script directory, avoiding a global
        # sys.path mutation that could affect unrelated test discovery.
        result = subprocess.run([sys.executable, "-c", "import download_public_oncology as d; print(d.PROJECTS)"],
                                cwd=ROOT/"scripts", capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "('TCGA-BRCA',)")

    def test_purge_removes_exact_archive_and_keeps_breast_files(self):
        report = archive.retire(self.root, self.external, apply=True)
        result = archive.purge(self.root, report["archive_root"])
        self.assertEqual(result["permanently_deleted_files"], 1)
        self.assertFalse(Path(report["archive_root"]).exists())
        self.assertTrue((self.root/"derived/tcga_brca_cases.csv").exists())
        self.assertEqual(archive.permanently_deleted_paths(self.root),
                         frozenset(["raw/gdc/TCGA-GBM_cases_00000.json"]))

    def test_purge_rejects_unexpected_extra_file(self):
        report = archive.retire(self.root, self.external, apply=True)
        extra = Path(report["archive_root"])/"user-notes.txt"
        extra.write_text("keep")
        with self.assertRaises(ValueError):
            archive.purge(self.root, report["archive_root"])
        self.assertEqual(extra.read_text(), "keep")

    def test_purge_rejects_modified_archived_data(self):
        report = archive.retire(self.root, self.external, apply=True)
        target = Path(report["archive_root"])/report["retired_files"][0]["path"]
        target.write_bytes(b"edited")
        with self.assertRaises(ValueError):
            archive.purge(self.root, report["archive_root"])
        self.assertTrue(target.exists())

    def test_purge_requires_exact_named_directory(self):
        report = archive.retire(self.root, self.external, apply=True)
        with self.assertRaises(ValueError):
            archive.purge(self.root, self.external)
        self.assertTrue(Path(report["archive_root"]).exists())

    def test_deleted_archive_cannot_be_restored(self):
        report = archive.retire(self.root, self.external, apply=True)
        archive.purge(self.root, report["archive_root"])
        with self.assertRaises(ValueError):
            archive.restore(self.root)
        with self.assertRaises(FileNotFoundError):
            archive.resolve_file(self.root, "raw/gdc/TCGA-GBM_cases_00000.json")

    def test_deletion_receipt_cannot_hide_missing_breast_data(self):
        report = archive.retire(self.root, self.external, apply=True)
        archive.purge(self.root, report["archive_root"])
        receipt_path = self.root/"retirement_manifest.json"
        receipt = json.loads(receipt_path.read_text())
        original = json.loads((self.root/"manifest.json").read_text())
        receipt["retired_files"] = [original["files"][1]]
        receipt_path.write_text(json.dumps(receipt))
        with self.assertRaises(ValueError):
            archive.permanently_deleted_paths(self.root)


if __name__ == "__main__":
    unittest.main()
