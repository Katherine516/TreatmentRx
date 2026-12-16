"""Generate the E5i comparison figure from the published paired estimates."""

import csv
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt  # noqa: E402


def draw(folder):
    def estimates(table, label):
        with (folder / (table + ".csv")).open() as source:
            return {
                (row[label], row["metric"]): [
                    float(row[k]) * 10000 for k in ("estimate", "lower", "upper")
                ]
                for row in csv.DictReader(source)
                if row["service"] == "base" and row.get("arm", "KHH") == "KHH"
            }

    effects = estimates("factorial", "effect")
    contrasts = estimates("contrasts", "reference")
    ink, muted = "#112f48", "#486077"
    figure = plt.figure(figsize=(12, 6.35), facecolor="white")

    def note(x, y, label, size=11, bold=False, color=ink):
        figure.text(
            x,
            y,
            label,
            color=color,
            fontsize=size,
            fontweight="bold" if bold else "normal",
            va="center",
        )

    note(
        0.035,
        0.945,
        "STUDY E5i     /     SYNTHETIC DEVELOPMENT     /     BASE SERVICE",
        10,
        True,
        muted,
    )
    note(
        0.035,
        0.87,
        "The month-6 switch reduced progression and increased sustained decline",
        17,
        True,
    )
    note(
        0.035,
        0.806,
        "Difference in events per 10,000 starters at 24 months. Lower is better for both outcomes.",
        12,
    )
    note(0.035, 0.71, "E5d replacing E5h", 12, True)
    note(0.035, 0.66, "Average over four settings", 10, False, muted)
    note(0.035, 0.412, "KHH compared with", 12, True)
    ys = [6, 5, 4, 2.5, 1.5, 0.5]
    labels = [
        "Month 6",
        "Month 12",
        "Month 18",
        "E5h   (HHH)",
        "E5d   (KKK)",
        "Oldest first   (D)",
    ]
    for y, label in zip(ys, labels):
        note(0.035, 0.155 + y * 0.074, label)
    for x, metric, title, color, ticks in (
        (
            0.255,
            "advanced",
            "Advanced disease",
            "#006d73",
            [-10, -7.5, -5, -2.5, 0, 2.5],
        ),
        (
            0.635,
            "persistent",
            "Sustained functional decline",
            "#aa4617",
            [-20, -10, 0, 10, 20],
        ),
    ):
        note(x, 0.71, title, 13, True, color)
        ax = figure.add_axes([x, 0.155, 0.265, 0.074 * 6.6])
        ax.set_ylim(0, 6.6)
        ax.set_xlim(ticks[0] - 0.5, ticks[-1] + 0.5)
        ax.set_xticks(ticks)
        ax.tick_params(length=0, colors=muted, labelsize=10)
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
        ax.grid(axis="x", color="#e2e9ef", lw=1)
        ax.axvline(0, lw=1.4, color=muted)
        ax.axhspan(2.98, 3.7, color="white", zorder=2.1)
        for i, (y, key) in enumerate(zip(ys, ("6", "12", "18", "HHH", "KKK", "D"))):
            avg, lo, hi = (effects if i < 3 else contrasts)[key, metric]
            ax.plot([lo, hi], [y, y], color=color, lw=2.7, solid_capstyle="round")
            ax.scatter(
                avg,
                y,
                s=80,
                color=color,
                marker="o" if i < 3 else "D",
                edgecolor="white",
                zorder=3,
            )
            note(
                x + 0.277,
                0.155 + y * 0.074,
                f"{avg:+.3f}".replace("-", "−"),
                11,
                True,
                color,
            )
    note(
        0.035,
        0.059,
        "KHH uses E5d at month 6 and E5h at months 12 and 18. Lines show unadjusted 95% paired intervals across 20 cohorts.",
        10,
        False,
        muted,
    )
    figure.savefig(folder / "comparison.png", dpi=180)
    plt.close(figure)


if __name__ == "__main__":
    draw(Path(sys.argv[1]))
