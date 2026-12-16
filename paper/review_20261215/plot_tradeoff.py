"""Exploratory display of E1 confirmation fits. Requires Matplotlib and NumPy."""

import csv
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
with (HERE / "e1_paired_changes.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == 100


def delta(key):
    return np.array([float(a[key]) for a in rows])


x, y = delta("value"), 100 * delta("advanced")
positive = x > 1e-10
discordant = positive & (y > 1e-8)
assert (positive.sum(), discordant.sum()) == (88, 47)
assert (positive & (y < -1e-8)).sum() == 41
ink, muted, amber, teal = "#162e42", "#466071", "#b84e14", "#08766c"
plt.rcParams.update(
    {
        "font.size": 11,
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": muted,
        "ytick.color": muted,
    }
)
fig, ax = plt.subplots(figsize=(11, 6.4))
fig.subplots_adjust(left=0.10, right=0.68, bottom=0.24, top=0.79)
fig.text(
    0.058,
    0.931,
    "A higher composite score can accompany more advanced disease",
    fontsize=17,
    weight="bold",
)
fig.text(
    0.058,
    0.872,
    "E1   /   Selective minus randomly timed advice with the same learned action rule"
    "   •   100 independent fits",
    fontsize=11,
    color=muted,
)
ax.set(
    xlim=(-0.00265, 0.0094),
    ylim=(-1.19, 1.98),
    xticks=[-0.002, 0, 0.002, 0.004, 0.006, 0.008],
    yticks=[-1, -0.5, 0, 0.5, 1, 1.5],
    xlabel="Change in mean B24 (synthetic units)",
    ylabel="Change in advanced disease (percentage points)",
)
ax.xaxis.set_major_formatter(lambda v, _: f"{v:+.3f}" if v else "0")
ax.yaxis.set_major_formatter(lambda v, _: f"{v:+.1f}" if v else "0")
ax.tick_params(length=0, pad=6)
ax.xaxis.labelpad = ax.yaxis.labelpad = 10
ax.spines[:].set_visible(False)
ax.grid(color="#e8edf0", linewidth=0.7)
ax.axhline(0, color="#718897", lw=1)
ax.axvline(0, color="#718897", lw=1)
for mask, color, symbol in (
    (~positive, "#8397a5", "s"),
    (positive & ~discordant, teal, "o"),
    (discordant, amber, "^"),
):
    ax.scatter(
        x[mask],
        y[mask],
        c=color,
        s=45,
        marker=symbol,
        alpha=0.84,
        linewidth=0.6,
        edgecolors="white",
        zorder=3,
    )
for yy, label, note, color in [
    (0.722, "47 fits", "Higher B24 and more\nadvanced disease", amber),
    (0.538, "41 fits", "Higher B24 and less\nadvanced disease", teal),
    (0.354, "12 fits", "Lower B24 in 11 fits\nand a tie in one", muted),
]:
    fig.text(0.727, yy, label, fontsize=16, color=color, weight="bold")
    fig.text(0.727, yy - 0.035, note, fontsize=11, va="top", linespacing=1.4)
fig.text(
    0.058,
    0.088,
    "Each point represents one fit trained on 1,000 synthetic histories. "
    "Random offers match conditional rates by eligible visit.",
    color=muted,
    fontsize=10,
)
fig.text(
    0.058,
    0.045,
    "Post hoc comparison of simulated outcomes at month 24. "
    "Counts refer to fitted policies.",
    color=muted,
    fontsize=10,
)
fig.savefig(HERE / "e1_tradeoff.png", dpi=170)
