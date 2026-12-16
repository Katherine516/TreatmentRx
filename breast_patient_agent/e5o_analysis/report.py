"""Paired factorial estimates, calibration and activity. Each cohort gets one vote."""

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
from e5k.experiment import COUNTS, SEEDS
from e5k.run import read, label
from e5l.run import tasks
from e5l_analysis.effects import estimate
from e5m.feasibility import write
from e5o.policy import ARMS
from e5o.run import inputs
from selection_timing.snapshots import digest, sha, atomic
from .cache import get
from .calibration import PARTS

SUBSETS = ("pilot", "remaining", "all")
MONTHS = (6, 12, 18)
BASES = ("DDD", "HHH")
WEIGHTS = {
    "CR-OR": (-1, 0, 1, 0),
    "CW-OW": (0, -1, 0, 1),
    "OW-OR": (-1, 1, 0, 0),
    "CW-CR": (0, 0, -1, 1),
    "correction": (-0.5, -0.5, 0.5, 0.5),
    "search": (-0.5, 0.5, -0.5, 0.5),
    "interaction": (1, -1, -1, 1),
    "CW-OR": (-1, 0, 0, 1),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def contrasts(vals):
    out = {
        k: sum(w * vals[a] for a, w in zip(ARMS, weights))
        for k, weights in WEIGHTS.items()
    }
    for ref in BASES:
        for arm in ARMS:
            out[arm + "-" + ref] = vals[arm] - vals[ref]
    out["HHH-DDD"] = vals["HHH"] - vals["DDD"]
    return out


def check_windows(rows, nwin, months, common):
    idx = {(z["month"], z["window"], z["arm"]): z for z in rows}
    require(
        len(idx) == len(rows)
        and set(idx) == {(t, i, a) for t in months for i in range(nwin) for a in ARMS},
        "Window coverage",
    )
    for (t, i, a), z in idx.items():
        k, r = divmod(COUNTS[t // 6 - 1], nwin)
        require(
            z["quota"] == k + (i < r)
            and 0 <= z["moved"] <= z["quota"]
            and z["margin_moves"] == z["negative_bands"] == 0,
            "Access",
        )
        require(
            min(z[f"band{j}"] for j in range(4)) >= -1e-10
            and abs(sum(z[f"band{j}"] for j in range(4)) - z["reduction"]) < 1e-8,
            "Bands",
        )
        require(
            min(z[key] for key in ("net", "function", "reduction", "prevention"))
            >= -2e-9
            and z["restricted"] - 1e-9 <= z["net"] <= z["upper"] + 1e-7,
            "Bounds",
        )
        if common or a[1] == "R":
            require(
                abs(idx[t, i, a[0] + "R"]["net"] - z["restricted"]) < 1e-9, "Incumbent"
            )
        if a[0] == "O":
            require(abs(z["net"] - z["original"]) < 1e-9, "Score")
        if a[1] == "R":
            require(z["wide"] == "off", "Unexpected escape")


def collect(archives, raw, cache):
    start = read(raw / "launch.json")
    end = read(raw / "completed.json")
    require(
        start["inputs"] == inputs(archives)
        and digest(start["inputs"]) == start["identity"] == end["identity"]
        and sha(raw / "launch.json") == end["launch"],
        "Input lock",
    )
    expected = {label(*x) + ".json" for x in tasks(False)}
    require(
        expected
        == set(end["records"])
        == {f.name for f in (raw / "blocks").glob("*.json")},
        "Replay files",
    )
    tab = defaultdict(list)
    streams = {}
    for s, i, v in tasks(False):
        f = raw / "blocks" / (label(s, i, v) + ".json")
        row = read(f)
        require(
            sha(f) == end["records"][f.name]
            and row["identity"] == start["identity"]
            and row["checksum"] == digest(row["draws"])
            and (s, i, v, SEEDS[s] + 1000 * i)
            == (row["source"], row["block"], row["service"], row["seed"])
            and len(row["draws"]) == 3,
            "Cohort",
        )
        diagnostics = get(f, cache)
        require(len(diagnostics) == 3, "Diagnostics")
        for rep, (z, diagnostic) in enumerate(zip(row["draws"], diagnostics)):
            require(
                z["rep"] == rep == diagnostic["rep"]
                and z["stream"] == streams.setdefault((s, i, rep), z["stream"]),
                "Pairing",
            )
            nwin = 1 if v == "base" else 10
            check_windows(z["local"], nwin, MONTHS[1:] if rep else MONTHS, True)
            check_windows(z["own"], nwin, MONTHS[1:], False)
            tag = dict(source=s, block=i, service=v, rep=rep)
            for kind in ("local", "own"):
                for w in z[kind]:
                    tab["windows"].append(
                        dict(
                            **tag,
                            queue=kind,
                            h=w.get("h", ""),
                            **{k: v for k, v in w.items() if k != "h"},
                        )
                    )
            for a in (*BASES, *ARMS):
                tab["results"].append(dict(**tag, arm=a, **z["results"][a]))
            for name, records in (
                ("visits", z["comparisons"]),
                ("components", diagnostic["details"]),
                ("pools", diagnostic["rows"]),
            ):
                tab[name].extend(dict(**tag, **x) for x in records)
    require(len(set(streams.values())) == len(streams) == 120, "Stream coverage")
    return tab


def matrix(rows, key):
    groups = defaultdict(dict)
    for r in rows:
        g = groups[r["source"], r["block"]]
        require(r["rep"] not in g, "Duplicate future")
        g[r["rep"]] = r[key]
    return np.array([[g[i] for i in range(3)] for _, g in sorted(groups.items())])


def reliability(yp, yt):
    x, y = yp.mean(1), yt.mean(1)
    return dict(
        predicted=float(x.mean()),
        realized=float(y.mean()),
        rmse=float(np.mean((x - y) ** 2) ** 0.5),
        zero_rmse=float(np.mean(y * y) ** 0.5),
        **estimate(yt - yp),
    )


def group(rows, *keys):
    out = defaultdict(list)
    for r in rows:
        out[tuple(r[k] for k in keys)].append(r)
    return out


def tables(tab):
    out = defaultdict(list)
    for subset in SUBSETS:
        for service in ("base", "rolling"):
            tags = dict(subset=subset, service=service)

            def subset_rows(name):
                return [
                    r
                    for r in tab[name]
                    if r["service"] == service
                    and (subset == "all" or (r["block"] < 2) == (subset == "pilot"))
                ]

            n = {"all": 40, "remaining": 36, "pilot": 4}[subset]
            rows = subset_rows("results")
            by = group(rows, "arm")
            for metric in list(rows[0])[5:]:
                values = {a: matrix(by[a,], metric) for a in (*ARMS, *BASES)}
                require(all(y.shape == (n, 3) for y in values.values()), "Path pairs")
                for contrast, y in contrasts(values).items():
                    out["effects"].append(
                        dict(**tags, metric=metric, contrast=contrast, **estimate(y))
                    )
            for (m, a), z in group(subset_rows("visits"), "month", "arm").items():
                yp = matrix(z, "predicted")
                yt = matrix(z, "realized")
                out["reliability"].append(
                    dict(
                        **tags,
                        month=m,
                        arm=a,
                        changed=float(matrix(z, "different").mean()),
                        replaced=float(
                            COUNTS[m // 6 - 1] - matrix(z, "overlap").mean()
                        ),
                        **reliability(yp, yt),
                    )
                )
            for (m, a), z in group(
                [x for x in subset_rows("windows") if x["queue"] == "local"],
                "month",
                "arm",
            ).items():

                def total(k):
                    return sum(x[k] for x in z)

                share = total("net") / total("h")
                common = total("original") / total("h")
                rate = total("moved") / total("quota")
                active = len({(x["source"], x["block"]) for x in z if x["net"] > 1e-10})
                out["activity"].append(
                    dict(
                        **tags,
                        month=m,
                        arm=a,
                        n=n,
                        windows=len(z),
                        active=active,
                        rate=rate,
                        share=share,
                        common=common,
                        bound=total("upper") / total("h"),
                        passes=bool(2 * active >= n and share >= 0.1 and rate >= 0.01),
                    )
                )
            for (a, model), z in group(
                subset_rows("components"), "assignment", "model"
            ).items():

                def col(k):
                    return matrix(z, k)

                details = dict(**tags, assignment=a, model=model)
                out["fixed"].append(
                    dict(
                        **details,
                        **reliability(col("pred"), col("actual")),
                        oracle=float(col("exact").mean()),
                        oracle_rmse=float(
                            np.mean((col("pred") - col("exact")).mean(1) ** 2) ** 0.5
                        ),
                    )
                )
                for name, v in (
                    ("state", col("truth") - col("pred")),
                    ("transition", col("exact") - col("truth")),
                    ("random", col("actual") - col("exact")),
                    *[(p, col("actual_" + p) - col("pred_" + p)) for p in PARTS],
                ):
                    out["decomposition"].append(
                        dict(**details, component=name, **estimate(v))
                    )
            for (pool, g, model), z in group(
                subset_rows("pools"), "pool", "group", "model"
            ).items():

                def avg(k):
                    return float(np.mean([r[k] for r in z]))

                rank = [r["rank"] for r in z if r["rank"] is not None]
                out["strata"].append(
                    dict(
                        **tags,
                        pool=pool,
                        group=g,
                        model=model,
                        draws=len(z),
                        count=sum(r["n"] for r in z),
                        predicted=avg("mean_pred"),
                        observed=avg("mean_actual"),
                        exact=avg("mean_exact"),
                        error=avg("mean_actual") - avg("mean_pred"),
                        rmse=avg("mse") ** 0.5,
                        zero=avg("zero") ** 0.5,
                        oracle_rmse=avg("oracle_mse") ** 0.5,
                        rank_draws=len(rank),
                        rank=float(np.mean(rank)) if rank else "",
                    )
                )
    for (q, a, svc, m), z in group(
        tab["windows"], "queue", "arm", "service", "month"
    ).items():

        def total(k):
            return sum(x[k] for x in z)

        out["solver"].append(
            dict(
                queue=q,
                arm=a,
                service=svc,
                month=m,
                windows=len(z),
                restricted=total("restricted"),
                net=total("net"),
                upper=total("upper"),
                improved=sum(x["wide"].startswith("improved") for x in z),
                no_witness=sum(x["wide"].startswith("no_witness") for x in z),
                wide_rejected=sum(x["wide"] == "rejected" for x in z),
                restricted_rejected=total("rejected"),
                loose=total("loose"),
                lp_retry=total("lp_retry"),
                seconds=total("seconds"),
                extra_seconds=total("wide_seconds"),
            )
        )
    return out


def gate(tab):
    decision = {}
    for a in ARMS:
        activity = [
            r for r in tab["activity"] if r["subset"] != "pilot" and r["arm"] == a
        ]
        value = [
            r
            for r in tab["effects"]
            if r["subset"] == "remaining"
            and r["metric"] == "net"
            and r["contrast"] == a + "-DDD"
        ]
        require(len(activity) == 12 and len(value) == 2, "Gate inputs")
        active = all(r["passes"] for r in activity)
        benefit = all(r["estimate"] >= 0.001 and r["lower"] > 0 for r in value)
        decision[a] = dict(
            activity=active, value=benefit, eligible_for_review=active and benefit
        )
    return decision


def run(archives, raw, cache, out):
    tab = collect(archives, raw, cache)
    summary = tables(tab)
    decision = gate(summary)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, z in {**tab, **summary}.items():
        p = out / (name + ".csv")
        write(p, z)
        hashes[p.name] = sha(p)
    atomic(
        out / "audit.json",
        dict(
            launch=read(raw / "launch.json"),
            completed=read(raw / "completed.json"),
            hashes=hashes,
            code={
                n + ".py": sha(Path(__file__).with_name(n + ".py"))
                for n in ("calibration", "cache", "report")
            },
            gate=decision,
        ),
    )
    print(decision)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archives", "raw", "cache", "out"):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
