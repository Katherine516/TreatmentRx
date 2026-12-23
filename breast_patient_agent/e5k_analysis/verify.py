"""Separate numerical check of the published block estimates against raw repeats."""

from __future__ import annotations

import argparse
import csv
import json
from hashlib import sha256
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, stdev, variance

from scipy.stats import t


def close(a, b):
    if not isclose(float(a), b, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError((a, b))


def verify(raw, folder):
    audit = json.loads((folder / "audit.json").read_text())
    for name, h in audit["hashes"].items():
        if sha256((folder / name).read_bytes()).hexdigest() != h:
            raise ValueError(name)
    data = []
    for name, h in sorted(audit["completed"]["records"].items()):
        blob = (raw / "blocks" / name).read_bytes()
        if sha256(blob).hexdigest() != h:
            raise ValueError(name)
        data.append(json.loads(blob))

    def read(name):
        with (folder / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    def matches(r):
        return [
            x
            for x in data
            if x["service"] == r["service"] and r["source"] in ("all", x["source"])
        ]

    def differences(r, blocks):
        def value(x):
            return (
                x["groups"][r["group"]][r["metric"]] if "group" in r else x[r["metric"]]
            )

        return [
            [
                value(y["results"][r["arm"]]) - value(y["results"][r["reference"]])
                for y in x["draws"]
            ]
            for x in blocks
        ]

    def interval(r, z, prefix=""):
        center = mean(z)
        width = critical[len(z)] * stdev(z) / sqrt(len(z))
        for name, v in (
            ("estimate", center),
            ("lower", center - width),
            ("upper", center + width),
        ):
            close(r[prefix + name], v)

    critical = {n: t.ppf(0.975, n - 1) for n in (20, 40)}
    lookup = {}
    for table in ("contrasts", "groups"):
        rows = read(table)
        for r in rows:
            blocks = matches(r)
            d = differences(r, blocks)
            means = [mean(x) for x in d]
            close(r["n"], len(means))
            interval(r, means)
            if table == "contrasts":
                w = mean(variance(x) for x in d)
                close(r["within_sd"], sqrt(w))
                close(r["between_sd"], sqrt(max(0.0, variance(means) - w / 20)))
                close(r["mean_mcse"], sqrt(w / 20))
                close(
                    r["mixed_blocks"],
                    sum(min(x) < -1e-12 and max(x) > 1e-12 for x in d),
                )
            lookup[
                r["source"],
                r["service"],
                r["arm"],
                r["reference"],
                r.get("group"),
                r["metric"],
            ] = r
        print(table, len(rows), "verified")

    rows = read("reliability")
    for r in rows:
        blocks = matches(r)
        d = differences(r, blocks)
        pred = [
            x["forecasts"][r["arm"]][r["metric"]]
            - x["forecasts"][r["reference"]][r["metric"]]
            for x in blocks
        ]
        y = [mean(x) for x in d]
        gap = [v - p for v, p in zip(y, pred)]
        close(r["predicted"], mean(pred))
        close(r["realized"], mean(y))
        interval(r, gap, "bias_")
        close(r["rmse"], sqrt(mean(g * g for g in gap)))
        close(r["zero_rmse"], sqrt(mean(v * v for v in y)))
        close(
            r["loo_mean_rmse"],
            sqrt(mean((v - mean(y[:i] + y[i + 1 :])) ** 2 for i, v in enumerate(y))),
        )
        if r["r"]:
            a, b = mean(y), mean(pred)
            close(
                r["r"],
                sum((v - a) * (p - b) for v, p in zip(y, pred))
                / ((len(y) - 1) * stdev(y) * stdev(pred)),
            )
    print("reliability", len(rows), "verified")
    levels = [
        f"{g}={flag}"
        for g in ("older", "comorbid", "fit", "susceptible", "slow_recovery")
        for flag in (0, 1)
    ]
    for table in ("screen", "priority"):
        rows = read(table)
        for r in rows:

            def get(metric, field, g=None):
                return float(
                    lookup[
                        r["source"], r["service"], r["arm"], r["reference"], g, metric
                    ][field]
                )

            passes = [
                get("advanced", "upper") <= 0,
                get("persistent", "upper") <= 0,
                get("function", "lower") >= 0,
                all(
                    get(m, "lower", g) >= -0.01
                    for m in ("request", "any_request")
                    for g in levels[:6]
                ),
            ]
            if table == "screen":
                passes.extend(
                    (
                        get("value", "lower") > 0,
                        get("net", "lower") > 0.001,
                        all(get("advanced", "upper", g) <= 0 for g in levels[:6]),
                        all(get("value", "estimate", g) > -0.01 for g in levels),
                    )
                )
            else:
                passes.append(get("net", "lower") >= 0)
            if str(all(passes)) != r["passes"]:
                raise ValueError(r)
        print(table, len(rows), "verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    verify(args.raw, args.folder)
