"""Make human-readable tables from the checked cohort summaries."""

from pathlib import Path
import pandas as pd
import numpy as np
from .analysis import DEST, PREVIOUS, sha, read, atomic, require


def refit_summary(x):
    rows = []
    for sample, idx in [
        ("remaining", x.block >= 2),
        ("pilot", x.block < 2),
        ("all", x.block >= 0),
    ]:
        for seed, d in x[idx].groupby("seed"):
            state = d.sum(numeric_only=True)
            denominator = len(d) * 1000
            require(
                (d.exact <= d.best_feasible + 1e-9).all()
                and (d.best_feasible <= d.relaxed + 1e-9).all(),
                "Order of bounds",
            )
            rows.append(
                dict(
                    subset=sample,
                    seed=seed,
                    windows=len(d),
                    active=(d.moved > 0).sum(),
                    nonpositive=((d.moved > 0) & (d.exact <= 0)).sum(),
                    retained=state.retained / state.quota,
                    moved=state.moved,
                    common=state.shared_additions,
                    **{
                        k: state[k] / denominator
                        for k in (
                            "forecast",
                            "fixed_score",
                            "solver_upper",
                            "exact",
                            "realized",
                            "best_feasible",
                            "relaxed",
                        )
                    },
                )
            )
    return pd.DataFrame(rows)


def main():
    lock = read(DEST / "audit.json")
    for k, v in lock["hashes"].items():
        require(sha(DEST / f"{k}.csv") == v, k)

    def table(k):
        return pd.read_csv(DEST / (k + ".csv"))

    ref = refit_summary(table("terminal_refits"))
    ref.to_csv(DEST / "refit_summary.csv", index=False, float_format="%.12g")
    e = table("effects")
    f = table("flows")
    z = table("mechanisms")
    o = table("onsets")
    keys = ["subset", "service", "policy"]
    cap = e[(e.contrast == "capacity") & (e.group == "all")].pivot(
        index=keys, columns="metric", values="estimate"
    )
    sums = z.groupby(keys + ["metric"]).estimate.sum().unstack()
    for m, code in [
        (6, "advanced_6"),
        (12, "advanced_12"),
        (18, "advanced_18"),
        (24, "advanced"),
    ]:
        np.testing.assert_allclose(sums[f"delta_{m}"], 10000 * cap[code], atol=1e-8)
    np.testing.assert_allclose(
        o.groupby(keys + ["group"]).estimate.sum(), 1.0, atol=1e-9
    )
    grouped = f[f.metric == "count"].pivot(
        index=keys + ["month"], columns="role", values="estimate"
    )
    np.testing.assert_allclose(
        grouped.added - grouped.displaced,
        grouped.index.get_level_values("month").map({6: 100, 12: -100, 18: 0}),
        atol=1e-8,
    )
    np.testing.assert_allclose(
        cap.months,
        -6 * cap[["advanced_6", "advanced_12", "advanced_18", "advanced"]].sum(axis=1),
        atol=1e-10,
    )
    txt = [
        "# E5q numerical supplement",
        "",
        "Tables use the 36 development cohorts unless a subset is named. Each cohort contributes one mean over its three paired futures. Brackets show descriptive 95% paired t intervals. Per 10,000 means per 10,000 group starters. Signs denote transfer minus original. See the [data dictionary](../../e5q/README.md) for units and interpretation.",
        "",
    ]

    def emit(title, columns, rows):
        txt.extend(
            ["## " + title, "", " | ".join(columns), " | ".join(["---"] * len(columns))]
        )
        txt.extend([" | ".join(map(str, r)) for r in rows])
        txt.append("")

    def cell(z, scale=1, digits=3):
        return (
            "{:+."
            + str(digits)
            + "f} [{:+."
            + str(digits)
            + "f}, {:+."
            + str(digits)
            + "f}]"
        ).format(*(scale * z[k] for k in ("estimate", "lower", "upper")))

    ix = e.set_index(keys + ["contrast", "group", "metric"], verify_integrity=True)

    def effect(s, p, m, c="capacity", g="all", sub="remaining", scale=10000, digits=2):
        return cell(ix.loc[(sub, s, p, c, g, m)], scale, digits)

    pairs = [(s, p) for s in ["base", "rolling"] for p in ("DDD", "CW", "DCW")]
    emit(
        "Net score and incremental gain",
        ["Cohorts", "Service", "Rule", "Net per starter", "Net beyond the DDD shift"],
        (
            (
                sub,
                s,
                p,
                effect(s, p, "net", sub=sub, scale=1, digits=7),
                effect(s, p, "net", "incremental", sub=sub, scale=1, digits=7)
                if p != "DDD"
                else "reference",
            )
            for sub in ("remaining", "pilot", "all")
            for s, p in pairs
        ),
    )
    emit(
        "Cumulative advanced cases and nonadvanced months per 10,000",
        [
            "Service",
            "Rule",
            "Month 6",
            "Month 12",
            "Month 18",
            "Month 24",
            "Months gained",
        ],
        (
            (
                s,
                p,
                *(
                    effect(s, p, m)
                    for m in (
                        "advanced_6",
                        "advanced_12",
                        "advanced_18",
                        "advanced",
                        "months",
                    )
                ),
            )
            for s, p in pairs
        ),
    )
    emit(
        "First observed advanced state per 10,000",
        [
            "Service",
            "Rule",
            "Earlier in transfer",
            "Later in transfer",
            "Only in original",
            "Only in transfer",
        ],
        (
            (
                s,
                p,
                *(
                    effect(s, p, m)
                    for m in ("earlier", "later", "only_equal", "only_transfer")
                ),
            )
            for s, p in pairs
        ),
    )

    def detailed(data, cols):
        tmp = data[data.subset == "remaining"].pivot(
            index=["service", "policy", "month", "role"],
            columns="metric",
            values="estimate",
        )
        return ((*k, *(f"{row[c]:.3f}" for c in cols)) for k, row in tmp.iterrows())

    emit(
        "Progression by first differing request per 10,000",
        [
            "Service",
            "Rule",
            "Visit",
            "Role",
            "Starters",
            "Changed order",
            "Early gain",
            "Still gained",
            "New gain",
            "Early loss",
            "Still lost",
            "New loss",
            "Net 12",
            "Net 24",
        ],
        detailed(
            z,
            [
                "starters",
                "changed_orders",
                "early_gain",
                "gain_persists",
                "new_gain",
                "early_loss",
                "loss_persists",
                "new_loss",
                "delta_12",
                "delta_24",
            ],
        ),
    )
    emit(
        "Overlapping request changes per 10,000",
        [
            "Service",
            "Rule",
            "Visit",
            "Role",
            "Requests",
            "Repeat",
            "Completed",
            "Failed",
            "Wait events",
            "Incorrect",
            "Updated",
            "Fallback",
            "Order change",
            "Receipt differs",
        ],
        detailed(
            f,
            [
                "count",
                "repeat",
                "complete",
                "failed",
                "during_wait",
                "incorrect",
                "updated",
                "fallback",
                "order_change",
                "different_receipt",
            ],
        ),
    )
    for name, kind in [
        ("Direct interactions", "interaction"),
        ("Trait groups", "capacity"),
    ]:
        groups = sorted(
            e.loc[(e.contrast == kind) & (e.group != "all"), "group"].unique()
        )
        emit(
            name,
            [
                "Service",
                "Rule",
                "Group",
                "Net per starter",
                "Advanced at 12 per 10,000",
                "Advanced at 24 per 10,000",
                "Sustained decline per 10,000",
                "Function per starter",
            ],
            (
                (
                    s,
                    p,
                    g,
                    effect(s, p, "net", kind, g, scale=1, digits=7),
                    *(
                        effect(s, p, m, kind, g)
                        for m in ("advanced_12", "advanced", "persistent")
                    ),
                    effect(s, p, "function", kind, g, scale=1, digits=6),
                )
                for s, p in pairs
                for g in groups
            ),
        )
    prior = pd.read_csv(PREVIOUS / "effects.csv")
    prev = prior[
        (prior.subset == "remaining")
        & (prior.group == "all")
        & (prior.vector == "12to6")
    ].set_index(["service", "policy", "contrast", "metric"])
    emit(
        "Fixed comparators from E5p",
        [
            "Service",
            "Rule",
            "Original comparator",
            "Net per starter",
            "Advanced at 24 per 10,000",
        ],
        (
            (
                s,
                p,
                c,
                cell(prev.loc[(s, p, c, "net")], 1, 7),
                cell(prev.loc[(s, p, c, "advanced")], 10000, 2),
            )
            for s, p in pairs
            if p != "DDD"
            for c in ("equal_DDD", "equal_HHH", "equal_OW")
        ),
    )
    emit(
        "Month 18 rolling reoptimization on original CW queues, first future",
        [
            "Cohorts",
            "Seed",
            "Retained",
            "Moves",
            "Shared additions",
            "Forecast",
            "Exact",
            "Realized",
            "Best feasible examined",
            "Relaxed ceiling",
        ],
        (
            (
                r.subset,
                r.seed,
                f"{r.retained:.2%}",
                int(r.moved),
                int(r.common),
                *(
                    f"{getattr(r, k):.7f}"
                    for k in (
                        "forecast",
                        "exact",
                        "realized",
                        "best_feasible",
                        "relaxed",
                    )
                ),
            )
            for r in ref.itertuples()
        ),
    )
    txt.append(
        "Gains above are per starter over the local oldest-first assignments. Best feasible examined and relaxed ceiling use hidden simulator information after allocation. They bound local opportunity and are repeated across fits. Retained is the share of assigned slots in common with the original fit."
    )
    (DEST / "tables.md").write_text("\n".join(txt) + "\n")
    manifest = {
        f.name: sha(f)
        for f in sorted(DEST.iterdir())
        if f.suffix in (".csv", ".md") or f.name == "audit.json"
    }
    atomic(
        DEST / "checksums.json",
        dict(
            tables=manifest,
            code={p.name: sha(p) for p in Path(__file__).parent.glob("*.py")},
        ),
    )


if __name__ == "__main__":
    main()
