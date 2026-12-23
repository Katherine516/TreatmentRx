"""Recompute E5n decisions directly from per-window and paired trajectory exports."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import t
from e5m_analysis.verify import confirm, require, table


def close(a, b):
    require(abs(float(a) - float(b)) < 1e-9, (a, b))


def recalc(folder):
    lock = json.loads((folder / "decision.json").read_text())
    for name, h in lock["hashes"].items():
        require(sha256((folder / name).read_bytes()).hexdigest() == h, name)
    win = table(folder, "windows")
    full = table(folder, "full")
    forecast = table(folder, "forecasts")
    require((len(win), len(full), len(forecast)) == (9240, 480, 2160), "Record totals")
    checks = {"NB": True, "NA": True}

    def matched(rows, row):
        return [
            x
            for x in rows
            if x["service"] == row["service"]
            and x["rule"] == row["rule"]
            and ("month" not in row or x["month"] == row["month"])
            and (
                row["subset"] == "all"
                or (int(x["block"]) < 2) == (row["subset"] == "pilot")
            )
        ]

    scores = table(folder, "feasibility")
    effects = table(folder, "rollouts")
    reliability = table(folder, "reliability")
    require(
        (len(scores), len(effects), len(reliability)) == (54, 72, 108), "Summary sizes"
    )
    for r in scores:
        z = matched(win, r)
        active = {(w["source"], w["block"]) for w in z if float(w["net"]) > 1e-10}
        n = int(r["n"])
        require(
            len(active) == int(r["active"]) and len(z) == int(r["windows"]), "Activity"
        )

        def total(key):
            value = fsum(float(w[key]) for w in z)
            close(value, r[key])
            return value

        frac = total("net") / total("h")
        rate = total("moved") / total("quota")
        close(frac, r["share"])
        close(rate, r["rate"])
        ok = len(active) * 2 >= n and frac >= 0.10 and rate >= 0.01
        require(ok == (r["passes"] == "True"), "Activity screen")
        if r["subset"] != "pilot" and r["rule"] in checks:
            checks[r["rule"]] &= ok
    for r in effects + reliability:
        variable = r["metric"]
        sample = defaultdict(list)
        is_forecast = "month" in r
        for x in matched(forecast if is_forecast else full, r):
            v = float(x[variable])
            if is_forecast:
                v -= float(x["pred_" + variable])
            sample[x["source"], x["block"]].append(v)
        require(all(len(v) == 3 for v in sample.values()), "Paired futures")
        avg = [mean(v) for v in sample.values()]
        n = len(avg)
        require(n == int(r["n"]), "Cohort count")
        mu = mean(avg)
        half = t.ppf(0.975, n - 1) * stdev(avg) / n**0.5
        for key, value in (
            ("estimate", mu),
            ("lower", mu - half),
            ("upper", mu + half),
        ):
            close(r[key], value)
        if not is_forecast and r["subset"] == "remaining" and variable == "net":
            checks[r["rule"]] &= bool(mu >= 0.001 and mu - half > 0)
    choice = next((a for a in ("NB", "NA") if checks[a]), None)
    require(choice == lock["selected"], "Gate decision")
    print(
        "Rechecked 54 feasibility rows, 72 rollout intervals, 108 calibration intervals",
        checks,
        choice,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--fresh", nargs=2, type=Path)
    a = p.parse_args()
    recalc(a.folder)
    if a.fresh:
        confirm(*a.fresh)
