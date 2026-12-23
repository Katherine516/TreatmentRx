"""Download the Tier 1 public sources into a dated snapshot, or verify one offline.

Follows the convention of TreatmentRx's `scripts/download_public_oncology.py`:
public HTTPS endpoints only, bytes preserved with their response headers, never
overwriting a raw file, and a manifest of SHA-256 hashes. No credentials, no
terms accepted, nothing uploaded.

    PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.fetch
    PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.fetch --verify
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

SNAPSHOT = "2026-11-13"
DATA = Path(__file__).resolve().parents[2] / "data"

DATAHUB = "https://media.githubusercontent.com/media/cBioPortal/datahub/master/public/brca_metabric/"
REGISTRY = "https://clinicaltrials.gov/api/v2/studies/"

# name -> (url, path under raw/, why it is here)
SOURCES = {
    "metabric_patient": (
        DATAHUB + "data_clinical_patient.txt", "cbioportal/brca_metabric/data_clinical_patient.txt",
        "METABRIC patient-level clinical data (cBioPortal datahub): age, treatment received, relapse and survival",
    ),
    "metabric_sample": (
        DATAHUB + "data_clinical_sample.txt", "cbioportal/brca_metabric/data_clinical_sample.txt",
        "METABRIC sample-level data: ER, PR and HER2 status, grade, tumor size and stage",
    ),
    "katherine_registry": (
        REGISTRY + "NCT01772472", "clinicaltrials/NCT01772472.json",
        "KATHERINE posted results: participant flow, outcomes and adverse events by arm (setting K)",
    ),
    "ea1131_registry": (
        REGISTRY + "NCT02445391", "clinicaltrials/NCT02445391.json",
        "EA1131 posted results: a US capecitabine arm in residual triple-negative disease (setting C transportability)",
    ),
}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def root(snapshot=SNAPSHOT):
    return DATA / snapshot


def fetch(url, destination):
    """Download once with curl; refuse to overwrite an existing raw file."""
    if destination.exists():
        raise FileExistsError("Raw file already exists: {}".format(destination))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="patient-agent-evidence-") as temp:
        body, headers = Path(temp) / "body", Path(temp) / "headers"
        result = subprocess.run(
            ["curl", "--location", "--fail", "--retry", "1", "--connect-timeout", "15",
             "--max-time", "120", "--silent", "--show-error", "--proto", "=https",
             "--proto-redir", "=https", "--dump-header", str(headers), "--output", str(body),
             "--write-out", "%{url_effective}\n%{http_code}\n%{content_type}", url],
            capture_output=True, text=True, timeout=180, check=False,
        )
        if result.returncode:
            raise RuntimeError("Download failed for {}: {}".format(url, result.stderr.strip()))
        payload = body.read_bytes()
        if not payload:
            raise ValueError("Empty download: {}".format(url))
        with destination.open("xb") as handle:
            handle.write(payload)
        with destination.with_name(destination.name + ".headers.txt").open("xb") as handle:
            handle.write(headers.read_bytes())
    effective, status, content_type = (result.stdout.splitlines() + ["", "", ""])[:3]
    print("Downloaded {} ({:,} bytes)".format(destination.name, len(payload)), flush=True)
    return {
        "requested_url": url, "effective_url": effective, "http_status": int(status or 0),
        "content_type": content_type, "retrieved_at_utc": now(),
        "bytes": len(payload), "sha256": sha256(destination),
    }


def download(snapshot=SNAPSHOT):
    base = root(snapshot)
    manifest_path = base / "manifest.json"
    if manifest_path.exists():
        raise FileExistsError("Snapshot already has a manifest: {}".format(manifest_path))
    entries = {}
    for name, (url, relative, purpose) in SOURCES.items():
        entry = fetch(url, base / "raw" / relative)
        entry.update(path="raw/" + relative, purpose=purpose)
        entries[name] = entry
    manifest = {
        "snapshot": snapshot,
        "created_at_utc": now(),
        "policy": "Public endpoints only; raw bytes are git-ignored; derived aggregate tables are tracked.",
        "sources": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify(snapshot=SNAPSHOT):
    """Return a list of problems; empty when every raw file matches its recorded hash."""
    base = root(snapshot)
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    problems = []
    for name, entry in manifest["sources"].items():
        path = base / entry["path"]
        if not path.exists():
            problems.append("{}: missing {}".format(name, entry["path"]))
        elif sha256(path) != entry["sha256"]:
            problems.append("{}: hash mismatch for {}".format(name, entry["path"]))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--snapshot", default=SNAPSHOT)
    parser.add_argument("--verify", action="store_true", help="check raw files against the manifest, offline")
    args = parser.parse_args(argv)
    if args.verify:
        problems = verify(args.snapshot)
        print("\n".join(problems) if problems else "All raw files match the manifest.")
        return 1 if problems else 0
    download(args.snapshot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
