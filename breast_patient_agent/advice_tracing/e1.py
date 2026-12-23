"""The additive account for the Study E1 agent, from its 100 stored records. Post hoc, no refitting.

    python3 -m advice_tracing.e1

Every contrast is paired within a training cohort. Intervals are 95% t
intervals across the 100 cohorts and describe variation between fits only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

from . import known, trace as tr

RECORDS = known.PROJECT.parent / "artifacts" / "selection-timing-e1-confirm-v1" / "records"
PUBLISHED = known.PROJECT / "docs" / "e1_confirmation" / "contrasts.csv"
OUTPUT = known.DOCS / "e1_account.json"
ARMS = ("U", "SR", "LR", "SG", "LG")  # U, RS, RL, GS, GL
ENDPOINTS = ("value", "function", "advanced", "controlled", "active")


def summary(values):
    x = np.asarray(values, dtype=float)
    se = x.std(ddof=1)/np.sqrt(len(x))
    half = stats.t.ppf(.975, len(x) - 1)*se
    return dict(mean=float(x.mean()), se=float(se), low=float(x.mean() - half), high=float(x.mean() + half),
                positive=int((x > 1e-10).sum()), negative=int((x < -1e-10).sum()))


def collect(rows):
    return {k: summary([r[k] for r in rows]) for k in rows[0]}


def load():
    records = []
    for path in sorted(RECORDS.glob("*.json")):
        data = json.loads(path.read_text())
        if hashlib.sha256(json.dumps(data["record"], sort_keys=True, allow_nan=False).encode()).hexdigest() != data["digest"]:
            raise ValueError("Changed record: " + path.name)
        records.append(data["record"]["arms"])
    if len(records) != 100:
        raise ValueError("Expected 100 records")
    return records


def main():
    records = load()
    out = dict(cohorts=len(records), endpoints={
        e: collect([tr.account(*(arms[a][e] for a in ARMS)) for arms in records]) for e in ENDPOINTS})
    out["groups"] = {g: dict(weight=records[0]["LG"]["groups"][g]["weight"], **collect(
        [tr.account(0., *(arms[a]["groups"][g]["gain"] for a in ARMS[1:])) for arms in records]))
        for g in records[0]["LG"]["groups"]}
    out["harmed"] = {a: float(np.mean([arms[a]["vs_U"]["loss"] for arms in records])) for a in ARMS[1:]}
    out["harmed_account"] = collect([tr.account(0., *(arms[a]["vs_U"]["loss"] for a in ARMS[1:])) for arms in records])
    published = {line.split(",")[0]: float(line.split(",")[3]) for line in PUBLISHED.read_text().splitlines()[1:]}
    for ours, theirs in (("timing_skill", "timing"), ("action_skill", "selection"), ("interaction", "interaction"),
                         ("total", "vs_usual")):
        if abs(out["endpoints"]["value"][ours]["mean"] - published[theirs]) > 1e-12:
            raise ArithmeticError("Differs from the published E1 contrast: " + theirs)
    known.DOCS.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    for name, part in list(out["endpoints"].items()) + list(out["groups"].items()) + [("harmed", out["harmed_account"])]:
        print(name, *("{} {:+.5f} [{:+.5f}, {:+.5f}]".format(k, part[k]["mean"], part[k]["low"], part[k]["high"])
                      for k in ("total", "speaking", "timing_share", "action_share", "interaction")), sep="\n   ")
    print(out["harmed"])


if __name__ == "__main__":
    main()
