"""Recalculate replay and development gates directly from exported records."""

import argparse
import csv
import json
from hashlib import sha256
from math import fsum, isclose
from pathlib import Path

from e5l_analysis.verify import verify


def require(ok, name):
    if not ok:
        raise ValueError(name)


def table(folder, name):
    with (folder / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def replay(folder):
    lock = json.loads((folder / "decision.json").read_text())
    for f, h in lock["hashes"].items():
        require(sha256((folder / f).read_bytes()).hexdigest() == h, f)
    records = table(folder, "windows")
    report = table(folder, "summary")
    require(len(records) == 9240 and len(report) == 18, "Record counts")
    qualified = {"A": True, "B": True}
    for svc, n in (("base", 1), ("rolling", 10)):
        for m, k in (("6", 1667), ("12", 1667), ("18", 1666)):

            def select(rows, a):
                return [
                    r
                    for r in rows
                    if (r["service"], r["month"], r["rule"]) == (svc, m, a)
                ]

            base = fsum(float(r["net"]) for r in select(records, "H"))
            for a in ("A", "B", "H"):
                (row,) = select(report, a)
                selected = select(records, a)
                size = 40 * n * (1 if m == "6" else 3)
                require(len(selected) == size, "Missing records")
                good = set()
                for r in selected:
                    w = int(r["window"])
                    require(int(r["quota"]) == k // n + int(w < k % n), "Window quota")
                    require(
                        int(r["changed"]) + int(r["fallback"]) == int(r["flexible"]),
                        "Cells",
                    )
                    if a != "H":
                        require(int(r["margin_moves"]) == 0, "Band margin")
                    if a == "B":
                        require(
                            min(float(r["band" + str(j)]) for j in range(4)) >= -1e-10,
                            "Protection",
                        )
                    if float(r["net"]) > 1e-10:
                        good.add((r["source"], r["block"]))
                for key in (
                    "net",
                    "moved",
                    "quota",
                    "reduction",
                    "fallback",
                    "negative_bands",
                    "cross",
                ):
                    require(
                        isclose(
                            fsum(float(r[key]) for r in selected),
                            float(row[key]),
                            abs_tol=1e-9,
                        ),
                        key,
                    )
                active = len(good)
                share = float(row["net"]) / base
                rate = int(row["moved"]) / int(row["quota"])
                test = active >= 20 and share >= 0.1 and rate >= 0.01
                require(
                    active == int(row["blocks"])
                    and isclose(share, float(row["share"]))
                    and isclose(rate, float(row["rate"]))
                    and test == (row["passes"] == "True"),
                    "Threshold",
                )
                if a != "H":
                    qualified[a] &= test
    choice = next((a for a in ["B", "A"] if qualified[a]), None)
    require(choice == lock["selected"], "Choice")
    print("Recalculated", len(records), "replay records", qualified, choice)


def confirm(raw, folder):
    verify(raw, folder)
    decision = json.loads((folder / "audit.json").read_text())["decision"]
    rows = table(folder, "effects")

    def value(s, a, b, g, k, bound):
        (r,) = [
            r
            for r in rows
            if (r["service"], r["arm"], r["reference"], r["group"], r["metric"])
            == (s, a, b, g, k)
        ]
        return float(r[bound])

    for r in table(folder, "screen"):
        s, a = r["service"], r["arm"]
        checks = all(
            r[k] == "True"
            for k in (
                "progression",
                "function",
                "value",
                "net",
                "groups",
                "observed_progression",
                "request_access",
                "reach_access",
                "persistence",
            )
        )
        require(checks == (r["passes"] == "True"), "Nine checks")
        extra = all(
            value(s, a, "DDD", g, "advanced", "upper") <= 0 for g in ("slow", "other")
        )
        require((extra and checks) == (r["extended"] == "True"), "Extended")
        if a == decision["rule"]:
            ok = (
                value(s, a, "HHH", "slow", "any_request", "lower") > 0
                and value(s, a, "HHH", "all", "advanced", "upper") <= 0
                and value(s, a, "HHH", "all", "net", "lower") >= 0
            )
            require(
                (ok and checks and extra) == decision["services"][s], "Service decision"
            )
    require(
        all(decision["services"].values()) == decision["qualified"], "Final decision"
    )
    print("Development gates verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("replay", type=Path)
    p.add_argument("--development", nargs=2, type=Path)
    args = p.parse_args()
    replay(args.replay)
    if args.development:
        confirm(*args.development)
