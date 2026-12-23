"""Audit development output and publish aggregate CSVs. No fitting."""
from __future__ import annotations

import argparse
import csv
import json
import math
import platform
from importlib.metadata import version
from pathlib import Path
from statistics import mean, stdev

from selection_timing.snapshots import ROOT, SUB, atomic, sha
from .timing import OUTPUT, BUDGETS, TOL
from .worlds import WORLDS


def check(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, records):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def audit_timing(data, out):
    blocks = data["blocks"]
    with (SUB / "docs/e1_pilot/paired.csv").open() as f:
        pilot = {r["fit"]: r for r in csv.DictReader(f)}
    check(len(blocks) == len(pilot) == len({b["sha256"] for b in blocks}) == 20
          and {b["label"] for b in blocks} == set(pilot), "Incomplete timing study")
    comparison, totals, groups = [], [], []
    max_error = 0.
    for block in blocks:
        fit, arms = block["label"], block["arms"]
        for name in ("U", "S-full", "SG", "LG"):
            check(abs(arms[name]["value"]-float(pilot[fit][name])) < 1e-10, "E1 replay failed")
        for name, arm in arms.items():
            check(abs(arm["controlled"]+arm["active"]+arm["advanced"]-1) < 1e-10, "Disease mass")
            check(abs(sum(arm["stage_offers"])-arm["offers"]) < TOL, "Offer count")
            if "-" in name and name != "S-full":
                key = name.split("-")[1]
                target = arms["SG"]["stage_offers"] if key in ("native", "shared") else [float(key)/4]*4
                check(len(arm["stage_offers"]) == len(target) == 4, "Visit count")
                max_error = max(max_error, max(abs(a-b) for a,b in zip(arm["stage_offers"],target)))
        comparison.append(dict(fit=fit, sha256=block["sha256"], offers=arms["SG"]["offers"],
                               **{k:arms[k]["value"] for k in ("SG","LG","rule-native","rule-shared",
                                                               "random-native","random-shared")}))
    check(max_error <= TOL, "Workload tolerance")
    for name in blocks[0]["arms"]:
        rows = [b["arms"][name] for b in blocks]
        keys = ("value","offers","accepted","changed","controlled","active","advanced","function","declines")
        totals.append(dict(arm=name, **{k:mean(r[k] for r in rows) for k in keys},
                           loss_vs_usual=mean(r["vs_U"]["loss"] for r in rows),
                           loss_vs_full=mean(r["vs_S-full"]["loss"] for r in rows)))
        for key in rows[0]["groups"]:
            g = [r["groups"][key] for r in rows]
            groups.append(dict(arm=name, group=key, weight=g[0]["weight"],
                               gain_vs_usual=mean(v["gain"] for v in g), loss_vs_usual=mean(v["loss"] for v in g)))
    for b in BUDGETS:
        for arm in ("rule", "random"):
            check(any(r["arm"] == f"{arm}-{b}" for r in totals), "Missing budget")
    paired = []
    for name in ("rule-native","rule-shared","random-native","random-shared","LG"):
        values = [r[name]-r["SG"] for r in comparison]
        paired.append(dict(arm=name, difference_vs_SG=mean(values), sd=stdev(values),
                           se=stdev(values)/math.sqrt(len(values)), wins=sum(v>1e-10 for v in values),
                           losses=sum(v < -1e-10 for v in values), minimum=min(values), maximum=max(values)))
    write(out/"timing.csv", totals)
    write(out/"subgroups.csv", groups)
    write(out/"fits.csv", comparison)
    write(out/"paired.csv", paired)
    return max_error


def audit_worlds(worlds, out):
    check(set(worlds) == set(WORLDS), "World coverage")
    rows, stages = [], []
    for world, result in worlds.items():
        arms = result["arms"]
        for name, a in arms.items():
            check(0 <= a["value"] <= 1 and 0 <= a["advanced"] <= 1 and 0 <= a["function"] <= 3, "Domain")
            rows.append(dict(world=world, arm=name, **a, gain_vs_simple=a["value"]-arms["simple"]["value"]))
        check(len(result["one_visit"]) == 4, "Missing decision")
        for t, stage in enumerate(result["one_visit"]):
            for name, v in stage.items():
                check(0 <= v["disagreement"] <= 1 and v["gain"] >= -1e-12, "Opportunity")
                stages.append(dict(world=world, month=6*t, information=name, **v))
    write(out/"worlds.csv", rows)
    write(out/"visits.csv", stages)


def audit_bridge(blocks, out):
    check(len(blocks) == 6 and {(b["world"],b["training_seed"]) for b in blocks} ==
          {(w,12612000+1000*i) for w in ("S1","S3") for i in range(3)}, "Missing bridge fits")
    rows = []
    for b in blocks:
        check(b["assessment_seed"] == b["training_seed"]+1 and b["n"] == 1000 and
              b["assessment"] == 8000, "Sample split")
        for key in ("audit", "history_audit"):
            audit = b[key]
            check(audit["supported"]+audit["forced"] == 4*b["n"], "Decision counts")
            for weights in audit["weights"].values():
                check(len(weights) == 11 and min(weights) >= 0 and abs(sum(weights)-1) < 1e-10, "Weights")
        check(set(b["arms"]) == {"ls11","history","four","single","nnls","equal","simple"}, "Missing comparator")
        for name, r in b["arms"].items():
            check(abs(r["value"]-b["arms"]["simple"]["value"]-r["gain"]) < 1e-12, "Paired gain")
            rows.append(dict(world=b["world"], seed=b["training_seed"], arm=name, **r))
    write(out/"bridge.csv", rows)
    atomic(out/"bridge_audit.json", [{k:v for k,v in b.items() if k != "arms"} for b in blocks])


def audit_choice(data, out):
    arms, flow = [], []
    for policy in ("usual","simple"):
        for mode in ("F0","F1","F2","F3"):
            r = data["policies"][policy][mode]
            arms.append(dict(policy=policy, mode=mode, n=data["n"], **{k:v for k,v in r.items() if k != "visits"}))
            check(len(r["visits"]) == 4, "Incomplete choice records")
            for v in r["visits"]:
                check(v["received_intensified"]+v["declined_intensification"] == v["ordered_intensified"]
                      and v["clinician_accepted"] <= v["offered"], "Flow imbalance")
                check(mode != "F0" or v["declined_intensification"] == 0, "Off switch")
                flow.append(dict(policy=policy, mode=mode, **v))
            for field in ("received","order"):
                key = "received_intensified" if field == "received" else "ordered_intensified"
                check(abs(sum(v[key] for v in r["visits"])/data["n"]-r[field]) < 1e-12, "Receipt count")
    write(out/"choice.csv", arms)
    write(out/"orders.csv", flow)


def export(folder, out):
    out.mkdir(parents=True, exist_ok=True)
    files = [folder/(name+".json") for name in ("timing","worlds","bridge","choice","veto")]
    timing, worlds, bridge, choice, veto = [json.loads(path.read_text()) for path in files]
    error = audit_timing(timing, out)
    audit_worlds(worlds, out)
    audit_bridge(bridge, out)
    audit_choice(choice, out)
    sensitivity = []
    for w in WORLDS:
        a = veto[w]["arms"]
        check(a["simple"] == worlds[w]["arms"]["simple"], "Changed veto reference")
        for name in ("history", "persona"):
            sensitivity.append(dict(world=w, arm=name,
                                     **{k:a[name][k]-a["simple"][k] for k in a[name]}))
    write(out/"progression_check.csv", sensitivity)
    sources = sorted(Path(__file__).parent.glob("*.py"))
    atomic(out/"audit.json", dict(status="exploratory", python=platform.python_version(),
           versions={k:version(k) for k in ("numpy","scipy","scikit-learn")},
           timing_fits=20, checked_against="docs/e1_pilot/paired.csv", max_error=error,
           tolerance=TOL, choice_seed=choice["seed"], inputs={p.name:sha(p) for p in files},
           sources={str(p.relative_to(ROOT)):sha(p) for p in sources},
           tables={p.name:sha(p) for p in sorted(out.glob("*.csv"))}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=OUTPUT)
    parser.add_argument("--output", type=Path, default=SUB/"docs/followup")
    args = parser.parse_args()
    export(args.input, args.output)
