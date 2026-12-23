"""Locked, restartable E5o replay. No fresh cohort generation."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import platform
import scipy
import numpy as np
from e5j.run import stamp
from e5k.run import label, read
from e5l.experiment import prepare_case
from e5l.run import tasks
from e5n.run import inputs as previous, LOCK
from selection_timing.snapshots import SUB, ROOT, atomic, digest, sha
from .policy import corrected, FIT_SEED
from .experiment import replay, fingerprint

N = "study-e5n-replay-v1"
L = "study-e5l-replay-v1"


def inputs(archives):
    decision = read(LOCK / "decision.json")
    if decision["selected"] is not None or decision["inputs"] != previous(
        archives, False
    ):
        raise ValueError("E5n study lock")
    for f, h in decision["hashes"].items():
        if sha(LOCK / f) != h:
            raise ValueError(f)
    if sha(archives / N / "completed.json") != decision["archive"]:
        raise ValueError("E5n archive")
    paths = [
        SUB / "docs/STUDY_E5O_DEVELOPMENT_PROTOCOL_20261214.md",
        LOCK / "decision.json",
        *sorted((SUB / "e5o").glob("*.py")),
    ]
    return dict(
        parent="d8e10a0de382d4137f48bc419ade57a04736bc7b",
        sources={str(p.relative_to(ROOT)): sha(p) for p in paths},
        archives={k: sha(archives / k / "completed.json") for k in (L, N)},
        python=platform.python_version(),
        scipy=scipy.__version__,
        numpy=np.__version__,
        seed=FIT_SEED,
        fit=fingerprint(corrected()[1]),
        draws=3,
    )


def worker(archives, out, identity, s, i, svc):
    name = label(s, i, svc) + ".json"
    data = []
    for key in (N, L):
        path = archives / key / "blocks" / name
        if sha(path) != read(archives / key / "completed.json")["records"][name]:
            raise ValueError(name)
        data.append(read(path))
    dest = out / "blocks" / name
    case = prepare_case(s, i)
    header = dict(identity=identity, source=s, block=i, service=svc, seed=case[0])
    if any(z["seed"] != case[0] for z in data):
        raise ValueError("Wrong seed")
    draws = []
    if dest.exists():
        row = read(dest)
        draws = row["draws"]
        if row != dict(**header, draws=draws, checksum=digest(draws)) or len(draws) > 3:
            raise ValueError("Checkpoint")
    cache = {}
    for r in range(len(draws), 3):
        draw = replay(case, svc, r, cache, *(z["draws"][r] for z in data))
        draws.append(draw)
        atomic(dest, dict(**header, draws=draws, checksum=digest(draws)))
        print(stamp(), name, r + 1, flush=True)
    return name, sha(dest)


def run(archives, out, jobs, resume):
    params = inputs(archives)
    identity = digest(params)
    path = out / "launch.json"
    if resume:
        if read(path)["inputs"] != params or read(path)["identity"] != identity:
            raise ValueError("Inputs changed")
    else:
        out.mkdir(parents=True, exist_ok=False)
        atomic(path, dict(inputs=params, identity=identity, started=stamp()))
    if (out / "completed.json").exists():
        raise FileExistsError("Already complete")
    hashes = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [
            pool.submit(worker, archives, out, identity, *a) for a in tasks(False)
        ]
        failures = []
        for f in as_completed(futures):
            try:
                name, h = f.result()
                hashes[name] = h
            except Exception as e:
                import traceback

                traceback.print_exc()
                failures.append(str(e))
        if failures:
            raise ValueError(failures)
    if inputs(archives) != params or len(hashes) != 80:
        raise ValueError("Integrity")
    atomic(
        out / "completed.json",
        dict(finished=stamp(), launch=sha(path), identity=identity, records=hashes),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=13)
    p.add_argument("--resume", action="store_true")
    run(**vars(p.parse_args()))
