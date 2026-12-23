"""Identity-checked development runs, separate from the E5i archive."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import subprocess
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from selection_timing.snapshots import ROOT, SUB, atomic, digest, sha

from .experiment import BLOCKS, BUDGET, SEED, TEST, TRAIN, block
from .experiment import SCENARIOS as SERVICES
from .replay import MID, PROTOCOL, gate, summarize_all
from .replay import identity as replay_inputs


def check_replay():
    folder = SUB / "docs/e5j_replay"
    decision = json.loads((folder / "decision.json").read_text())
    if decision["inputs"] != replay_inputs() or any(
        sha(folder / file) != decision["hashes"][file]
        for file in ("replay.csv", "feasibility.csv")
    ):
        raise ValueError("Replay inputs or results changed")
    with (folder / "replay.csv").open() as f:
        rows = [
            {
                k: (v if k in ("service", "lp", "mip", "outcome") else float(v))
                for k, v in row.items()
            }
            for row in csv.DictReader(f)
        ]
    midpoint = {r["service"]: r for r in summarize_all(rows) if r["alpha"] == MID}
    if (
        midpoint != decision["midpoint"]
        or not decision["proceed"]
        or not gate(midpoint)
    ):
        raise ValueError("Replay did not qualify")
    return [
        folder / file for file in ("decision.json", "replay.csv", "feasibility.csv")
    ]


ARCHIVE = "a5240ba03cfe83769334261b875ca115aab3b8f9"


def stamp():
    return datetime.now(timezone.utc).isoformat()


def inputs():
    prior = SUB / "docs/e5i"
    audit = json.loads((prior / "audit.json").read_text())
    files = [ROOT / name for name in audit["launch"]["inputs"]["sources"]]
    files += check_replay() + [
        PROTOCOL,
        *sorted((SUB / "e5j").glob("*.py")),
        *sorted((SUB / "e5i_analysis").glob("*.py")),
        SUB / "docs/STUDY_E5I_DEVELOPMENT_RESULTS_20261213.md",
        SUB / "e5i/README.md",
        *sorted(p for p in prior.glob("*") if p.suffix in (".csv", ".json", ".png")),
    ]
    sources = {str(p.relative_to(ROOT)): sha(p) for p in files}
    for name, h in audit["launch"]["inputs"]["sources"].items():
        if sources[name] != h:
            raise ValueError("Changed E5i input: " + name)
    for name, h in audit["hashes"].items():
        if sha(prior / name) != h:
            raise ValueError("Changed E5i result: " + name)
    return dict(
        seed=SEED,
        blocks=BLOCKS,
        train=TRAIN,
        test=TEST,
        budgets=[BUDGET],
        services={k: asdict(v) for k, v in SERVICES.items()},
        e5i_archive=ARCHIVE,
        sources=sources,
        python=platform.python_version(),
        versions={
            k: version(k)
            for k in ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")
        },
    )


def worker(folder, i, identity):
    name = f"e5j-{i:02d}.json"
    path = folder / "blocks" / name
    try:
        if path.exists():
            saved = json.loads(path.read_text())
            if (
                saved["identity"] != identity
                or saved["result"]["block"] != i
                or digest(saved["result"]) != saved["checksum"]
            ):
                raise ValueError("Incompatible block")
        else:
            result = block(i)
            atomic(
                path,
                dict(
                    identity=identity,
                    checksum=digest(result),
                    result=result,
                    finished=stamp(),
                ),
            )
        return name, sha(path)
    except Exception:
        atomic(
            folder / "errors" / (name + "-" + stamp().replace(":", "-") + ".json"),
            dict(block=i, traceback=traceback.format_exc()),
        )
        raise


def run(folder, jobs, resume, archive):
    if (folder / "completed.json").exists():
        raise FileExistsError("Study completed. Use a new output directory.")
    params = inputs()
    identity = digest(params)
    manifest = folder / "launch.json"
    predecessor = archive / "completed.json"
    previous = json.loads(predecessor.read_text())
    prev_launch = json.loads((archive / "launch.json").read_text())
    if previous["launch_sha"] != sha(archive / "launch.json"):
        raise ValueError("Changed predecessor launch")
    audit = json.loads((SUB / "docs/e5i/audit.json").read_text())
    if previous != audit["completed"] or prev_launch != audit["launch"]:
        raise ValueError("Expected archived E5i development")
    if len(previous["records"]) != BLOCKS or any(
        sha(archive / "blocks" / name) != h for name, h in previous["records"].items()
    ):
        raise ValueError("Damaged predecessor")
    linkage = dict(phase="dev", predecessor_sha=sha(predecessor), identity=identity)
    if resume:
        saved = json.loads(manifest.read_text())
        if any(saved[k] != v for k, v in linkage.items()):
            raise ValueError("Cannot resume under different inputs")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        atomic(
            manifest,
            dict(**linkage, inputs=params, commit=head, start=stamp(), jobs=jobs),
        )
    records = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        tasks = [pool.submit(worker, folder, i, identity) for i in range(BLOCKS)]
        for task in as_completed(tasks):
            key, h = task.result()
            records[key] = h
            print(stamp(), len(records), key, flush=True)
    if len(records) != BLOCKS or inputs() != params:
        raise ArithmeticError("Incomplete run or changed inputs")
    atomic(
        folder / "completed.json",
        dict(
            identity=identity,
            records=records,
            launch_sha=sha(manifest),
            finished=stamp(),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    run(
        args.output.resolve(),
        args.jobs,
        args.resume,
        args.archive.resolve(),
    )
