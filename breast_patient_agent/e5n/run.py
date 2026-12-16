"""Resumable, source-locked replay and conditional E5n experiment."""

import argparse
import csv
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from e5j.run import stamp
from e5k.run import read, label
from e5k.experiment import REPS
from e5l.experiment import prepare_case
from e5l.run import tasks
from e5m.experiment import PROBES, NEW as OLD, fresh_case
from e5m.feasibility import LOCK as PRIOR, locked
from selection_timing.snapshots import ROOT, SUB, atomic, sha, digest
from .experiment import NEW, probe, fresh

LOCK = SUB / "docs/e5n_replay"
PARENT = "054cd5af7721b7a63e91130b4e52d83054ee1bc1"


def inputs(archives, development):
    base = locked(archives)
    files = [
        SUB / "docs/STUDY_E5N_DEVELOPMENT_PROTOCOL_20261213.md",
        SUB / "docs/STUDY_E5M_DEVELOPMENT_RESULTS_20261213.md",
        *sorted((SUB / "e5n").glob("*.py")),
        *sorted((SUB / "e5m_analysis").glob("*.py")),
    ]
    rule = None
    if development:
        decision = read(LOCK / "decision.json")
        rule = decision["selected"]
        if rule not in ("NB", "NA") or decision["archive"] != sha(
            archives / "study-e5n-replay-v1/completed.json"
        ):
            raise ValueError("No qualifying replay")
        if decision["inputs"] != inputs(archives, False):
            raise ValueError("Changed policy")
        for f, h in decision["hashes"].items():
            if sha(LOCK / f) != h:
                raise ValueError(f)
        files.extend([LOCK / "decision.json", *[LOCK / f for f in decision["hashes"]]])
    return dict(
        parent=PARENT,
        previous=base,
        sources={str(p.relative_to(ROOT)): sha(p) for p in files},
        selected=rule,
        draws=REPS if development else PROBES,
    )


def task(folder, archives, identity, rule, s, i, svc):
    key = label(s, i, svc)
    p = folder / "blocks" / (key + ".json")
    total = REPS if rule else PROBES
    raw = archives / "study-e5l-replay-v1"
    if rule:
        if (NEW - OLD) % 1000:
            raise ValueError("Seed stride")
        case = fresh_case(i + (NEW - OLD) // 1000)
    else:
        if (
            sha(raw / "blocks" / p.name)
            != read(raw / "completed.json")["records"][p.name]
        ):
            raise ValueError(key)
        archive = read(raw / "blocks" / p.name)
        case = prepare_case(s, i)
        with (PRIOR / "windows.csv").open() as f:
            legacy = {
                (int(r["rep"]), int(r["month"]), int(r["window"]), r["rule"]): r
                for r in csv.DictReader(f)
                if (r["source"], int(r["block"]), r["service"]) == (s, i, svc)
            }
    header = dict(
        key=key,
        identity=identity,
        selected=rule,
        source=s,
        block=i,
        service=svc,
        seed=case[0],
        slow=int(case[-1]["slow_recovery=1"].sum()),
    )
    draws = []
    if p.exists():
        row = read(p)
        draws = row["draws"]
        if (
            row != {**header, "draws": draws, "checksum": digest(draws)}
            or len(draws) > total
        ):
            raise ValueError("Bad checkpoint")
    starts = {}
    for r in range(len(draws), total):
        d = (
            fresh(case, svc, r, starts, rule)
            if rule
            else probe(case, svc, r, starts, archive, legacy)
        )
        draws.append(dict(d, rep=r))
        atomic(p, dict(**header, draws=draws, checksum=digest(draws)))
        print(stamp(), key, r + 1, flush=True)
    return p.name, sha(p)


def run(archives, folder, jobs, development, resume):
    params = inputs(archives, development)
    identity = digest(params)
    file = folder / "launch.json"
    if (folder / "completed.json").exists():
        raise FileExistsError("Complete")
    if resume:
        if read(file)["inputs"] != params or read(file)["identity"] != identity:
            raise ValueError("Changed inputs")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        atomic(
            file,
            dict(
                start=stamp(),
                jobs=jobs,
                identity=identity,
                inputs=params,
                commit=commit,
            ),
        )
    todo = tasks(development)
    records = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        work = [
            pool.submit(task, folder, archives, identity, params["selected"], *t)
            for t in todo
        ]
        for fut in as_completed(work):
            key, h = fut.result()
            records[key] = h
            print(stamp(), "complete", len(records), key, flush=True)
    if len(records) != len(todo) or inputs(archives, development) != params:
        raise ValueError("Incomplete or changed")
    atomic(
        folder / "completed.json",
        dict(
            finished=stamp(), launch_sha=sha(file), records=records, identity=identity
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=13)
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    run(a.archives.resolve(), a.out.resolve(), a.jobs, a.fresh, a.resume)
