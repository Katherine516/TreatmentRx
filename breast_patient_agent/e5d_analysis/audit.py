"""Reject unpaired blocks, changed inputs, inconsistent access or incomplete flows."""

from __future__ import annotations

import json
import numpy as np

from e4_analysis.report import verify
from e5.experiment import COUNTS, OUTCOMES, GROUPS
from e5.policy import quotas
from e5c.policy import WEIGHTS
from e5d.experiment import (
    ARMS,
    SEED,
    BLOCKS,
    TRAIN,
    TEST,
    BUDGET,
    SCENARIOS,
    CELLS,
    MARGINAL,
    MONTHS,
)
from e5d.run import inputs
from selection_timing.snapshots import digest, sha

GROUP_METRICS = (*OUTCOMES, "request", "any_request", "persistent", "below_24")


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
            r["ranking"] is None or r["ranking"] in range(len(WEIGHTS)), "Weight choice"
        )
        if r["ranking"] is None:
            verify(
                r["displaced"] == 0
                and max(abs(r[key]) for key in ("function", "net", "reduction"))
                < 1e-10,
                "Fallback",
            )
        if arm == "K":
            verify(
                r["function"] >= -1e-10
                and r["net"] >= -1e-10
                and r["reduction"] + 1e-10 >= r["floor"] >= 0,
                "Local constraint",
            )
    if arm == "A":
        verify(len({r["ranking"] for r in rows}) <= 1, "Access-only common weights")
    for key in ("function", "net", "reduction"):
        verify(sum(r[key] for r in rows) >= -1e-9, "Overall predicted loss")


def check_groups(x, sizes):
    groups = x["groups"]
    verify(
        set(groups) == set(MARGINAL + CELLS)
        and {g: y["n"] for g, y in groups.items()} == sizes,
        "Groups",
    )
    for labels in [CELLS, *[(f"{g}=0", f"{g}=1") for g in GROUPS]]:
        verify(
            sum(groups[g]["n"] for g in labels) == TEST
            and min(groups[g]["n"] for g in labels) > 0,
            "Denominator",
        )
        for k in GROUP_METRICS:
            verify(
                abs(sum(groups[g][k] * groups[g]["n"] for g in labels) / TEST - x[k])
                < 1e-10,
                "Group averages",
            )
    if "cells" in x["queues"][0][0]:
        # Each person's first request contributes once to an even-numbered cell.
        cells = [r for q in x["queues"] for w in q for r in w["cells"]]
        for i, label in enumerate(CELLS):
            for k, ids in (("any_request", (2 * i,)), ("request", (2 * i, 2 * i + 1))):
                actual = sum(r["assigned"] for r in cells if r["cell"] in ids)
                verify(
                    abs(groups[label][k] * sizes[label] - actual) < 1e-8,
                    "First or repeat totals",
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
            check_groups(x, sizes)


def read(folder):
    manifest = folder / "launch.json"
    launch = json.loads(manifest.read_text())
    end = json.loads((folder / "completed.json").read_text())
    identity = digest(launch["inputs"])
    verify(
        launch["inputs"] == inputs()
        and identity == launch["identity"] == end["identity"]
        and sha(manifest) == end["launch_sha"],
        "Input identity",
    )
    names = [f"e5d-{i:02d}.json" for i in range(BLOCKS)]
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
