"""Apply E5f criteria to independently verified, paired development blocks."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean

from e4_analysis.report import ci
from e5d.experiment import CELLS, MARGINAL, OBSERVED
from e5d_analysis.audit import GROUP_METRICS
from e5e_analysis.report import METRICS as PREVIOUS, screen
from e5f.experiment import ARMS, SCENARIOS
from selection_timing.snapshots import atomic, sha
from .audit import read

PAIRS = tuple(tuple(s) for s in "FD FK FT FJ RT FR JD KD TD RD TK".split())
METRICS = (
    *PREVIOUS,
    "low_visits",
    "depth",
    "ever_low",
    "early_low",
    "returned",
    "both",
    "progress_first",
    "same_visit",
    "decline_first",
)


def fallback(c):
    return c["ranking"] is None and not c.get("search", {}).get("improved", False)


def aggregate(rows):
    tables = defaultdict(list)
    for name in SCENARIOS:
        cases = [r["scenarios"][name] for r in rows]
        for arm in ARMS:
            keys = dict(service=name, arm=arm)
            items = [x[arm] for x in cases]
            cols = (*METRICS, "worse_D", "better_D")
            for r, item in zip(rows, items):
                tables["cohorts"].append(
                    dict(**keys, seed=r["training_seed"], **{k: item[k] for k in cols})
                )
            tables["policies"].append(
                dict(**keys, **{k: mean(x[k] for x in items) for k in cols})
            )
            if arm in ("K", "T", "F", "R"):
                for t in range(3):
                    windows = [d for x in items for d in x["queues"][t]]
                    cells = [c for d in windows for c in d["cells"]]
                    active = [c for c in cells if 0 < c["quota"] < c["eligible"]]
                    tables["queues"].append(
                        dict(
                            **keys,
                            month=6 * (t + 1),
                            windows=len(windows),
                            cells=len(cells),
                            flexible_cells=len(active),
                            fallback_cells=sum(fallback(c) for c in active),
                            grid_added_rankings=sum(c["extended"] for c in active)
                            if arm != "K"
                            else None,
                            buffer_changed=sum(c["buffer_changed"] for c in active)
                            if arm != "K"
                            else None,
                            forgone_floor=sum(
                                c["target"] > 0 and fallback(c) for c in active
                            )
                            if arm != "K"
                            else None,
                            prevention=sum(c["prevention"] for c in cells)
                            if arm != "K"
                            else None,
                            first=sum(
                                c["assigned"] for c in cells if c["cell"] % 2 == 0
                            ),
                            **{
                                k: sum(c[k] for c in cells)
                                for k in (
                                    "quota",
                                    "assigned",
                                    "displaced",
                                    "net",
                                    "reduction",
                                    "function",
                                )
                            },
                            max_access_error=max(
                                abs(c["assigned"] - c["quota"]) for c in cells
                            ),
                        )
                    )
        for arm, ref in PAIRS:
            key = dict(service=name, arm=arm, reference=ref)
            stats = {}
            for k in METRICS:
                stats[k] = ci(x[arm][k] - x[ref][k] for x in cases)
                tables["contrasts"].append(dict(**key, metric=k, **stats[k]))
            groups = {}
            for g in (*MARGINAL, *CELLS):
                pair = [(x[arm]["groups"][g], x[ref]["groups"][g]) for x in cases]
                groups[g] = {}
                for k in GROUP_METRICS:
                    effect = ci(a[k] - b[k] for a, b in pair)
                    groups[g][k] = effect
                    tables["groups"].append(
                        dict(
                            **key,
                            group=g,
                            metric=k,
                            members=sum(a["n"] for a, b in pair),
                            arm_mean=mean(a[k] for a, b in pair),
                            reference_mean=mean(b[k] for a, b in pair),
                            **effect,
                        )
                    )
                if g in OBSERVED:
                    m = groups[g]
                    tables["observed"].append(
                        dict(
                            **key,
                            group=g,
                            **{
                                k: m[k]["estimate"]
                                for k in (
                                    "request",
                                    "any_request",
                                    "advanced",
                                    "function",
                                    "value",
                                    "persistent",
                                )
                            },
                            request_lower=m["request"]["lower"],
                            reach_lower=m["any_request"]["lower"],
                            advanced_upper=m["advanced"]["upper"],
                        )
                    )
            if ref == "D":
                tables["screen"].append(dict(**key, **screen(stats, groups)))
    return tables


def diagnostics(rows, replay):
    grouped = defaultdict(list)
    searches = []

    def add(phase, service, arm, i, month, j, c):
        if "search" not in c:
            return
        s = c["search"]
        row = dict(phase=phase, service=service, arm=arm, month=month)
        for label, hit in (
            ("all_searched", True),
            ("fallback", not s["grid"]),
            ("positive_fallback", not s["grid"] and c["target"] > 0),
        ):
            if hit:
                grouped[(phase, service, arm, month, label)].append(row)
        row.update(
            block=i,
            window=j,
            **{
                k: c[k]
                for k in (
                    "cell",
                    "eligible",
                    "quota",
                    "target",
                    "ranking",
                    "displaced",
                    "reduction",
                    "function",
                    "prevention",
                )
            },
            **{k: v for k, v in s.items() if k != "relax"},
        )
        row.update(
            {
                "drop_" + k: s["relax"].get(k)
                for k in ("buffer", "function", "prevention")
            }
        )
        searches.append(row)

    for r in replay:
        for c in r["cells"]:
            add("replay", "base", "F", r["block"], c["month"], 0, c)
    for r in rows:
        for service, arms in r["scenarios"].items():
            for arm in ("F", "R"):
                for t, windows in enumerate(arms[arm]["queues"][:2], 1):
                    for w in windows:
                        for c in w["cells"]:
                            add("dev", service, arm, r["block"], 6 * t, w["window"], c)
    summary = []
    for (phase, service, arm, month, label), cells in grouped.items():
        row = dict(
            phase=phase,
            service=service,
            arm=arm,
            month=month,
            subset=label,
            cells=len(cells),
            slots=sum(c["quota"] for c in cells),
        )
        for key, values in (
            ("lp", ("positive", "infeasible", "no_gain", "unknown")),
            ("outcome", ("feasible", "lp_blocked", "integer_blocked", "unresolved")),
            (
                "mip",
                (
                    "integral_lp",
                    "within_gap",
                    "limited",
                    "skipped",
                    "infeasible",
                    "no_gain",
                    "unverified",
                    "unknown",
                ),
            ),
        ):
            for value in values:
                hits = [c for c in cells if c[key] == value]
                row[key + "_" + value] = len(hits)
                if key == "outcome":
                    row[value + "_slots"] = sum(c["quota"] for c in hits)
        for key in ("drop_buffer", "drop_function", "drop_prevention"):
            row[key] = sum(c[key] is True for c in cells) if phase == "replay" else None
        row.update(
            improved=sum(c["improved"] for c in cells),
            improved_slots=sum(c["quota"] for c in cells if c["improved"]),
            displaced=sum(c["displaced"] for c in cells),
            grid_net=sum(c["grid_net"] for c in cells),
            verified_net=sum(c["gain"] for c in cells),
            lp_residual_sum=sum(
                c["residual"] or 0 for c in cells if c["lp"] == "positive"
            ),
        )
        summary.append(row)
    return dict(searches=searches, feasibility=summary)


def export(folder, out, archive, replay):
    old, old_launch, old_end = read(replay, archive, "replay")
    rows, launch, end = read(folder, replay)
    tables = aggregate(rows)
    tables.update(diagnostics(rows, old))
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, table in tables.items():
        path = out / (name + ".csv")
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        hashes[path.name] = sha(path)
    primary = next(
        r for r in tables["screen"] if r["service"] == "base" and r["arm"] == "F"
    )
    atomic(
        out / "audit.json",
        dict(
            launch=launch,
            replay_launch=old_launch,
            replay_completed=old_end,
            verified_replay=len(old),
            replay_errors=[p.name for p in (replay / "errors").glob("*.json")],
            completed=end,
            hashes=hashes,
            report_sha=sha(Path(__file__)),
            checks_sha=sha(Path(__file__).with_name("audit.py")),
            verified_blocks=len(rows),
            development=primary,
            errors=[p.name for p in (folder / "errors").glob("*.json")],
            confirmation="hold",
            workflow_calibrated=False,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    export(args.folder, args.out, args.archive, args.replay)
