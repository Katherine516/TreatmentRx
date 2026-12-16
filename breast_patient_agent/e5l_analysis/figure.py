"""Plot the archived single-visit contrasts and the separately locked check."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

INK = "#142e42"
BATCH = "#006e66"
ROLLING = "#9c4c10"
SUB = "#435f74"
PANELS = (
    (
        "slow",
        "any_request",
        "Reached at least once",
        "Slow recovery  ·  percentage points",
        100,
    ),
    ("slow", "advanced", "Progression", "Slow recovery  ·  per 10,000", 10000),
    ("other", "advanced", "Progression", "Other starters  ·  per 10,000", 10000),
    ("gap", "advanced", "Progression gap", "Slow minus other  ·  per 10,000", 10000),
)


def plot(replay, fresh, dest):
    selected = json.loads((replay / "selection.json").read_text())["selected"]
    if (
        json.loads((fresh / "audit.json").read_text())["decision"]["selected"]
        != selected
    ):
        raise ValueError("Different visit")
    data = {}
    for folder in (replay, fresh):
        with (folder / "effects.csv").open() as f:
            for r in csv.DictReader(f):
                if r["source"] in ("all", "fresh") and r["reference"] == "HHH":
                    data[folder, r["arm"], r["service"], r["group"], r["metric"]] = [
                        float(r[k]) for k in ("lower", "estimate", "upper")
                    ]
    plt.rcParams.update(
        {"font.family": "DejaVu Sans", "text.color": INK, "axes.unicode_minus": True}
    )
    fig, axes = plt.subplots(1, 4, figsize=(14, 5.6))
    fig.subplots_adjust(left=0.146, right=0.982, top=0.72, bottom=0.195, wspace=0.13)
    fig.text(
        0.024,
        0.91,
        "What changes when the oldest reports come first at one visit?",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.025,
        0.852,
        "Each row changes only the named visit of HHH. Points show the change at 24 months with paired 95% intervals.",
        fontsize=11,
        color=SUB,
    )
    labels = [
        "Month 6",
        "Month 12",
        "Month 18",
        f"Month {6 * (1 + selected.index('D'))}",
    ]
    for j, (ax, (group, metric, title, unit, scale)) in enumerate(zip(axes, PANELS)):
        ax.text(0, 1.088, title, transform=ax.transAxes, fontsize=12, weight="bold")
        ax.text(0, 1.02, unit, transform=ax.transAxes, fontsize=9, color=SUB)
        ax.axhspan(-0.48, 0.48, color="#eaf2f5")
        ax.axvline(0, color="#8293a1", lw=1)
        for i, a in enumerate(("DHH", "HDH", "HHD", selected)):
            folder = replay if i < 3 else fresh
            if j == 0:
                for offset, txt, size, weight in (
                    (0.09, labels[i], 11, "bold"),
                    (
                        -0.15,
                        ("Replay" if i < 3 else "Fresh") + "  ·  " + a,
                        9,
                        "normal",
                    ),
                ):
                    ax.text(
                        -0.58,
                        3 - i + offset,
                        txt,
                        transform=ax.get_yaxis_transform(),
                        fontsize=size,
                        weight=weight,
                        va="center",
                    )
            for svc, offset, color, mark in (
                ("base", 0.112, BATCH, "o"),
                ("rolling", -0.112, ROLLING, "s"),
            ):
                lo, y, hi = [x * scale for x in data[folder, a, svc, group, metric]]
                ax.errorbar(
                    y,
                    3 - i + offset,
                    xerr=[[y - lo], [hi - y]],
                    capsize=3,
                    lw=1.65,
                    color=color,
                    marker=mark,
                    markersize=5.5,
                )
        ax.set_ylim(-0.52, 3.52)
        ax.margins(x=0.10)
        ax.set_yticks([])
        ax.tick_params(axis="x", colors=SUB, length=0, pad=6, labelsize=9)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#e1e7ea", lw=0.75)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.legend(
        handles=[
            Line2D([], [], marker=m, color=c, label=s)
            for m, c, s in (("o", BATCH, "Batch"), ("s", ROLLING, "Rolling"))
        ],
        loc="lower left",
        bbox_to_anchor=(0.017, 0.034),
        frameon=False,
        ncol=2,
    )
    fig.text(
        0.255,
        0.067,
        "Higher reach and fewer events favor the change. The gap is signed. Each panel uses its own scale.",
        fontsize=10,
    )
    fig.text(
        0.025,
        0.025,
        "E5l   /   Synthetic development     •     40 replay cohorts and 20 fresh cohorts, each with 20 paired futures. Intervals use cohort means.",
        color=SUB,
        fontsize=9,
    )
    fig.savefig(dest, dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("replay", "fresh", "dest"):
        p.add_argument(field, type=Path)
    args = p.parse_args()
    plot(args.replay, args.fresh, args.dest)
