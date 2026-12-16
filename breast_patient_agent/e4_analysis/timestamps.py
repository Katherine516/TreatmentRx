"""Local-only report-timing audit. Uses pseudonymous keys and relative days."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import median


def relative_day(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("A relative day must be finite")
    return result


def audit(reports, decisions):
    """Match the latest assessment that had actually been released by each decision."""
    records = defaultdict(list)
    seen = set()
    for r in reports:
        person, report = r["patient_key"], r["report_key"]
        if not person or not report or (person,report) in seen:
            raise ValueError("Missing or duplicate report identifier")
        seen.add((person,report))
        assessed = relative_day(r["assessment_day"])
        issued = relative_day(r["available_day"]) if r["available_day"] else None
        if issued is not None and issued < assessed:
            raise ValueError("Report predates assessment")
        records[person].append((assessed,issued))
    visits, ages, lag = set(), [], []
    counts = Counter({k:0 for k in ("no_assessment","none_released","newer_pending","available")})
    bins = Counter({b:0 for b in ("same_day","to_7","to_30","to_90","to_180","over_180")})
    for d in decisions:
        patient, key = d["patient_key"],d["decision_key"]
        if not patient or not key or (patient,key) in visits:
            raise ValueError("Missing or duplicate decision identifier")
        visits.add((patient,key))
        day = relative_day(d["decision_day"])
        assessed = [r for r in records.get(patient,[]) if r[0]<=day]
        released = [r for r in assessed if r[1] is not None and r[1]<=day]
        if not released:
            counts["none_released" if assessed else "no_assessment"] += 1
            continue
        sample, issue = max(released)
        counts["available"] += 1
        counts["newer_pending"] += int(any(a>sample for a,_ in assessed))
        age = day-sample
        ages.append(age)
        lag.append(issue-sample)
        for limit,label in zip((0,7,30,90,180,math.inf),bins):
            if age <= limit:
                bins[label] += 1
                break
    if not visits:
        raise ValueError("No decisions")
    return dict(decisions=len(visits),reports=len(seen),counts=dict(counts),
                unavailable_share=1-len(ages)/len(visits),age_bins=dict(bins),
                median_age_days=median(ages) if ages else None,
                median_release_lag_selected_days=median(lag) if lag else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports",type=Path)
    parser.add_argument("decisions",type=Path)
    args = parser.parse_args()
    with args.reports.open(newline="") as reports, args.decisions.open(newline="") as decisions:
        print(json.dumps(audit(csv.DictReader(reports),csv.DictReader(decisions)),indent=2))
