"""Recovery, visit substitutions, descriptive attribution and the frozen next phase."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from e5i_analysis.report import screen
from e5k.experiment import SEEDS, SERVICES
from e5l.experiment import ARMS, OPTIONS
from selection_timing.snapshots import atomic, sha

from .audit import VISITS, load
from .effects import AGE, DIRECTION, POPULATIONS, Cases, estimate, shapley, switches


def choose(table):
    """Select a diagnostic visit using only the locked HHH conditions."""
    candidates = []
    for a in OPTIONS:
        values = {}
        for svc in SERVICES:
            rows = {
                (r["group"], r["metric"]): r["estimate"]
                for r in table
                if r["source"] == "all"
                and r["service"] == svc
                and r["arm"] == a
                and r["reference"] == "HHH"
            }
            values[svc] = dict(
                reach=rows["slow", "any_request"],
                advanced=rows["slow", "advanced"],
                gap=rows["gap", "advanced"],
            )
        qualifies = all(
            v["reach"] > 0 and v["advanced"] < 0 and v["gap"] < 0
            for v in values.values()
        )
        candidates.append(dict(arm=a, qualifies=qualifies, **values))
    allowed = [r for r in candidates if r["qualifies"]]
    chosen = min(allowed or candidates, key=lambda r: r["base"]["advanced"])
    return dict(
        selected=chosen["arm"], diagnostic_only=not allowed, candidates=candidates
    )


def effect_tables(tables, cases, source, service, selected):
    fields = dict(source=source, service=service)
    controls = ("HHH",) if selected else ("HHH", "JHH")
    pairs = [(a, "DDD") for a in cases.arms if a != "DDD"]
    pairs.extend(
        (a, b) for b in controls for a in ([selected] if selected else switches(b))
    )
    if not selected:
        pairs.append(("JHH", "HHH"))
    for a, b in pairs:
        item = dict(**fields, arm=a, reference=b)
        stats = {}
        for g in POPULATIONS:
            stats[g] = {k: estimate(v) for k, v in cases.differences(a, b, g).items()}
            for k, v in stats[g].items():
                tables["effects"].append(dict(**item, group=g, metric=k, **v))
        if b == "DDD":
            groups = {
                group: {
                    k: estimate(x - cases.marginal[b][group][k]) for k, x in m.items()
                }
                for group, m in cases.marginal[a].items()
            }
            checks = screen(stats["all"], groups)
            protected = stats["slow"]["advanced"]["upper"] <= 0
            tables["screen"].append(
                dict(
                    **item,
                    **checks,
                    slow_advanced=protected,
                    extended=checks["passes"] and protected,
                )
            )
        elif a != "JHH":
            checks = dict(
                slow_reach=stats["slow"]["any_request"]["lower"] > 0,
                slow_advanced=stats["slow"]["advanced"]["upper"] < 0,
                gap_advanced=stats["gap"]["advanced"]["upper"] < 0,
            )
            tables["mechanism"].append(
                dict(
                    **item,
                    month=6 * (a.index("D") + 1),
                    **checks,
                    passes=all(checks.values()),
                )
            )
        if source not in ("all", "fresh") or (
            b == "DDD" and a not in (*controls, selected)
        ):
            continue
        for g in POPULATIONS:
            for metric, array in cases.flow_difference(a, b, g).items():
                for j, m in enumerate(VISITS):
                    tables["flow_effects"].append(
                        dict(
                            **item,
                            group=g,
                            month=m,
                            metric=metric,
                            **estimate(array[:, :, j]),
                        )
                    )
    if not selected:
        for policy in controls:
            for g in POPULATIONS:
                for metric in DIRECTION:
                    v = {a: cases.end[a, g][metric] for a in cases.arms}
                    for j, data in enumerate(shapley(v, policy)):
                        tables["attribution"].append(
                            dict(
                                **fields,
                                policy=policy,
                                group=g,
                                month=VISITS[j],
                                metric=metric,
                                **estimate(data),
                            )
                        )
    if source not in ("all", "fresh"):
        return
    for a in cases.arms:
        for g in POPULATIONS:
            for metric, array in cases.end[a, g].items():
                tables["outcomes"].append(
                    dict(**fields, arm=a, group=g, metric=metric, mean=array.mean())
                )
            for i, block in enumerate(cases.blocks):
                tables["cohorts"].append(
                    dict(
                        source=block["source"],
                        service=service,
                        block=block["block"],
                        seed=block["seed"],
                        slow=block["slow"],
                        arm=a,
                        group=g,
                        **{k: cases.end[a, g][k][i].mean() for k in DIRECTION},
                    )
                )
            if g == "gap":
                continue
            for j, m in enumerate(VISITS):
                tables["visits"].append(
                    dict(
                        **fields,
                        arm=a,
                        group=g,
                        month=m,
                        **{
                            k: v[:, :, j].mean()
                            for k, v in cases.visit[a, g].items()
                            if k not in AGE
                        },
                    )
                )


def aggregate(rows, selected):
    tables = defaultdict(list)
    arms = ARMS if not selected else ("DDD", "HHH", selected)
    for svc in SERVICES:
        for source in ("fresh",) if selected else ("all", *SEEDS):
            cases = Cases(
                [
                    r
                    for r in rows
                    if r["service"] == svc and source in ("all", r["source"])
                ],
                arms,
            )
            effect_tables(tables, cases, source, svc, selected)
    return tables


def export(raw, archives, out):
    rows, launch, end = load(raw, archives)
    selected = launch["inputs"]["selected"]
    tables = aggregate(rows, selected)
    decision = (
        choose(tables["effects"])
        if not selected
        else dict(
            selected=selected,
            supported=all(x["passes"] for x in tables["mechanism"]),
            extended=all(
                x["extended"] for x in tables["screen"] if x["arm"] == selected
            ),
        )
    )
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for key, table in tables.items():
        path = out / (key + ".csv")
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
        hashes[path.name] = sha(path)
    audit = dict(
        launch=launch,
        completed=end,
        hashes=hashes,
        rows={k: len(v) for k, v in tables.items()},
        analysis={p.name: sha(p) for p in Path(__file__).parent.glob("*.py")},
        decision=decision,
        confirmation="hold",
    )
    atomic(out / "audit.json", audit)
    if not selected:
        atomic(
            out / "selection.json",
            dict(
                **decision,
                replay_sha=sha(raw / "completed.json"),
                hashes={**hashes, "audit.json": sha(out / "audit.json")},
            ),
        )
    print(decision, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "archives", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    export(a.raw, a.archives, a.out)
