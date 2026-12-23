"""Optional plot of the exact development screens from the audited tables."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    def rows(name):
        with (folder / f"{name}.csv").open() as f:
            return list(csv.DictReader(f))

    pairs = rows("fits")
    worlds = {(r["world"], r["arm"]): r for r in rows("worlds")}
    ink, green, red, gray = "#162D42", "#047767", "#A44423", "#586979"
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.3), gridspec_kw={"width_ratios":[1.45,1,1]})
    fig.subplots_adjust(left=.07, right=.98, bottom=.22, top=.74, wspace=.46)
    fig.text(.04,.92,"When to advise and what to choose", color=ink, size=17, weight="bold")
    fig.text(.04,.85,"Development simulations   /   B24 combines disease state and physical function at month 24",
             color=gray, size=10)
    a,b,c = axes
    a.set_title("Timing at matched volume", loc="left")
    a.axhline(0,color=gray,lw=.8)
    for row in pairs:
        delta = float(row["rule-native"])-float(row["SG"])
        a.scatter(float(row["offers"]),delta, color=green if delta>=0 else red,s=31)
    a.set_xlabel("Offers per patient")
    a.set_ylabel("Rule minus learned gate, B24")
    labels = sorted({w for w,arm in worlds})
    y = list(range(len(labels)))
    for ax,metric,title in ((b,"value","Change in B24"), (c,"advanced","Change in advanced share")):
        ax.set_title(title,loc="left")
        ax.axvline(0,color=gray,lw=.8)
        for arm,offset,color in (("history",-.15,gray),("persona",.15,green)):
            values = [float(worlds[w,arm][metric])-float(worlds[w,"simple"][metric]) for w in labels]
            ax.barh([v+offset for v in y],values,height=.28,color=color,
                    label="History" if arm=="history" else "History + persona")
        ax.set_yticks(y, labels)
        ax.invert_yaxis()
        ax.set_xlabel("vs simple advice at every visit")
    c.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="y" if ax==a else "x",alpha=.22)
        ax.tick_params(colors=gray,labelsize=9,length=0,pad=5)
        ax.spines[:].set_visible(False)
        ax.title.set_color(ink)
    fig.text(.07,.035,"One point per development fit",size=9,color=gray)
    b.legend(loc="upper left",bbox_to_anchor=(-.1,-.21),ncol=2,frameon=False,fontsize=9)
    fig.savefig(folder/"screens.png", dpi=170, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    plot(parser.parse_args().folder)
