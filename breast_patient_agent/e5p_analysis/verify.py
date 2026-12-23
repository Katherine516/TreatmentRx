"""Independently rederive the E5p findings from portable CSV exports."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev
from functools import lru_cache
from scipy.stats import t


def check(ok):
    if not ok:
        raise ValueError("Verification failure")


def close(a, b):
    if abs(float(a) - float(b)) > 1e-10:
        raise ValueError((a, b))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(None)
def mult(n):
    return float(t.ppf(0.975, n - 1) / n**0.5)


def included(i, subset):
    return subset == "all" or (int(i) < 2) == (subset == "pilot")


def verify(folder):
    def rows(name):
        with (folder / (name + ".csv")).open() as f:
            yield from csv.DictReader(f)

    audit = json.loads((folder / "audit.json").read_text())
    for name, h in audit["hashes"].items():
        check(sha(folder / name) == h)
    for name, h in audit["code"].items():
        check(sha(Path(__file__).with_name(name)) == h)
    raw = {}
    for name in ("results", "ow"):
        for row in rows(name):
            key = tuple(
                row[x]
                for x in ("service", "source", "block", "rep", "vector", "policy")
            )
            check(key not in raw)
            raw[key] = row
    check(len(raw) == 5040)

    @lru_cache(None)
    def block(v, s, i, vec, a, k, g):
        def value(r):
            x = raw[v, s, i, str(r), vec, a]
            if g == "gap":
                return float(x["slow_" + k]) - float(x["other_" + k])
            return float(x[k if g == "all" else g + "_" + k])

        return sum(value(j) for j in range(3)) / 3

    results = {}
    for row in rows("effects"):
        sub, v, vec, a, c, k, g = [
            row[x]
            for x in (
                "subset",
                "service",
                "vector",
                "policy",
                "contrast",
                "metric",
                "group",
            )
        ]

        def sample(s, i):
            def y(arm, quota=vec):
                return block(v, s, i, quota, arm, k, g)

            u = y(a)
            if c == "level":
                return u
            if c == "capacity":
                return u - y(a, "equal")
            if c == "priority":
                return u - y("CW")
            if c == "interaction":
                return u - y(a, "equal") - y("CW") + y("CW", "equal")
            if c == "incremental":
                return u - y(a, "equal") - y("DDD") + y("DDD", "equal")
            when, arm = c.split("_")
            return u - y(arm, vec if when == "matched" else "equal")

        x = [
            sample(s, str(i))
            for s in ("e5i", "e5j")
            for i in range(20)
            if included(i, sub)
        ]
        mu = mean(x)
        w = mult(len(x)) * stdev(x)
        for field, num in zip(
            ("n", "estimate", "lower", "upper"), (len(x), mu, mu - w, mu + w)
        ):
            close(row[field], num)
        results[sub, v, vec, a, c, k, g] = (mu, mu - w, mu + w)
    windows = defaultdict(list)
    n = 0
    for row in rows("windows"):
        windows[tuple(row[k] for k in ("service", "vector", "policy", "month"))].append(
            row
        )
        check(row["negative_bands"] == row["margin_moves"] == "0")
        n += 1
    check(n == 28600)
    checks = defaultdict(list)
    for row in rows("activity"):
        v, vec, a, m, d, sub = [
            row[k] for k in ("service", "vector", "policy", "month", "score", "subset")
        ]
        z = [w for w in windows[v, vec, a, m] if included(w["block"], sub)]

        def total(k):
            return sum(float(w[k]) for w in z)

        active = len(
            {(w["source"], w["block"]) for w in z if float(w["cw_" + d]) > 1e-10}
        )
        share = total("cw_" + d) / total("h_" + d) if total("h_" + d) > 0 else None
        if share is not None:
            close(row["share"], share)
        rate = total("moved") / total("quota")
        close(row["rate"], rate)
        close(row["active"], active)
        ok = (
            active * 2 >= int(row["n"])
            and share is not None
            and share >= 0.1
            and rate >= 0.01
        )
        check((row["passes"] == "True") == ok)
        if sub != "pilot" and d == "corrected":
            checks[v, vec, a].append(ok)
    review = defaultdict(list)
    for row in rows("screen"):
        v, vec, a = [row[k] for k in ("service", "vector", "policy")]

        def val(c, k, g):
            return results["remaining", v, vec, a, c, k, g]

        mu, lwr, _ = val("equal_DDD", "net", "all")
        value = mu >= 0.001 and lwr > 0
        safe = vec == "equal" or all(
            val("capacity", k, g)[2] <= 1e-12
            for k in ("advanced_12", "advanced")
            for g in ("slow", "other")
        )
        harms = any(
            val("equal_DDD", k, g)[1] > 0
            for k in ("advanced_12", "advanced", "persistent")
            for g in ("slow", "other")
        )
        active = all(checks[v, vec, a])
        check(len(checks[v, vec, a]) == (4 if a == "DCW" else 6))
        ok = value and safe and active and not harms
        for k, z in (("activity", active), ("value", value), ("review", ok)):
            check(row[k] == str(z))
        if vec != "equal":
            check(row["transfer_clear"] == str(safe))
        review[vec, a].append(ok)
    check(len(review) == 10 and all(len(z) == 2 for z in review.values()))
    check(
        sorted([list(k) for k, z in review.items() if all(z)])
        == sorted(audit["eligible"])
    )
    print(
        "Verified",
        len(results),
        "intervals,",
        n,
        "window records and eligibility",
        audit["eligible"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    verify(**vars(p.parse_args()))
