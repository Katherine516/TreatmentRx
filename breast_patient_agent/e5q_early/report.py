"""Cohort-paired month-6 fit checks with independent reconstruction of E5p anchors."""

from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from e5q.analysis import summarize, SUBSETS
from . import recovery
from .run import (
    OUT,
    PREVIOUS,
    SEEDS,
    FIT_SEED,
    VECTORS,
    sha,
    require,
    atomic,
    label,
    read,
    digest,
    tasks,
    integrity,
    QUOTAS,
)

METRICS = ["advanced", "function", "changed", "complete", "different"]
IDS = ["service", "vector", "source", "block", "rep", "seed"]


def collect():
    spec = integrity()
    identity = digest(spec)
    end = read(OUT / "complete.json")
    require(
        end["identity"] == identity
        and read(OUT / "launch.json") == spec
        and len(end["records"]) == 160,
        "Lock",
    )
    windows = []
    outcomes = []
    for task in tasks(False):
        for vector in VECTORS:
            file = OUT / (label(*task) + "-" + vector + ".json")
            require(sha(file) == end["records"][file.name], "Input")
            r = read(file)
            z = r["data"]
            require(
                r["identity"] == identity
                and r["hash"] == digest(z)
                and z["task"] == [*task, vector],
                "Checkpoint",
            )
            tags = dict(source=task[0], block=task[1], service=task[2], vector=vector)
            nwin = 1 if task[2] == "base" else 10
            require(
                [(q["window"], q["seed"]) for q in z["windows"]]
                == [(w, s) for w in range(nwin) for s in SEEDS],
                "Coverage",
            )
            for w in z["windows"]:
                extra = {
                    f"{k}_{s}": x
                    for k in ("gains", "h")
                    for s, x in zip(SEEDS, w.pop(k))
                }
                windows.append(dict(**tags, **w, **extra))
            require(
                [(q["rep"], q["seed"], q["group"]) for q in z["rows"]]
                == [
                    (j, s, g)
                    for j in range(3)
                    for s in (0, *SEEDS)
                    for g in ("slow", "fast")
                ],
                "Outcome keys",
            )
            outcomes.extend(dict(**tags, **x) for x in z["rows"])
    return pd.DataFrame(windows), pd.DataFrame(outcomes)


def activity(windows):
    rows = []
    for sub, idx in SUBSETS.items():
        d = windows[windows.block.isin(idx)]
        for (service, vector, seed), w in d.groupby(["service", "vector", "seed"]):
            n = len(idx) * 2
            quota = int(w.quota.sum())
            require(quota == n * QUOTAS[vector][0], "Budget")
            for score in SEEDS:
                val = w[f"gains_{score}"]
                h = w[f"h_{score}"].sum()
                gain = val.sum()
                active = w[val > 1e-10][["source", "block"]].drop_duplicates().shape[0]
                share = gain / h if h > 0 else np.nan
                rate = w.moved.sum() / quota
                rows.append(
                    dict(
                        subset=sub,
                        service=service,
                        vector=vector,
                        seed=seed,
                        score=score,
                        cohorts=n,
                        windows=len(w),
                        positive_windows=int((val > 1e-10).sum()),
                        active=active,
                        quota=quota,
                        moved=int(w.moved.sum()),
                        rate=rate,
                        retained=w.retained.sum() / quota,
                        shared=int(w.shared.sum()),
                        gain=gain,
                        h=h,
                        share=share,
                        passes=bool(
                            h > 0 and active * 2 >= n and rate >= 0.01 and share >= 0.1
                        ),
                        upper_share=w.upper.sum() / h
                        if seed == score and h > 0
                        else None,
                        loose=int(w.loose.sum()),
                    )
                )
    return pd.DataFrame(rows)


def effects(rows):
    total = rows.groupby(IDS)[["n", *METRICS]].sum().reset_index().assign(group="all")
    require((total.n == 10000).all() and (rows.n > 0).all(), "Group coverage")
    data = pd.concat([rows, total]).set_index(IDS + ["group"], verify_integrity=True)
    require(
        data.groupby(["source", "block", "group"]).n.nunique().eq(1).all(),
        "Group drift",
    )
    rate = data[METRICS].div(data.n, axis=0)
    gap = rate.xs("slow", level="group") - rate.xs("fast", level="group")
    x = pd.concat(
        [rate.reset_index(), gap.reset_index().assign(group="gap")]
    ).set_index(IDS + ["group"])[METRICS]
    pieces = []
    for s in SEEDS:
        for ref, name in ((0, "same_D"), (FIT_SEED, "same_CW")):
            if s == ref:
                continue
            delta = x.xs(s, level="seed") - x.xs(ref, level="seed")
            # Different counts actual order disagreements with original CW, not a signed change.
            delta["different"] = x.xs(s, level="seed")["different"]
            pieces.append(delta.reset_index().assign(contrast=name, seed=s))
    delta = x.xs("12to6", level="vector") - x.xs("equal", level="vector")
    pieces.append(delta.reset_index().assign(vector="12to6", contrast="capacity"))
    out = summarize(
        pd.concat(pieces), ["service", "vector", "seed", "contrast", "group"], METRICS
    )
    return out[~((out.metric == "different") & (out.contrast != "same_CW"))]


def check(act, eff):
    old = pd.read_csv(PREVIOUS / "activity.csv")
    old = old[
        (old.month == 6)
        & (old.policy == "CW")
        & old.vector.isin(VECTORS)
        & old.score.isin(["corrected", "rep1", "rep2"])
    ].copy()
    old["score"] = old.score.map(dict(zip(("corrected", "rep1", "rep2"), SEEDS)))
    z = act[act.seed == FIT_SEED].merge(
        old, on=["subset", "vector", "service", "score"], validate="one_to_one"
    )
    require(len(z) == 36, "Activity coverage")
    for key in ("active", "rate", "share", "gain", "h", "passes"):
        np.testing.assert_allclose(
            z[key + "_x"], z[key + "_y"], atol=1e-9, rtol=0, equal_nan=True
        )
    prev = pd.read_csv(PREVIOUS / "effects.csv")
    q = eff[(eff.metric == "advanced") & eff.seed.isin([0, FIT_SEED])].copy()
    q["policy"] = q.seed.map({0: "DDD", FIT_SEED: "CW"})
    q["group"] = q.group.replace({"fast": "other"})
    q["contrast"] = q.contrast.replace({"same_D": "matched_DDD"})
    test = q.merge(
        prev[prev.metric == "advanced_12"],
        on=["subset", "service", "vector", "policy", "group", "contrast"],
        validate="one_to_one",
    )
    require(len(test) == len(q) == 96, "Endpoint coverage")
    for key in ("estimate", "lower", "upper"):
        np.testing.assert_allclose(
            test[key + "_x"], test[key + "_y"], atol=1e-11, rtol=0
        )
    return dict(activity=len(z), progression=len(test))


def main(dest):
    w, y = collect()
    a, e = activity(w), effects(y)
    checked = check(a, e)
    groups = recovery.run()
    tables = dict(windows=w, counts=y, activity=a, effects=e, recovery=groups)
    dest.mkdir(exist_ok=False, parents=True)
    hashes = {}
    for name, df in tables.items():
        p = dest / (name + ".csv")
        df.to_csv(p, index=False, float_format="%.12g")
        hashes[p.name] = sha(p)
    atomic(
        dest / "audit.json",
        dict(
            launch=read(OUT / "launch.json"),
            completed=sha(OUT / "complete.json"),
            report=sha(Path(__file__)),
            recovery=sha(Path(recovery.__file__)),
            checked=checked,
            hashes=hashes,
        ),
    )
    print(checked, {k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dest", type=Path)
    main(parser.parse_args().dest)
