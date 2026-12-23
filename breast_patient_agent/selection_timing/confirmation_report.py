"""Post-run E1 audit and display, deliberately separate from the frozen estimator.

Run on a completed output directory. No training or simulation code is invoked.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, stdev

DOCS = Path(__file__).resolve().parents[1] / "docs"
PILOT = DOCS / "e1_pilot"
CORE = ("U", "S-full", "SA", "LA", "SR", "LR", "SG", "LG")
PRIMARY = {"selection": ("LG", "SG"), "timing": ("LG", "LR")}


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a, b):
    if not isclose(a, b, rel_tol=1e-10, abs_tol=1e-12):
        raise ArithmeticError((a, b))


def save(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def audit(folder, pilot=PILOT):
    from scipy.special import stdtr, stdtrit

    summary = read(folder / "summary.json")
    lock = DOCS / "e1_confirmation_manifest.json"
    inputs = read(lock)["inputs"]
    launch = read(folder / "launch.json")
    if (
        not summary["integrity"]
        or summary["n"] != 100
        or summary["clinical_release"]
        or summary["manifest"] != sha(lock)
        or launch["manifest"] != sha(lock)
        or summary["commit"] != launch["commit"]
        or sha(pilot / "audit.json") != inputs["audit"]
        or read(lock)["frozen_utc"] >= launch["start"]
        or launch["start"] >= summary["end"]
        or list((folder / "failures").glob("*.json"))
    ):
        raise ValueError("Incomplete or mismatched frozen study")
    files = sorted((folder / "records").glob("*.json"))
    if (
        len(files) != 100
        or set(summary["hashes"]) != set(inputs["labels"])
        or len(set(inputs["labels"].values())) != 100
    ):
        raise ValueError("Cohort count or seeds")
    records = []
    for path in files:
        data = read(path)
        r = data["record"]
        raw = json.dumps(r, sort_keys=True, allow_nan=False).encode()
        if (
            sha(path) != summary["hashes"][path.stem]
            or r["seed"] != inputs["labels"][path.stem]
            or r["label"] != path.stem
            or r["manifest"] != sha(lock)
            or hashlib.sha256(raw).hexdigest() != data["digest"]
        ):
            raise ValueError(path.name)
        a = r["arms"]
        for k, arm in a.items():
            close(sum(arm["stage_offers"]), arm["offers"])
            close(arm["controlled"] + arm["active"] + arm["advanced"], 1.0)
            close(arm["accepted"], 0.9 * arm["offers"])
            for ref in ("U", "S-full"):
                close(arm["value"] - a[ref]["value"], arm["vs_" + ref]["gain"])
                if not 0 <= arm["vs_" + ref]["loss"] <= 1 + 1e-10:
                    raise ValueError("Invalid loss")
        for visit, rate in enumerate(a["LG"]["stage_rate"]):
            for policy in ("LR", "SR"):
                close(
                    a[policy]["stage_offers"][visit],
                    rate * a[policy]["eligible"][visit],
                )
        for leader in ("L", "S"):
            if r["matches"][leader]["rate"] is not None:
                if (
                    abs(a[leader + "G"]["offers"] - a[leader + "-matched"]["offers"])
                    > 1e-6
                ):
                    raise ValueError("Offer counts")
        for name, (left, right) in PRIMARY.items():
            close(a[left]["value"] - a[right]["value"], r["contrasts"][name])
        records.append(r)
    if (
        len(set(r["grid"] for r in records)) != 1
        or [i for i, r in enumerate(records) if r["verified"]] != inputs["checks"]
    ):
        raise ValueError("Grid or class comparisons")
    for name, (left, right) in PRIMARY.items():
        differences = [
            r["arms"][left]["value"] - r["arms"][right]["value"] for r in records
        ]
        est, sd = mean(differences), stdev(differences)
        half = stdtrit(99, 0.9875) * sd / 10
        reported = summary["primary"][name]
        for key, value in (("mean", est), ("sd", sd), ("se", sd / 10)):
            close(value, reported[key])
        close(est - half, reported["interval"][0])
        close(est + half, reported["interval"][1])
        if sd >= 1e-12:
            close(min(1.0, 4 * stdtr(99, -abs(10 * est / sd))), reported["adjusted_p"])
        if sum(abs(x) <= 1e-10 for x in differences) != reported["tied"]:
            raise ValueError("Tie count")
    for k, arm in summary["arms"].items():
        rows = [r["arms"][k] for r in records if k in r["arms"]]
        close(arm["value"], mean(row["value"] for row in rows))
        for ref in ("vs_U", "vs_S-full"):
            close(arm[ref]["loss"], mean(row[ref]["loss"] for row in rows))
            close(arm[ref]["below"], sum(row[ref]["gain"] < -1e-9 for row in rows))
    return summary, records


def export(folder, out):
    s, records = audit(folder)
    pilot = read(PILOT / "audit.json")
    out.mkdir(exist_ok=True, parents=True)
    fits = []
    for r in records:
        a = r["arms"]
        fits.append(
            dict(
                fit=r["label"],
                **{k: a[k]["value"] for k in CORE},
                selection=r["contrasts"]["selection"],
                timing=r["contrasts"]["timing"],
                gated_offers=a["LG"]["offers"],
                disagreeing_offers=sum(a["LG"]["disagreement"]),
                workload_timing=(
                    a["LG"]["value"] - a["L-matched"]["value"]
                    if "L-matched" in a
                    else None
                ),
                calibrated=r["calibrated"],
                LG_loss=a["LG"]["vs_U"]["loss"],
                LR_loss=a["LR"]["vs_U"]["loss"],
            )
        )
    save(out / "paired.csv", fits)
    rows = []
    for key, c in s["descriptive"].items():
        old = pilot["contrasts"][key]
        rows.append(
            dict(
                contrast=key,
                primary=key in PRIMARY,
                pilot=old["mean"],
                confirmation=c["mean"],
                change=c["mean"] - old["mean"],
                sd=c["sd"],
                se=c["se"],
                lower=c["interval"][0],
                upper=c["interval"][1],
                boot_low=c["bootstrap"][0],
                boot_high=c["bootstrap"][1],
                adjusted_p=c["adjusted_p"] if key in PRIMARY else None,
                positive=c["positive"],
                tied=c["tied"],
                negative=c["negative"],
            )
        )
    save(out / "contrasts.csv", rows)
    save(
        out / "arms.csv",
        [
            dict(
                policy=k,
                **{key: v for key, v in a.items() if isinstance(v, (float, int))},
                **{
                    key + "_" + m: x
                    for key in ("vs_U", "vs_S-full")
                    for m, x in a[key].items()
                },
            )
            for k, a in s["arms"].items()
        ],
    )
    save(
        out / "subgroups.csv",
        [
            dict(policy=k, group=g, **v)
            for k in CORE
            for g, v in s["arms"][k]["groups"].items()
        ],
    )
    save(
        out / "visits.csv",
        [
            dict(
                policy=k,
                month=6 * i,
                **{q: x[i] for q, x in s["arms"][k].items() if isinstance(x, list)},
            )
            for k in CORE
            for i in range(4)
        ],
    )
    details = {}
    for x, y in (
        ("LG", "L-matched"),
        ("SG", "S-matched"),
        ("LG", "SR"),
        ("SG", "SR-own"),
    ):
        diffs = [
            r["arms"][x]["value"] - r["arms"][y]["value"]
            for r in records
            if y in r["arms"]
        ]
        if diffs:
            details[x + "-" + y] = dict(
                n=len(diffs),
                mean=mean(diffs),
                se=stdev(diffs) / sqrt(len(diffs)) if len(diffs) > 1 else None,
                positive=sum(d > 1e-10 for d in diffs),
            )
    info = dict(
        summary=s,
        summary_sha256=sha(folder / "summary.json"),
        pilot_sha256=sha(PILOT / "audit.json"),
        analysis_sha256=sha(Path(__file__)),
        descriptive_checks=details,
        summed_worker_seconds=sum(
            r[k]
            for r in records
            for k in ("fit_seconds", "grid_seconds", "evaluation_seconds")
        ),
        input_checks="passed",
        confirmation_only=True,
    )
    (out / "audit.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", type=Path, default=DOCS / "e1_confirmation")
    args = parser.parse_args()
    export(args.folder, args.out)
