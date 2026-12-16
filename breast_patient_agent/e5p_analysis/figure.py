"""Make the comparison figure from exported E5p intervals."""

from pathlib import Path
import argparse
import csv
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

TEAL = "#00786d"
INK = "#18354a"
GRAY = "#526a7c"
RUST = "#b54b10"
BLUE = "#365e9d"


def plot(folder, out):
    with (folder / "effects.csv").open() as f:
        index = {
            (
                r["service"],
                r["vector"],
                r["policy"],
                r["contrast"],
                r["metric"],
                r["group"],
            ): r
            for r in csv.DictReader(f)
            if r["subset"] == "remaining"
        }
    fig, axes = plt.subplots(2, 3, figsize=(15, 8.8), sharex="col")
    fig.subplots_adjust(
        left=0.154, right=0.974, top=0.765, bottom=0.147, wspace=0.19, hspace=0.38
    )

    def title(x, y, s, size=11, color=INK, weight="normal"):
        fig.text(x, y, s, weight=weight, fontsize=size, color=color)

    title(
        0.024,
        0.935,
        "Does moving reassessment slots improve outcomes?",
        20,
        weight="bold",
    )
    title(
        0.024,
        0.883,
        "E5p    /    36 synthetic cohorts outside the pilot    •    3 paired futures per cohort    •    5,000 slots per schedule",
        12,
        GRAY,
    )
    columns = (
        ("Net B24 × 10,000   → better", (("net", "all", TEAL),)),
        (
            "Progression   ← fewer events",
            (("advanced_12", "all", BLUE), ("advanced", "all", RUST)),
        ),
        (
            "Month-24 progression by group",
            (("advanced", "slow", TEAL), ("advanced", "other", RUST)),
        ),
    )
    for i, (svc, name) in enumerate((("base", "Batch"), ("rolling", "Rolling"))):
        for j, (head, series) in enumerate(columns):
            ax = axes[i, j]
            ax.spines[:].set_visible(False)
            ax.axvline(0, color="#7c93a4", lw=1, ls="--")
            ax.axhspan(3.46, 4.54, color="#ecf3f7")
            ax.set_ylim(-0.55, 4.55)
            ax.set_yticks(
                [4, 3, 2, 1, 0],
                ["Oldest first at 6", "6 → 12", "6 → 18", "12 → 6", "18 → 6"]
                if not j
                else [""] * 5,
            )
            ax.tick_params(length=0, pad=7, labelsize=10, colors=GRAY, labelbottom=True)
            ax.grid(axis="x", lw=0.6, color="#e0e8ec")
            ax.set_axisbelow(True)
            ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
            if not i:
                ax.set_title(
                    head, fontsize=12, loc="left", color=INK, weight="bold", pad=15
                )
            if not j:
                ax.text(
                    -0.42,
                    1.025,
                    name,
                    fontsize=13,
                    weight="bold",
                    color=INK,
                    transform=ax.transAxes,
                )
            if j:
                names = (
                    ("By month 12", "By month 24")
                    if j == 1
                    else ("Slow recovery", "Other")
                )
                ax.legend(
                    [
                        Line2D([], [], marker="o", color=color, lw=1.4)
                        for _, _, color in series
                    ],
                    names,
                    loc="upper center",
                    bbox_to_anchor=(0.5, -0.108),
                    ncol=2,
                    frameon=False,
                    fontsize=9.5,
                )
            for k, v in enumerate(("equal", "6to12", "6to18", "12to6", "18to6")):
                a, c = ("CW", "capacity") if k else ("DCW", "priority")
                for m, (metric, g, color) in enumerate(series):
                    row = index[svc, v, a, c, metric, g]
                    mid, lo, hi = [
                        float(row[key]) * 10000
                        for key in ("estimate", "lower", "upper")
                    ]
                    ax.errorbar(
                        mid,
                        4 - k + (0.126 - 0.252 * m if j else 0),
                        xerr=[[mid - lo], [hi - mid]],
                        fmt="o",
                        ms=5.5,
                        color=color,
                        capsize=3,
                        lw=1.65,
                    )
    title(
        0.024,
        0.044,
        "Shaded rows change only month-6 priority. Arrows move 100 slots between months with CW at all visits. Each row compares with equal-capacity CW.",
        10.2,
        GRAY,
    )
    title(
        0.024,
        0.017,
        "Points show paired mean differences with 95% intervals. Progression is measured per 10,000 starters or per 10,000 members of each recovery group.",
        10.2,
        GRAY,
    )
    fig.savefig(out, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    plot(**vars(p.parse_args()))
