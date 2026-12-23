"""Aggregate METABRIC tables for settings K and C, from the cBioPortal clinical files.

What METABRIC can and cannot supply. Its patients were treated surgery-first,
mostly before trastuzumab, and it records no neoadjuvant response. So it gives
the mix at diagnosis (age, size, nodes, grade, stage), the treatment actually
received, and relapse timing under historical care. It cannot give residual
disease, pCR, or a modern HER2+ baseline; those come from the trials. Its
relapse-free status counts loco-regional relapse, distant relapse and
breast-cancer death as events (the cBioPortal definition), and censors other
deaths.

Only aggregate counts and Kaplan-Meier estimates leave this module.
"""
from __future__ import annotations

import csv
import math

LANDMARKS = (12, 24, 36, 60, 120)
INTERVALS = ((0, 12), (12, 24), (24, 36), (36, 60), (60, 120))
# Bands are half-open, [low, high).
AGE_BANDS = ((0, 40, "<40"), (40, 50, "40-49"), (50, 60, "50-59"), (60, 70, "60-69"), (70, 200, "70+"))
NODE_BANDS = ((0, 1, "0"), (1, 4, "1-3"), (4, 10, "4-9"), (10, 10 ** 6, "10+"))

SETTINGS = {
    "K": "HR-/HER2+: ER negative, PR negative, HER2 positive",
    "C": "triple-negative: ER negative, PR negative, HER2 negative",
}


def read(path):
    """cBioPortal tab-separated file: leading '#' lines are metadata, then a header row."""
    with open(path, encoding="utf-8") as handle:
        lines = [line for line in handle if not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def setting(sample):
    """K, C, or None. Missing receptor status is never imputed."""
    er, pr, her2 = sample["ER_STATUS"], sample["PR_STATUS"], sample["HER2_STATUS"]
    if er != "Negative" or pr != "Negative":
        return None
    return {"Positive": "K", "Negative": "C"}.get(her2)


def number(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def kaplan_meier(times, events, landmarks=LANDMARKS):
    """Survival at each landmark with a log-log Greenwood 95% interval.

    Events at a time precede censorings at that time, the usual convention.
    Returns None for a landmark beyond the last observed time.
    """
    data = sorted(zip(times, events), key=lambda pair: (pair[0], -pair[1]))
    at_risk, survival, greenwood = len(data), 1.0, 0.0
    curve, index = [], 0
    while index < len(data):
        time = data[index][0]
        deaths = removed = 0
        while index < len(data) and data[index][0] == time:
            deaths += data[index][1]
            removed += 1
            index += 1
        if deaths:
            survival *= 1 - deaths / at_risk
            if at_risk > deaths:
                greenwood += deaths / (at_risk * (at_risk - deaths))
        curve.append((time, survival, greenwood, at_risk - removed))
        at_risk -= removed
    last = data[-1][0] if data else 0
    out = []
    for landmark in landmarks:
        if landmark > last:
            out.append({"month": landmark, "survival": None, "lower": None, "upper": None, "at_risk_after": None})
            continue
        s, g, risk = 1.0, 0.0, len(data)
        for time, s_t, g_t, remaining in curve:
            if time > landmark:
                break
            s, g, risk = s_t, g_t, remaining
        lower = upper = None
        if 0 < s < 1 and g > 0:
            spread = 1.96 * math.sqrt(g) / abs(math.log(s))
            lower, upper = s ** math.exp(spread), s ** math.exp(-spread)
        out.append({"month": landmark, "survival": s, "lower": lower, "upper": upper, "at_risk_after": risk})
    return out


def interval_rates(times, events, intervals=INTERVALS):
    """Events per 100 person-years within each interval: the shape of relapse over time."""
    out = []
    for start, end in intervals:
        exposure = sum(max(0.0, min(t, end) - start) for t in times) / 12
        count = sum(1 for t, e in zip(times, events) if e and start < t <= end)
        out.append({"months": "{}-{}".format(start, end), "events": count,
                    "person_years": exposure, "per_100_person_years": 100 * count / exposure if exposure else None})
    return out


def counts(values, bands=None):
    total = len(values)
    if bands is None:
        tally = {}
        for value in values:
            key = value if value not in ("", "NA") else "missing"
            tally[key] = tally.get(key, 0) + 1
    else:
        tally = {label: 0 for _, _, label in bands}
        tally["missing"] = 0
        for value in values:
            x = number(value)
            label = "missing" if x is None else next(l for lo, hi, l in bands if lo <= x < hi)
            tally[label] += 1
    return {key: {"n": n, "share": n / total} for key, n in sorted(tally.items())}


def quantiles(values, probabilities=(0.1, 0.25, 0.5, 0.75, 0.9)):
    data = sorted(x for x in (number(v) for v in values) if x is not None)
    if not data:
        return {}
    out = {"n": len(data), "mean": sum(data) / len(data)}
    for p in probabilities:
        position = p * (len(data) - 1)
        low = int(math.floor(position))
        high = min(low + 1, len(data) - 1)
        out["p{:02d}".format(int(round(100 * p)))] = data[low] + (data[high] - data[low]) * (position - low)
    return out


def survival(patients, months, status, event_label):
    pairs = [(number(p[months]), p[status]) for p in patients]
    pairs = [(t, s.startswith(event_label)) for t, s in pairs if t is not None and s not in ("", "NA")]
    times, events = [t for t, _ in pairs], [int(e) for _, e in pairs]
    return {"n": len(times), "events": sum(events),
            "landmarks": kaplan_meier(times, events), "intervals": interval_rates(times, events)}


def summarize(patient_path, sample_path):
    patients = {row["PATIENT_ID"]: row for row in read(patient_path)}
    samples = read(sample_path)
    groups = {key: [] for key in SETTINGS}
    for sample in samples:
        key = setting(sample)
        if key and sample["PATIENT_ID"] in patients:
            groups[key].append((patients[sample["PATIENT_ID"]], sample))
    out = {"source": "METABRIC, cBioPortal datahub brca_metabric",
           "patients_in_files": len(patients), "settings": {}}
    for key, rows in groups.items():
        people = [p for p, _ in rows]
        out["settings"][key] = {
            "definition": SETTINGS[key],
            "n": len(rows),
            "age_at_diagnosis": {"bands": counts([p["AGE_AT_DIAGNOSIS"] for p in people], AGE_BANDS),
                                 "quantiles": quantiles([p["AGE_AT_DIAGNOSIS"] for p in people])},
            "tumor_size_mm": quantiles([s["TUMOR_SIZE"] for _, s in rows]),
            "positive_nodes": counts([p["LYMPH_NODES_EXAMINED_POSITIVE"] for p in people], NODE_BANDS),
            "grade": counts([s["GRADE"] for _, s in rows]),
            "stage": counts([s["TUMOR_STAGE"] for _, s in rows]),
            "menopausal_state": counts([p["INFERRED_MENOPAUSAL_STATE"] for p in people]),
            "chemotherapy": counts([p["CHEMOTHERAPY"] for p in people]),
            "hormone_therapy": counts([p["HORMONE_THERAPY"] for p in people]),
            "radiotherapy": counts([p["RADIO_THERAPY"] for p in people]),
            "relapse_free": survival(people, "RFS_MONTHS", "RFS_STATUS", "1:"),
            "overall_survival": survival(people, "OS_MONTHS", "OS_STATUS", "1:"),
            "vital_status": counts([p["VITAL_STATUS"] for p in people]),
        }
    return out
