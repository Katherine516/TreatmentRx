"""Identity-checked development runs, separate from the E5c archive."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
import traceback

from selection_timing.snapshots import ROOT, SUB, atomic, digest, sha
from .experiment import BLOCKS, TRAIN, TEST, SEED, block
from .experiment import SCENARIOS as SERVICES, BUDGET

PROTOCOL = SUB / "docs/STUDY_E5D_DEVELOPMENT_PROTOCOL_20261212.md"
ARCHIVE = "0ef66c5fe7a209015f96d324d5088b2a09cb3feb"


def stamp():
    return datetime.now(timezone.utc).isoformat()


def inputs():
    prior = SUB / "docs/e5c"
    audit = json.loads((prior / "audit.json").read_text())
    files = [ROOT / name for name in audit["launch"]["inputs"]["sources"]]
    files += [
        PROTOCOL,
        *sorted((SUB / "e5d").glob("*.py")),
        *sorted((SUB / "e5c_analysis").glob("*.py")),
        SUB / "docs/STUDY_E5C_DEVELOPMENT_RESULTS_20261212.md",
        SUB / "e5c/README.md",
        *sorted((prior / "exploratory").glob("*.*")),
        *sorted(p for p in prior.glob("*") if p.suffix in (".csv", ".json", ".png")),
    ]
    sources = {str(p.relative_to(ROOT)): sha(p) for p in files}
    for name, h in audit["launch"]["inputs"]["sources"].items():
        if sources[name] != h:
            raise ValueError("Changed E5c input: " + name)
    for name, h in audit["hashes"].items():
        if sha(prior / name) != h:
            raise ValueError("Changed E5c result: " + name)
    return dict(
        seed=SEED,
        blocks=BLOCKS,
        train=TRAIN,
        test=TEST,
        budgets=[BUDGET],
        services={k: asdict(v) for k, v in SERVICES.items()},
        e5c_archive=ARCHIVE,
        sources=sources,
        python=platform.python_version(),
        versions={
            k: version(k)
            for k in ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")
        },
    )


def worker(folder, i, identity):
    name = f"e5d-{i:02d}.json"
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


def run(folder, jobs, resume):
    if (folder / "completed.json").exists():
        raise FileExistsError("Study completed. Use a new output directory.")
    params = inputs()
    identity = digest(params)
    manifest = folder / "launch.json"
    if resume:
        if json.loads(manifest.read_text())["identity"] != identity:
            raise ValueError("Cannot resume under different inputs")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        atomic(
            manifest,
            dict(
                identity=identity, inputs=params, commit=head, start=stamp(), jobs=jobs
            ),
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
    args = parser.parse_args()
    run(args.output.resolve(), args.jobs, args.resume)
