"""Plot the observed paired effects from the audited contrasts."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt

    with (folder / "contrasts.csv").open() as f:
        rows = {
            (r["arm"], r["metric"]): r
            for r in csv.DictReader(f)
            if r["service"] == "base" and r["reference"].startswith("D-")
        }
    ink = "#163246"
    fig, axes = plt.subplots(1, 3, figsize=(12, 5.35))
    fig.subplots_adjust(left=0.205, right=0.972, top=0.74, bottom=0.24, wspace=0.24)
    fig.text(
        0.035,
        0.91,
        "P reduced progression at both budgets. Only 0.5 showed a clear net gain.",
        fontsize=16,
        weight="bold",
        color=ink,
    )
    fig.text(
        0.035,
        0.837,
        "E5b    /    Each strategy minus oldest reports first    •    Paired means and 95% intervals across 20 simulated cohorts",
        color="#496578",
        fontsize=11,
    )
    metrics = [
        ("advanced", "Advanced disease", "percentage points  ·  lower is better", 100),
        ("net", "Net B24", "× 1,000  ·  higher is better", 1000),
        ("function", "Function", "0–3 scale  ·  higher is better", 1),
    ]
    for j, (k, title, unit, factor) in enumerate(metrics):
        ax = axes[j]
        ax.set_title(title, loc="left", color=ink, weight="bold", size=12, pad=10)
        ax.axvline(0, color="#708896", ls="--", lw=1)
        ax.axhspan(-0.48, 0.48, color="#edf3f6", zorder=-1)
        ax.set_yticks([3, 2, 1, 0])
        ax.set_yticklabels(
            [
                "G   Timely forecast",
                "V   Repeat forecast",
                "R   Reserve only",
                "P   Constrained",
            ]
            if j == 0
            else [],
            color=ink,
        )
        for i, a in enumerate("GVRP"):
            for b, off, color in (("0.5", 0.13, "#007567"), ("1.0", -0.13, "#b55227")):
                r = rows[f"{a}-{b}", k]
                mid, lo, hi = [
                    float(r[x]) * factor for x in ("estimate", "lower", "upper")
                ]
                label = (
                    b
                    + (" request" if b == "1.0" else " requests")
                    + " per starting patient"
                    if j == 0 and i == 0
                    else None
                )
                ax.errorbar(
                    mid,
                    3 - i + off,
                    xerr=[[mid - lo], [hi - mid]],
                    fmt="o" if b == "0.5" else "s",
                    ms=6,
                    color=color,
                    lw=1.7,
                    capsize=3,
                    label=label,
                )
        ax.set_xlabel(unit, fontsize=9, color="#496578", labelpad=7)
        ax.set_ylim(-0.5, 3.5)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6, labelcolor=ink)
        ax.tick_params(axis="x", labelsize=9)
    fig.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 0.03),
        frameon=False,
        ncol=2,
        labelcolor=ink,
    )
    fig.savefig(folder / "comparison.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    plot(parser.parse_args().folder)
