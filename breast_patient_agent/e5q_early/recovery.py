"""First divergences and visit flows per 10,000 group starters."""

import numpy as np
import pandas as pd
from e5l.run import tasks
from e5q.analysis import (
    load,
    unpack,
    strata,
    summarize,
    flows,
    mechanisms,
    POLICIES,
    VECTORS,
    DEST,
    require,
)


def subset(x, mask):
    return {k: v[..., mask] for k, v in x.items() if isinstance(v, np.ndarray)}


def group_rows(a, b, slow):
    for group, mask in (("slow", slow), ("fast", ~slow)):
        n = int(mask.sum())
        require(n > 0, "Missing group")
        pair = subset(a, mask), subset(b, mask)
        for f, m in zip(flows(*pair), mechanisms(*pair)):
            require((f["month"], f["role"]) == (m["month"], m["role"]), "Alignment")
            require(
                f["complete"] + f["during_wait"] + f["failed"] == f["count"]
                and f["order_change"] <= f["complete"],
                "Service totals",
            )
            require(m["starters"] <= f["count"], "First change")
            yield dict(
                group=group,
                n=n,
                month=f["month"],
                role=f["role"],
                **{"visit_" + k: v for k, v in f.items() if k not in ("month", "role")},
                **{"first_" + k: v for k, v in m.items() if k not in ("month", "role")},
            )


def run():
    rows = []
    for task in tasks(False):
        src, i, svc = task
        for rep in range(3):
            raw = [load(task, rep, v) for v in VECTORS]
            require(np.array_equal(raw[0]["trait"], raw[1]["trait"]), "Pairing")
            slow = strata(raw[0]["trait"])["slow"]
            for p in POLICIES:
                a, b = [unpack(x, p, v) for x, v in zip(raw, VECTORS)]
                rows.extend(
                    dict(source=src, block=i, service=svc, rep=rep, policy=p, **r)
                    for r in group_rows(a, b, slow)
                )
    df = pd.DataFrame(rows)
    cols = [k for k in df if k.startswith(("visit_", "first_"))]
    keys = ["service", "policy", "month", "role"]
    ix = keys + ["source", "block", "rep"]
    total = df.groupby(ix)[["n", *cols]].sum()
    require((total.n == 10000).all(), "Denominators")
    check = summarize(total.reset_index(), keys, cols)
    for prefix, table in (("visit_", "flows"), ("first_", "mechanisms")):
        old = pd.read_csv(DEST / (table + ".csv"))
        old.metric = prefix + old.metric
        joined = old.merge(check, on=keys + ["subset", "metric"], validate="one_to_one")
        require(len(joined) == len(old), "Visit table")
        for k in ("estimate", "lower", "upper"):
            np.testing.assert_allclose(
                joined[k + "_x"], joined[k + "_y"], atol=1e-8, rtol=1e-10
            )
    x = (
        df.set_index(ix + ["group"])[cols].div(df.set_index(ix + ["group"]).n, axis=0)
        * 10000
    )
    gap = x.xs("slow", level="group") - x.xs("fast", level="group")
    full = pd.concat([x.reset_index(), gap.reset_index().assign(group="gap")])
    result = summarize(full, keys + ["group"], cols)
    vals = result[
        result.metric.isin(["first_delta_12", "first_delta_18", "first_delta_24"])
    ].copy()
    vals["metric"] = vals.metric.replace(
        {
            "first_delta_12": "advanced_12",
            "first_delta_18": "advanced_18",
            "first_delta_24": "advanced",
        }
    )
    ids = ["service", "policy", "group", "subset", "metric"]
    ref = pd.read_csv(DEST / "effects.csv")
    ref = ref[
        (ref.contrast == "capacity")
        | ((ref.group == "slow_minus_fast") & (ref.contrast == "interaction"))
    ].copy()
    ref["group"] = ref.group.replace({"slow_minus_fast": "gap"})
    sums = vals.groupby(ids).estimate.sum().reset_index()
    test = sums.merge(ref, on=ids, validate="one_to_one")
    require(len(test) == len(sums) == 162, "Group coverage")
    np.testing.assert_allclose(
        test.estimate_x, test.estimate_y * 10000, atol=1e-9, rtol=0
    )
    return result


if __name__ == "__main__":
    from pathlib import Path
    import sys

    run().to_csv(Path(sys.argv[1]), index=False, float_format="%.12g")
