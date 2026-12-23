"""Render the S3 results from aggregate tables only. Requires matplotlib."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mtick

    def rows(name):
        with (folder / (name+".csv")).open() as f:
            return list(csv.DictReader(f))

    data = {(r["arm"], r["metric"]):r for r in rows("contrasts")
            if r["world"]=="S3" and r["reference"]=="A"}
    arms = ["C","B","D","E","F","H","G"]
    labels = ["C   Filter + simple","B   LS-11, last report","D   Filter + LS-11, history",
              "E   Filter + LS-11, persona","F   Known model + LS-11","H   E with outcome checks",
              "G   Timely reports + simple"]
    ink, green, red, gray = "#112d45","#067666","#ac4729","#577086"
    fig, axes = plt.subplots(1,3,figsize=(13.6,5.35), gridspec_kw={"width_ratios":[1,1,1]})
    fig.subplots_adjust(left=.217,right=.98,top=.72,bottom=.24,wspace=.22)
    fig.text(.035,.91,"How treatment policies performed with delayed reports",size=18,weight="bold",color=ink)
    fig.text(.035,.843,"Each point shows the mean change from simple advice on the latest available report (A).",
             size=11,color=gray)
    titles = ("B24 benefit","Advanced disease (pp)","Function (0–3)")
    for j,(ax,metric,title) in enumerate(zip(axes,("value","advanced","function"),titles)):
        ax.set_title(title,fontsize=12,color=ink,pad=15,weight="bold")
        scale = 100 if metric=="advanced" else 1
        ax.axvline(0,lw=1,color=gray,zorder=2)
        for i,arm in enumerate(arms):
            row = data[arm,metric]
            m,lo,hi = [scale*float(row[k]) for k in ("estimate","lower","upper")]
            direction = -1 if metric=="advanced" else 1
            color = gray if lo<=0<=hi else green if m*direction>0 else red
            if arm=="H":
                ax.axhspan(i-.45,i+.45,color="#edf2f6",zorder=0)
            ax.errorbar(m,i,xerr=[[m-lo],[hi-m]],color=color,fmt="o",ms=6,capsize=3,lw=1.8,zorder=3)
        ax.set_ylim(len(arms)-.5,-.5)
        ax.set_yticks(range(len(arms)),labels if not j else [""]*len(arms))
        ax.tick_params(axis="both",colors=ink,length=0,labelsize=10,pad=7)
        ax.grid(axis="x",alpha=.18)
        ax.spines[:].set_visible(False)
        ax.xaxis.set_major_locator(mtick.MaxNLocator(5))
        ax.set_xlabel("Lower is better" if j==1 else "Higher is better",color=gray,labelpad=10)
    fig.text(.035,.072,"Bars are 95% intervals across 20 paired training cohorts.  Green indicates improvement, rust indicates deterioration, and gray includes zero.",
             fontsize=9.3,color=gray)
    fig.text(.035,.032,"H is the primary comparison.  G changes information availability for both agent and clinician.  pp = percentage points.  Synthetic data only.",
             fontsize=9.3,color=gray)
    fig.savefig(folder/"e4_outcomes.png",dpi=165,facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    plot(parser.parse_args().folder)
