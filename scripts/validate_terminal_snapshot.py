"""Validate a frozen study plus final focused tests without a changing suite."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time

from treatmentrx.feedback.terminal_study import atomic_json, source_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--wait-pid", type=int)
    args = parser.parse_args()
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    if args.wait_pid:
        for _ in range(1440):
            process = subprocess.run(["ps", "-p", str(args.wait_pid), "-o", "command="], text=True, capture_output=True)
            if process.returncode or "-m unittest discover" not in process.stdout:
                break
            time.sleep(30)
        else:
            raise RuntimeError("Earlier regression run did not finish within 12 hours")
    source = source_identity()
    commands = [
        ("frozen_full_suite", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"]),
        ("current_terminal_tests", [sys.executable, "-m", "unittest", "discover", "-s", str(Path(args.project)/"tests"), "-p", "test_terminal*.py", "-q"]),
        ("current_documentation_tests", [sys.executable, "-m", "unittest", "discover", "-s", str(Path(args.project)/"tests"), "-p", "test_docs.py", "-q"]),
    ]
    results = []
    for name, command in commands:
        log_path = output / (name + ".log")
        with log_path.open("x") as handle:
            start = time.monotonic()
            result = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT,
                                    env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1"))
        results.append(dict(name=name, command=command, returncode=result.returncode,
                            elapsed_seconds=time.monotonic()-start,
                            log_sha256=hashlib.sha256(log_path.read_bytes()).hexdigest()))
        atomic_json(output / "validation_progress.json", dict(results=results))
    current_matches = all((Path(args.project)/name).exists() and
                          hashlib.sha256((Path(args.project)/name).read_bytes()).hexdigest() == checksum
                          for name, checksum in source["files"].items())
    atomic_json(output / "validation.json", dict(
        passed=all(r["returncode"] == 0 for r in results) and current_matches and source == source_identity(),
        source_sha256=source["sha256"], results=results, current_source_matches_frozen=current_matches,
        note="Frozen full suite plus final current focused tests; no tests omitted from the source snapshot"))


if __name__ == "__main__":
    main()
