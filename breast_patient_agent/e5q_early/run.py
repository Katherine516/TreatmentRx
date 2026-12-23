"""Reoptimize the first queue under independent scores. Stop at the next state."""

from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np
from e5.patient import simulate
from e5b.forecast import scores
from e5b.queue import allocate
from e5k.experiment import SCENARIOS, redraw
from e5k.run import label, read
from e5l.experiment import prepare_case
from e5l.run import tasks
from e5o.policy import features, schedule, FIT_SEED
from e5p.policy import SHARED, QUOTAS, fit
from e5p.run import inputs
from e5q.analysis import load, RAW, DEST, PREVIOUS, VECTORS, require, SUB
from e5q.replay import ARCHIVE
from selection_timing.snapshots import sha, atomic, digest, ROOT

SEEDS = (FIT_SEED, *SHARED)
PLAN = SUB / "docs/STUDY_E5Q_EARLY_PLAN_20261215.md"
OUT = ROOT / "artifacts/study-e5q-early-v1"


class EndVisit(Exception):
    pass


class First:
    def scores(self, arm, view, t, wait, svc):
        require(t == 1 and arm == "G", "Unexpected queue")
        self.args = view, t, wait, svc
        raise EndVisit


def first(pop, pick, svc, k):
    # Use the full simulation to observe the actual next state and service events.
    # Zero requests after month 6 avoid introducing any subsequent decisions.
    class Fixed:
        def scores(self, arm, view, t, wait, service):
            if t == 1:
                return pick.astype(float)
            return np.zeros_like(pick, dtype=float)

    queue = Fixed()
    result = simulate(pop, queue, "G", svc, (k, 0, 0), positive=True)
    require(
        np.array_equal(result.events[1]["request"], pick)
        and all(not x["request"].any() for x in result.events[2:]),
        "Isolated visit",
    )
    return result


def integrity():
    p = read(PREVIOUS / "audit.json")
    require(
        p["launch"]["inputs"] == inputs(ROOT / "artifacts")
        and p["completed"] == read(ARCHIVE / "completed.json"),
        "E5p lock",
    )
    for f, h in p["hashes"].items():
        require(sha(PREVIOUS / f) == h, f)
    q = read(DEST / "checksums.json")
    for key, path in (("tables", DEST), ("code", SUB / "e5q")):
        for f, h in q[key].items():
            require(sha(path / f) == h, f)
    require(
        read(RAW / "complete.json") == read(DEST / "audit.json")["inputs"], "E5q lock"
    )
    return dict(
        plan=sha(PLAN),
        code=sha(Path(__file__)),
        e5q=sha(DEST / "checksums.json"),
        e5p=sha(PREVIOUS / "audit.json"),
        seeds=list(SEEDS),
    )


def worker(task, identity):
    source, i, v, vector = task
    group = task[:3]
    stem = label(*group)
    file = OUT / (stem + "-" + vector + ".json")
    if file.exists():
        record = read(file)
        require(
            record["identity"] == identity and digest(record["data"]) == record["hash"],
            "Checkpoint",
        )
        return file.name, sha(file)
    svc = SCENARIOS[v]
    k = QUOTAS[vector][0]
    nwin = 10 if v == "rolling" else 1
    seed, pop, params, masks = prepare_case(source, i)
    old = load(group, 0, vector)
    d = old["DDD_request"][0]
    original = old["CW_request"][0]
    new = redraw(pop, seed, 0)
    # Capture only the history visible at the decision.
    capture = First()
    try:
        simulate(new, capture, "G", svc, QUOTAS[vector])
    except EndVisit:
        pass
    view, t, wait, service = capture.args
    args = view, t, wait, service
    data = features(params, np.zeros_like(d), *args)
    eligible, age = data[:2]
    base, _ = allocate("D", eligible, new.tie[1], k, nwin, age)
    require(
        np.array_equal(d, base) and np.array_equal(old["DCW_request"][0], base),
        "Oldest",
    )
    family = "baseline" if vector == "equal" else "earlier"
    path = ARCHIVE / "blocks" / f"{stem}-{family}.json"
    require(
        sha(path) == read(ARCHIVE / "completed.json")["records"][path.name],
        "Prior outcomes",
    )
    ref = read(path)["items"][0]
    require(ref["vector"] == vector and ref["rep"] == 0, "Prior schedule")
    prior = [r for r in ref["windows"] if r["month"] == 6]
    require(len(prior) == nwin, "Window coverage")
    choices = [original]
    objectives = [data[-1]]
    checks = [prior]
    for s in SHARED:
        alt = scores(*fit(s), *args)[0]
        same, y, rows = schedule((*data[:-1], alt), new.tie[1], 1, k, nwin, ("CW",))
        require(np.array_equal(same, base), "Comparator")
        choices.append(y["CW"])
        objectives.append(alt)
        checks.append(rows)
    windows = []
    for w, sl in enumerate(np.split(np.arange(len(d)), nwin)):
        a, b = original[sl], d[sl]
        o = prior[w]
        for j, (choice, info) in enumerate(zip(choices, checks)):
            z = info[w]
            y = choice[sl]
            require(
                z["window"] == w
                and z["month"] == 6
                and z["margin_moves"] == z["negative_bands"] == 0,
                "Protection",
            )
            require(
                y.sum() == a.sum() == b.sum() == z["quota"]
                and not (y & ~eligible[sl]).any(),
                "Quota",
            )
            gains = [float((y.astype(int) - b) @ x[sl]) for x in objectives]
            tags = ("corrected", "rep1", "rep2")
            if not j:
                np.testing.assert_allclose(
                    gains, [o["cw_" + tag] for tag in tags], atol=1e-10, rtol=0
                )
            require(
                abs(z["net"] - gains[j]) < 1e-9
                and z["upper"] >= gains[j] - 1e-7
                and (y & ~b).sum() == z["moved"],
                "Forecast",
            )
            windows.append(
                dict(
                    window=w,
                    seed=SEEDS[j],
                    quota=int(y.sum()),
                    moved=int((y & ~b).sum()),
                    retained=int((a & y).sum()),
                    shared=int((a & y & ~b).sum()),
                    upper=z["upper"],
                    loose=z["loose"],
                    gains=gains,
                    h=[o["h_" + tag] for tag in tags],
                )
            )
    rows = []
    slow = masks["slow_recovery=1"]
    for rep in range(3):
        raw = load(group, rep, vector)
        new = redraw(pop, seed, rep)
        for j, pick in enumerate([d, *choices]):
            trace = first(new, pick, svc, k)
            ev = trace.events[1]
            state = trace.states[2]
            if j < 2:
                code = ("DDD", "CW")[j] + "_"
                for key, value in (
                    ("request", pick),
                    ("complete", ev["complete"]),
                    ("order_change", ev["order_change"]),
                    ("intensified", ev["intensified"]),
                ):
                    require(
                        np.array_equal(raw[code + key][0], value), "Archived " + key
                    )
                require(np.array_equal(state, raw[code + "states"][2]), "State drift")
            for g, m in (("slow", slow), ("fast", ~slow)):
                rows.append(
                    dict(
                        rep=rep,
                        seed=([0, *SEEDS])[j],
                        group=g,
                        n=int(m.sum()),
                        advanced=int((state[m] // 4 == 2).sum()),
                        function=int((state[m] % 4).sum()),
                        complete=int(ev["complete"][m].sum()),
                        changed=int(ev["order_change"][m].sum()),
                        different=int(
                            (ev["intensified"][m] != raw["CW_intensified"][0, m]).sum()
                        ),
                    )
                )
    data = dict(task=list(task), windows=windows, rows=rows)
    atomic(file, dict(identity=identity, data=data, hash=digest(data)))
    return file.name, sha(file)


def main(jobs, resume):
    spec = integrity()
    identity = digest(spec)
    if resume:
        require(read(OUT / "launch.json") == spec, "Changed inputs")
    else:
        OUT.mkdir(exist_ok=False)
        atomic(OUT / "launch.json", spec)
    require(not (OUT / "complete.json").exists(), "Already complete")
    records = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [
            pool.submit(worker, (*task, vector), identity)
            for task in sorted(tasks(False), key=lambda x: x[2] == "base")
            for vector in VECTORS
        ]
        for future in as_completed(futures):
            name, h = future.result()
            records[name] = h
            print(len(records), name, flush=True)
    require(len(records) == 160 and integrity() == spec, "Final checks")
    atomic(OUT / "complete.json", dict(identity=identity, records=records))


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--jobs", type=int, default=14)
    p.add_argument("--resume", action="store_true")
    main(**vars(p.parse_args()))
