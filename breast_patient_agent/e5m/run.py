"""Run fresh E5m development only after the archived feasibility lock."""

import argparse
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from e5j.run import stamp
from e5k.experiment import REPS
from e5k.run import label, read
from e5l.run import tasks
from selection_timing.snapshots import ROOT, atomic, digest, sha

from .experiment import fresh_case, repeat
from .feasibility import locked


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
    case = fresh_case(i)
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
        draws.append(repeat(case, r, name, starts, selected))
        if (r + 1) % 5 == 0:
            atomic(
                saved, dict(header=digest(header), checksum=digest(draws), draws=draws)
            )
            print(stamp(), key, r + 1, flush=True)
    atomic(path, dict(**header, draws=draws, checksum=digest(draws)))
    saved.unlink(missing_ok=True)
    return path.name, sha(path)


def run(folder, archives, jobs, resume):
    worklist = tasks(True)
    file = folder / "launch.json"
    if (folder / "completed.json").exists():
        raise FileExistsError("Already complete")
    params = locked(archives)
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
    if len(records) != len(worklist) or params != locked(archives):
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
