"""Independent evaluator cache keyed to raw cohort and evaluator hashes."""

import time
from pathlib import Path
import argparse
from concurrent.futures import ProcessPoolExecutor
from selection_timing.snapshots import sha, atomic, digest
from e5k.run import read, label
from e5l.run import tasks
from . import calibration


def get(record, cache):
    key = digest([sha(Path(calibration.__file__)), sha(record)])
    dest = cache / record.name
    if dest.exists():
        x = read(dest)
        if x["key"] != key or digest(x["values"]) != x["checksum"]:
            raise ValueError("Different calibration inputs or damaged file")
        return x["values"]
    data = read(record)
    if len(data["draws"]) != 3 or digest(data["draws"]) != data["checksum"]:
        raise ValueError("Incomplete cohort")
    values = calibration.analyze_block(data)
    atomic(dest, dict(key=key, checksum=digest(values), values=values))
    return values


def run(raw, cache, jobs, watch):
    todo = {raw / "blocks" / (label(*x) + ".json") for x in tasks(False)}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        while todo:
            ready = [
                p for p in sorted(todo) if p.exists() and len(read(p)["draws"]) == 3
            ]
            if not ready:
                if not watch or (raw / "completed.json").exists():
                    raise ValueError("Missing records")
                time.sleep(15)
                continue
            jobs = [pool.submit(get, p, cache) for p in ready]
            for p, j in zip(ready, jobs):
                j.result()
                todo.remove(p)
                print(p.name, len(todo), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--watch", action="store_true")
    run(**vars(p.parse_args()))
