"""Observable function feasibility and realized progression against two references."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def read(folder, name):
    with (folder / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def plot(replay, fresh, dest):
    feasibility = read(replay, "summary")
    effects = read(fresh, "effects")
    rule = read(fresh, "priority")[0]["arm"]
    ink = "#142e42"
    slate = "#425e76"
    colors = ["#04746d", "#a54f18"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": ink})
    fig, axes = plt.subplots(
        2, 2, figsize=(12.6, 7.3), gridspec_kw=dict(width_ratios=[1, 1.1])
    )
    fig.subplots_adjust(
        left=0.112, right=0.971, top=0.75, bottom=0.17, wspace=0.40, hspace=0.51
    )
    fig.text(
        0.025,
        0.925,
        "Can function-based access protection preserve the benefits of scheduling?",
        weight="bold",
        size=17,
    )
    fig.text(
        0.025,
        0.877,
        "E5m   /   Synthetic development      •      Green and orange identify the two service models. Each point on the right has a paired 95% interval.",
        size=10,
        color=slate,
    )
    for i, (x, title, sub) in enumerate(
        (
            (
                0.025,
                "1   Forecast benefit retained",
                "40 archived cohorts   ·   share of H’s predicted net gain over D",
            ),
            (
                0.532,
                "2   Progression with rule " + rule,
                "20 new cohorts   ·   extra events per 10,000 group starters",
            ),
        )
    ):
        fig.text(x, 0.814, title, size=13, weight="bold")
        fig.text(x, 0.78, sub, size=9.4, color=slate)
    for i, (a, ref) in enumerate((("A", "DDD"), ("B", "HHH"))):
        left, right = axes[i]
        for ax in (left, right):
            ax.set_axisbelow(True)
            ax.grid(axis="x", color="#e2e9ec")
            ax.tick_params(axis="both", length=0, labelsize=9, pad=5, colors=slate)
            for spine in ax.spines.values():
                spine.set_visible(False)
        left.set_title(
            [
                "A   /   Preserve access",
                "B   /   Preserve access and forecast progression",
            ][i],
            loc="left",
            size=10.5,
            weight="bold",
            pad=6,
        )
        left.set_xlim(0, 75)
        left.set_xticks(range(0, 71, 10), [f"{v}%" for v in range(0, 71, 10)])
        left.set_yticks([2, 1, 0], ["Month 6", "Month 12", "Month 18"])
        left.axvline(10, ls="--", color=ink, zorder=4, lw=1)
        right.set_title(
            [
                "Compared with oldest first (DDD)",
                "Compared with optimized scheduling (HHH)",
            ][i],
            loc="left",
            size=10.5,
            weight="bold",
            pad=6,
        )
        right.axvline(0, color=ink, lw=1)
        right.set_yticks([2, 1, 0], ["Slow recovery", "Other", "Overall"])
        right.set_ylim(-0.5, 2.5)
        for j, (svc, name) in enumerate((("base", "Batch"), ("rolling", "Rolling"))):
            offset = 0.18 if not j else -0.18
            for k, (m, g) in enumerate(
                zip(("6", "12", "18"), ("slow", "other", "all"))
            ):
                v = 100 * float(
                    next(
                        r["share"]
                        for r in feasibility
                        if (r["month"], r["service"], r["rule"]) == (m, svc, a)
                    )
                )
                left.barh(
                    2 - k + offset,
                    v,
                    0.31,
                    color=colors[j],
                    label=name if k == 0 else None,
                )
                left.text(
                    v + 1,
                    2 - k + offset,
                    f"{v:.1f}%",
                    size=8.5,
                    va="center",
                    bbox=dict(color="white", alpha=0.9, pad=0.1, lw=0),
                    zorder=5,
                )
                row = next(
                    r
                    for r in effects
                    if (r["arm"], r["reference"], r["group"], r["service"], r["metric"])
                    == (rule, ref, g, svc, "advanced")
                )
                lo, y, hi = [
                    10000 * float(row[u]) for u in ("lower", "estimate", "upper")
                ]
                right.errorbar(
                    y,
                    2 - k + offset,
                    xerr=[[y - lo], [hi - y]],
                    color=colors[j],
                    marker=("o", "s")[j],
                    lw=1.7,
                    ms=5,
                    capsize=3,
                )
    limits = [ax.get_xlim() for ax in axes[:, 1]]
    for ax in axes[:, 1]:
        ax.set_xlim(min(t[0] for t in limits), max(t[1] for t in limits))
    fig.legend(
        *axes[0, 0].get_legend_handles_labels(),
        loc="lower left",
        bbox_to_anchor=(0.017, 0.06),
        frameon=False,
        ncol=2,
    )
    fig.text(
        0.238,
        0.087,
        "Dashed line marks the 10% forecast threshold. Negative event differences favor the new rule.",
        size=10,
    )
    fig.text(
        0.025,
        0.035,
        "The gate also required activity in at least 20 archived cohorts and reassignment of at least 1% of slots per visit and service. Only the selected rule ran on new cohorts.",
        size=9,
        color=slate,
    )
    fig.savefig(dest, dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("replay", "fresh", "dest"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    plot(a.replay, a.fresh, a.dest)
