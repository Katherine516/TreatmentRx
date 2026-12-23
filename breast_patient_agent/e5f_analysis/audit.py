"""Reject unpaired blocks, changed inputs, inconsistent access or incomplete flows."""

from __future__ import annotations

import json
import numpy as np

from e4_analysis.report import verify
from e5.experiment import COUNTS
from e5.policy import quotas
from e5c.policy import WEIGHTS
from e5d.experiment import MONTHS
from e5d_analysis.audit import check_groups
from e5e.experiment import SEED as OLD
from e5f.experiment import ARMS, SEED, BLOCKS, TRAIN, TEST, BUDGET, SCENARIOS
from e5e.policy import EXTRA
from e5f.run import inputs
from selection_timing.snapshots import digest, sha


def check_search(r, arm, t):
    expected = (
        t <= 2
        and 0 < r["quota"] < r["eligible"]
        and (arm == "F" or (arm == "R" and r["ranking"] is None))
    )
    verify(("search" in r) == expected, "Search coverage")
    if not expected:
        return r["ranking"] is None
    s = r["search"]
    verify(
        s["grid"] == (r["ranking"] is not None) and 1 <= s["types"] <= r["eligible"],
        "Grid history",
    )
    verify(
        s["gain"] == r["net"]
        and s["gain"] >= s["grid_net"]
        and s["improved"] == (s["gain"] > s["grid_net"] + 1e-10),
        "Search gain",
    )
    verify(
        (s["grid_net"] > 1e-10) == s["grid"]
        and s["lp"] in ("positive", "no_gain", "unknown", "infeasible"),
        "Grid incumbent",
    )
    if s["bound"] is not None:
        verify(
            s["residual"] == max(0, s["bound"] - s["gain"])
            and (s["gain"] == 0 or s["gain"] <= s["bound"] + 1e-8),
            "LP bound",
        )
    fallback = not (s["grid"] or s["improved"])
    outcome = (
        "feasible"
        if not fallback
        else "lp_blocked"
        if s["lp"] in ("infeasible", "no_gain")
        else "integer_blocked"
        if s["mip"] in ("infeasible", "no_gain")
        else "unresolved"
    )
    verify(
        s["outcome"] == outcome and (r["displaced"] > 0) == (not fallback),
        "Feasibility status",
    )
    return fallback


def check_window(d, k, arm, j, t):
    verify(d["quota"] == k <= d["eligible"] and d.get("window", j) == j, "Window count")
    if arm in ("D", "J"):
        if arm == "J":
            verify(min(d["net"], d["function"], d["reduction"]) >= -1e-10, "J forecast")
        return
    rows = d["cells"]
    verify(len({x["cell"] for x in rows}) == len(rows), "Duplicate cell")
    verify(
        sum(r["eligible"] for r in rows) == d["eligible"]
        and sum(r["quota"] for r in rows) == k,
        "Cell totals",
    )
    for r in rows:
        verify(0 <= r["cell"] < 16 and (t > 1 or r["cell"] % 2 == 0), "Cell or repeat")
        verify(
            0 <= r["displaced"] <= r["assigned"] == r["quota"] <= r["eligible"],
            "Cell allocation",
        )
        verify(
            r["ranking"] is None
            or r["ranking"]
            in range(len(WEIGHTS) * (1 + len(EXTRA) if arm in ("T", "R", "F") else 1)),
            "Weight choice",
        )
        fallback = check_search(r, arm, t)
        if fallback:
            verify(
                r["displaced"] == 0
                and max(abs(r[key]) for key in ("function", "net", "reduction"))
                < 1e-10,
                "Fallback",
            )
        if arm in ("T", "R", "F"):
            verify(
                r["extended"]
                == (r["ranking"] is not None and r["ranking"] >= len(WEIGHTS)),
                "Grid flag",
            )
            verify(
                r["target"] >= 0
                and r["floor"] == (r["target"] if not fallback else 0.0),
                "Floor accounting",
            )
            verify(
                r["prevention"] >= -1e-10
                and (not fallback or abs(r["prevention"]) < 1e-10),
                "Sustained decline forecast",
            )

        if arm in ("K", "T", "R", "F"):
            verify(
                r["function"] >= -1e-10
                and r["net"] >= -1e-10
                and r["reduction"] + 1e-10 >= r["floor"] >= 0,
                "Local constraint",
            )
    for key in ("function", "net", "reduction"):
        verify(sum(r[key] for r in rows) >= -1e-9, "Overall predicted loss")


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
                        check_window(d, k // windows + int(j < k % windows), arm, j, t)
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
                and 0 <= x["returned"] <= x["early_low"] <= x["ever_low"] <= 1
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


def check_replay(row, i, archive):
    seed = OLD + 1000 * i
    verify(
        (row["block"], row["training_seed"], row["assessment_seed"])
        == (i, seed, seed + 1),
        "Replay seeds",
    )
    original = json.loads((archive / "blocks" / f"e5e-{i:02d}.json").read_text())[
        "result"
    ]["scenarios"]["base"]["T"]
    verify(row["matched"] == digest(original), "Replay history")
    verify(all(r["month"] in (6, 12) for r in row["cells"]), "Replay months")
    for t, k in enumerate(quotas(TEST, BUDGET)[:2], 1):
        window = original["queues"][t - 1][0]
        cells = [r for r in row["cells"] if r["month"] == 6 * t]
        check_window(dict(window, cells=cells), k, "F", 0, t)
        verify(len(cells) == len(window["cells"]), "Missing cell")
        for r, g in zip(cells, window["cells"]):
            verify(
                all(
                    r[key] == g[key]
                    for key in ("cell", "eligible", "quota", "target", "ranking")
                ),
                "Archived quota",
            )
            if "search" in r:
                s = r["search"]
                verify(
                    abs(s["grid_net"] - g["net"]) < 1e-10
                    and bool(s["relax"]) == (s["outcome"] == "lp_blocked"),
                    "Replay diagnostic",
                )


def read(folder, archive, phase="dev"):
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
        launch["phase"] == phase
        and launch["predecessor_sha"] == sha(archive / "completed.json")
        and launch["inputs"] == inputs()
        and identity == launch["identity"] == end["identity"]
        and sha(manifest) == end["launch_sha"],
        "Input identity",
    )
    names = [f"e5f-{i:02d}.json" for i in range(BLOCKS)]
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
        if phase == "dev":
            check(record["result"], i)
        else:
            check_replay(record["result"], i, archive)
        rows.append(record["result"])
    return rows, launch, end
