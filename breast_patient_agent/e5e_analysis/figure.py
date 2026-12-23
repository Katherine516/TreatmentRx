"""Base paired development intervals, with fixed decision thresholds."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    with (folder / "contrasts.csv").open() as f:
        data = {
            (r["arm"], r["metric"]): r
            for r in csv.DictReader(f)
            if r["service"] == "base" and r["reference"] == "D"
        }
    fig, axes = plt.subplots(1, 4, figsize=(13.2, 5.45))
    fig.subplots_adjust(left=0.185, right=0.978, top=0.705, bottom=0.235, wspace=0.22)
    ink = "#193547"
    fig.text(
        0.035,
        0.90,
        "E5e   /   What changed at the same reassessment workload?",
        color=ink,
        fontsize=17,
        weight="bold",
    )
    fig.text(
        0.035,
        0.82,
        "Each policy minus oldest reports first     •     20 paired synthetic cohorts     •     95% intervals     •     Base service",
        color="#455e71",
        fontsize=11.5,
    )
    panels = [
        ("persistent", "Sustained decline", "per 10,000", 10000, 0),
        ("advanced", "Advanced disease", "per 10,000", 10000, 0),
        ("function", "Mean function", "score × 1,000", 1000, 0),
        ("net", "Net benefit", "B24 × 1,000", 1000, 1),
    ]
    names = {
        "J": "J   E5c joint ranking",
        "A": "A   Access control",
        "Z": "Z   Zero buffer",
        "K": "K   E5d buffered",
        "T": "T   E5e trajectory",
    }
    for i, (ax, (key, title, unit, scale, target)) in enumerate(zip(axes, panels)):
        ax.set_title(title, loc="left", color=ink, weight="bold", size=11.7, pad=11)
        ax.axhspan(-0.47, 0.47, color="#e5f4f2", zorder=-1)
        ax.axvline(0, color="#8194a2", lw=1.0)
        if target:
            ax.axvline(target, color="#ab5c2d", ls="--", lw=1.5)
        for j, arm in enumerate(names):
            row = data[arm, key]
            m, low, high = [
                float(row[k]) * scale for k in ("estimate", "lower", "upper")
            ]
            color = {"T": "#006c64", "K": "#904723", "J": "#335b95"}.get(arm, "#627988")
            ax.errorbar(
                m,
                4 - j,
                xerr=[[m - low], [high - m]],
                fmt="o" if arm != "T" else "D",
                color=color,
                ms=6.2,
                capsize=3,
                lw=1.75,
            )
        ax.set_ylim(-0.5, 4.5)
        ax.set_yticks(range(4, -1, -1))
        ax.set_yticklabels(list(names.values()) if not i else [])
        ax.tick_params(length=0, pad=6, labelcolor=ink, labelsize=10)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.set_xlabel(
            unit + "   ·   " + ("lower better" if i < 2 else "higher better"),
            fontsize=9.5,
            color="#445d70",
            labelpad=8,
        )
        ax.spines[:].set_visible(False)
        ax.margins(x=0.085)
    fig.text(
        0.035,
        0.052,
        "Sustained decline means two consecutive follow-ups below starting function. The dashed line marks the +0.001 net benefit requirement.",
        size=10,
        color="#465e70",
    )
    fig.savefig(folder / "comparison.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    plot(p.parse_args().folder)
