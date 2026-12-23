"""Render the paired E5h development contrasts using the saved tables."""

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    with (folder / "contrasts.csv").open() as f:
        data = {
            (r["arm"] + r["reference"], r["metric"]): r
            for r in csv.DictReader(f)
            if r["service"] == "base"
        }
    ink, teal, orange, blue = "#16384b", "#007465", "#b74d27", "#37599b"
    fig = plt.figure(figsize=(13.6, 6.6))
    fig.text(
        0.035,
        0.91,
        "E5h    /    Protecting function at month 12",
        fontsize=20,
        color=ink,
        weight="bold",
    )
    fig.text(
        0.035,
        0.845,
        "Simulated differences per 10,000 starters across 20 paired cohorts     •     Base service     •     95% intervals",
        color="#486275",
        size=12,
    )
    contrasts = [
        ("HE", "H vs early only", blue),
        ("HF", "H vs full E5f", teal),
        ("HD", "H vs oldest first", teal),
        ("HK", "H vs E5d", orange),
    ]
    for i, (key, label) in enumerate(
        (("persistent", "Sustained decline"), ("advanced", "Advanced disease"))
    ):
        ax = fig.add_axes(
            [0.145, 0.285 + i * 0, 0.24, 0.455]
            if i == 0
            else [0.415, 0.285, 0.163, 0.455]
        )
        ax.set_title(label, loc="left", weight="bold", color=ink, pad=14, size=12)
        ax.axvline(0, color="#819ba8", lw=1)
        ax.axhspan(0.5, 1.5, color="#eaf5f3")
        for j, (pair, _, color) in enumerate(contrasts):
            x, lo, hi = (
                float(data[pair, key][k]) * 10000
                for k in ("estimate", "lower", "upper")
            )
            ax.errorbar(
                x,
                3 - j,
                xerr=[[x - lo], [hi - x]],
                color=color,
                fmt="o",
                ms=7,
                capsize=4,
                lw=1.8,
            )
        ax.set_yticks([3, 2, 1, 0])
        ax.set_yticklabels([x[1] for x in contrasts] if not i else [])
        ax.set_ylim(-0.5, 3.5)
        ax.set_xlabel("Fewer to the left", color=ink, labelpad=10)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.tick_params(length=0, pad=8, labelcolor=ink)
        ax.spines[:].set_visible(False)
    ax = fig.add_axes([0.665, 0.285, 0.30, 0.455])
    ax.set_title(
        "First sustained decline vs early only",
        loc="left",
        weight="bold",
        color=ink,
        pad=14,
        size=12,
    )
    ax.axhline(0, lw=1, color="#819ba8")
    for pair, dx, color, label in (
        ("FE", -0.17, orange, "Full E5f"),
        ("HE", 0.17, teal, "Protected H"),
    ):
        for i, k in enumerate(("first_18", "first_24", "persistent")):
            y = float(data[pair, k]["estimate"]) * 10000
            ax.bar(i + dx, y, width=0.30, color=color, label=label if i == 0 else None)
            ax.text(
                i + dx,
                y + (0.19 if y >= 0 else -0.19),
                f"{y:+.2f}",
                va="bottom" if y >= 0 else "top",
                ha="center",
                color=color,
                weight="bold",
                fontsize=10,
            )
    ax.set_xticks(range(3))
    ax.set_xticklabels(["Month 18", "Month 24", "Total"])
    ax.set_ylim(-3, 8.1)
    ax.set_yticks([-2, 0, 2, 4, 6, 8])
    ax.tick_params(length=0, pad=7, labelcolor=ink)
    ax.spines[:].set_visible(False)
    ax.legend(
        ncol=2,
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.085),
        fontsize=10,
    )
    fig.text(
        0.035,
        0.112,
        "H uses E5f at month 6, protected optimization at month 12 and E5e at month 18. Early only uses E5e at month 12.",
        size=11,
        color=ink,
    )
    fig.text(
        0.035,
        0.052,
        "Bars are point estimates. First events at month 12 were identical across the three timing arms. Sustained decline requires two consecutive visits below baseline.",
        size=9.8,
        color="#506777",
    )
    fig.savefig(folder / "comparison.png", dpi=155)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    plot(p.parse_args().folder)
