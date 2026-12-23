"""Plot exported Study E1 results. No dependency on the training environment."""

from __future__ import annotations

import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

DOC = Path(__file__).resolve().parents[1] / "docs"
PILOT, OUT = DOC / "e1_pilot", DOC / "e1_confirmation"
INK, MUTED = "#102e46", "#486477"
BLUE, GOLD = "#116e7e", "#aa4d1a"
PALE = "#d7e3ea"


def read(path):
    return json.loads(path.read_text())


def style(axis):
    axis.spines[:].set_visible(False)
    axis.tick_params(length=0, pad=6, labelsize=10, colors=MUTED)
    axis.set_axisbelow(True)


def compare(pilot, full):
    fig, axes = plt.subplots(2, 1, figsize=(10.8, 5.5))
    fig.subplots_adjust(left=0.19, right=0.74, top=0.79, bottom=0.20, hspace=0.86)
    fig.text(
        0.045,
        0.915,
        "What changed in 100 fresh cohorts?",
        fontsize=19,
        color=INK,
        weight="bold",
    )
    fig.text(
        0.045,
        0.855,
        "Mean paired differences in expected B24    /    97.5% paired t intervals    /    S1 simulation",
        fontsize=11,
        color=MUTED,
    )
    for ax, k, label, color in zip(
        axes,
        ["selection", "timing"],
        ["Treatment choice   ·   LG − SG", "Timing of advice   ·   LG − LR"],
        [GOLD, BLUE],
    ):
        style(ax)
        ax.grid(axis="x", color=PALE)
        ax.set_title(label, loc="left", color=INK, fontsize=12, weight="bold", pad=8)
        ax.axvline(0, lw=1.4, color=MUTED)
        for y, grp, c in [(1, pilot[k], MUTED), (0, full[k], color)]:
            low, high = grp["interval"]
            ax.plot([low, high], [y, y], lw=2.6, color=c)
            ax.plot([low, high], [y, y], "|", color=c, markersize=10)
            ax.scatter([grp["mean"]], [y], s=65, c=c, edgecolors="white", zorder=4)
            ax.text(
                1.04,
                y,
                f"{grp['mean']:+.6f}",
                va="center",
                transform=ax.get_yaxis_transform(),
                color=c,
                weight="bold",
                size=11,
            )
            ax.text(
                1.24,
                y,
                f"{grp['positive']}/{grp['positive'] + grp['negative'] + grp['tied']} positive",
                transform=ax.get_yaxis_transform(),
                va="center",
                size=9,
                color=MUTED,
            )
        ax.set(
            ylim=(-0.45, 1.45),
            yticks=[1, 0],
            yticklabels=["Pilot (20)", "Confirmation (100)"],
        )
        ax.margins(x=0.12)
        ax.xaxis.set_major_locator(MaxNLocator(6))
        ax.ticklabel_format(useOffset=False, style="plain", axis="x")
    fig.text(
        0.045,
        0.055,
        "Axes use different scales. Positive values favor the learned action (top) or the agent’s timing (bottom).",
        fontsize=10,
        color=MUTED,
    )
    fig.savefig(OUT / "comparison.png", dpi=170)
    plt.close(fig)


def workload(arms):
    fig, ax = plt.subplots(figsize=(10, 5.8))
    fig.subplots_adjust(left=0.12, right=0.955, bottom=0.21, top=0.79)
    fig.text(
        0.05,
        0.91,
        "How much advice did each policy give?",
        size=18,
        color=INK,
        weight="bold",
    )
    fig.text(
        0.05,
        0.85,
        "Gain over usual care on the synthetic B24 scale    /    100 training fits    /    90% clinician acceptance",
        color=MUTED,
        size=11,
    )
    style(ax)
    ax.grid(color=PALE, lw=0.7)
    offsets = {
        "U": (10, 3),
        "SG": (-62, 24),
        "LG": (25, 24),
        "LR": (20, -25),
        "SR": (-68, -20),
        "SA": (-38, -26),
        "LA": (-128, 5),
        "S-full": (-105, 9),
    }
    names = {
        "U": "Usual care",
        "SG": "SG",
        "LG": "LG",
        "SR": "SR",
        "LR": "LR",
        "SA": "SA",
        "LA": "LA · learned, eligible",
        "S-full": "Simple, full",
    }
    for k, (dx, dy) in offsets.items():
        x, y = arms[k]["offers"], arms[k]["vs_U"]["gain"]
        c = BLUE if k[0] == "L" else GOLD if k[0] == "S" else INK
        ax.scatter(
            [x], [y], color=c, marker="o" if k[0] == "L" else "s", s=55, zorder=3
        )
        ax.annotate(
            names[k],
            (x, y),
            xytext=(dx, dy),
            textcoords="offset points",
            color=c,
            weight="bold",
            size=10,
            arrowprops=dict(arrowstyle="-", color=c, lw=0.8),
        )
    ax.set(
        xlabel="Mean offers per starting patient",
        ylabel="Mean B24 gain",
        xlim=(-0.12, 4.06),
        ylim=(-0.0015, 0.038),
    )
    fig.text(
        0.05,
        0.052,
        "S = simple rule    L = learned action    G = agent timing    R = matched random timing    A = every eligible visit",
        color=MUTED,
        size=10,
    )
    fig.savefig(OUT / "workload.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    info = read(OUT / "audit.json")
    compare(read(PILOT / "audit.json")["contrasts"], info["summary"]["primary"])
    workload(info["summary"]["arms"])
