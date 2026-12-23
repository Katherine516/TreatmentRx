"""Integrity-checked, resumable E5k development experiment."""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from importlib.metadata import version
from pathlib import Path

from e5j.run import stamp
from selection_timing.snapshots import ROOT, SUB, atomic, digest, sha

from .experiment import (
    REPS,
    SCENARIOS,
    SEEDS,
    SERVICES,
    STREAM,
    fingerprint,
    future,
    original,
    prepare_block,
    redraw,
)

PROTOCOL = SUB / "docs/STUDY_E5K_DEVELOPMENT_PROTOCOL_20261213.md"
PARENT = "df7e4d05dfdb943031ad2a7830e5a8ad47eab55b"
TASKS = [
    (source, i, name)
    for i in range(20)
    for source in SEEDS
    for name in ("rolling", "base")
]


def read(path):
    return json.loads(path.read_text())


def inputs(archives):
    files = [
        PROTOCOL,
        *sorted((SUB / "e5k").glob("*.py")),
        SUB / "e5j/README.md",
        SUB / "docs/STUDY_E5J_DEVELOPMENT_RESULTS_20261213.md",
        *sorted((SUB / "e5j_analysis").glob("*.py")),
    ]
    sources = {}
    links = {}
    for source in SEEDS:
        prior = SUB / "docs" / source
        audit = read(prior / "audit.json")
        folder = archives / f"study-{source}-dev-v1"
        for part in ("completed", "launch"):
            if read(folder / (part + ".json")) != audit[part]:
                raise ValueError("Manifest mismatch")
        for file, h in audit["completed"]["records"].items():
            if sha(folder / "blocks" / file) != h:
                raise ValueError("Damaged archive " + file)
        for file, h in audit["hashes"].items():
            if sha(prior / file) != h:
                raise ValueError("Changed results " + file)
        sources.update(audit["launch"]["inputs"]["sources"])
        links[source] = sha(folder / "completed.json")
        files.extend(
            sorted(p for p in prior.iterdir() if p.suffix in (".json", ".csv", ".png"))
        )
    for file, h in sources.items():
        if sha(ROOT / file) != h:
            raise ValueError("Changed input " + file)
    sources.update({str(p.relative_to(ROOT)): sha(p) for p in files})
    return dict(
        parent=PARENT,
        archives=links,
        sources=sources,
        stream=STREAM,
        reps=REPS,
        services=list(SERVICES),
        python=platform.python_version(),
        versions={
            v: version(v)
            for v in ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")
        },
    )


def label(source, i, name):
    return f"{source}-{i:02d}-{name}"


def task(folder, archives, identity, source, i, name):
    key = label(source, i, name)
    path = folder / "blocks" / (key + ".json")
    saved = folder / "progress" / (key + ".json")
    if path.exists():
        row = read(path)
        if (
            row["identity"] != identity
            or row["key"] != key
            or len(row["draws"]) != REPS
            or digest(row["draws"]) != row["checksum"]
        ):
            raise ValueError("Incompatible saved block")
        return path.name, sha(path)
    seed, pop, params, masks = prepare_block(source, i)
    svc = SCENARIOS[name]
    windows = 10 if name == "rolling" else 1
    src = archives / f"study-{source}-dev-v1" / "blocks" / f"{source}-{i:02d}.json"
    raw = read(src)
    old = raw["result"]
    if (
        digest(old) != raw["checksum"]
        or old["training_seed"] != seed
        or old["assessment_seed"] != seed + 1
    ):
        raise ValueError("Damaged previous block")
    archived = old["scenarios"][name]
    starts, baseline, control, forecasts = original(
        pop, params, masks, svc, windows, archived
    )
    header = dict(
        identity=identity,
        key=key,
        source=source,
        block=i,
        service=name,
        seed=seed,
        states=fingerprint(baseline.states[:2]),
        requests={a: fingerprint(m) for a, (m, _) in starts.items()},
        control=control,
        forecasts=forecasts,
    )
    draws = []
    if saved.exists():
        row = read(saved)
        draws = row["draws"]
        if row["header"] != digest(header) or row["checksum"] != digest(draws):
            raise ValueError("Damaged checkpoint")
    for r in range(len(draws), REPS):
        new = redraw(pop, seed, r)
        result = future(new, params, masks, svc, windows, starts, baseline)
        draws.append(dict(rep=r, stream=fingerprint(new.movement[1:]), results=result))
        if (r + 1) % 5 == 0:
            atomic(
                saved, dict(header=digest(header), checksum=digest(draws), draws=draws)
            )
            print(stamp(), key, r + 1, flush=True)
    atomic(path, dict(**header, draws=draws, checksum=digest(draws)))
    saved.unlink(missing_ok=True)
    return path.name, sha(path)


def run(folder, archives, jobs, resume):
    file = folder / "launch.json"
    if (folder / "completed.json").exists():
        raise FileExistsError("Already complete")
    params = inputs(archives)
    identity = digest(params)
    if resume:
        if read(file)["identity"] != identity or read(file)["inputs"] != params:
            raise ValueError("Changed parameters")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        atomic(
            file,
            dict(
                start=stamp(), jobs=jobs, commit=head, identity=identity, inputs=params
            ),
        )
    records = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        work = [pool.submit(task, folder, archives, identity, *t) for t in TASKS]
        for item in as_completed(work):
            key, h = item.result()
            records[key] = h
            print(stamp(), "complete", len(records), key, flush=True)
    if len(records) != len(TASKS) or params != inputs(archives):
        raise ValueError("Incomplete or changed study")
    atomic(
        folder / "completed.json",
        dict(
            identity=identity, launch_sha=sha(file), records=records, finished=stamp()
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    run(a.output.resolve(), a.archives.resolve(), a.jobs, a.resume)
