"""Plot E5o exported estimates with Matplotlib, independently of replay dependencies."""

import argparse
import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

INK = "#163449"
GRAY = "#47647a"
TEAL = "#00766f"
RUST = "#ae4d12"
SERVICES = ("base", "rolling")
LABELS = ("Batch", "Rolling")


def plot(folder, out):
    def table(name):
        with (folder / (name + ".csv")).open() as f:
            return [r for r in csv.DictReader(f) if r["subset"] == "remaining"]

    fx = {
        (r["service"], r["contrast"]): r
        for r in table("effects")
        if r["metric"] == "net"
    }
    fixed = {(r["service"], r["assignment"], r["model"]): r for r in table("fixed")}
    fig, axes = plt.subplots(1, 3, figsize=(15.6, 6))
    fig.subplots_adjust(left=0.081, right=0.978, top=0.72, bottom=0.24, wspace=0.52)

    def title(x, y, s, size=11, weight="normal", color=INK):
        fig.text(x, y, s, fontsize=size, fontweight=weight, color=color)

    title(
        0.022,
        0.91,
        "Does a better forecast lead to a better reassessment schedule?",
        19,
        "bold",
    )
    title(
        0.022,
        0.84,
        "E5o   /   36 archived synthetic cohorts outside the pilot   •   Three paired futures each   •   All panels show net B24 × 1,000",
        11,
        color=GRAY,
    )
    for ax in axes:
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6, labelsize=10, colors=GRAY)
        ax.grid(axis="x", color="#e2ebef")
        ax.set_axisbelow(True)
        ax.axvline(0, color="#90a7b4", lw=1)
    ax = axes[0]
    ax.set_title(
        "1    Month 18, same assignments",
        loc="left",
        fontsize=12,
        color=INK,
        weight="bold",
        pad=17,
    )
    for i, v in enumerate(SERVICES):
        values = fixed[v, "OR", "O"], fixed[v, "OR", "C"]
        for j, x in enumerate(
            [
                float(values[0]["predicted"]),
                float(values[1]["predicted"]),
                float(values[0]["realized"]),
            ]
        ):
            y = 6 - i * 4 - j
            ax.barh(y, x * 1000, color=[GRAY, TEAL, RUST][j], height=0.61)
            ax.text(
                x * 1000 + 0.018,
                y,
                f"{x * 1000:.2f}",
                va="center",
                fontsize=10,
                color=INK,
            )
    ax.set_yticks([6, 5, 4, 2, 1, 0], ["Original", "Corrected", "Realized"] * 2)
    ax.set_ylim(-0.6, 7.75)
    ax.margins(x=0.22)
    for y, s in [(7.1, "Batch"), (3.1, "Rolling")]:
        ax.text(0, y, s, weight="bold", fontsize=10, color=INK)
    for ix, (ax, head, names, labels) in enumerate(
        (
            (
                axes[1],
                "2    Full path vs oldest first",
                ["OR-DDD", "OW-DDD", "CR-DDD", "CW-DDD"],
                ["Original · R", "Original · W", "Corrected · R", "Corrected · W"],
            ),
            (
                axes[2],
                "3    Full-path factorial effects",
                ["correction", "search", "interaction", "CW-OR"],
                ["Forecast", "Search", "Interaction", "Both vs OR"],
            ),
        )
    ):
        ax.set_title(head, fontsize=12, loc="left", weight="bold", color=INK, pad=17)
        for i, v in enumerate(SERVICES):
            for j, key in enumerate(names):
                r = fx[v, key]
                x, lower, h = [
                    1000 * float(r[k]) for k in ("estimate", "lower", "upper")
                ]
                ax.errorbar(
                    x,
                    3 - j + 0.12 - i * 0.24,
                    xerr=[[x - lower], [h - x]],
                    fmt="o",
                    color=[TEAL, RUST][i],
                    ms=6,
                    lw=1.8,
                    capsize=3,
                )
        ax.set_yticks(range(3, -1, -1), labels)
        ax.set_ylim(-0.55, 3.55)
        ax.locator_params(axis="x", nbins=5)
        if ix == 0:
            ax.axvline(1, ls="--", lw=1.3, color=GRAY)
            ax.text(1, 3.36, "Target", ha="right", fontsize=9, color=GRAY)
            ax.set_xlim(right=max(1.06, ax.get_xlim()[1]))
    fig.legend(
        [Line2D([], [], color=c, marker="o") for c in (TEAL, RUST)],
        LABELS,
        loc="lower left",
        bbox_to_anchor=(0.37, 0.11),
        ncol=2,
        frameon=False,
        fontsize=10,
    )
    title(0.022, 0.14, "Fixed OR switches vs local oldest first", 10, color=GRAY)
    title(0.605, 0.14, "Points show means with paired 95% intervals", 10, color=GRAY)
    title(
        0.022,
        0.052,
        "R = restricted search. W = best verified result from both searches. Main effects average over the other factor. The interaction is the difference in search effects.",
        10,
        color=GRAY,
    )
    fig.savefig(out, dpi=165)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    plot(**vars(p.parse_args()))
