"""Recheck E5p and apply a stricter provisional research screen. No clinical use."""

import json
import numpy as np
import pandas as pd
from scipy.stats import t
from selection_timing.snapshots import ROOT, SUB, sha
from e5p_analysis.report import gate
from .replay import require

OLD = SUB / "docs/e5p_replay"
OUT = SUB / "docs/e5q"
LIMITS = {
    "advanced_12": "upper",
    "advanced": "upper",
    "persistent": "upper",
    "function": "lower",
}


def assess(df, screen):
    """Retain the original gate, then inspect both recovery groups for each comparison."""
    keys = ["service", "policy", "contrast", "metric", "group"]
    x = df[(df.subset == "remaining") & (df.vector == "12to6")].set_index(
        keys, verify_integrity=True
    )
    records = []
    decisions = []
    for arm in ("CW", "DCW"):
        for svc in ("base", "rolling"):
            s = screen[
                (screen.policy == arm)
                & (screen.service == svc)
                & (screen.vector == "12to6")
            ]
            require(len(s) == 1, "Missing E5p screen")
            a = s.iloc[0]

            def get(c, m, g):
                z = x.loc[(svc, arm, c, m, g)]
                require(
                    z.n == 36
                    and np.isfinite([z.estimate, z.lower, z.upper]).all()
                    and z.lower <= z.estimate <= z.upper,
                    "Invalid estimate",
                )
                return z

            safe = True
            for c in ("capacity", "equal_DDD", "equal_HHH"):
                for m, side in LIMITS.items():
                    for g in ("slow", "other"):
                        z = get(c, m, g)
                        adverse = z.upper if side == "upper" else -z.lower
                        ok = adverse <= 1e-12
                        if c != "equal_HHH":
                            safe &= ok
                        records.append(
                            dict(
                                policy=arm,
                                service=svc,
                                reference=c,
                                group=g,
                                metric=m,
                                estimate=z.estimate,
                                lower=z.lower,
                                upper=z.upper,
                                adverse_bound=adverse,
                                passes_zero=ok,
                                diagnostic_only=c == "equal_HHH",
                            )
                        )
            gain = get("equal_DDD", "net", "all")
            decisions.append(
                dict(
                    policy=arm,
                    service=svc,
                    gain=gain.estimate,
                    lower=gain.lower,
                    upper=gain.upper,
                    activity=a.activity,
                    value=a.value,
                    own_progression=a.transfer_clear,
                    original=a.review,
                    provisional_guard=safe,
                    joint=bool(a.review and safe),
                )
            )
    result = pd.DataFrame(decisions)
    result["both_services"] = result.groupby("policy").joint.transform("all")
    return pd.DataFrame(records), result


def main():
    OUT.mkdir(exist_ok=True)
    audit = json.loads((OLD / "audit.json").read_text())
    for path, h in audit["hashes"].items():
        require(sha(OLD / path) == h, "Archived screen provenance")
    effects = pd.read_csv(OLD / "effects.csv")
    activity = pd.read_csv(OLD / "activity.csv")
    screen = pd.DataFrame(gate(effects.to_dict("records"), activity.to_dict("records")))
    expected = pd.read_csv(OLD / "screen.csv", keep_default_na=False)
    # CSV blank entries are missing by design at equal capacity.
    pd.testing.assert_frame_equal(screen.fillna("").astype(str), expected.astype(str))
    for name, d in zip(("guard_bounds", "screen"), assess(effects, screen)):
        d.to_csv(OUT / (name + ".csv"), index=False, float_format="%.12g")
    print(d.to_string(index=False))
    e = pd.read_csv(ROOT / "paper/review_20261215/e1_paired_changes.csv")
    require(len(e) == e.fit.nunique() == 100, "E1 records")
    for k in ("advanced", "function"):
        m = e[k].mean()
        h = e[k].sem() * t.ppf(0.975, 99)
        print("E1 diagnostic only", k, m, m - h, m + h)


if __name__ == "__main__":
    main()
