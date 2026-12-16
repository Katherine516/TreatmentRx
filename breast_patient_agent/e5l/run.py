"""Integrity-checked, resumable E5l development experiment."""

from __future__ import annotations

import argparse
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from e5j.run import stamp
from e5k.experiment import REPS, SEEDS, SERVICES
from e5k.run import inputs as previous_inputs
from e5k.run import label, read
from selection_timing.snapshots import ROOT, SUB, atomic, digest, sha

from .experiment import OPTIONS, prepare_case, repeat

PROTOCOL = SUB / "docs/STUDY_E5L_DEVELOPMENT_PROTOCOL_20261213.md"
PARENT = "85a1206a86eee8353ce800c4523765828f7d06e4"
SELECTION = SUB / "docs/e5l_replay/selection.json"


def tasks(fresh):
    return [
        (source, i, name)
        for i in range(20)
        for source in (("fresh",) if fresh else SEEDS)
        for name in ("rolling", "base")
    ]


def inputs(archives, fresh):
    prior = read(SUB / "docs/e5k/audit.json")
    old = archives / "study-e5k-dev-v1"
    params = previous_inputs(archives)
    if params != prior["launch"]["inputs"] or any(
        read(old / (part + ".json")) != prior[part] for part in ("launch", "completed")
    ):
        raise ValueError("Changed E5k inputs")
    if any(
        sha(old / "blocks" / file) != h
        for file, h in prior["completed"]["records"].items()
    ):
        raise ValueError("E5k block hash")
    for name, h in prior["hashes"].items():
        if sha(SUB / "docs/e5k" / name) != h:
            raise ValueError("E5k table hash")
    sources = params["sources"].copy()
    files = [
        PROTOCOL,
        *sorted((SUB / "e5l").glob("*.py")),
        SUB / "e5k/README.md",
        SUB / "docs/STUDY_E5K_DEVELOPMENT_RESULTS_20261213.md",
        *sorted((SUB / "e5k_analysis").glob("*.py")),
        *sorted((SUB / "docs/e5k").glob("*.*")),
        *sorted((SUB / "docs/e5k_exploratory").glob("*.*")),
    ]
    selected = None
    if fresh:
        choice = read(SELECTION)
        selected = choice["selected"]
        if selected not in OPTIONS or choice["replay_sha"] != sha(
            archives / "study-e5l-replay-v1/completed.json"
        ):
            raise ValueError("Invalid phase lock")
        if any(
            sha(SELECTION.parent / file) != h for file, h in choice["hashes"].items()
        ):
            raise ValueError("Changed replay analysis")
        files.extend(
            [SELECTION, *[SELECTION.parent / name for name in choice["hashes"]]]
        )
    sources.update({str(p.relative_to(ROOT)): sha(p) for p in files})
    return dict(
        parent=PARENT,
        sources=sources,
        selected=selected,
        phase="fresh" if fresh else "replay",
        archive=sha(old / "completed.json"),
        reps=REPS,
        services=list(SERVICES),
        python=params["python"],
        versions=params["versions"],
    )


def task(folder, archives, identity, selected, source, i, name):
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
    previous = (
        None if selected else read(archives / "study-e5k-dev-v1" / "blocks" / path.name)
    )
    case = prepare_case(source, i)
    seed, _, _, masks = case
    header = dict(
        identity=identity,
        key=key,
        source=source,
        block=i,
        service=name,
        seed=seed,
        slow=int(masks["slow_recovery=1"].sum()),
        selected=selected,
    )
    starts = {}
    draws = []
    if saved.exists():
        row = read(saved)
        draws = row["draws"]
        if row["header"] != digest(header) or row["checksum"] != digest(draws):
            raise ValueError("Damaged checkpoint")
    for r in range(len(draws), REPS):
        draws.append(repeat(case, r, name, starts, previous, selected))
        if (r + 1) % 5 == 0:
            atomic(
                saved, dict(header=digest(header), checksum=digest(draws), draws=draws)
            )
            print(stamp(), key, r + 1, flush=True)
    atomic(path, dict(**header, draws=draws, checksum=digest(draws)))
    saved.unlink(missing_ok=True)
    return path.name, sha(path)


def run(folder, archives, jobs, resume, fresh):
    worklist = tasks(fresh)
    file = folder / "launch.json"
    if (folder / "completed.json").exists():
        raise FileExistsError("Already complete")
    params = inputs(archives, fresh)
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
        work = [
            pool.submit(task, folder, archives, identity, params["selected"], *t)
            for t in worklist
        ]
        for item in as_completed(work):
            key, h = item.result()
            records[key] = h
            print(stamp(), "complete", len(records), key, flush=True)
    if len(records) != len(worklist) or params != inputs(archives, fresh):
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
    p.add_argument("--fresh", action="store_true")
    a = p.parse_args()
    run(a.output.resolve(), a.archives.resolve(), a.jobs, a.resume, a.fresh)
