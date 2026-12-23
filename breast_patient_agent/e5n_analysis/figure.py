"""Plot verified opportunities and the independent value gate within the archive."""

import argparse
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
from e5m_analysis.verify import table


def plot(folder, dest):
    def lookup(name, k):
        return {
            tuple(r[key] for key in k): r
            for r in table(folder, name)
            if r["subset"] == "remaining" and r.get("metric", "net") == "net"
        }

    fs = lookup("feasibility", ("service", "rule", "month"))
    roll = lookup("rollouts", ("service", "rule"))
    ink = "#152e40"
    slate = "#45617a"
    colors = {"NH": "#536580", "NA": "#0a7774", "NB": "#ad4c18"}
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": ink})
    fig, axes = plt.subplots(
        1, 3, figsize=(14, 6.6), gridspec_kw=dict(width_ratios=[1, 1, 1.13])
    )
    fig.subplots_adjust(left=0.065, right=0.974, top=0.73, bottom=0.215, wspace=0.32)
    fig.text(
        0.027,
        0.915,
        "Does broader search recover benefit under function protections?",
        weight="bold",
        size=20,
    )
    fig.text(
        0.027,
        0.851,
        "E5n   /   Archived development     •     36 cohorts outside the earlier solver diagnostic     •     Three paired futures per cohort",
        size=11,
        color=slate,
    )
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#e4ebef", lw=0.85)
        ax.tick_params(axis="both", length=0, pad=5, labelsize=9, colors=slate)
        for s in ax.spines.values():
            s.set_visible(False)
    high = max(float(r["bound_share"]) for r in fs.values())
    for ax, svc, title in zip(
        axes, ("base", "rolling"), ("Batch scheduling", "Rolling scheduling")
    ):
        ax.set_title(title, loc="left", fontsize=13, weight="bold", pad=17)
        ax.set_yticks([2, 1, 0], ["Month 6", "Month 12", "Month 18"])
        ax.set_ylim(-0.5, 2.5)
        ax.set_xlim(0, high * 1.08)
        ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.axvline(1, ls="--", color=ink, lw=1)
        for j, m in enumerate(("6", "12", "18")):
            for rule, offset in (("NH", 0.21), ("NA", 0), ("NB", -0.21)):
                r = fs[svc, rule, m]
                y = 2 - j + offset
                old, net, upper = [
                    float(r[k]) for k in ("original_share", "share", "bound_share")
                ]
                col = colors[rule]
                ax.plot([old, net], [y, y], lw=3, c=col)
                ax.plot([net, upper], [y, y], lw=1, c=col, ls=":")
                ax.plot(old, y, marker="o", mfc="white", mec=col, ms=6)
                ax.plot(net, y, marker="o", c=col, ms=6)
                ax.plot(upper, y, marker="|", c=col, ms=9)
        ax.set_xlabel(
            "Predicted net gain as a share of legacy H", fontsize=9.5, labelpad=10
        )
    ax = axes[2]
    ax.set_title(
        "Realized gain over oldest first",
        loc="left",
        fontsize=13,
        weight="bold",
        pad=17,
    )
    ax.axvline(1, color=ink, ls="--", lw=1)
    ax.set_yticks(
        [3, 2, 1, 0], ["NA  Batch", "NB  Batch", "NA  Rolling", "NB  Rolling"]
    )
    ax.set_ylim(-0.6, 3.6)
    ax.set_xlim(
        min(0, min(float(r["lower"]) * 1000 for r in roll.values()) - 0.05),
        max(1.3, max(float(r["upper"]) * 1000 for r in roll.values()) + 0.15),
    )
    for j, (svc, a) in enumerate(
        [("base", "NA"), ("base", "NB"), ("rolling", "NA"), ("rolling", "NB")]
    ):
        lo, y, hi = [
            float(roll[svc, a][k]) * 1000 for k in ("lower", "estimate", "upper")
        ]
        ax.errorbar(
            y,
            3 - j,
            xerr=[[y - lo], [hi - y]],
            color=colors[a],
            marker="o",
            capsize=4,
            lw=2,
        )
        ax.text(
            y,
            3 - j + 0.23,
            f"{y:.2f}",
            ha="center",
            color=colors[a],
            fontsize=10,
            weight="bold",
        )
    ax.set_xlabel(
        "Net B24 × 1,000 with paired 95% intervals", fontsize=9.5, labelpad=10
    )
    legend = [
        Line2D([], [], color=colors[a], lw=4, label=title)
        for a, title in (
            ("NH", "NH   Demographic protections"),
            ("NA", "NA   Add function counts"),
            ("NB", "NB   Add progression floors"),
        )
    ]
    fig.legend(
        handles=legend,
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.02, 0.075),
        loc="lower left",
        fontsize=10,
    )
    fig.text(
        0.027,
        0.042,
        "Left panels show the prior assignment (open), verified search (filled) and relaxed bound (tick). Right panel uses full paths. The dashed target there is 0.001.",
        fontsize=9.5,
        color=slate,
    )
    fig.savefig(dest, dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("dest", type=Path)
    a = p.parse_args()
    plot(a.folder, a.dest)
