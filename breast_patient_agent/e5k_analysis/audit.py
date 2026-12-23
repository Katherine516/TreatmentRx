"""Check paired paths, scenarios, identities, original controls and terminal measures."""

from __future__ import annotations

from math import isfinite

from e4_analysis.report import verify
from e5k.experiment import (
    ARMS,
    COUNTS,
    FOCUS,
    GROUP,
    MARGINAL,
    METRICS,
    REPS,
    SEEDS,
    SERVICES,
    TEST,
)
from e5k.run import TASKS, inputs, label, read
from selection_timing.snapshots import digest, sha


def check_outcome(x, control):
    verify(
        set(x) == set(METRICS) | {"groups"} and all(isfinite(x[k]) for k in METRICS),
        "Outcomes",
    )
    for m in METRICS:
        if m not in ("function", "value", "net"):
            verify(
                0 <= x[m] <= 1 and abs(x[m] * TEST - round(x[m] * TEST)) < 1e-8,
                "Event count",
            )
    verify(
        0 <= x["function"] <= 3
        and x["net"] <= x["value"]
        and x["onset_6"] == control["onset_6"]
        and x["during_wait"] <= x["advanced"]
        and max(COUNTS) / TEST <= x["any_request"] <= sum(COUNTS) / TEST,
        "Outcome ranges",
    )
    for key, terminal, months in [
        ("onset", "advanced", (6, 12, 18, 24)),
        ("first", "persistent", (12, 18, 24)),
    ]:
        verify(
            abs(sum(x[f"{key}_{m}"] for m in months) - x[terminal]) < 1e-12,
            "Event accounting",
        )
    verify(set(x["groups"]) == set(MARGINAL), "Group coverage")
    for group in x["groups"].values():
        verify(
            set(group) == set(GROUP)
            and all(isfinite(z) for z in group.values())
            and group["any_request"] <= group["request"] + 1e-12,
            "Marginal group outcomes",
        )


def check_block(row, source, i, name, archived):
    verify(
        (row["key"], row["seed"], row["source"], row["block"], row["service"])
        == (label(source, i, name), SEEDS[source] + 1000 * i, source, i, name),
        "Block identity",
    )
    verify(
        len(row["draws"]) == REPS and digest(row["draws"]) == row["checksum"],
        "Replicate checksum",
    )
    verify(
        set(row["requests"]) == set(row["control"]) == set(ARMS)
        and row["requests"]["KHH"] == row["requests"]["KKK"],
        "Initial selections",
    )
    verify(
        set(row["forecasts"]) == {"JHH", "KHH", "HHH"}
        and all(
            set(f) == set(FOCUS) and all(isfinite(v) for v in f.values())
            for f in row["forecasts"].values()
        ),
        "Forecast identity",
    )
    for arm, x in row["control"].items():
        check_outcome(x, row["control"]["D"])
        if arm == "JHH" and source == "e5i":
            continue
        old = archived[arm]
        verify(
            all(old[k] == x[k] for k in METRICS)
            and all(
                old["groups"][g][k] == x["groups"][g][k]
                for g in MARGINAL
                for k in GROUP
            ),
            "Original mismatch",
        )
    for rep, draw in enumerate(row["draws"]):
        verify(
            rep == draw["rep"] and set(draw["results"]) == set(ARMS),
            "Replicate sequence",
        )
        for x in draw["results"].values():
            check_outcome(x, row["control"]["D"])
    return tuple(r["stream"] for r in row["draws"])


def load(folder, archives):
    launch = read(folder / "launch.json")
    end = read(folder / "completed.json")
    verify(
        sha(folder / "launch.json") == end["launch_sha"]
        and launch["inputs"] == inputs(archives)
        and digest(launch["inputs"]) == launch["identity"] == end["identity"],
        "Input identity",
    )
    expected = {label(*task) + ".json" for task in TASKS}
    verify(
        set(end["records"])
        == expected
        == {p.name for p in (folder / "blocks").glob("*.json")},
        "Block set",
    )
    rows = []
    all_streams = set()
    for source in SEEDS:
        for i in range(20):
            archive = (
                archives
                / f"study-{source}-dev-v1"
                / "blocks"
                / f"{source}-{i:02d}.json"
            )
            data = read(archive)["result"]["scenarios"]
            common = None
            for name in SERVICES:
                file = folder / "blocks" / (label(source, i, name) + ".json")
                row = read(file)
                verify(
                    row["identity"] == end["identity"]
                    and sha(file) == end["records"][file.name],
                    "Block hash",
                )
                streams = check_block(row, source, i, name, data[name])
                if common is None:
                    verify(
                        len(set(streams)) == REPS and not set(streams) & all_streams,
                        "Repeated random streams",
                    )
                    all_streams.update(streams)
                    common = (streams, row["states"])
                else:
                    verify(
                        common == (streams, row["states"]), "Unpaired service models"
                    )
                rows.append(row)
    return rows, launch, end
