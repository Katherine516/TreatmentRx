"""Optional paired subgroup plot from verified E5d group contrasts."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    with (folder / "groups.csv").open() as f:
        rows = {
            (r["arm"], r["group"], r["metric"]): r
            for r in csv.DictReader(f)
            if r["service"] == "base" and r["reference"] == "D"
        }
    labels = {
        "older=0": "Age under 50",
        "older=1": "Age 50+",
        "comorbid=0": "No comorbidity",
        "comorbid=1": "Comorbidity",
        "fit=1": "Higher fitness",
        "fit=0": "Lower fitness",
        "slow_recovery=1": "Slow recovery*",
    }
    colors = {"J": "#94531f", "K": "#006e72"}
    ink = "#122f43"
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.8))
    fig.subplots_adjust(left=0.195, right=0.965, wspace=0.16, top=0.74, bottom=0.19)
    fig.text(
        0.043,
        0.91,
        "E5d restored access across observed groups. Progression remained uncertain.",
        fontsize=15.2,
        weight="bold",
        color=ink,
    )
    fig.text(
        0.043,
        0.845,
        "Each policy minus oldest reports first   /   20 paired synthetic cohorts   /   0.5 requests per starting patient",
        color="#476479",
        size=11,
    )
    for j, (metric, title) in enumerate(
        [
            ("any_request", "Reached at least once   ·   pp"),
            ("advanced", "Advanced disease at month 24   ·   pp"),
        ]
    ):
        ax = axes[j]
        ax.set_title(title, size=12, pad=11, loc="left", color=ink, weight="bold")
        ax.axvline(0, color="#718594", lw=1, ls="--")
        for y in (0, 2, 4, 6):
            ax.axhspan(y - 0.46, y + 0.46, color="#f0f5f7", zorder=-1)
        for i, g in enumerate(labels):
            for arm, offset in (("J", 0.16), ("K", -0.16)):
                r = rows[arm, g, metric]
                low, m, high = [
                    float(r[k]) * 100 for k in ("lower", "estimate", "upper")
                ]
                ax.errorbar(
                    m,
                    6 - i + offset,
                    xerr=[[m - low], [high - m]],
                    color=colors[arm],
                    lw=1.5,
                    fmt="s" if arm == "J" else "o",
                    ms=5,
                    capsize=2.5,
                )
        ax.set_ylim(-0.5, 6.5)
        ax.set_yticks(range(6, -1, -1))
        ax.set_yticklabels(list(labels.values()) if not j else [])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7, labelcolor=ink)
        ax.margins(x=0.09)
    legend = [
        Line2D([], [], color=colors[a], marker=m, label=label, lw=1.5)
        for a, m, label in (
            ("J", "s", "E5c joint ranking"),
            ("K", "o", "E5d subgroup constraints"),
        )
    ]
    fig.legend(
        handles=legend,
        loc="lower left",
        bbox_to_anchor=(0.032, 0.068),
        ncol=2,
        frameon=False,
        labelcolor=ink,
    )
    fig.text(
        0.043,
        0.034,
        "Paired 95% intervals in percentage points (pp). Lower progression is favorable.   *Hidden trait used only for evaluation.",
        fontsize=9.5,
        color="#476479",
    )
    fig.savefig(folder / "subgroups.png", dpi=165)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    plot(parser.parse_args().folder)
