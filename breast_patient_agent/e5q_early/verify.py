"""Verify exported estimates and activity from counts without raw simulations."""

from argparse import ArgumentParser
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean, stdev
from math import isclose, sqrt
import hashlib
import json
from scipy.stats import t

FITS = (191212000, 201212000, 211212000)
BLOCKS = {"remaining": range(2, 20), "pilot": range(2), "all": range(20)}


def close(actual, expected):
    if not isclose(float(actual), expected, abs_tol=1e-9, rel_tol=1e-9):
        raise ValueError((actual, expected))


def verify(folder):
    audit = json.loads((folder / "audit.json").read_text())

    def rows(name):
        p = folder / (name + ".csv")
        if hashlib.sha256(p.read_bytes()).hexdigest() != audit["hashes"][p.name]:
            raise ValueError(p.name)
        with p.open() as f:
            return list(csv.DictReader(f))

    counts = {}
    for r in rows("counts"):
        key = (
            r["service"],
            r["vector"],
            int(r["seed"]),
            r["source"],
            int(r["block"]),
            int(r["rep"]),
            r["group"],
        )
        if key in counts:
            raise ValueError("Duplicate counts")
        counts[key] = r
    close(len(counts), 3840)
    eff = rows("effects")
    close(len(eff), 1440)
    keys = set()
    for r in eff:
        v, z, s, k, g, c = (
            r["service"],
            r["vector"],
            int(r["seed"]),
            r["metric"],
            r["group"],
            r["contrast"],
        )
        keys.add((v, z, s, k, g, c, r["subset"]))

        def value(vector, seed, unit):
            slow, fast = [
                counts[(v, vector, seed, *unit, group)] for group in ("slow", "fast")
            ]
            a, b = float(slow[k]), float(fast[k])
            n, m = int(slow["n"]), int(fast["n"])
            close(n + m, 10000)
            return {
                "all": (a + b) / 10000,
                "gap": a / n - b / m,
                "slow": a / n,
                "fast": b / m,
            }[g]

        def difference(unit):
            target = value(z, s, unit)
            if k == "different":
                if c != "same_CW":
                    raise ValueError("Order comparison")
                return target
            if c == "capacity":
                return target - value("equal", s, unit)
            return target - value(z, {"same_D": 0, "same_CW": FITS[0]}[c], unit)

        pairs = [
            mean(difference((source, i, j)) for j in range(3))
            for source in ("e5i", "e5j")
            for i in BLOCKS[r["subset"]]
        ]
        n = len(pairs)
        close(r["n"], n)
        mu = mean(pairs)
        half = t.ppf(0.975, n - 1) * stdev(pairs) / sqrt(n)
        for item, expected in zip(
            ("estimate", "lower", "upper"), (mu, mu - half, mu + half)
        ):
            close(r[item], expected)
    close(len(keys), len(eff))
    slots = defaultdict(list)
    for x in rows("windows"):
        slots[x["service"], x["vector"], int(x["seed"])].append(x)
    activity = rows("activity")
    close(len(activity), 108)
    for r in activity:
        v, z, s, k = r["service"], r["vector"], int(r["seed"]), r["score"]
        idx = BLOCKS[r["subset"]]
        data = [x for x in slots[v, z, s] if int(x["block"]) in idx]
        close(len(data), len(idx) * 2 * (10 if v == "rolling" else 1))

        def total(col):
            return sum(float(x[col]) for x in data)

        den = total("h_" + k)
        gain = total("gains_" + k)
        active = len(
            {(x["source"], x["block"]) for x in data if float(x["gains_" + k]) > 1e-10}
        )
        rate = total("moved") / total("quota")
        close(r["active"], active)
        close(r["rate"], rate)
        close(r["retained"], total("retained") / total("quota"))
        close(r["shared"], total("shared"))
        close(r["positive_windows"], sum(float(x["gains_" + k]) > 1e-10 for x in data))
        if den > 0:
            close(r["share"], gain / den)
            if str(s) == k:
                close(r["upper_share"], total("upper") / den)
        ok = den > 0 and gain / den >= 0.1 and rate >= 0.01 and active >= len(idx)
        if str(ok) != r["passes"]:
            raise ValueError("Activity")
    fields = defaultdict(dict)
    for r in rows("recovery"):
        fields[
            tuple(
                r[k] for k in ("service", "policy", "group", "subset", "month", "role")
            )
        ][r["metric"]] = float(r["estimate"])
    close(len(fields), 324)
    for x in fields.values():
        close(
            x["visit_count"],
            x["visit_complete"] + x["visit_failed"] + x["visit_during_wait"],
        )
        close(
            x["first_delta_24"],
            x["first_loss_persists"]
            + x["first_new_loss"]
            - x["first_gain_persists"]
            - x["first_new_gain"],
        )
    print(
        "Verified",
        len(eff),
        "intervals,",
        len(activity),
        "activity estimates,",
        len(fields),
        "group partitions",
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("folder", type=Path)
    verify(p.parse_args().folder)
