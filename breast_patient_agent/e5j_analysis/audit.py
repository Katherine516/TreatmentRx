"""Reject unpaired blocks, changed inputs, inconsistent access or incomplete flows."""

from __future__ import annotations

import json

import numpy as np
from e4_analysis.report import verify
from e5.experiment import COUNTS
from e5.policy import quotas
from e5d.experiment import MONTHS
from e5d_analysis.audit import check_groups
from e5g_analysis.audit import check_window as prior_window
from e5h_analysis.audit import check_protected
from e5i.progression import PERIOD
from e5i_analysis.audit import check_progression
from e5j.experiment import ARMS, BLOCKS, BUDGET, EDGES, SCENARIOS, SEED, TEST, TRAIN
from e5j.policy import EPS, MID, NAMES
from e5j.run import inputs
from selection_timing.snapshots import digest, sha


def check_partial(d, h, k, j, count):
    verify(
        d["window"] == j
        and d["quota"] == count
        and d["eligible"] == h["eligible"]
        and len(d["cells"]) == len(k["cells"]) == len(h["cells"]),
        "Partial coverage",
    )
    swaps = 0
    for r, a, b in zip(d["cells"], h["cells"], k["cells"]):
        verify(
            all(
                r[key] == a[key] == b[key]
                for key in ("cell", "eligible", "quota", "assigned")
            )
            and 0 <= r["displaced"] <= min(r["quota"], r["eligible"] - r["quota"]),
            "Partial access",
        )
        if not 0 < r["quota"] < r["eligible"]:
            verify(
                "partial" not in r
                and all(r[key] == a[key] for key in (*NAMES, "displaced")),
                "Fixed group",
            )
            continue
        z = r["partial"]
        gap = max(0.0, b["reduction"] - a["reduction"])
        target = max(a["target"], a["reduction"] + MID * gap)
        guard = max(0.0, a["prevention"])
        verify(
            z["alpha"] == MID
            and z["buffer"] == a["target"] == b["floor"]
            and z["k"] == b["reduction"]
            and z["gap"] == gap
            and z["target"] == target
            and z["guard"] == guard
            and all(z[key] == r[key] and z["h_" + key] == a[key] for key in NAMES),
            "Target identity",
        )
        verify(
            r["prevention"] >= guard - EPS and min(r[key] for key in NAMES) >= -EPS,
            "Predicted protection",
        )
        if z["outcome"] == "feasible":
            verify(
                a["reduction"] < target - EPS <= r["reduction"]
                and r["net"] > EPS
                and 0 < z["swaps"] <= min(r["quota"], r["eligible"] - r["quota"]),
                "Verified improvement",
            )
        else:
            verify(
                z["outcome"]
                in ("retained", "lp_blocked", "integer_blocked", "unresolved")
                and (z["outcome"] == "retained") == (r["reduction"] >= target - EPS)
                and z["swaps"] == 0
                and all(r[key] == a[key] for key in (*NAMES, "displaced")),
                "Fallback classification",
            )
        swaps += z["swaps"]
    return swaps


def check_pairs(data, comparisons):
    verify(
        set(comparisons) == {a + "-" + b for t, a, b in EDGES},
        "Initial schedule pairs",
    )
    for t, a, b in EDGES:
        left, right = data[a], data[b]
        pair = comparisons[a + "-" + b]
        verify(
            left["queues"][: t - 1] == right["queues"][: t - 1]
            and left["visits"][:t] == right["visits"][:t],
            "Shared actions",
        )
        for m in MONTHS[:t]:
            verify(
                all(
                    left[k + "_" + str(m)] == right[k + "_" + str(m)]
                    for k in (*PERIOD, "level", "below", "fall")
                )
                and (m == 6 or left[f"first_{m}"] == right[f"first_{m}"]),
                "Pre-switch histories",
            )
        strata = pair["strata"]
        total = strata["all"]
        verify(
            total["n"] == TEST
            and set(strata) == ({"all"} if t == 1 else {"all", "prior", "none"}),
            "Stratum names",
        )
        for k in ("advanced", "persistent"):
            verify(abs(total[k] / TEST - left[k] + right[k]) < 1e-12, "Paired rate")
        verify(
            all(
                len(pair[k]) == 4 - t and all(0 <= y <= TEST for y in pair[k])
                for k in ("different_orders", "different_requests")
            )
            and pair["different_requests"][0] == total["swaps"],
            "Divergence",
        )
        for r in strata.values():
            verify(
                0 < r["n"] <= TEST
                and 0 <= r["swaps"] <= r["n"]
                and max(abs(r[k]) for k in ("advanced", "persistent")) <= r["n"],
                "Stratum counts",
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
        check_pairs(data, row["comparisons"][name])
        verify(data["KHH"]["queues"][0] == data["KKK"]["queues"][0], "Common K")
        swaps = sum(
            check_partial(
                d,
                data["HHH"]["queues"][0][j],
                data["KKK"]["queues"][0][j],
                j,
                quotas(TEST, BUDGET)[0] // windows
                + int(j < quotas(TEST, BUDGET)[0] % windows),
            )
            for j, d in enumerate(data["JHH"]["queues"][0])
        )
        verify(
            swaps == row["comparisons"][name]["JHH-HHH"]["different_requests"][0],
            "Reassigned slots",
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
                        rule = "D" if arm == "D" else arm[t - 1]
                        count = k // windows + int(j < k % windows)
                        if rule == "J" and t == 1:
                            continue
                        if rule == "H" and t == 2:
                            grid = x["grid"][j]
                            prior_window(grid, count, "T", j, t)
                            check_protected(d, grid, j)
                        else:
                            prior_window(
                                d,
                                count,
                                ("F" if t == 1 else "T") if rule == "H" else rule,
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
            check_progression(x)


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
    names = [f"e5j-{i:02d}.json" for i in range(BLOCKS)]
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
