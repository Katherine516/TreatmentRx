"""Analyze paired replays only after verifying all archives. No policy fitting."""

from __future__ import annotations

from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from scipy.stats import t
from patient_agents.world import TRAIT_CELLS
from e5k.run import label, read
from e5l.run import tasks
from e5p.policy import QUOTAS
from e5p_analysis.report import SUBSETS
from selection_timing.snapshots import atomic, sha, SUB
from .replay import ARCHIVE, EVENTS, POLICIES, PROTOCOL, RAW, VECTORS, require
from . import replay, forecast

PREVIOUS = SUB / "docs/e5p_replay"
DEST = SUB / "docs/e5q"
MONTHS = (6, 12, 18, 24)
AXES = (
    ("slow", "fast"),
    ("susceptible", "less_susceptible"),
    ("low_sensitivity", "high_sensitivity"),
)
PRIMARY = [
    "advanced_6",
    "advanced_12",
    "advanced_18",
    "advanced",
    "persistent",
    "function",
    "value",
    "net",
    "any_request",
    "months",
    "earlier",
    "later",
    "only_equal",
    "only_transfer",
    "order_diff",
    "wait_events",
    "first_6",
    "repeat_12",
    "first_12",
    "lost_12",
    "added_6",
]


def strata(trait):
    bits = np.array(
        [
            [x.recovery == "slow", x.susceptibility == "high", x.sensitivity == "low"]
            for x in TRAIT_CELLS
        ]
    )[trait]
    masks = {"all": np.ones(len(bits), bool)}
    for (a, b), z in zip(AXES, bits.T):
        masks[a] = z
        masks[b] = ~z
    for i, traits in enumerate(TRAIT_CELLS):
        masks[
            f"{traits.recovery}_tox{traits.susceptibility}_sens{traits.sensitivity}"
        ] = trait == i
    require(all(m.any() for m in masks.values()), "Empty stratum")
    return masks


def load(task, rep, vector):
    stem = label(*task)
    path = RAW / f"{stem}-{vector}-{rep}.npz"
    meta = read(path.with_suffix(".json"))
    family = "baseline" if vector == "equal" else "earlier"
    require(
        meta["source"] == sha(ARCHIVE / "blocks" / f"{stem}-{family}.json")
        and meta["sha"] == sha(path),
        "Path provenance",
    )
    with np.load(path, allow_pickle=False) as f:
        return {
            k: np.unpackbits(x, axis=1, count=10000).astype(bool)
            if k.split("_", 1)[-1] in EVENTS
            else x
            for k, x in f.items()
        }


def unpack(raw, policy, vector):
    x = {k.split("_", 1)[1]: v for k, v in raw.items() if k.startswith(policy + "_")}
    states = x["states"].astype(int)
    f = states % 4
    a = states[1:] // 4 == 2
    req = x["request"]
    require(np.array_equal(req.sum(1), QUOTAS[vector]), "Quota")
    require(not (a[:-1] & ~a[1:]).any(), "Nonabsorbing")
    require(
        np.array_equal(req, x["complete"] | x["failed"] | x["during_wait"]),
        "Service flow",
    )
    require(np.array_equal(req * 7, x["wait"]), "Turnaround")
    # Completed reports that differ flip a binary disease report. Wait events suppress advice.
    final = np.where(
        x["during_wait"], 2, np.where(x["updated"], 1 - x["report"], x["report"])
    )
    require(np.array_equal(final < 2, x["offer"]), "Feasibility")
    x["final"] = final
    x["onset"] = np.where(a.any(0), a.argmax(0), 4)
    below = f[1:] < f[0]
    val = (f[-1] / 3) * (1 - 0.5 * (states[-1] // 4))
    m = dict(
        advanced_6=a[0],
        advanced_12=a[1],
        advanced_18=a[2],
        advanced=a[3],
        persistent=(below[1:] & below[:-1]).any(0),
        function=f[-1],
        value=val,
        net=val - 0.0017 * req.sum(0) - 0.001 * x["extra"].sum(0),
        any_request=req.any(0),
        months=6 * (~a).sum(0),
        wait_events=x["during_wait"].sum(0),
    )
    for i, mon in enumerate(MONTHS[:3]):
        prior = req[:i].any(0)
        m[f"first_{mon}"] = req[i] & ~prior
        m[f"repeat_{mon}"] = req[i] & prior
    x["metrics"] = m
    return x


def paired_paths(a, b):
    """Transfer minus equal. Timing of first observed advanced state is interval-censored."""
    require(np.array_equal(a["states"][:2], b["states"][:2]), "Prefix drift")
    old, new = a["onset"], b["onset"]
    both = (old < 4) & (new < 4)
    delta = {
        k: b["metrics"][k].astype(float) - v.astype(float)
        for k, v in a["metrics"].items()
    }
    delta.update(
        earlier=both & (new < old),
        later=both & (new > old),
        only_equal=(old < 4) & (new == 4),
        only_transfer=(old == 4) & (new < 4),
        order_diff=(a["intensified"] != b["intensified"]).any(0),
        lost_12=a["request"][1] & ~b["request"][1],
        added_6=~a["request"][0] & b["request"][0],
    )
    require(
        np.array_equal(
            delta["advanced"], delta["only_transfer"].astype(int) - delta["only_equal"]
        ),
        "Onset decomposition",
    )
    require(np.array_equal(delta["months"], 6 * (new - old)), "Area identity")
    return delta


def flows(a, b):
    """Numerators are per starter, including patients with no change."""
    old, new = a["onset"], b["onset"]
    for i, m in enumerate(MONTHS[:3]):
        for role, p, q in (("added", b, a), ("displaced", a, b)):
            z = p["request"][i] & ~q["request"][i]
            out = {
                k: int(np.sum(z & p[k][i]))
                for k in (
                    "complete",
                    "failed",
                    "during_wait",
                    "incorrect",
                    "updated",
                    "order_change",
                    "accepted",
                    "intensified",
                )
            }
            out.update(
                count=z.sum(),
                lost_eligibility=(z & ~q["eligible"][i]).sum(),
                added_at_six=(z & b["request"][0] & ~a["request"][0]).sum(),
                repeat=(z & p["request"][:i].any(0)).sum(),
                stale_days=p["age"][i, z].sum(),
                usable_days=p["wait"][i, z & p["complete"][i]].sum(),
                fallback=(z & p["offer"][i] & ~p["accepted"][i]).sum(),
                different_advice=(z & (p["final"][i] != q["final"][i])).sum(),
                different_receipt=(
                    z & (p["intensified"][i] != q["intensified"][i])
                ).sum(),
                only_transfer=(z & (old == 4) & (new < 4)).sum(),
                only_equal=(z & (old < 4) & (new == 4)).sum(),
                function_change=(
                    (b["states"][-1, z] % 4).astype(int) - a["states"][-1, z] % 4
                ).sum(),
            )
            yield dict(month=m, role=role, **out)


def mechanisms(a, b):
    # Disjoint first divergences allocate the entire change, including displaced appointments.
    changed = a["request"] != b["request"]
    idx = np.where(changed.any(0), changed.argmax(0), 3)
    require(
        np.array_equal(a["states"][:, idx == 3], b["states"][:, idx == 3]),
        "Unexplained divergence",
    )
    old, new = a["onset"], b["onset"]
    for i, m in enumerate(MONTHS[:3]):
        for role, p in (("added", b), ("displaced", a)):
            z = (idx == i) & p["request"][i]
            yield dict(
                month=m,
                role=role,
                starters=z.sum(),
                changed_orders=(
                    z & (a["intensified"] != b["intensified"]).any(0)
                ).sum(),
                early_gain=(z & (old <= 1) & (new > 1)).sum(),
                early_loss=(z & (new <= 1) & (old > 1)).sum(),
                gain_persists=(z & (old <= 1) & (new == 4)).sum(),
                loss_persists=(z & (new <= 1) & (old == 4)).sum(),
                new_gain=(z & (old > 1) & (old < 4) & (new == 4)).sum(),
                new_loss=(z & (new > 1) & (new < 4) & (old == 4)).sum(),
                delayed=(z & (old < new) & (new < 4)).sum(),
                accelerated=(z & (old > new) & (old < 4)).sum(),
                only_transfer=(z & (old == 4) & (new < 4)).sum(),
                only_equal=(z & (old < 4) & (new == 4)).sum(),
                **{
                    f"delta_{k}": int((new[z] <= j).sum()) - int((old[z] <= j).sum())
                    for j, k in enumerate(MONTHS)
                },
            )


def block(task):
    src, i, svc = task
    tags = dict(source=src, block=i, service=svc)
    results = {k: [] for k in ("cohorts", "onsets", "flows", "mechanisms", "terminal")}
    for r in range(3):
        raw = [load(task, r, v) for v in VECTORS]
        for x, v in zip(raw, VECTORS):
            seed = read(RAW / f"{label(*task)}-{v}-{r}.json")["seed"]
            results["terminal"].extend(
                dict(**tags, **z) for z in forecast.terminal(x, seed, svc, r, v)
            )
        for k in ("trait", "persona"):
            require(np.array_equal(raw[0][k], raw[1][k]), "Population")
        masks = strata(raw[0]["trait"])
        for pol in POLICIES:
            a, b = [unpack(x, pol, v) for x, v in zip(raw, VECTORS)]
            delta = paired_paths(a, b)
            attribution = list(mechanisms(a, b))
            for j, month in enumerate(MONTHS):
                require(
                    sum(z[f"delta_{month}"] for z in attribution)
                    == int(delta["advanced" if j == 3 else f"advanced_{month}"].sum()),
                    "First divergence accounting",
                )
            for z in attribution:
                require(
                    z["gain_persists"] + z["new_gain"] == z["only_equal"]
                    and z["loss_persists"] + z["new_loss"] == z["only_transfer"],
                    "Persistence accounting",
                )
            fields = dict(**tags, policy=pol, rep=r)
            for k, rows in (("flows", flows(a, b)), ("mechanisms", attribution)):
                results[k].extend(dict(**fields, **z) for z in rows)
            for name, mask in masks.items():
                results["cohorts"].append(
                    dict(
                        **fields,
                        group=name,
                        n_starters=mask.sum(),
                        **{k: v[mask].mean() for k, v in delta.items()},
                    )
                )
                if name in ("all", "slow", "fast"):
                    cells = np.bincount(
                        a["onset"][mask] * 5 + b["onset"][mask], minlength=25
                    )
                    results["onsets"].append(
                        dict(
                            **fields,
                            group=name,
                            **{
                                f"from_{j}_to_{k}": x / mask.sum()
                                for (j, k), x in zip(
                                    (
                                        (m, n)
                                        for m in (*MONTHS, "none")
                                        for n in (*MONTHS, "none")
                                    ),
                                    cells,
                                )
                            },
                        )
                    )
    return results


def summarize(df, keys, cols):
    """Average three paired futures within source/block, then estimate across independent blocks."""
    ids = keys + ["source", "block"]
    grp = df.groupby(ids, sort=True)
    require((grp.size() == 3).all() and (grp.rep.nunique() == 3).all(), "Future count")
    d = grp[cols].mean().reset_index()
    rows = []
    for subset, blocks in SUBSETS.items():
        sub = d[d.block.isin(blocks)]
        g = sub.groupby(keys)[cols]
        n = 2 * len(blocks)
        require((g.size() == n).all(), "Cohort count")
        mean = g.mean()
        half = g.std(ddof=1) * t.ppf(0.975, n - 1) / np.sqrt(n)
        tmp = pd.concat(
            [
                mean.stack().rename("estimate"),
                (mean - half).stack().rename("lower"),
                (mean + half).stack().rename("upper"),
            ],
            axis=1,
        )
        tmp.index.names = [*keys, "metric"]
        rows.append(tmp.reset_index().assign(subset=subset, n=n))
    return pd.concat(rows, ignore_index=True)


def differences(df):
    ids = ["service", "source", "block", "policy", "rep", "group"]
    x = df.set_index(ids)[PRIMARY]
    out = [df.assign(contrast="capacity")]
    for left, right in AXES:
        d = x.xs(left, level="group") - x.xs(right, level="group")
        out.append(
            d.reset_index().assign(
                group=left + "_minus_" + right, contrast="interaction"
            )
        )
    for p in ("CW", "DCW"):
        d = x.xs(p, level="policy") - x.xs("DDD", level="policy")
        out.append(d.reset_index().assign(policy=p, contrast="incremental"))
    return pd.concat(out, ignore_index=True)


def windows():
    df = pd.read_csv(PREVIOUS / "windows.csv")
    d = df[df.vector.isin(VECTORS) & (df.block >= 2)].copy()
    require(
        (d.margin_moves == 0).all() and (d.negative_bands == 0).all(),
        "Window constraints",
    )
    d["active"] = d.moved > 0
    d["tight_band"] = (
        d[[f"band{i}" for i in range(4)]].min(axis=1) <= 1e-10
    ) & d.active
    d["no_room"] = d.upper <= 1e-10
    for k in ("rep1", "rep2", "matched"):
        d[k + "_nonpositive"] = d.active & (d["cw_" + k] <= 0)
    out = d.groupby(["service", "vector", "policy", "month"]).agg(
        windows=("net", "size"),
        active=("active", "sum"),
        moved=("moved", "sum"),
        slots=("quota", "sum"),
        zero_band_margin=("tight_band", "sum"),
        near_zero_bound=("no_room", "sum"),
        corrected=("cw_corrected", "sum"),
        rep1=("cw_rep1", "sum"),
        rep2=("cw_rep2", "sum"),
        matched=("cw_matched", "sum"),
        nonpositive1=("rep1_nonpositive", "sum"),
        nonpositive2=("rep2_nonpositive", "sum"),
        nonpositive_matched=("matched_nonpositive", "sum"),
    )
    return out.reset_index()


def reconcile(effects):
    old = pd.read_csv(PREVIOUS / "effects.csv")
    keys = ["subset", "service", "policy", "contrast", "metric", "group"]
    a = effects[effects.group.isin(["all", "slow", "fast"])].replace(
        {"group": {"fast": "other"}}
    )
    b = old[
        (old.vector == "12to6")
        & old.contrast.isin(["capacity", "incremental"])
        & old.group.isin(["all", "slow", "other"])
        & old.policy.isin(POLICIES)
        & old.metric.isin(PRIMARY)
    ]
    z = b.merge(a, on=keys, validate="one_to_one")
    require(len(z) == len(b) > 0, "Archive coverage")
    for k in ("estimate", "lower", "upper"):
        np.testing.assert_allclose(z[k + "_x"], z[k + "_y"], atol=1e-11, rtol=0)
    return len(z)


def run(dest):
    lock = read(RAW / "complete.json")
    require(
        lock
        == dict(
            script=sha(Path(replay.__file__)),
            protocol=sha(PROTOCOL),
            archive=sha(ARCHIVE / "completed.json"),
        ),
        "Replay source",
    )
    audit = read(PREVIOUS / "audit.json")
    require(
        all(sha(PREVIOUS / k) == v for k, v in audit["hashes"].items()),
        "Archived tables",
    )
    pieces = [block(task) for task in tasks(False)]
    tables = {
        k: pd.DataFrame([row for piece in pieces for row in piece[k]])
        for k in pieces[0]
    }
    keys = ["service", "policy"]
    effects = summarize(
        differences(tables["cohorts"]), keys + ["contrast", "group"], PRIMARY
    )
    matched = reconcile(effects)
    out = dict(
        effects=effects,
        windows=windows(),
        forecast=forecast.compare(
            tables["terminal"], pd.read_csv(PREVIOUS / "windows.csv")
        ),
    )
    for name in ("flows", "mechanisms", "onsets"):
        extra = ["group"] if name == "onsets" else ["month", "role"]
        cols = [
            k
            for k in tables[name]
            if k not in keys + extra + ["rep", "source", "block"]
        ]
        out[name] = summarize(tables[name], keys + extra, cols)
    out["cohorts"] = (
        tables["cohorts"]
        .groupby(keys + ["group", "source", "block"], as_index=False)[
            ["n_starters", *PRIMARY]
        ]
        .mean()
    )
    dest.mkdir(exist_ok=True, parents=True)
    for name, df in out.items():
        require(not df.isna().any().any(), name)
        df.to_csv(dest / (name + ".csv"), index=False, float_format="%.12g")
    atomic(
        dest / "audit.json",
        dict(
            inputs=lock,
            script=sha(Path(__file__)),
            forecast_script=sha(Path(forecast.__file__)),
            cohorts=40,
            futures=3,
            paired_policy_paths=1440,
            matched_estimates=matched,
            hashes={k: sha(dest / (k + ".csv")) for k in out},
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=DEST)
    run(p.parse_args().out)
