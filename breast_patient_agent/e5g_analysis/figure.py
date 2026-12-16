"""Plot replay feasibility separately from paired effects on fresh histories."""

import argparse
import csv
from pathlib import Path


def plot(folder):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter, MaxNLocator

    def data(name):
        with (folder / (name + ".csv")).open() as f:
            return [r for r in csv.DictReader(f) if r["service"] == "base"]

    replay = [
        r
        for r in data("feasibility")
        if r["phase"] == "replay" and r["alpha"] == r["beta"]
    ]
    effects = {(r["effect"], r["metric"]): r for r in data("timing")}
    pairs = {(r["arm"] + r["reference"], r["metric"]): r for r in data("contrasts")}
    ink = "#173449"
    blue = "#3458a4"
    teal = "#00766c"
    orange = "#b04d24"
    fig = plt.figure(figsize=(14, 7.4), facecolor="white")
    fig.text(
        0.04,
        0.922,
        "E5g    /    Can both protections be retained, and when do outcomes change?",
        fontsize=18,
        weight="bold",
        color=ink,
    )
    fig.text(
        0.04,
        0.865,
        "Archived E5f queues     •     20 cohorts",
        fontsize=12,
        color=ink,
        weight="bold",
    )
    fig.text(
        0.46,
        0.865,
        "Fresh paired comparisons     •     20 new cohorts",
        fontsize=12,
        color=ink,
        weight="bold",
    )
    left = fig.add_axes([0.075, 0.285, 0.275, 0.46])
    for month, color in (("6", blue), ("12", teal)):
        for label, style in (("all", "-"), ("both_active", "--")):
            rows = sorted(
                (r for r in replay if r["month"] == month and r["subset"] == label),
                key=lambda r: float(r["alpha"]),
            )
            left.plot(
                [float(r["alpha"]) * 100 for r in rows],
                [100 * int(r["feasible"]) / int(r["cells"]) for r in rows],
                color=color,
                marker="o" if style == "-" else "s",
                ls=style,
                ms=5,
                lw=2,
                label="Month "
                + month
                + ("   all" if style == "-" else "   both active"),
            )
    left.set_ylim(0, 104)
    left.set_xticks([0, 25, 50, 75, 100])
    left.set_yticks([0, 25, 50, 75, 100])
    left.yaxis.set_major_formatter(PercentFormatter())
    left.xaxis.set_major_formatter(PercentFormatter())
    left.set_xlabel("Fraction of both forecast gains required", labelpad=10, color=ink)
    left.set_title(
        "Groups with verified assignments", loc="left", weight="bold", color=ink, pad=14
    )
    left.legend(
        ncol=2,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.215),
        frameon=False,
        fontsize=9,
        columnspacing=1.2,
    )
    left.grid(axis="y", alpha=0.22)
    left.tick_params(length=0, pad=8, labelcolor=ink)
    left.spines[:].set_visible(False)
    labels = [
        ("ET", "6 only vs T"),
        ("LT", "12 only vs T"),
        ("FT", "Both vs T"),
        ("interaction", "Interaction"),
        ("PD", "Joint vs D"),
        ("PK", "Joint vs K"),
        ("PT", "Joint vs T"),
        ("PF", "Joint vs F"),
    ]
    for i, (key, title, scale) in enumerate(
        (
            ("persistent", "Sustained decline", 10000),
            ("advanced", "Advanced disease", 10000),
            ("net", "Net benefit", 1000),
        )
    ):
        ax = fig.add_axes([0.465 + i * 0.177, 0.232, 0.15, 0.515])
        ax.set_title(title, fontsize=11, weight="bold", color=ink, pad=14)
        ax.axhspan(-0.5, 3.5, color="#eef6f6")
        ax.axvline(0, lw=1, color="#8b9ba4")
        for j, (contrast, name) in enumerate(labels):
            r = (effects if contrast == "interaction" else pairs)[contrast, key]
            mid, lo, hi = (scale * float(r[k]) for k in ("estimate", "lower", "upper"))
            ax.errorbar(
                mid,
                7 - j,
                xerr=[[mid - lo], [hi - mid]],
                fmt="D" if j == 3 else "o",
                color=orange if j == 3 else blue if j < 3 else teal,
                ms=5,
                capsize=3,
                lw=1.6,
            )
        ax.set_ylim(-0.5, 7.5)
        ax.set_yticks(range(7, -1, -1))
        ax.set_yticklabels([y for _, y in labels] if not i else [])
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.set_xlabel(
            "per 10,000   ↓" if i < 2 else "B24 × 1,000   ↑", color=ink, labelpad=8
        )
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6, labelcolor=ink, labelsize=9)
    fig.text(
        0.46,
        0.112,
        "D   Oldest first       K   E5d       T   E5e       F   E5f       Joint   E5g with fallback",
        color=ink,
        fontsize=10,
    )
    fig.text(
        0.04,
        0.047,
        "Base service. Dashed lines restrict to groups with two additional targets. Points show paired differences with 95% intervals. Arrows indicate favorable direction.",
        fontsize=10,
        color="#445e70",
    )
    fig.savefig(folder / "comparison.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    plot(parser.parse_args().folder)
