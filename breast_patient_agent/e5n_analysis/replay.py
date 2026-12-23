"""Audit every archive and summarize scheduling, forecast calibration and rollouts."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
from e4_analysis.report import verify
from e5k.experiment import COUNTS, SEEDS, SERVICES
from e5k.run import label, read
from e5l.run import tasks
from e5l_analysis.effects import estimate
from e5m.experiment import PROBES
from e5m.feasibility import LOCK as PRIOR, write
from e5n.experiment import RULES
from e5n.run import inputs
from selection_timing.snapshots import atomic, digest, sha

MONTHS = (6, 12, 18)


def valid(r):
    rule = r["rule"]
    verify(
        rule in RULES
        and r["net"] >= r["original"] - 1e-9
        and r["net"] <= r["upper"] + 1e-7
        and r["changed"] + r["fallback"] == r["flexible"]
        and 0 <= r["moved"] <= r["quota"] <= r["eligible"]
        and (r["moved"] > 0) == (r["changed"] > 0)
        and min(r[k] for k in ("net", "function", "prevention", "reduction")) >= -2e-9
        and r["retry"] in (0, 1)
        and r["status"] in ("bound", "fixed", "unresolved", "incumbent", "improved")
        and r["seconds"] >= 0,
        "Verified assignment record",
    )
    band = [r["band" + str(j)] for j in range(4)]
    verify(
        abs(sum(band) - r["reduction"]) < 1e-9
        and sum(x < -1e-10 for x in band) == r["negative_bands"]
        and (rule == "NH" or r["margin_moves"] == 0)
        and (rule != "NB" or r["negative_bands"] == 0),
        "Function guard",
    )


def collect(raw, archives):
    params = inputs(archives, False)
    start = read(raw / "launch.json")
    end = read(raw / "completed.json")
    verify(
        start["inputs"] == params
        and digest(params) == start["identity"] == end["identity"]
        and sha(raw / "launch.json") == end["launch_sha"],
        "Replay lock",
    )
    expected = {label(*x) + ".json" for x in tasks(False)}
    verify(
        set(end["records"])
        == expected
        == {p.name for p in (raw / "blocks").glob("*.json")},
        "All blocks",
    )
    with (PRIOR / "windows.csv").open() as f:
        legacy = {
            (
                r["source"],
                int(r["block"]),
                r["service"],
                int(r["rep"]),
                int(r["month"]),
                int(r["window"]),
                r["rule"],
            ): r
            for r in csv.DictReader(f)
        }
    tables = defaultdict(list)
    seen = set()
    for src, i, svc in tasks(False):
        name = label(src, i, svc)
        file = raw / "blocks" / (name + ".json")
        row = read(file)
        draws = row["draws"]
        old = read(archives / "study-e5l-replay-v1/blocks" / file.name)
        verify(
            sha(file) == end["records"][file.name]
            and row["identity"] == digest(params)
            and (row["source"], row["block"], row["service"], row["seed"], row["key"])
            == (src, i, svc, SEEDS[src] + 1000 * i, name)
            and len(draws) == PROBES
            and digest(draws) == row["checksum"],
            "Block integrity",
        )
        tags = dict(
            source=src, block=i, service=svc, subset="pilot" if i < 2 else "remaining"
        )
        n = 1 if svc == "base" else 10
        first = None
        for rep, d in enumerate(draws):
            verify(
                d["rep"] == rep and d["stream"] == old["draws"][rep]["stream"],
                "Draw identity",
            )
            if svc == "base":
                verify(d["stream"] not in seen, "Duplicate stream")
                seen.add(d["stream"])
            keys = {(r["month"], r["window"], r["rule"]): r for r in d["records"]}
            expected = {
                (m, j, a)
                for m in MONTHS
                if m != 6 or rep == 0
                for j in range(n)
                for a in RULES
            }
            verify(
                set(keys) == expected and len(keys) == len(d["records"]), "Window set"
            )
            for (m, j, a), r in keys.items():
                valid(r)
                idx = src, i, svc, rep, m, j
                old_net = float(legacy[(*idx, a[1])]["net"])
                verify(
                    r["quota"]
                    == COUNTS[m // 6 - 1] // n + int(j < COUNTS[m // 6 - 1] % n)
                    and abs(old_net - r["original"]) < 1e-9
                    and abs(float(legacy[(*idx, "H")]["net"]) - r["h"]) < 1e-9,
                    "Controls",
                )
                if a in ("NB", "NA"):
                    loose = keys[m, j, {"NB": "NA", "NA": "NH"}[a]]
                    verify(
                        loose["net"] + 1e-9 >= r["net"]
                        and loose["upper"] + 1e-7 >= r["upper"],
                        "Nested gains",
                    )
                tables["windows"].append(dict(**tags, **r))
            if not rep:
                first = keys
            verify(
                len(d["forecasts"]) == 9
                and {(r["month"], r["rule"]) for r in d["forecasts"]}
                == {(m, a) for m in MONTHS for a in RULES},
                "Forecast set",
            )
            verify(
                len(d["full"]) == 2 and {r["rule"] for r in d["full"]} == {"NA", "NB"},
                "Full comparisons",
            )
            for r in d["forecasts"]:
                m, a = r["month"], r["rule"]
                items = first if m == 6 else keys
                for k in ("net", "reduction"):
                    verify(
                        abs(
                            r["pred_" + k] * 10000
                            - sum(items[m, j, a][k] for j in range(n))
                        )
                        < 1e-9,
                        "Forecast",
                    )
            for part in ("forecasts", "full"):
                verify(all(r["rep"] == rep for r in d[part]), "Replicate")
                tables[part].extend(dict(**tags, **r) for r in d[part])
    return tables, start, end


def summarize(tables):
    for subset, num in (("all", 40), ("remaining", 36), ("pilot", 4)):
        for svc in SERVICES:

            def matrix(part, arm, month=None):
                rows = [
                    r
                    for r in tables[part]
                    if r["service"] == svc
                    and r["rule"] == arm
                    and (month is None or r["month"] == month)
                    and (subset == "all" or r["subset"] == subset)
                ]
                return sorted(rows, key=lambda r: (r["source"], r["block"], r["rep"]))

            for a in RULES:
                tags = dict(subset=subset, service=svc, rule=a)
                for m in MONTHS:
                    z = matrix("windows", a, m)

                    def total(k):
                        return sum(r[k] for r in z)

                    active = len(
                        {(r["source"], r["block"]) for r in z if r["net"] > 1e-10}
                    )
                    share = total("net") / total("h")
                    rate = total("moved") / total("quota")
                    tables["feasibility"].append(
                        dict(
                            **tags,
                            month=m,
                            n=num,
                            windows=len(z),
                            active=active,
                            share=share,
                            rate=rate,
                            bound_share=total("upper") / total("h"),
                            original_share=total("original") / total("h"),
                            passes=active * 2 >= num and share >= 0.10 and rate >= 0.01,
                            unchanged=sum(r["moved"] == 0 for r in z),
                            better=sum(r["net"] > r["original"] + 1e-10 for r in z),
                            unclosed=sum(r["upper"] > r["net"] + 1e-7 for r in z),
                            unresolved=sum(r["status"] == "unresolved" for r in z),
                            no_move_open=sum(
                                r["moved"] == 0 and r["upper"] > 1e-7 for r in z
                            ),
                            **{
                                k: total(k)
                                for k in (
                                    "moved",
                                    "quota",
                                    "fallback",
                                    "flexible",
                                    "changed",
                                    "inherited",
                                    "net",
                                    "h",
                                    "original",
                                    "upper",
                                    "reduction",
                                    "function",
                                    "prevention",
                                    "margin_moves",
                                    "negative_bands",
                                    "seconds",
                                    "retry",
                                    "limited",
                                    "nodes",
                                    "rejected",
                                    "lp_retry",
                                    "loose_bound",
                                )
                            },
                        )
                    )
                    f = matrix("forecasts", a, m)
                    for k in ("net", "reduction"):
                        p, y = [
                            np.array([r[t] for r in f]).reshape(num, PROBES)
                            for t in ("pred_" + k, k)
                        ]
                        x = p.mean(1)
                        obs = y.mean(1)
                        tables["reliability"].append(
                            dict(
                                **tags,
                                month=m,
                                metric=k,
                                predicted=p.mean(),
                                realized=y.mean(),
                                rmse=np.mean((x - obs) ** 2) ** 0.5,
                                zero_rmse=np.mean(obs**2) ** 0.5,
                                correlation=float(np.corrcoef(x, obs)[0, 1])
                                if min(np.std(x), np.std(obs)) > 1e-14
                                else None,
                                **estimate(y - p),
                            )
                        )
                if a == "NH":
                    continue
                rows = matrix("full", a)
                for k in (
                    "net",
                    "advanced",
                    "persistent",
                    "function",
                    "value",
                    "any_request",
                ):
                    v = np.array([r[k] for r in rows]).reshape(num, PROBES)
                    tables["rollouts"].append(dict(**tags, metric=k, **estimate(v)))


def gate(tables):
    decisions = []
    for rule in ("NB", "NA"):
        fs = [
            r
            for r in tables["feasibility"]
            if r["rule"] == rule and r["subset"] != "pilot"
        ]
        vals = [
            r
            for r in tables["rollouts"]
            if r["subset"] == "remaining" and r["rule"] == rule and r["metric"] == "net"
        ]
        verify(len(fs) == 12 and len(vals) == 2, "Incomplete screen")
        activity = all(r["passes"] for r in fs)
        value = all(r["estimate"] >= 0.001 and r["lower"] > 0 for r in vals)
        decisions.append(
            dict(
                rule=rule,
                activity=bool(activity),
                value=bool(value),
                passes=bool(activity and value),
            )
        )
    return dict(
        selected=next((r["rule"] for r in decisions if r["passes"]), None),
        candidates=decisions,
    )


def export(raw, archives, out):
    tables, start, end = collect(raw, archives)
    summarize(tables)
    decision = gate(tables)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, rows in tables.items():
        path = out / (name + ".csv")
        write(path, rows)
        hashes[path.name] = sha(path)
    atomic(
        out / "audit.json",
        dict(
            launch=start,
            completed=end,
            hashes=hashes,
            analysis=sha(Path(__file__)),
            counts={k: len(v) for k, v in tables.items()},
        ),
    )
    atomic(
        out / "decision.json",
        dict(
            **decision,
            inputs=start["inputs"],
            archive=sha(raw / "completed.json"),
            hashes={**hashes, "audit.json": sha(out / "audit.json")},
        ),
    )
    print(decision)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for f in ("raw", "archives", "out"):
        p.add_argument(f, type=Path)
    a = p.parse_args()
    export(a.raw, a.archives, a.out)
