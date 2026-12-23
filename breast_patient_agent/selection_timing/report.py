"""Export aggregate E1 pilot figures, audit and tables. Requires matplotlib for plotting."""
import csv
import json
from pathlib import Path
import hashlib
import math
import statistics as st
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


ARMS = ["U", "S-full", "SA", "LA", "SR", "LR", "SG", "LG"]
INK, TEAL, ORANGE = "#142d46", "#007960", "#be531f"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path, data):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def figures(out, d, fits):
    fig, (left,right) = plt.subplots(1,2,figsize=(13,5.4), gridspec_kw={"width_ratios":[1,1.2]})
    fig.subplots_adjust(left=.10, right=.97, top=.76, bottom=.21, wspace=.38)
    fig.text(.025,.92,"Study E1   /   When did learned advice help?",size=18,weight="bold",color=INK)
    fig.text(.025,.855,"S1 simulation     •     20 independent fits of 1,000 patients     •     90% clinician acceptance",size=11,color=INK)
    for ax in (left,right):
        ax.spines[:].set_visible(False)
        ax.grid(axis="x" if ax==left else "y",color="#e0e7ee")
        ax.tick_params(length=0, pad=6, colors=INK)
        ax.set_axisbelow(True)
    left.set_title("Paired changes in B24",loc="left",color=INK,weight="bold")
    left.axvline(0, color=INK, lw=1)
    for i,(key,color) in enumerate([("selection",ORANGE),("timing",TEAL)]):
        a = d["contrasts"][key]
        y = 1-i
        points = [r[key] for r in fits]
        left.scatter(points, [y+.08+.019*j for j in range(len(points))],color=color,
                     s=12,alpha=.6,edgecolors="none")
        left.plot(a["interval"],[y,y],lw=3,c=color)
        left.plot(a["interval"],[y,y],"|",markersize=9,color=color)
        left.plot(a["mean"],y,"o",markersize=5,mec="white",color=color)
        left.text(a["mean"],y-.20,f'{a["mean"]:+.6f}',ha="center",color=color,weight="bold")
    left.set(ylim=(-.45,1.52),yticks=[0,1],yticklabels=["Timing","Selection"],
             xlabel="Mean difference in expected B24",xlim=(-.0018,.0078))
    right.set_title("Benefit and frequency of advice",loc="left",color=INK,weight="bold")
    offsets = {"U":(7,0),"SG":(-45,10),"LG":(8,10),"LR":(9,-13),"SR":(-46,-7),
               "SA":(-46,-18),"LA":(-42,-3),"S-full":(-70,8)}
    for name in ARMS:
        arm = d["arms"][name]
        x,y = arm["offers"],arm["vs_U"]["gain"]
        color = TEAL if name[0]=="L" else ORANGE if name[0]=="S" else INK
        right.scatter([x],[y],color=color,marker="o" if name[0]=="L" else "s",s=44)
        right.annotate(name,(x,y),xytext=offsets[name],textcoords="offset points",color=color,
                       weight="bold",size=9,arrowprops=dict(arrowstyle="-",color=color,alpha=.7))
    right.set(xlabel="Mean offers per starting patient",ylabel="B24 gain over usual care",
              xlim=(-.15,4.05),ylim=(-.002,.038))
    fig.text(.025,.045,"Each small dot represents a fit. Bars show 97.5% paired t intervals.     S = simple, L = learned, A = every eligible visit, R = random, G = agent gate.",size=9,color=INK)
    fig.savefig(out/"pilot.png", dpi=170)
    plt.close(fig)


def export(folder, out):
    d = read(folder/"summary.json")
    manifest = read(folder/"evaluation.json")
    if not d["integrity"]["passed"] or d["manifest_sha256"] != sha(folder/"evaluation.json"):
        raise ValueError("Unverified pilot")
    fits, checks, files = [], {}, {}
    for name, h in sorted(manifest["fits"].items()):
        if sha(folder/"fits"/(name+".json")) != h:
            raise ValueError("Stale fit")
        if "-fixture-" in name:
            path = folder/"checks"/(name+".json")
            block = read(path)
            tests = [v for k in ("checks","changes","secondary") for v in block[k].values()]
            if not all(v["passed"] for v in tests):
                raise ValueError("Unexpected fixture failure")
            checks[name] = dict(n=block["n"], tests=len(tests),
                                max_abs_z=max(abs(v["error"])/v["se"] for v in tests if v["se"]>0))
        else:
            path = folder/"records"/(name+".json")
            r = read(path)
            v = {k:r["arms"][k]["value"] for k in ARMS}
            a = r["arms"]["LG"]
            fits.append(dict(fit=name, **v, selection=v["LG"]-v["SG"], timing=v["LG"]-v["LR"],
                             gated_offers=a["offers"], disagreeing_offers=sum(a["disagreement"]),
                             workload_timing=v["LG"]-r["arms"]["L-matched"]["value"]))
        files[str(path.relative_to(folder))] = sha(path)
    if len(fits)!=20 or len(checks)!=3:
        raise ValueError("Incomplete experiment")
    for k in ("selection","timing"):
        values = [x[k] for x in fits]
        if (abs(st.mean(values)-d["contrasts"][k]["mean"])>1e-12 or
            math.ceil((3.523*1.2*st.stdev(values)/.001)**2)!=d["sizing"]["raw"][k]):
            raise ArithmeticError("Contrast or sizing discrepancy")
    out.mkdir(parents=True,exist_ok=True)
    table(out/"paired.csv",fits)
    table(out/"arms.csv",[dict(policy=k, **{key:v for key,v in a.items() if isinstance(v,(float,int))},
                             **{key+"_"+m:x for key in ("vs_U","vs_S-full") for m,x in a[key].items()})
                          for k,a in d["arms"].items()])
    table(out/"subgroups.csv",[dict(policy=k,group=g,**v) for k in ARMS for g,v in d["arms"][k]["groups"].items()])
    table(out/"visits.csv",[dict(policy=k,month=6*i,**{q:x[i] for q,x in d["arms"][k].items() if isinstance(x,list)})
                             for k in ARMS for i in range(4)])
    figures(out,d,fits)
    audit = dict(manifest=manifest, training=read(folder/"training.json"), files=files, checks=checks,
                 summary_sha256=sha(folder/"summary.json"), report_sha256=sha(Path(__file__)),
                 integrity=d["integrity"], contrasts=d["contrasts"], sizing=d["sizing"],
                 acceptance=d["acceptance"], unmatched=d["unmatched"], matplotlib=matplotlib.__version__)
    (out/"audit.json").write_text(json.dumps(audit,sort_keys=True,indent=2)+"\n")


if __name__ == "__main__":
    export(Path(sys.argv[1]),Path(sys.argv[2]))
