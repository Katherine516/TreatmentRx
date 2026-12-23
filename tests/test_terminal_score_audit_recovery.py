"""Operational recovery never replaces a result or refits a completed policy."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

SPEC = importlib.util.spec_from_file_location(
    "score_audit_recovery", Path(__file__).resolve().parents[1]/"scripts/recover_terminal_score_audit.py")
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)
audit = recovery.audit


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.origin = Path(self.temp.name)/"origin"
        self.folder = self.origin/"cohorts/shared_000"
        self.folder.mkdir(parents=True)
        protocol = self.origin/"snapshot/docs"/audit.PROTOCOL
        protocol.parent.mkdir(parents=True)
        protocol.write_text("frozen protocol")
        self.config = dict(audit.CONFIG, worlds=["shared"], replicates=1)
        self.p = dict(world="shared", replicate=0, status="completed", config_sha256=audit.digest(self.config),
                      numerical={"passed":True}, precision_pass=True)
        for filename, key in (("frozen.pkl.gz", "checkpoint_sha256"),
                              ("cv.npz", "cv_sha256"), ("assessment.npz", "assessment_sha256")):
            (self.folder/filename).write_bytes(b"not a model; must never be unpickled by recovery")
            self.p[key] = audit.file_hash(self.folder/filename)
        audit.atomic_json(self.folder/"precision.json", self.p)
        audit.atomic_json(self.origin/"protocol.json", dict(config=self.config, source={}, environment={},
                                                          protocol_digest=audit.digest(protocol.read_text())))
        audit.atomic_json(self.origin/"precision_summary.json", audit.summarize([self.p], [], self.config))
        audit.atomic_json(self.origin/"preserved_before.json", {})
        for name in ("source_identity", "environment"):
            mock = patch.object(audit, name, return_value={})
            mock.start()
            self.addCleanup(mock.stop)

    def test_validates_all_frozen_inputs_without_unpickling(self):
        _, records = recovery.validate_origin(self.origin)
        self.assertEqual(records, [self.p])
        (self.folder/"assessment.npz").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            recovery.validate_origin(self.origin)

    def test_saved_failed_or_partial_audit_is_never_replaced(self):
        for filename in ("audit.json", "audit.npz"):
            with self.subTest(filename=filename):
                path = self.folder/filename
                path.write_text("failed or interrupted output")
                with self.assertRaisesRegex(ValueError, "Never recover"):
                    recovery.validate_origin(self.origin)
                path.unlink()

    def test_existing_destination_refused(self):
        with self.assertRaisesRegex(ValueError, "New sibling"):
            recovery.recover(self.origin, self.origin)

    def test_recovery_copies_inputs_and_retains_failures_without_fits(self):
        before = audit.artifact_hashes(self.origin)
        failed = dict(world="shared", replicate=0, status="failed", config_sha256=audit.digest(self.config))
        executor = MagicMock()
        executor.__enter__.return_value.map.return_value = [failed]
        out = self.origin.parent/"recovery"
        with patch.object(recovery, "ProcessPoolExecutor", return_value=executor), \
             patch.object(audit, "fit_fqe", side_effect=AssertionError("refit")), \
             patch.object(audit.stack, "fit_stack", side_effect=AssertionError("policy refit")):
            recovery.recover(self.origin, out)
        self.assertEqual(before, audit.artifact_hashes(self.origin))
        self.assertEqual(audit.file_hash(out/"cohorts/shared_000/frozen.pkl.gz"), self.p["checkpoint_sha256"])
        result = json.loads((out/"summary.json").read_text())
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(result["audit_failed"], 1)
        self.assertTrue(json.loads((out/"preservation.json").read_text())["passed"])
        ledger = json.loads((out/"recovery.json").read_text())
        self.assertEqual(ledger["prior_missing_audit_records"], 1)
        self.assertTrue(ledger["no_outcome_based_retry"])


if __name__ == "__main__":
    unittest.main()
