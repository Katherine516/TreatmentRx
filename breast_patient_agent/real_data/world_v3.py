"""msk1-v3: the patient-agent world refitted with the disease-tempo proxies (protocol Section 11).

Step 1 found that five proxies for how fast the disease was moving (P1-P5, dated on
or before time zero) stay imbalanced after the primary adjustment, and that adding
them moves the AIPW contrast from -0.048 to -0.018. msk1-v2 was fitted without
them, so its "truth" carries that confounding. msk1-v3 adds the seven proxy
columns (P1 and P2 centred with missing indicators, P3-P5 as 0/1) to both the hazard
model and the usual-care propensity; nothing else changes.

The deployed TreatmentRx agent still sees only the 17 primary features, so in
msk1-v3 its hidden confounding is the part the negative controls measured, rather
than an invented one. MSK1-U(gamma) on top of msk1-v3 adds an invented confounder
beyond it.

What it is not. A fitted model of confounded observational data with more of the
confounding modelled; it does not say what chemotherapy does.

    PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.world_v3 \\
        --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json \\
        --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/msk1-v3
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import time

from real_data import agent as ag
from real_data import sensitivity as sn
from real_data import study as st
from real_data import world as wd

VERSION = "msk1-v3"
KEYS = ("p1_cea", "p1_missing", "p2_rise", "p2_missing", "p3_new_distant", "p4_new_visceral", "p5_radiation")
GAMMAS = (0.5, 1.0, 1.5)


def augment(rows, table):
    """Copies of the rows carrying the seven proxy columns, centred and coded as in Section 10.3."""
    columns = sn.augmented_columns(rows, table)
    width = len(ag.features("full", rows[0], tempo=False))
    out = []
    for r in rows:
        extra = columns(r)[width:]
        out.append(dict(r, **dict(zip(KEYS, extra))))
    return out


def v3_columns(r):
    """The 17 primary features plus the seven proxy columns (module level, so worlds pickle)."""
    return ag.features("full", r, tempo=False) + [float(r[k]) for k in KEYS]


def fit(rows, interaction=None):
    return wd.fit_world(rows, interaction=interaction, columns=v3_columns, version=VERSION)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", required=True)
    parser.add_argument("--raw", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--replicates", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--large", type=int, default=2800)
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out)
    if "artifacts" not in out.resolve().parts:
        raise SystemExit("refusing to write outside the git-ignored artifacts/ folder")
    if out.exists():
        raise SystemExit("output folder exists; completed result roots are immutable")
    out.mkdir(parents=True)
    shutil.copytree(pathlib.Path(__file__).resolve().parent, out / "source",
                    ignore=shutil.ignore_patterns("__pycache__"))
    rows = json.loads(pathlib.Path(args.cohort).read_text())
    t0 = time.time()
    report = dict(protocol="docs/BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md Section 11", cohort=len(rows))

    def save():
        report["seconds"] = round(time.time() - t0, 1)
        (out / "report.json").write_text(json.dumps(report, indent=2))

    # msk1-v2 refitted by the changed code, to check it is unchanged.
    v2, _ = wd.fit_world(rows)
    report["msk1_v2_check"] = st.calibration_check(v2, rows)["world"]
    save()

    augmented = augment(rows, sn.proxies(pathlib.Path(args.raw), rows))
    v3, deviance = fit(augmented)
    report["interaction_penalty_deviance"] = deviance
    report["worlds"] = {v3.label: st.calibration_check(v3, augmented)}
    save()
    confounded = [wd.confounded(v3, g) for g in GAMMAS]
    for w in confounded:
        report["worlds"][w.label] = st.calibration_check(w, augmented)
        save()
    report["gate"] = []
    for n in (len(rows), args.large):
        report["gate"].append(st.gate(v3, n, args.replicates, args.jobs))
        save()
    print(json.dumps(report["worlds"][v3.label]["world"], indent=2))


if __name__ == "__main__":
    main()
