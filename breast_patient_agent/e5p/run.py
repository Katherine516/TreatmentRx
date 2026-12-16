"""Hash-locked resumable E5p capacity replay."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import argparse
import traceback
from e5k.run import read, label
from e5j.run import stamp
from e5l.run import tasks
from e5l.experiment import prepare_case
from e5o.run import inputs as previous
from selection_timing.snapshots import ROOT, SUB, atomic, sha, digest
from .experiment import evaluate
from .policy import seeds

OLD = "study-e5o-replay-v1"
AUDIT = SUB / "docs/e5o_replay/audit.json"
FAMILIES = {
    "baseline": ("equal",),
    "later": ("6to12", "6to18"),
    "earlier": ("12to6", "18to6"),
}


def inputs(archives):
    audit = read(AUDIT)
    if audit["launch"]["inputs"] != previous(archives) or any(
        audit[k] != read(archives / OLD / (k + ".json"))
        for k in ("launch", "completed")
    ):
        raise ValueError("Prior replay")
    if any(sha(AUDIT.parent / f) != h for f, h in audit["hashes"].items()):
        raise ValueError("E5o results")
    paths = [
        SUB / "docs/STUDY_E5P_DEVELOPMENT_PROTOCOL_20261214.md",
        AUDIT,
        *sorted((SUB / "e5p").glob("*.py")),
    ]
    return dict(
        parent="4975d229fb45eeaf99f798e267089cec976b2fe9",
        sources={str(p.relative_to(ROOT)): sha(p) for p in paths},
        prior=audit["launch"]["identity"],
        draws=3,
    )


def worker(archives, out, identity, s, i, v, family):
    stem = label(s, i, v)
    source = archives / OLD / "blocks" / (stem + ".json")
    if sha(source) != read(AUDIT)["completed"]["records"][source.name]:
        raise ValueError("Prior block")
    old = read(source)
    if family != "baseline":
        a = read(out / "blocks" / (stem + "-baseline.json"))
        if (
            len(a["items"]) != 3
            or a["identity"] != identity
            or a["checksum"] != digest(a["items"])
        ):
            raise ValueError("First-stage reference")
    vectors = FAMILIES[family]
    todo = [(key, r) for key in vectors for r in range(3)]
    dest = out / "blocks" / (stem + "-" + family + ".json")
    items = []
    if dest.exists():
        a = read(dest)
        items = a["items"]
        if (
            a["checksum"] != digest(items)
            or a["identity"] != identity
            or [(z["vector"], z["rep"]) for z in items] != todo[: len(items)]
        ):
            raise ValueError("Checkpoint")
        if len(items) == len(todo):
            return dest.name, sha(dest)
    case = prepare_case(s, i)
    if old["seed"] != case[0]:
        raise ValueError("Seed mismatch")
    header = dict(
        identity=identity,
        source=s,
        block=i,
        service=v,
        seed=case[0],
        slow=int(case[-1]["slow_recovery=1"].sum()),
        refits=list(seeds(s, i)),
    )
    if items and any(a[k] != val for k, val in header.items()):
        raise ValueError("Header")
    cache = {}
    for key, r in todo[len(items) :]:
        row = evaluate(case, v, r, key, cache, header["refits"], old["draws"][r])
        if items and any(
            row["outcomes"][code]["first"] != items[0]["outcomes"][code]["first"]
            for code in row["outcomes"]
        ):
            raise ValueError("Month 6 changed")
        items.append(row)
        atomic(dest, dict(**header, items=items, checksum=digest(items)))
        print(stamp(), stem, key, r + 1, flush=True)
    return dest.name, sha(dest)


def run(archives, out, jobs, resume):
    params = inputs(archives)
    identity = digest(params)
    path = out / "launch.json"
    if resume:
        if read(path)["inputs"] != params or read(path)["identity"] != identity:
            raise ValueError("Changed protocol")
    else:
        out.mkdir(parents=True, exist_ok=False)
        atomic(path, dict(identity=identity, inputs=params, started=stamp()))
    if (out / "completed.json").exists():
        raise FileExistsError("Complete")
    hashes = {}
    for families in (("baseline",), ("later", "earlier")):
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            pending = [
                pool.submit(worker, archives, out, identity, *task, group)
                for task in sorted(tasks(False), key=lambda z: z[2] == "base")
                for group in families
            ]
            failures = []
            for f in as_completed(pending):
                try:
                    name, h = f.result()
                    hashes[name] = h
                except Exception as exc:
                    traceback.print_exc()
                    failures.append(str(exc))
            if failures:
                raise ValueError(failures[:3])
        print(stamp(), families, "complete", flush=True)
    if inputs(archives) != params or len(hashes) != 240:
        raise ValueError("Replay integrity")
    atomic(
        out / "completed.json",
        dict(finished=stamp(), identity=identity, launch=sha(path), records=hashes),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=13)
    p.add_argument("--resume", action="store_true")
    run(**vars(p.parse_args()))
