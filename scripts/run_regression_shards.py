"""Run every unittest file in isolated parallel processes, preserving all logs."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from treatmentrx.feedback.terminal_study import atomic_json, source_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Positive worker count required")
    repo = Path(__file__).resolve().parents[1]
    root = args.root.resolve()
    root.mkdir(exist_ok=False)
    paths = sorted((repo/"tests").glob("test*.py"))
    test_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    source = source_identity()
    atomic_json(root/"pins.json", dict(tests=test_hashes, source=source))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1", PYTHONPATH=str(repo/"src"))
    def run(path):
        start = time.monotonic()
        command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", path.name]
        with (root/(path.stem+".log")).open("w") as log:
            result = subprocess.run(command, cwd=repo, env=env, stdout=log, stderr=subprocess.STDOUT)
        output = (root/(path.stem+".log")).read_text()
        matches = re.findall(r"Ran (\d+) tests? in", output)
        return dict(file=path.name, returncode=result.returncode,
                    tests=int(matches[-1]) if matches else None,
                    elapsed_seconds=time.monotonic()-start,
                    log_sha256=hashlib.sha256(output.encode()).hexdigest())
    records = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run, p) for p in paths]
        for future in as_completed(futures):
            row = future.result()
            records.append(row)
            atomic_json(root/"progress.json", sorted(records, key=lambda r: r["file"]))
            print(row["file"], row["returncode"], row["tests"], flush=True)
    unchanged = (source_identity() == source and
                 {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths} == test_hashes)
    result = dict(files=len(records), tests=sum(r["tests"] or 0 for r in records),
                  failed_files=[r["file"] for r in records if r["returncode"] or r["tests"] is None],
                  source_and_tests_unchanged=unchanged,
                  records=sorted(records, key=lambda r: r["file"]), mode="one subprocess per test file")
    atomic_json(root/"summary.json", result)
    if result["failed_files"] or not unchanged:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
