"""Read saved synthetic fits. Run with Python 3 and SciPy from the local research checkout.

Print aggregate tables to stdout. Use --export for fit-level changes. The E1 component
intervals and joint direction counts are post hoc, descriptive, and unadjusted.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import binomtest, t

ROOT = Path(__file__).resolve().parents[2] / "artifacts"


def records(name):
    paths = sorted((ROOT / name / "records").glob("*.json"))
    return [json.loads(p.read_text()) for p in paths]


def interval(diffs, level):
    center = mean(diffs)
    half = t.ppf((1 + level) / 2, len(diffs) - 1) * stdev(diffs) / sqrt(len(diffs))
    return f"{center:+.8f} [{center - half:+.8f}, {center + half:+.8f}]"


def study_d():
    rows = records("agent-loop-abstention-v1")
    assert len(rows) == len({(r["care"], r["n"], r["index"]) for r in rows}) == 1160
    assert all(r["status"] == "completed" for r in rows)
    main = [r for r in rows if r["care"] == "current"]
    assert Counter(r["n"] for r in main) == {300: 400, 500: 400, 1000: 100, 4000: 100}
    small = [r for r in main if r["n"] in (300, 500)]
    print(
        "D | training N, arm, below/total, mean class loss share, maximum share,"
        " mean gain, mean signed shortfall, worst gain"
    )
    for n in (300, 500, 1000, 4000, None):
        subset = [r for r in main if r["n"] == n] if n else small
        for arm in ("abstain", "forced", "random"):
            a = [r["arms"][arm] for r in subset]
            d = [x["minus_usual"] for x in a]
            h = [x["harmed"] for x in a]
            print(
                n or "300+500",
                arm,
                f"{sum(x < -1e-9 for x in d)}/{len(d)}",
                f"{mean(h):.5%}",
                f"{max(h):.5%}",
                f"{mean(d):+.8f}",
                f"{mean(min(x, 0) for x in d):.8f}",
                f"{min(d):+.8f}",
            )
    for arm in ("forced", "random"):
        pairs = Counter(
            (
                r["arms"]["abstain"]["minus_usual"] < -1e-9,
                r["arms"][arm]["minus_usual"] < -1e-9,
            )
            for r in small
        )
        x, y = pairs[True, False], pairs[False, True]
        print(
            "A vs",
            arm,
            "discordant",
            x,
            y,
            "one-sided exact p",
            binomtest(x, x + y, alternative="less").pvalue,
        )
    print("D | mean expected recommendations on assisted histories")
    for n in (300, 500, 1000, 4000):
        print(
            n,
            mean(
                r["speech"]["bootstrap_ordinary"]["recommendations"]
                for r in main
                if r["n"] == n
            ),
        )
    print(
        "D | sandwich material class loss share",
        f"{mean(r['arms']['abstain_sandwich']['harmed'] for r in small):.5%}",
    )


def study_e1(export):
    fits = [r["record"] for r in records("selection-timing-e1-confirm-v1")]
    assert {r["label"] for r in fits} == {f"e1-confirm-v1-{i:03}" for i in range(100)}
    assert len(fits) == len({r["seed"] for r in fits}) == 100
    manifest = ROOT.parent / "breast_patient_agent/docs/e1_confirmation_manifest.json"
    key = hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert all(r["manifest"] == key for r in fits)
    assert {r["label"]: r["seed"] for r in fits} == json.loads(manifest.read_text())[
        "inputs"
    ]["labels"]
    arms = [r["arms"] for r in fits]
    if export:
        with (
            Path(__file__)
            .with_name("e1_paired_changes.csv")
            .open("w", newline="") as stream
        ):
            writer = csv.writer(stream, lineterminator="\n")
            fields = ("value", "advanced", "function")
            writer.writerow(["fit", *fields])
            for fit, row in zip(fits, arms):
                writer.writerow(
                    [fit["label"], *(row["LG"][k] - row["LR"][k] for k in fields)]
                )
    print("E1 | policy, B24, offers, function, advanced, loss vs U, loss vs S-full")
    for name in ("U", "S-full", "LG", "SG", "LR", "L-matched"):
        a = [r[name] for r in arms]
        print(
            name,
            *(
                f"{mean(x[k] for x in a):.8f}"
                for k in ("value", "offers", "function", "advanced")
            ),
            *(f"{mean(x[k]['loss'] for x in a):.6%}" for k in ("vs_U", "vs_S-full")),
        )
    print("E1 | paired LG minus comparator, mean and t interval across fits")
    for comparator in ("LR", "SG", "S-full", "U", "L-matched"):

        def change(outcome):
            return [r["LG"][outcome] - r[comparator][outcome] for r in arms]

        primary = comparator in ("LR", "SG")
        level = 0.975 if primary else 0.95
        print(comparator, f"B24 ({level:.1%})", interval(change("value"), level))
        for outcome in ("function", "advanced"):
            print("   ", outcome, "(descriptive 95%)", interval(change(outcome), 0.95))
        print(
            "    fits with higher B24 and more advanced disease (post hoc)",
            sum(
                v > 1e-10 and a > 1e-10
                for v, a in zip(change("value"), change("advanced"))
            ),
            "of",
            sum(v > 1e-10 for v in change("value")),
            "with higher B24",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--export", action="store_true", help="Write E1 timing differences for the plot"
    )
    args = parser.parse_args()
    study_d()
    study_e1(args.export)
