"""Durable, resumable worker records bound to a protocol and source fingerprint."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".pending-", delete=False) as handle:
            temporary = handle.name
            json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            os.unlink(temporary)


class StudyStore:
    """Resume only records from the same protocol, Python and package source.

    Every completed or failed worker is saved before dispatch results are
    summarised. A failed attempt is retained on resume, not retried until it
    becomes a success. A new analysis requires a new output directory.
    """

    def __init__(self, root, protocol):
        self.root = Path(root)
        package = Path(__file__).resolve().parents[1]
        sources = {str(p.relative_to(package)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted(package.rglob("*.py"))}
        self.manifest = {"protocol": protocol, "protocol_sha256": fingerprint(protocol),
                         "source_sha256": fingerprint(sources), "source_files": sources,
                         "python": sys.version, "schema": "treatmentrx-worker-store-v1"}
        path = self.root / "manifest.json"
        if path.exists():
            if json.loads(path.read_text()) != self.manifest:
                raise ValueError("Cannot resume: protocol, runtime or source differs from this study")
        else:
            if self.root.exists() and any(self.root.iterdir()):
                raise ValueError("Study output directory must be empty or contain a matching manifest")
            atomic_json(path, self.manifest)

    def _path(self, key):
        return self.root / "workers" / (fingerprint(key) + ".json")

    def read(self, key):
        path = self._path(key)
        if not path.exists():
            return None
        record = json.loads(path.read_text())
        if record["key"] != list(key):
            raise ValueError("Worker key differs from its stored identity")
        return record["result"]

    def save(self, key, result):
        path = self._path(key)
        if path.exists():
            if self.read(key) != result:
                raise ValueError("Refusing to overwrite a different completed worker")
            return
        atomic_json(path, {"key": list(key), "result": result})

    def finish(self, summary):
        path = self.root / "summary.json"
        if path.exists() and json.loads(path.read_text()) != summary:
            raise ValueError("Refusing to replace a different study summary")
        atomic_json(path, summary)
