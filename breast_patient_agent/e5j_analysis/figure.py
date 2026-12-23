"""Plot queue replay and fresh paired event differences on separate scales."""

from pathlib import Path
import csv
import sys
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402


def draw(folder, replay):
    def read(file):
        with file.open() as source:
            return list(csv.DictReader(source))

    rows = read(replay / "feasibility.csv")
    fresh = {
        (r["metric"], r["reference"]): [
            10000 * float(r[k]) for k in ("estimate", "lower", "upper")
        ]
        for r in read(folder / "contrasts.csv")
        if r["arm"] == "JHH" and r["service"] == "base"
    }
    fig = plt.figure(figsize=(12, 5.6), facecolor="white")
    ink, gray, teal, orange = "#142f48", "#455e72", "#007369", "#b24d1c"

    def note(x, y, label, size=11, bold=False, color=ink):
        fig.text(
            x,
            y,
            label,
            fontsize=size,
            color=color,
            fontweight="bold" if bold else "normal",
            va="center",
        )

    def style(ax):
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=10, colors=gray)
        ax.set_axisbelow(True)

    note(
        0.035,
        0.945,
        "STUDY E5j     /     MONTH 6     /     SYNTHETIC DEVELOPMENT",
        10,
        True,
        gray,
    )
    note(0.035, 0.854, "How much protection could the allocator deliver?", 19, True)
    note(0.035, 0.741, "01    Queue replay", 13, True)
    note(0.035, 0.68, "Predicted progression gap recovered", 10, False, gray)
    ax = fig.add_axes([0.075, 0.225, 0.265, 0.36])
    style(ax)
    ax.set(xlim=(-4, 104), ylim=(-2, 46))
    ax.set_yticks([0, 10, 20, 30, 40], ["0%", "10%", "20%", "30%", "40%"])
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", color="#e1e9ed")
    ax.axvspan(46, 54, color="#edf2f7", zorder=0)
    for name, label, color, marker in (
        ("base", "Batch", teal, "o"),
        ("rolling", "Rolling", orange, "s"),
    ):
        p = [r for r in rows if r["service"] == name]
        x = [100 * float(r["alpha"]) for r in p]
        y = [100 * float(r["share"]) for r in p]
        ax.plot(x, y, lw=2.3, color=color, marker=marker, label=label)
        ax.annotate(
            f"{y[2]:.1f}%",
            (50, y[2]),
            xytext=(0, 9 if name == "base" else -18),
            textcoords="offset points",
            ha="center",
            color=color,
            weight="bold",
            fontsize=10,
        )
    ax.legend(loc="upper left", frameon=False, fontsize=9, borderaxespad=0)
    note(0.094, 0.145, "Requested share of gap", 10, False, gray)
    note(0.394, 0.741, "02    Fresh cohorts at the 50% target", 13, True)
    note(
        0.394,
        0.68,
        "E5j minus each reference per 10,000 starters in batch service. Lower is better.",
        10,
        False,
        gray,
    )
    refs = ("HHH", "KHH", "KKK", "D")
    for i, label in enumerate(("E5h", "E5i", "E5d", "Oldest first")):
        note(0.395, 0.54 - i * 0.089, label, 10, True)
    for left, key, title, color in (
        (0.48, "advanced", "Advanced disease", teal),
        (0.747, "persistent", "Sustained decline", orange),
    ):
        note(left, 0.608, title, 11, True, color)
        ax = fig.add_axes([left, 0.228, 0.175, 0.356])
        style(ax)
        ax.set_ylim(-0.5, 3.5)
        ax.set_yticks([])
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.axvline(0, color=gray, lw=1)
        ax.grid(axis="x", color="#e1e9ed")
        for i, ref in enumerate(refs):
            avg, lo, hi = fresh[key, ref]
            ax.plot([lo, hi], [3 - i] * 2, lw=2.8, color=color, solid_capstyle="round")
            ax.scatter(avg, 3 - i, s=76, color=color, edgecolor="white", zorder=3)
            note(
                left + 0.18,
                0.54 - i * 0.089,
                f"{avg:+.2f}".replace("-", "−"),
                10,
                True,
                color,
            )
    note(0.48, 0.145, "Lines show unadjusted 95% paired intervals.", 10, False, gray)
    note(
        0.035,
        0.052,
        "Replay used E5i queues. The outcome comparison used 20 fresh cohorts and 200,000 simulated patients. Both later visits used E5h in E5j.",
        9.6,
        False,
        gray,
    )
    fig.savefig(folder / "comparison.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    draw(Path(sys.argv[1]), Path(sys.argv[2]))
