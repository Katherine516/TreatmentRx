"""Independently reconstruct terminal contrasts and visit accounting from stored blocks."""

from __future__ import annotations

import argparse
import csv
import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from scipy.stats import t


def check(left, right):
    if abs(float(left) - float(right)) > 1e-10:
        raise ValueError((left, right))


def verify(raw, folder):
    audit = json.loads((folder / "audit.json").read_text())
    for f, h in audit["hashes"].items():
        if sha256((folder / f).read_bytes()).hexdigest() != h:
            raise ValueError(f)

    @lru_cache(None)
    def table(name):
        with (folder / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    critical = {n: t.ppf(0.975, n - 1) for n in (20, 40)}

    def interval(row, delta):
        center = mean(delta)
        width = critical[len(delta)] * stdev(delta) / len(delta) ** 0.5
        check(row["estimate"], center)
        check(row["lower"], center - width)
        check(row["upper"], center + width)

    # Compute each group average per raw block using direct sums.
    scores = {}
    stages = {}
    for name, h in sorted(audit["completed"]["records"].items()):
        buf = (raw / "blocks" / name).read_bytes()
        if sha256(buf).hexdigest() != h:
            raise ValueError(name)
        x = json.loads(buf)
        src = x["source"]
        for a in x["draws"][0]["arms"]:
            cases = [r["arms"][a] for r in x["draws"]]
            vals = {}
            for g, flag in (("slow", 1), ("other", 0)):
                arr = [r["groups"][f"slow_recovery={flag}"] for r in cases]
                vals[g] = {k: sum(v[k] for v in arr) / 20 for k in arr[0]}
            vals["gap"] = {k: z - vals["other"][k] for k, z in vals["slow"].items()}
            vals["all"] = {
                k: sum(r["summary"][k] for r in cases) / 20 for k in cases[0]["summary"]
            }
            vals["all"]["request"] = 0.5
            for s in [src] if src == "fresh" else [src, "all"]:
                for g, data in vals.items():
                    for k, z in data.items():
                        scores.setdefault((s, x["service"], a, g, k), []).append(z)
            for month in ("6", "12", "18"):
                for g, n in [("slow", x["slow"]), ("other", 10000 - x["slow"])]:
                    for metric in (
                        "eligible",
                        "request",
                        "local",
                        "first",
                        "repeat",
                        "complete",
                        "updated",
                        "order_change",
                        "onset",
                        "wait_event",
                    ):
                        total = sum(r["visits"][month][g][metric] for r in cases)
                        stages.setdefault(
                            (x["service"], a, g, month, metric), []
                        ).append(total / (20 * n))
    for r in table("effects"):

        def arm(a):
            return scores[r["source"], r["service"], a, r["group"], r["metric"]]

        interval(r, [x - y for x, y in zip(arm(r["arm"]), arm(r["reference"]))])
    print(len(table("effects")), "paired intervals checked")
    count = 0
    for r in table("flow_effects"):
        k = (r["service"], r["arm"], r["group"], r["month"], r["metric"])
        if k in stages:
            interval(
                r,
                [
                    x - y
                    for x, y in zip(stages[k], stages[(k[0], r["reference"], *k[2:])])
                ],
            )
            count += 1
    print(count, "flow intervals checked")
    if "attribution.csv" in audit["hashes"]:
        for r in table("attribution"):
            # Three-player Shapley weights by size of preceding subset.
            policy = r["policy"]
            target = int(r["month"]) // 6 - 1

            def v(code):
                return np.array(
                    scores[r["source"], r["service"], code, r["group"], r["metric"]]
                )

            value = 0.0
            for j in range(8):
                if j & (1 << target):
                    continue
                s = "".join(a if j & (1 << i) else "D" for i, a in enumerate(policy))
                added = s[:target] + policy[target] + s[target + 1 :]
                value += (v(added) - v(s)) / (6 if bin(j).count("1") == 1 else 3)
            interval(r, value.tolist())
        print(len(table("attribution")), "contributions checked")
        choices = []
        for a in ("DHH", "HDH", "HHD"):

            def get(svc, g, k):
                return mean(scores["all", svc, a, g, k]) - mean(
                    scores["all", svc, "HHH", g, k]
                )

            passed = all(
                get(s, "slow", "advanced") < 0
                and get(s, "slow", "any_request") > 0
                and get(s, "gap", "advanced") < 0
                for s in ("base", "rolling")
            )
            choices.append(
                (not passed, get("base", "slow", "advanced"), a.index("D"), a)
            )
        if min(choices)[-1] != audit["decision"]["selected"]:
            raise ValueError("Selected visit")
        print("verified visit", min(choices)[-1])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    verify(args.raw, args.report)
