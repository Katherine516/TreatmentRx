"""Render descriptive E5q differences from aggregate data only."""

from pathlib import Path
import csv
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "docs/e5q"


def load(name):
    with (ROOT / (name + ".csv")).open() as f:
        for row in csv.DictReader(f):
            if (
                row["subset"] == "remaining"
                and row["service"] == "rolling"
                and row["policy"] == "DCW"
            ):
                yield row


def interval(row, scale):
    return scale * np.array([float(row[k]) for k in ("estimate", "lower", "upper")])


def main():
    ink = "#17344c"
    teal = "#00776f"
    orange = "#b04913"
    slate = "#496274"
    plt.rcParams.update(
        {
            "font.size": 11,
            "text.color": ink,
            "axes.labelcolor": ink,
            "xtick.color": slate,
            "ytick.color": slate,
        }
    )
    fig, (a, b) = plt.subplots(
        1, 2, figsize=(13, 5.7), gridspec_kw={"width_ratios": [0.90, 1.12]}
    )
    fig.subplots_adjust(left=0.07, right=0.975, top=0.714, bottom=0.26, wspace=0.51)
    fig.text(
        0.042,
        0.904,
        "Earlier access and later displacement under a fixed budget",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.043,
        0.837,
        "Moving 100 slots from month 12 to 6    /    Rolling service, DCW    /    36 paired synthetic cohorts",
        fontsize=12,
        color=slate,
    )
    for ax in (a, b):
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.tick_params(length=0, pad=6)
    a.set_title(
        "A    Cumulative difference by visit",
        loc="left",
        color=ink,
        weight="bold",
        fontsize=13,
        pad=16,
    )
    a.axhline(0, c="#8ba1ac", lw=1)
    a.set_xticks([6, 12, 18, 24])
    a.set_xlim(4, 26)
    a.set_ylim(-1.98, 0.86)
    a.set_xlabel("Month", labelpad=9)
    a.grid(axis="y", color="#dee6eb", lw=0.65)
    rows = {
        r["metric"]: r
        for r in load("effects")
        if r["contrast"] == "capacity" and r["group"] == "all"
    }
    for m, k in zip(
        (6, 12, 18, 24), ("advanced_6", "advanced_12", "advanced_18", "advanced")
    ):
        v, lo, hi = interval(rows[k], 10000)
        a.errorbar(
            [m],
            [v],
            yerr=[[v - lo], [hi - v]],
            color=teal,
            capsize=5,
            fmt="o",
            lw=2,
            ms=7,
        )
        a.text(
            m,
            hi + 0.12,
            ("%+.2f" % v if v else "0"),
            ha="center",
            color=teal,
            weight="bold",
        )
    b.set_title(
        "B    Month 24 by first request difference",
        loc="left",
        color=ink,
        weight="bold",
        fontsize=13,
        pad=16,
    )
    b.axvline(0, c="#8ba1ac", lw=1)
    rows = [
        r
        for r in load("mechanisms")
        if r["metric"] == "delta_24" and (r["month"], r["role"]) != ("6", "displaced")
    ]
    rows.sort(key=lambda r: (int(r["month"]), r["role"]))
    b.set_yticks(range(5), [r["month"] + " mo  " + r["role"] for r in rows])
    b.set_xlim(-4.75, 4.75)
    b.set_ylim(4.65, -0.65)
    b.set_xticks(range(-4, 5, 2))
    b.set_xlabel("Fewer cases                         More cases", labelpad=9)
    for y, r in enumerate(rows):
        v, lo, hi = interval(r, 1.0)
        c = teal if v < 0 else orange
        b.barh(y, v, color=c, alpha=0.2, height=0.54)
        b.errorbar(v, y, xerr=[[v - lo], [hi - v]], color=c, fmt="o", capsize=4, lw=2)
        b.text(
            lo - 0.21 if v < 0 else hi + 0.21,
            y,
            "%+.2f" % v,
            va="center",
            ha="right" if v < 0 else "left",
            color=c,
            weight="bold",
        )
    fig.text(
        0.043,
        0.103,
        "Advanced cases per 10,000 starters, shifted minus original schedule. Bars show descriptive 95% intervals across cohorts.",
        fontsize=10.8,
    )
    fig.text(
        0.043,
        0.049,
        "Panel B partitions the total of −0.50 by the first differing request. These groups are defined after scheduling.",
        fontsize=10.8,
        color=slate,
    )
    fig.savefig(ROOT / "mechanism.png", dpi=165)
    plt.close(fig)


if __name__ == "__main__":
    main()
