"""E5n cohort-first estimates and pre-specified screens."""

import argparse
from collections import defaultdict
from pathlib import Path

from e5i_analysis.report import screen
from e5k.experiment import SERVICES
from e5l_analysis.audit import VISITS
from e5l_analysis.effects import AGE, DIRECTION, POPULATIONS, Cases, estimate
from e5m.feasibility import write
from selection_timing.snapshots import atomic, sha
from .audit import load


def decisions(stats):
    tests = dict(
        reach=stats["slow"]["any_request"]["lower"] > 0,
        progression=stats["all"]["advanced"]["upper"] <= 0,
        net=stats["all"]["net"]["lower"] >= 0,
    )
    return dict(**tests, passes=all(tests.values()))


def analyze(tables, rows, service, rule):
    fields = dict(source="fresh", service=service)
    cases = Cases(rows, ("DDD", "HHH", "A", rule))
    for a, b in (
        ("HHH", "DDD"),
        ("A", "DDD"),
        (rule, "DDD"),
        (rule, "HHH"),
        (rule, "A"),
    ):
        item = dict(**fields, arm=a, reference=b)
        stats = {}
        for g in POPULATIONS:
            stats[g] = {k: estimate(v) for k, v in cases.differences(a, b, g).items()}
            for k, v in stats[g].items():
                tables["effects"].append(dict(**item, group=g, metric=k, **v))
            for metric, arr in cases.flow_difference(a, b, g).items():
                for j, m in enumerate(VISITS):
                    tables["flow_effects"].append(
                        dict(
                            **item,
                            group=g,
                            month=m,
                            metric=metric,
                            **estimate(arr[:, :, j]),
                        )
                    )
        if b == "DDD":
            groups = {
                g: {k: estimate(v - cases.marginal[b][g][k]) for k, v in data.items()}
                for g, data in cases.marginal[a].items()
            }
            checks = screen(stats["all"], groups)
            slow = stats["slow"]["advanced"]["upper"] <= 0
            other = stats["other"]["advanced"]["upper"] <= 0
            tables["screen"].append(
                dict(
                    **item,
                    **checks,
                    slow=slow,
                    other=other,
                    extended=checks["passes"] and slow and other,
                )
            )
        elif b == "HHH":
            tables["priority"].append(dict(**item, **decisions(stats)))
    for j, m in enumerate(VISITS):
        logs = [
            w
            for row in rows
            for d in row["draws"]
            if j or d["rep"] == 0
            for w in d["allocation"][j]
        ]
        tables["allocation"].append(
            dict(
                **fields,
                month=m,
                windows=len(logs),
                inactive=sum(w["moved"] == 0 for w in logs),
                unresolved=sum(w["status"] == "unresolved" for w in logs),
                **{
                    k: sum(w[k] for w in logs)
                    for k in logs[0]
                    if k not in ("status", "h")
                },
            )
        )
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


def export(raw, archives, out):
    rows, launch, end = load(raw, archives)
    rule = launch["inputs"]["selected"]
    tables = defaultdict(list)
    for svc in SERVICES:
        analyze(tables, [r for r in rows if r["service"] == svc], svc, rule)
    tests = {
        s: next(
            r["extended"]
            for r in tables["screen"]
            if r["arm"] == rule and r["service"] == s
        )
        and next(r["passes"] for r in tables["priority"] if r["service"] == s)
        for s in SERVICES
    }
    decision = dict(
        rule=rule, services=tests, qualified=all(tests.values()), confirmation="hold"
    )
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for k, table in tables.items():
        file = out / (k + ".csv")
        write(file, table)
        hashes[file.name] = sha(file)
    atomic(
        out / "audit.json",
        dict(
            launch=launch,
            completed=end,
            hashes=hashes,
            decision=decision,
            analysis={p.name: sha(p) for p in Path(__file__).parent.glob("*.py")},
            rows={k: len(v) for k, v in tables.items()},
        ),
    )
    print(decision)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for f in ("raw", "archives", "out"):
        p.add_argument(f, type=Path)
    a = p.parse_args()
    export(a.raw, a.archives, a.out)
