"""Verify frozen E4 inputs and records. Summarize by independent cohort seed."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from scipy.stats import t as student

from e4.experiment import ARMS, BLOCKS, SEED, TRAIN, TEST
from e4.policy import CLASS_LOSS, FUNCTION_MARGIN
from e4.run import inputs
from e4.simulation import DELAYS, WORLDS
from selection_timing.snapshots import digest, sha

METRICS = ("value","advanced","function","controlled","offers","accepted","changed","veto",
           "order","received","declined","regret_per_offer","absolute_contrast")
OUTCOMES = METRICS[:4]
CONTRASTS = ("BA","CA","DA","EA","FA","GA","HA","ED","FE","EB","DB","EC","HE","HG")


def verify(ok,message):
    if not ok:
        raise ValueError(message)


def validate(row, world, i):
    verify((row["world"],row["block"],row["n"],row["assessment"]) == (world,i,TRAIN,TEST), "Block")
    seed = SEED + 1000*i
    verify(row["training_seed"]==seed and row["assessment_seed"]==seed+1, "Split")
    verify(len(row["classes"])==256 and sum(row["classes"])==TEST, "Classes")
    arms = row["arms"]
    verify(set(arms)==set(ARMS), "Arms")
    for key,arm in arms.items():
        verify(0 <= arm["advanced"] <= 1 and 0 <= arm["controlled"] <= 1-arm["advanced"]+1e-12, "Disease")
        verify(0 <= arm["function"] <= 3 and 0 <= arm["value"] <= 1, "Domain")
        verify(abs(arm["value"] - arms["A"]["value"] - arm["gain"]) < 1e-12, "Difference")
        verify(0 <= arm["veto"] <= arm["offers"] <= 4 and arm["declined"] == 0, "F0 flow")
        verify(0 <= arm["accepted"] <= arm["offers"] and arm["order"] == arm["received"], "Acceptance")
        verify(0 <= arm["regret_per_offer"] <= arm["absolute_contrast"] + 1e-12, "Regret")
        verify(len(arm["class_gain_sum"])==256 and
               abs(sum(arm["class_gain_sum"])/TEST-arm["gain"]) < 1e-12, "Class weighting")
        verify(key=="H" or arm["veto"]==0, "Unexpected veto")
        verify(len(arm["groups"]) == 10, "Groups")
    for a,info in row["audits"].items():
        if "identical_to" in info:
            verify(a in ("E","F") and world!="S3" and info["identical_to"]=="B","Control")
        else:
            w = info["weights"]
            verify(info["forced"]+info["supported"] == 4*TRAIN, "Support")
            verify(len(w)==11 and min(w)>=0 and abs(sum(w)-1)<1e-10, "LS weights")
    if world == "S3":
        verify(set(row["delays"]) == set(map(str,DELAYS)), "Delay sweep")
        verify(set(row["choice"]) == {"F1","F2","F3"}, "Choice modes")
        for k in OUTCOMES:
            verify(row["delays"]["0"]["A"][k] == arms["G"][k], "Timely reference")
        for r in row["choice"].values():
            for item in r.values():
                verify(0<=item["received"]<=item["order"], "Receipt")
    else:
        verify(arms["A"]==arms["C"]==arms["G"] and arms["B"]==arms["E"]==arms["F"], "Control equivalence")
        verify(row["filters"]["learned_all"]["brier"]==0, "Timely filter error")


def load(folder):
    launch = json.loads((folder/"launch.json").read_text())
    finish = json.loads((folder/"completed.json").read_text())
    identity = digest(launch["inputs"])
    verify(identity == finish["identity"] == launch["identity"], "Identity")
    verify(finish["launch_sha"] == sha(folder/"launch.json"), "Launch hash")
    verify(launch["inputs"] == inputs(), "Sources or environment changed")
    verify(set(finish["records"])=={f"{w}-{i:02d}" for w in WORLDS for i in range(BLOCKS)}, "Coverage")
    runs = defaultdict(list)
    for i in range(BLOCKS):
        for w in WORLDS:
            label = f"{w}-{i:02d}"
            path = folder/"blocks"/(label+".json")
            verify(finish["records"][label]==sha(path), "Record digest")
            obj = json.loads(path.read_text())
            verify(obj["identity"] == identity and digest(obj["result"]) == obj["checksum"], "Result digest")
            row = obj["result"]
            validate(row,w,i)
            runs[w].append(row)
        for w in WORLDS:
            verify(runs[w][i]["classes"]==runs["S1"][i]["classes"],"Pairing")
        for k in OUTCOMES:
            verify(runs["S3"][i]["arms"]["G"][k]==runs["S1"][i]["arms"]["A"][k],"Timely replay")
    return runs,launch,finish


def ci(values):
    data = list(values)
    n = len(data)
    se = stdev(data)/math.sqrt(n)
    m = mean(data)
    dist = float(student.ppf(.975,n-1))*se
    return dict(n=n,estimate=m,se=se,lower=m-dist,upper=m+dist,positive=sum(x>1e-12 for x in data))


def decision(stats,group_min):
    result = dict(progression=stats["advanced"]["upper"]<=0,
                  function=stats["function"]["lower"]>=-FUNCTION_MARGIN,
                  value=stats["value"]["lower"]>0,subgroups=group_min > -CLASS_LOSS)
    return dict(**result,passes=all(result.values()),
                passes_zero_function=all(result.values()) and stats["function"]["lower"]>=0)


def aggregate(runs):
    tables = defaultdict(list)
    for w,rows in runs.items():
        counts = np.array([r["classes"] for r in rows]).sum(axis=0)
        verify(counts.sum()==BLOCKS*TEST, "Class denominator")
        for arm in ARMS:
            group_effects = []
            items = [r["arms"][arm] for r in rows]
            for r,item in zip(rows,items):
                tables["cohorts"].append(dict(world=w,arm=arm,seed=r["training_seed"],
                      **{k:item[k] for k in METRICS},gain=item["gain"],paired_mcse=item["mcse"]))
            class_sum = np.array([a["class_gain_sum"] for a in items]).sum(axis=0)
            loss = counts[(counts>0) & (class_sum <= -CLASS_LOSS*counts)].sum()/counts.sum()
            for group in items[0]["groups"]:
                for k in OUTCOMES:
                    stats = ci(a["groups"][group][k] for a in items)
                    if k=="value":
                        group_effects.append(stats["estimate"])
                    tables["groups"].append(dict(world=w,arm=arm,group=group,metric=k,**stats))
            tables["policies"].append(dict(world=w,arm=arm,**{k:mean(a[k] for a in items) for k in METRICS},
                 estimated_class_loss=loss,smallest_class=int(counts.min()),worst_group_gain=min(group_effects)))
            if arm != "A":
                diffs = {k:ci(a[k]-r["arms"]["A"][k] for a,r in zip(items,rows)) for k in OUTCOMES}
                tables["screen"].append(dict(world=w,arm=arm,**decision(diffs,min(group_effects)),
                   progression_upper=diffs["advanced"]["upper"],function_lower=diffs["function"]["lower"],
                   value_lower=diffs["value"]["lower"],worst_group_gain=min(group_effects)))
        for a,b in CONTRASTS:
            for k in OUTCOMES:
                tables["contrasts"].append(dict(world=w,arm=a,reference=b,metric=k,
                      **ci(r["arms"][a][k]-r["arms"][b][k] for r in rows)))
        for name in rows[0]["filters"]:
            metrics = {k:mean(r["filters"][name][k] for r in rows) for k in rows[0]["filters"][name]}
            tables["filters"].append(dict(world=w,method=name,**metrics))
        for row in rows:
            for a,info in row["audits"].items():
                if "weights" not in info:
                    continue
                tables["weights"].append(dict(world=w,block=row["block"],arm=a,
                    penalty=info["passes"][-1]["penalty"],fallback=info["passes"][-1]["fallback"],
                    **dict(zip(info["names"],info["weights"]))))
    for days in map(str,DELAYS):
        data = [r["delays"][days] for r in runs["S3"]]
        for a in ("A","C"):
            tables["delays"].append(dict(days=days,arm=a,**{k:mean(d[a][k] for d in data) for k in OUTCOMES},
                **{method:mean(d["filters"][method+"_all"]["brier"] for d in data)
                   for method in ("last","logistic","learned","known")},
                **ci(d[a]["gain"] for d in data)))
    for mode in ("F0","F1","F2","F3"):
        data = [r["arms"] if mode=="F0" else r["choice"][mode] for r in runs["S3"]]
        for a in ("A","H"):
            tables["choice"].append(dict(mode=mode,arm=a,
                **{k:mean(d[a][k] for d in data) for k in METRICS[:-2]},
                **ci(d[a]["value"]-d["A"]["value"] for d in data)))
    return tables


def export(folder,out):
    runs,launch,finish = load(folder)
    out.mkdir(exist_ok=True,parents=True)
    hashes = {}
    for name,rows in aggregate(runs).items():
        path = out/(name+".csv")
        with path.open("w",newline="") as handle:
            writer = csv.DictWriter(handle,fieldnames=list(rows[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        hashes[path.name] = sha(path)
    audit = dict(status="development",launch=launch,finished=finish,report_sha=sha(Path(__file__)),
                 hashes=hashes,retry_logs=[p.name for p in sorted((folder/"errors").glob("*.json"))])
    (out/"audit.json").write_text(json.dumps(audit,sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    export(args.folder,args.out)
