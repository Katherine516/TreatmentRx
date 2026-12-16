"""Optional figure using only the audited aggregate contrast table."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    with (folder / "contrasts.csv").open() as f:
        table = {
            (r["arm"], r["reference"], r["metric"]): r
            for r in csv.DictReader(f)
            if r["service"] == "base"
        }
    ink, gray = "#142e44", "#536a7b"
    colors = dict(D="#066f71", G="#964619")
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 5.2))
    fig.subplots_adjust(left=0.062, right=0.977, bottom=0.235, top=0.67, wspace=0.29)
    fig.text(
        0.046,
        0.914,
        "How should limited reassessments be allocated?",
        weight="bold",
        size=18,
        color=ink,
    )
    fig.text(
        0.047,
        0.839,
        "Changes versus random allocation at the same visit quotas. Higher is better in all three panels.",
        size=11,
        color=gray,
    )
    labels = {"D": "Oldest reports first (D)", "G": "Estimated benefit after costs (G)"}
    legend = [
        Line2D([0], [0], color=colors[k], marker=m, label=labels[k], lw=1.8)
        for k, m in (("D", "o"), ("G", "s"))
    ]
    fig.legend(
        handles=legend,
        loc="center left",
        bbox_to_anchor=(0.038, 0.766),
        frameon=False,
        ncol=2,
        fontsize=10,
    )
    for ax, metric, title, sign in zip(
        axes,
        ("value", "advanced", "function"),
        ("B24 gain", "Advanced disease reduction (pp)", "Function gain (0–3)"),
        (1, -100, 1),
    ):
        ax.axhline(0, color=gray, linewidth=0.9)
        ax.grid(axis="y", alpha=0.2)
        ax.set_title(title, fontsize=11, color=ink, weight="bold", pad=11)
        for arm, dx, shape in (("D", -0.04, "o"), ("G", 0.04, "s")):
            x, y, err = [], [], []
            for i, b in enumerate(("0.5", "1.0", "2.0")):
                r = table[arm + "-" + b, "C-" + b, metric]
                x.append(i + dx)
                y.append(sign * float(r["estimate"]))
                err.append(abs(sign) * (float(r["upper"]) - float(r["lower"])) / 2)
            ax.errorbar(
                x,
                y,
                yerr=err,
                capsize=4,
                elinewidth=1.35,
                lw=1.7,
                marker=shape,
                ms=6,
                color=colors[arm],
            )
        ax.set_xticks([0, 1, 2], ["0.5", "1", "2"])
        ax.set_xlim(-0.35, 2.35)
        ax.set_xlabel("Requests per starting patient", color=gray, labelpad=9)
        ax.tick_params(length=0, pad=5, labelsize=9, colors=gray)
        ax.spines[:].set_visible(False)
    fig.text(
        0.047,
        0.052,
        "Study E5   /   Synthetic base service   /   Intervals show paired 95% uncertainty over 20 cohorts.   pp = percentage points.",
        fontsize=9,
        color=gray,
    )
    fig.savefig(folder / "reassessment.png", dpi=160, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    plot(parser.parse_args().folder)
