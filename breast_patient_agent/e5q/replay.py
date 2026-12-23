"""Recreate E5p paths without the unused H comparator or secondary rescoring."""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from unittest.mock import patch
import numpy as np
from e5.patient import simulate
from e5k.experiment import SCENARIOS, fingerprint, redraw
from e5k.run import label, read
from e5l.experiment import prepare_case, Substitution
from e5l.run import tasks
from e5o.policy import features, schedule
from e5p.policy import QUOTAS
from e5p.experiment import outcomes
from e5p_analysis.replay import repaired, TARGET
from selection_timing.snapshots import digest, sha, atomic, SUB, ROOT

ARCHIVE = ROOT / "artifacts/study-e5p-replay-v1"
RAW = ROOT / "artifacts/study-e5q-replay-v1"
PROTOCOL = SUB / "docs/STUDY_E5Q_PROTOCOL_20261215.md"
POLICIES = ("DDD", "DCW", "CW")
VECTORS = ("equal", "12to6")
EVENTS = (
    "request",
    "complete",
    "incorrect",
    "failed",
    "during_wait",
    "updated",
    "order_change",
    "offer",
    "accepted",
    "intensified",
    "extra",
    "eligible",
    "missing",
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


class Queue:
    def __init__(self, params, pop, code, quota, windows, cache):
        self.params, self.tie, self.code, self.quota, self.windows, self.cache = (
            params,
            pop.tie,
            code,
            quota,
            windows,
            cache,
        )
        self.prior = np.zeros(len(pop.initial), bool)
        self.oldest = Substitution("DDD", {}, *params, pop.tie, quota, windows)
        self.reports = []

    def scores(self, arm, view, t, wait, svc):
        self.reports.append(view.reports[t].copy())
        if self.code == "DDD" or (self.code == "DCW" and t == 1):
            pick = self.oldest.scores(arm, view, t, wait, svc).astype(bool)
        else:
            data = features(self.params, self.prior, view, t, wait, svc)
            k = self.quota[t - 1]
            key = (t, k, tuple(fingerprint(x) for x in (*data, self.tie[t])))
            if key not in self.cache:
                _, choices, _ = schedule(data, self.tie[t], t, k, self.windows, ("CW",))
                self.cache[key] = choices["CW"]
            pick = self.cache[key]
        self.prior |= pick
        return pick.astype(float)


def worker(task):
    s, i, v = task
    stem = label(*task)
    done = read(ARCHIVE / "completed.json")
    seed, pop, params, masks = prepare_case(s, i)
    nwin = 10 if v == "rolling" else 1
    cache = {}
    for vector, family in zip(VECTORS, ("baseline", "earlier")):
        source = ARCHIVE / "blocks" / (stem + "-" + family + ".json")
        require(sha(source) == done["records"][source.name], "Source hash")
        old = read(source)
        require(
            old["checksum"] == digest(old["items"]) and old["seed"] == seed,
            "Provenance",
        )
        quota = QUOTAS[vector]
        for rep in range(3):
            dest = RAW / (stem + "-" + vector + "-" + str(rep) + ".npz")
            meta = dest.with_suffix(".json")
            if meta.exists():
                require(read(meta)["sha"] == sha(dest), "Checkpoint")
                continue
            ref = next(
                a for a in old["items"] if a["vector"] == vector and a["rep"] == rep
            )
            new = redraw(pop, seed, rep)
            require(ref["stream"] == fingerprint(new.movement[1:]), "Movement")
            record = {
                "trait": pop.trait.astype(np.uint8),
                "persona": pop.persona.astype(np.uint8),
            }
            for code in POLICIES:
                queue = Queue(params, new, code, quota, nwin, cache)
                path = simulate(new, queue, "G", SCENARIOS[v], quota)
                check = outcomes(
                    path, SCENARIOS[v], masks["slow_recovery=1"], quota, nwin
                )
                target = ref["outcomes"][code]
                require(
                    target["first"] == fingerprint(path.events[1]["request"]), "Month 6"
                )
                require(
                    check.keys() == target["values"].keys()
                    and all(
                        abs(x - target["values"][k]) < 1e-12 for k, x in check.items()
                    ),
                    (stem, code, rep, vector, "Endpoint drift"),
                )
                record[code + "_states"] = path.states.astype(np.uint8)
                record[code + "_report"] = np.asarray(queue.reports, np.uint8)
                for key in (*EVENTS, "wait", "age"):
                    val = np.array([a[key] for a in path.events[1:]])
                    record[code + "_" + key] = (
                        np.packbits(val, axis=1)
                        if key in EVENTS
                        else val.astype(np.int16)
                    )
            work = dest.with_suffix(".tmp")
            with work.open("wb") as stream:
                np.savez_compressed(stream, **record)
            os.replace(work, dest)
            atomic(
                meta,
                dict(
                    sha=sha(dest), source=sha(source), seed=seed, rep=rep, vector=vector
                ),
            )
            print(dest.name, flush=True)
    return stem


def run_one(task):
    if task == ("e5j", 2, "rolling"):
        with patch(TARGET + ".milp", repaired):
            return worker(task)
    return worker(task)


def run(jobs):
    RAW.mkdir(exist_ok=True)
    identity = dict(
        script=sha(Path(__file__)),
        protocol=sha(PROTOCOL),
        archive=sha(ARCHIVE / "completed.json"),
    )
    lock = RAW / "inputs.json"
    if lock.exists():
        require(read(lock) == identity, "Replay changed")
    else:
        atomic(lock, identity)
    failures = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        pending = {
            pool.submit(run_one, t): t
            for t in sorted(tasks(False), key=lambda x: (x[2] == "base", x[1] < 2))
        }
        for f in as_completed(pending):
            try:
                print("verified", f.result(), flush=True)
            except Exception as e:
                print("ERROR", pending[f], repr(e), flush=True)
                failures.append(pending[f])
    require(not failures, failures)
    require(len(list(RAW.glob("*.npz"))) == 480, "Count")
    atomic(RAW / "complete.json", identity)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=13)
    run(p.parse_args().jobs)
