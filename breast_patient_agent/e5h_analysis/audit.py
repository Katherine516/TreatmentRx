"""Reject unpaired blocks, changed inputs, inconsistent access or incomplete flows."""

from __future__ import annotations

import json
import numpy as np

from e4_analysis.report import verify
from e5.experiment import COUNTS
from e5.policy import quotas
from e5d.experiment import MONTHS
from e5d_analysis.audit import check_groups
from e5h.experiment import ARMS, SEED, BLOCKS, TRAIN, TEST, BUDGET, SCENARIOS
from e5h.run import inputs
from selection_timing.snapshots import digest, sha


from math import comb
from e5b.forecast import AGES
from e5g_analysis.audit import check_window as prior_window
from e5c.policy import EPS


def check_protected(window, grid, j):
    verify(
        window["window"] == grid["window"] == j
        and window["eligible"] == grid["eligible"]
        and window["quota"] == grid["quota"]
        and len(window["cells"]) == len(grid["cells"]),
        "Month 12 shared window",
    )
    for r, g in zip(window["cells"], grid["cells"]):
        flexible = 0 < g["quota"] < g["eligible"]
        verify(("protection" in r) == flexible, "Search coverage")
        if not flexible:
            verify(r == g, "Fixed allocation")
            continue
        s = r["protection"]
        verify(
            all(
                r[k] == g[k]
                for k in (
                    "cell",
                    "quota",
                    "eligible",
                    "ranking",
                    "target",
                    "assigned",
                    "extended",
                    "buffer_changed",
                )
            ),
            "Shared cell",
        )
        verify(
            s["t_net"] == g["net"]
            and s["t_prevention"] == g["prevention"]
            and s["progression"] == g["target"]
            and s["prevention"] == max(0.0, g["prevention"]),
            "Incumbent",
        )
        verify(
            r["prevention"] >= s["prevention"] - EPS
            and r["net"] >= g["net"] - EPS
            and r["function"] >= -EPS
            and 0 <= r["displaced"] <= r["quota"],
            "Terminal guards",
        )
        feasible = s["gain"] > EPS
        expected = (
            "feasible"
            if feasible
            else "lp_blocked"
            if s["lp"] in ("infeasible", "no_gain")
            else "integer_blocked"
            if s["mip"] in ("no_gain", "infeasible") or s["enumerated"]
            else "unresolved"
        )
        verify(
            s["outcome"] == expected
            and (g["ranking"] is None or feasible)
            and (not feasible or s["bound"] is None or s["gain"] <= s["bound"] + 1e-8),
            "Feasibility",
        )
        if s["enumerated"] or expected == "unresolved":
            n = comb(r["eligible"], r["quota"])
            verify(s["enumerated"] == (n if n <= 5000 else 0), "Enumeration")
        verify(
            s["improved"] == (r["net"] > g["net"] + EPS)
            and abs(s["gain"] - r["net"]) < 1e-9,
            "Net change",
        )
        if s["improved"]:
            verify(
                0 < s["swaps"] <= min(r["quota"], r["eligible"] - r["quota"])
                and r["reduction"] >= r["floor"] - EPS
                and r["floor"] == r["target"]
                and r["net"] == s["gain"],
                "Changed assignment",
            )
        else:
            verify(
                s["swaps"] == 0 and all(r[k] == v for k, v in g.items()), "Retained T"
            )


def check_continuation(x):
    c = x["continuation"]
    allocation = c["allocation"]
    verify(
        len(allocation) == len(AGES) * 2
        and {(r["age"], r["missing"], r["prior"]) for r in allocation}
        == {
            (int(age), j == len(AGES) - 1, prior)
            for j, age in enumerate(AGES)
            for prior in (False, True)
        },
        "Age bins",
    )
    for r in allocation:
        verify(
            0 <= r["overlap"] <= min(r["oldest"], r["actual"])
            and r["oldest"] + r["actual"] - r["overlap"] <= r["eligible"]
            and 0 <= r["expected"] <= r["eligible"],
            "Continuation overlap",
        )
    verify(
        sum(r["eligible"] for r in allocation) == x["visits"][3]["eligible"]
        and all(
            sum(r[k] for r in allocation) == x["visits"][3]["request"]
            for k in ("oldest", "actual")
        ),
        "Continuation quota",
    )
    for method in ("D", "T"):
        by = c[method]
        verify(
            by["all"]["n"] == TEST
            and by["prior6"]["n"]
            == x["visits"][1]["request"]
            == TEST - by["no_prior6"]["n"],
            "Strata",
        )
        for key, val in by["all"].items():
            if key == "n":
                continue
            verify(
                abs(
                    val
                    - sum(by[g]["n"] * by[g][key] for g in ("prior6", "no_prior6"))
                    / TEST
                )
                < 1e-10,
                "Stratum totals",
            )
            if method == "T":
                verify(abs(val - x[key]) < 1e-10, "Continuation endpoints")
        for g, y in by.items():
            verify(
                abs(y["persistent"] - sum(y["first_" + str(m)] for m in (12, 18, 24)))
                < 1e-10
                and all(y[k] == c["T"][g][k] for k in ("first_12", "first_18")),
                "Pre-switch first events",
            )


def check(row, i):
    seed = SEED + 1000 * i
    verify(
        (
            row["block"],
            row["training_seed"],
            row["assessment_seed"],
            row["train"],
            row["assessment"],
        )
        == (i, seed, seed + 1, TRAIN, TEST),
        "Block identity",
    )
    verify(set(row["scenarios"]) == set(SCENARIOS), "Services")
    sizes = {g: y["n"] for g, y in row["scenarios"]["base"]["D"]["groups"].items()}
    for name, service in SCENARIOS.items():
        data = row["scenarios"][name]
        windows = 10 if name == "rolling" else 1
        verify(set(data) == set(ARMS), "Arms")
        for a, b in (("E", "F"), ("H", "F")):
            verify(
                data[a]["queues"][0] == data[b]["queues"][0]
                and all(
                    data[a][key] == data[b][key]
                    for key in ("first_12", "below_12", "level_12")
                ),
                "Timing prefix",
            )
        for arm, x in data.items():
            verify(len(x["visits"]) == 4 and len(x["queues"]) == 3, "Visits")
            for t, (v, k) in enumerate(zip(x["visits"], (0, *quotas(TEST, BUDGET)))):
                verify(
                    v["request"] == k <= v["eligible"] <= TEST
                    and v["wait"] == k * service.days
                    and v["failed"] + v["during_wait"] + v["complete"] == k
                    and v["extra"] <= k
                    and v["order_change"] <= v["updated"] <= v["complete"],
                    "Visit flow",
                )
                if t:
                    q = x["queues"][t - 1]
                    verify(
                        len(q) == windows
                        and sum(d["eligible"] for d in q) == v["eligible"],
                        "Window coverage",
                    )
                    for j, d in enumerate(q):
                        if arm == "H" and t == 2:
                            check_protected(d, data["E"]["queues"][1][j], j)
                        else:
                            prior_window(
                                d,
                                k // windows + int(j < k % windows),
                                "E" if arm == "H" else arm,
                                j,
                                t,
                            )
            for k in COUNTS:
                verify(
                    abs(sum(v[k] for v in x["visits"]) / TEST - x[k]) < 1e-10,
                    "Flow totals",
                )
            verify(
                abs(
                    x["value"]
                    - service.fee * x["request"]
                    - 0.001 * x["extra"]
                    - 0.0001 * x["wait"]
                    - x["net"]
                )
                < 1e-10,
                "Costs",
            )
            verify(
                abs(x["function"] - x["level_24"]) < 1e-10
                and x["below_6"] == x["fall_6"],
                "Function",
            )
            verify(
                all(
                    0 <= x[f"{key}_{m}"] <= 1
                    for m in MONTHS
                    for key in ("below", "fall")
                ),
                "Trajectory rates",
            )
            verify(
                x["worse_D"] + x["better_D"] <= 1
                and (arm != "D" or x["worse_D"] == x["better_D"] == 0),
                "Pairing",
            )
            verify(
                np.isclose(
                    x["gain"], x["value"] - data["D"]["value"], atol=1e-12, rtol=0
                ),
                "Reference",
            )
            starts = [x[f"first_{m}"] for m in (12, 18, 24)]
            verify(abs(sum(starts) - x["persistent"]) < 1e-12, "First event totals")
            for j, rate in enumerate(starts):
                verify(
                    0 <= rate <= min(x[f"below_{m}"] for m in MONTHS[j : j + 2]),
                    "Onset",
                )
            verify(
                x["level_6"] == data["D"]["level_6"]
                and x["below_6"] == data["D"]["below_6"],
                "Predecision function",
            )
            verify(
                abs(x["low_visits"] - sum(x[f"below_{m}"] for m in MONTHS)) < 1e-12
                and 0
                <= x["repeated"]
                <= x["returned"]
                <= x["early_low"]
                <= x["ever_low"]
                <= 1
                and 0 <= x["both"] <= min(x["ever_low"], x["advanced"])
                and abs(
                    x["both"]
                    - x["progress_first"]
                    - x["same_visit"]
                    - x["decline_first"]
                )
                < 1e-12,
                "Recovery and progression",
            )
            check_groups(x, sizes)
            if arm in ("E", "F", "H"):
                check_continuation(x)


def read(folder, archive):
    predecessor = json.loads((archive / "completed.json").read_text())
    verify(
        all(
            sha(archive / "blocks" / name) == h
            for name, h in predecessor["records"].items()
        ),
        "Changed predecessor",
    )
    manifest = folder / "launch.json"
    launch = json.loads(manifest.read_text())
    end = json.loads((folder / "completed.json").read_text())
    identity = digest(launch["inputs"])
    verify(
        launch["phase"] == "dev"
        and launch["predecessor_sha"] == sha(archive / "completed.json")
        and launch["inputs"] == inputs()
        and identity == launch["identity"] == end["identity"]
        and sha(manifest) == end["launch_sha"],
        "Input identity",
    )
    names = [f"e5h-{i:02d}.json" for i in range(BLOCKS)]
    verify(
        set(names)
        == set(end["records"])
        == {p.name for p in (folder / "blocks").glob("*.json")},
        "Record set",
    )
    rows = []
    for i, name in enumerate(names):
        path = folder / "blocks" / name
        record = json.loads(path.read_text())
        verify(
            end["records"][name] == sha(path)
            and record["identity"] == identity
            and digest(record["result"]) == record["checksum"],
            "Record checksum",
        )
        check(record["result"], i)
        rows.append(record["result"])
    return rows, launch, end
