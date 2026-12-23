"""Study E4 development. Resume only matching seeds and source hashes."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
import traceback

from selection_timing.snapshots import ROOT, SUB, atomic, sha, digest
from .experiment import BLOCKS, TRAIN, TEST, SEED, ARMS, block
from .simulation import WORLDS, DELAYS, MISSING


def stamp():
    return datetime.now(timezone.utc).isoformat()


def inputs():
    sources = [SUB/"docs/STUDY_E4_DEVELOPMENT_PROTOCOL_20261212.md"]
    for directory in (SUB/"e4",SUB/"followup",SUB/"selection_timing",SUB/"agent_loop",
                      SUB/"patient_agents", ROOT/"src/treatmentrx"):
        sources.extend(sorted(directory.rglob("*.py")))
    return dict(seed=SEED, blocks=BLOCKS, train=TRAIN, assessment=TEST, arms=list(ARMS),
                worlds=list(WORLDS), delays=list(DELAYS), missing=MISSING, python=platform.python_version(),
                versions={p:version(p) for p in ("numpy","scipy","scikit-learn","threadpoolctl","joblib")},
                sources={str(f.relative_to(ROOT)):sha(f) for f in sources})


def worker(folder, world, i, identity):
    label = f"{world}-{i:02d}"
    path = folder/"blocks"/(label+".json")
    if path.exists():
        item = json.loads(path.read_text())
        if (item["identity"] != identity or item["world"] != world or item["block"] != i
                or digest(item["result"]) != item["checksum"]):
            raise ValueError("Blocked incompatible resume")
        return label,sha(path)
    try:
        result = block(world,i)
        atomic(path,dict(identity=identity,world=world,block=i,result=result,
                         checksum=digest(result),finished=stamp()))
        return label,sha(path)
    except Exception:
        atomic(folder/"errors"/(label+"-"+stamp().replace(":","-")+".json"),
               dict(world=world,block=i,traceback=traceback.format_exc()))
        raise


def launch(folder, jobs, resume):
    manifest = folder/"launch.json"
    if (folder/"completed.json").exists():
        raise FileExistsError("Use a new directory for a completed run")
    params = inputs()
    identity = digest(params)
    if resume:
        if json.loads(manifest.read_text())["identity"] != identity:
            raise ValueError("Input change during development")
    else:
        folder.mkdir(parents=True,exist_ok=False)
        commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        atomic(manifest,dict(identity=identity,inputs=params,commit=commit,start=stamp(),jobs=jobs))
    print(stamp(),"start",identity,flush=True)
    records = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        tasks = [pool.submit(worker,folder,w,i,identity) for w in ("S3","S1","S5") for i in range(BLOCKS)]
        for task in as_completed(tasks):
            label,checksum = task.result()
            records[label] = checksum
            print(stamp(),len(records),label,flush=True)
    if params != inputs() or len(records) != BLOCKS*len(WORLDS):
        raise ArithmeticError("Changed sources or incomplete blocks")
    atomic(folder/"completed.json",dict(identity=identity,records=records,finished=stamp(),
                                       launch_sha=sha(manifest)))
    print(stamp(),"complete",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--resume",action="store_true")
    args = parser.parse_args()
    launch(args.output.resolve(),args.jobs,args.resume)
