"""Create paired effect and forecast diagnostics from E5k CSV exports."""

import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
import numpy as np

INK = "#122f49"
MUTED = "#465d73"
TEAL = "#006f6a"
ORANGE = "#bd5118"
BLUE = "#4155af"
GRID = "#e1e8ed"


def rows(folder, table):
    with (folder / (table + ".csv")).open() as stream:
        return list(csv.DictReader(stream))


def note(fig, x, y, text, size=11, bold=False, color=INK):
    fig.text(
        x,
        y,
        text,
        va="center",
        fontsize=size,
        color=color,
        fontweight="bold" if bold else "normal",
    )


def clean(ax):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelsize=10, colors=MUTED)
    ax.set_axisbelow(True)


def summary(folder):
    def read(name):
        return {
            (r["source"], r["service"], r["arm"], r["metric"]): r
            for r in rows(folder, name)
            if r["reference"] == "HHH" and r["arm"] in ("KHH", "JHH")
        }

    stats, fc, hist = map(read, ("contrasts", "reliability", "historical"))
    fig = plt.figure(figsize=(12.2, 6.8), facecolor="white")
    note(
        fig,
        0.038,
        0.947,
        "STUDY E5k    /    REPEATED TRAJECTORIES    /    SYNTHETIC DEVELOPMENT",
        10,
        True,
        MUTED,
    )
    note(
        fig,
        0.038,
        0.872,
        "What changed when the same patients had 20 possible futures?",
        19,
        True,
    )
    note(
        fig,
        0.038,
        0.805,
        "Advanced outcomes per 10,000 starters compared with E5h. Negative values favor the month-6 change.",
        11.6,
    )
    keys = [("e5i", "base"), ("e5j", "base"), ("all", "base"), ("all", "rolling")]
    labels = ["E5i cohorts", "E5j cohorts", "All cohorts", "All cohorts"]
    for i, label in enumerate(labels):
        note(fig, 0.038, 0.59 - 0.103 * i, label, 11, i >= 2)
        note(
            fig,
            0.038,
            0.555 - 0.103 * i,
            ("Rolling deadlines" if i == 3 else "Batch service"),
            9,
            False,
            MUTED,
        )
    for col, (arm, title) in enumerate(
        (("KHH", "E5i   /   Full month-6 switch"), ("JHH", "E5j   /   Midpoint"))
    ):
        x = 0.20 + 0.41 * col
        note(fig, x, 0.699, title, 13, True)
        ax = fig.add_axes([x, 0.197, 0.285, 0.412])
        clean(ax)
        ax.set_ylim(-0.5, 3.5)
        ax.set_yticks([])
        ax.axvline(0, color=MUTED, lw=1)
        ax.grid(axis="x", color=GRID)
        ax.xaxis.set_major_locator(MaxNLocator(5))
        for i, (source, svc) in enumerate(keys):
            key = (source, svc, arm, "advanced")
            v = stats[key]
            mean, lo, hi = [float(v[q]) * 10000 for q in ("estimate", "lower", "upper")]
            y = 3 - i + 0.19
            ax.plot([lo, hi], [y, y], lw=2.8, solid_capstyle="round", color=TEAL)
            ax.scatter(mean, y, s=76, color=TEAL, edgecolor="white", zorder=4)
            ax.scatter(
                float(fc[key]["predicted"]) * 10000,
                y - 0.25,
                marker="^",
                s=57,
                color=BLUE,
                zorder=3,
            )
            if key in hist:
                ax.scatter(
                    float(hist[key]["original"]) * 10000,
                    y - 0.25,
                    s=44,
                    marker="D",
                    color=ORANGE,
                    zorder=4,
                )
            note(
                fig,
                x + 0.295,
                0.589 - 0.103 * i,
                f"{mean:+.2f}".replace("-", "−"),
                11,
                True,
                TEAL,
            )
        ax.margins(x=0.10)
    # Keep both policies on a common event scale.
    limits = np.array([a.get_xlim() for a in fig.axes])
    for axis in fig.axes:
        axis.set_xlim(limits[:, 0].min(), limits[:, 1].max())
    handles = [
        Line2D(
            [],
            [],
            marker=marker,
            ms=7,
            color=c,
            label=label,
            lw=2 if marker == "o" else 0,
        )
        for marker, c, label in (
            ("o", TEAL, "Repeated mean and paired 95% interval"),
            ("^", BLUE, "Month-6 forecast"),
            ("D", ORANGE, "Archived single run"),
        )
    ]
    fig.legend(
        handles=handles,
        loc="lower left",
        bbox_to_anchor=(0.029, 0.078),
        ncol=3,
        frameon=False,
        fontsize=10.5,
    )
    note(
        fig,
        0.038,
        0.047,
        "Each source contains 20 cohorts. The midpoint was introduced after E5i. Combined results average 40 cohorts, each with 20 new futures.",
        9.6,
        False,
        MUTED,
    )
    fig.savefig(folder / "comparison.png", dpi=180)
    plt.close(fig)


def forecasts(folder):
    data = rows(folder, "blocks")
    errors = rows(folder, "reliability")
    fig, axes = plt.subplots(2, 2, figsize=(11.8, 8.1))
    fig.subplots_adjust(
        left=0.10, right=0.95, top=0.76, bottom=0.16, hspace=0.50, wspace=0.27
    )
    note(
        fig,
        0.055,
        0.95,
        "STUDY E5k    /    FORECAST DIAGNOSTICS    /    BATCH SERVICE",
        10,
        True,
        MUTED,
    )
    note(
        fig,
        0.055,
        0.89,
        "Did forecasts identify which cohorts would benefit?",
        19,
        True,
    )
    note(
        fig,
        0.055,
        0.833,
        "Each dot represents one cohort. Both axes show differences from E5h in events per 10,000 starters.",
        11,
    )
    for col, (metric, endpoint) in enumerate(
        (("advanced", "advanced disease"), ("persistent", "sustained decline"))
    ):
        for row, (arm, policy) in enumerate(
            (("KHH", "Full switch"), ("JHH", "Midpoint"))
        ):
            ax = axes[row, col]
            clean(ax)

            def match(r):
                return (
                    r["metric"] == metric
                    and r["arm"] == arm
                    and r["reference"] == "HHH"
                    and r["service"] == "base"
                )

            d = next(r for r in errors if match(r) and r["source"] == "all")
            ax.set_title(
                f"{policy} · {endpoint}",
                color=INK,
                loc="left",
                fontsize=11.6,
                fontweight="bold",
            )
            ax.set_title(
                f"r = {float(d['r']):.2f}" if d["r"] else "r undefined",
                color=MUTED,
                loc="right",
                fontsize=10,
            )
            for src, c, shape in (("e5i", TEAL, "o"), ("e5j", ORANGE, "s")):
                subset = [r for r in data if match(r) and r["source"] == src]
                x, y = (
                    np.array(
                        [[float(r["predicted"]), float(r["realized"])] for r in subset]
                    ).T
                    * 10000
                )
                ax.scatter(
                    x,
                    y,
                    s=39,
                    c=c,
                    marker=shape,
                    alpha=0.83,
                    lw=0.6,
                    edgecolor="white",
                    zorder=4,
                )
            lo, hi = ax.get_xlim()
            bottom, top = ax.get_ylim()
            ax.plot([lo, hi], [lo, hi], ls="--", color=MUTED, lw=1.4)
            ax.set(xlim=(lo, hi), ylim=(min(lo, bottom), max(hi, top)))
            ax.grid(color=GRID)
            ax.yaxis.set_major_locator(MaxNLocator(5))
            if col == 0:
                ax.set_ylabel("Mean of 20 futures", color=MUTED)
            if row == 1:
                ax.set_xlabel("Month-6 forecast", color=MUTED)
    fig.legend(
        handles=[
            Line2D([], [], marker="o", color=TEAL, lw=0, label="E5i cohorts"),
            Line2D([], [], marker="s", color=ORANGE, lw=0, label="E5j cohorts"),
            Line2D([], [], color=MUTED, ls="--", label="Forecast equals repeated mean"),
        ],
        ncol=3,
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(0.045, 0.026),
    )
    fig.savefig(folder / "forecast.png", dpi=165)
    plt.close(fig)


if __name__ == "__main__":
    output = Path(sys.argv[1])
    summary(output)
    forecasts(output)
