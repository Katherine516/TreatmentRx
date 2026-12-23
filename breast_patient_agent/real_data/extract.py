"""The one-decision cohort from the local MSK-CHORD release (protocol Sections 2-3).

Reads the raw files from a path given on the command line and writes the
patient-level extract and the flow counts to a git-ignored folder. Every rule is
the 2026-12-22 draft; none is oncologist-reviewed. Timeline days are relative to
the first sequenced sample; months are days / 30.4375.

    PYTHONPATH=src:breast_patient_agent python3 -m real_data.extract \
        --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/derived
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import pathlib

CDK = frozenset({"PALBOCICLIB", "RIBOCICLIB", "ABEMACICLIB", "LETROZOLE-RIBOCICLIB"})
OVARIAN = frozenset({"LEUPROLIDE", "GOSERELIN", "TRIPTORELIN"})  # suppression often spans lines
DISTANT = frozenset({"Bone", "Liver", "Lung", "CNS/Brain", "Pleura", "Adrenal Glands", "Intra-Abdominal"})
VISCERAL = frozenset({"Liver", "Lung", "Pleura", "Adrenal Glands", "Intra-Abdominal"})
ADC = frozenset({"SACITUZUMAB GOVITECAN", "FAM-TRASTUZUMAB DERUXTECAN", "ADO-TRASTUZUMAB EMTANSINE"})
SYSTEMIC = frozenset({"Chemo", "Hormone", "Targeted", "Biologic", "Investigational", "Immuno"})
COURSE_GAP = 90
SWITCH_WINDOW = 30
ECOG_LOOKBACK = 180
CA_LOOKBACK = 90
MONTH = 30.4375
CDK_CAP_MONTHS = 36.0


def read(raw, name):
    with open(pathlib.Path(raw) / "{}.txt".format(name)) as handle:
        return list(csv.DictReader((line for line in handle if not line.startswith("#")), delimiter="\t"))


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def _by_patient(rows, keep, value):
    out = collections.defaultdict(list)
    for r in rows:
        if r["PATIENT_ID"] in keep:
            v = value(r)
            if v is not None:
                out[r["PATIENT_ID"]].append(v)
    return out


def cdk_course(treatments):
    """First CDK4/6 course: (start, end), joining records less than COURSE_GAP days apart."""
    cdk = [t for t in treatments if t["AGENT"] in CDK]
    if not cdk:
        return None
    start = num(cdk[0]["START_DATE"])
    end = _stop(cdk[0], start)
    for t in cdk[1:]:
        s = num(t["START_DATE"])
        if s - end > COURSE_GAP:
            break
        end = max(end, _stop(t, s))
    return start, end


def _stop(t, start):
    """Stop day, or the start when it is missing; an explicit test, so a stop on day 0 counts."""
    stop = num(t["STOP_DATE"])
    return start if stop is None else stop


def next_line(treatments, start, end):
    """(day, class, agents, late) of the line after the CDK4/6 course, or None.

    `late` is 1 when the agent that decided the class started after time zero (within the
    30-day window). Classifying on it is a small immortal-time problem, which is reported, not
    corrected, in this round (protocol Section 8)."""
    later = [t for t in treatments
             if t["SUBTYPE"] in SYSTEMIC and t["AGENT"] not in CDK | OVARIAN
             and num(t["START_DATE"]) > start + 30 and num(t["START_DATE"]) >= end - SWITCH_WINDOW]
    if not later:
        return None
    day = num(later[0]["START_DATE"])
    block = [t for t in later if num(t["START_DATE"]) <= day + SWITCH_WINDOW]
    kinds = {t["SUBTYPE"] for t in block}
    agents = {t["AGENT"] for t in block}
    if "Investigational" in kinds:
        kind, decides = "investigational", lambda t: t["SUBTYPE"] == "Investigational"
    elif "Chemo" in kinds:
        kind, decides = "chemotherapy", lambda t: t["SUBTYPE"] == "Chemo"
    elif agents & ADC:
        kind, decides = "antibody-drug conjugate", lambda t: t["AGENT"] in ADC
    elif "Hormone" in kinds:
        kind, decides = "endocrine-based", lambda t: t["SUBTYPE"] == "Hormone"
    else:
        kind, decides = "other targeted only", lambda t: True
    late = int(min(num(t["START_DATE"]) for t in block if decides(t)) > day)
    return day, kind, sorted(agents), late


def last_within(values, day, lookback):
    """Latest (date, value) with day - lookback <= date <= day, else None."""
    eligible = [(d, v) for d, v in values if day - lookback <= d <= day]
    return max(eligible)[1] if eligible else None


def build(raw):
    samples = read(raw, "data_clinical_sample")
    breast = {s["PATIENT_ID"] for s in samples if s["CANCER_TYPE"] == "Breast Cancer"}
    patients = {p["PATIENT_ID"]: p for p in read(raw, "data_clinical_patient") if p["PATIENT_ID"] in breast}
    keep = {pid for pid, p in patients.items() if p["HR"] == "Yes" and p["HER2"] == "No"}
    flow = collections.OrderedDict()
    flow["breast patients"] = len(breast)
    flow["HR+/HER2- (patient-level flags)"] = len(keep)

    treatments = collections.defaultdict(list)
    for t in read(raw, "data_timeline_treatment"):
        if t["PATIENT_ID"] in keep and num(t["START_DATE"]) is not None:
            treatments[t["PATIENT_ID"]].append(t)
    for v in treatments.values():
        v.sort(key=lambda t: num(t["START_DATE"]))
    stage4 = _by_patient(read(raw, "data_timeline_diagnosis"), keep,
                         lambda d: num(d["START_DATE"]) if "BREAST" in d["DX_DESCRIPTION"]
                         and d["STAGE_CDM_DERIVED"] == "Stage 4" else None)
    sites = _by_patient(read(raw, "data_timeline_tumor_sites"), keep,
                        lambda s: (num(s["START_DATE"]), s["TUMOR_SITE"])
                        if s["TUMOR_SITE"] in DISTANT and num(s["START_DATE"]) is not None else None)
    ecog = _by_patient(read(raw, "data_timeline_performance_status"), keep,
                       lambda e: (num(e["START_DATE"]), e["ECOG"]) if num(e["START_DATE"]) is not None else None)
    progression = _by_patient(read(raw, "data_timeline_progression"), keep,
                              lambda g: num(g["START_DATE"]) if g["PROGRESSION"] == "Y" else None)
    ca153 = _by_patient(read(raw, "data_timeline_ca_15-3_labs"), keep,
                        lambda c: (num(c["START_DATE"]), num(c["RESULT"]))
                        if num(c["START_DATE"]) is not None and num(c["RESULT"]) is not None else None)

    counts = collections.Counter()
    classes = collections.Counter()
    cohort = []
    for pid in sorted(keep):
        tx = treatments.get(pid, [])
        course = cdk_course(tx)
        if course is None:
            continue
        counts["received a CDK4/6 inhibitor"] += 1
        start, end = course
        metastatic = [d for d in stage4.get(pid, []) if d is not None] + [d for d, _ in sites.get(pid, [])]
        if not any(d <= start + 30 for d in metastatic):
            continue
        counts["metastatic evidence dated by CDK4/6 start + 30 days"] += 1
        line = next_line(tx, start, end)
        if line is None:
            counts["no later systemic line"] += 1
            continue
        day, kind, agents, late = line
        classes[kind] += 1
        if kind not in ("chemotherapy", "endocrine-based"):
            continue
        counts["next line chemotherapy or endocrine-based"] += 1
        if day < 0:
            counts["excluded: next line started before sequencing"] += 1
            continue
        p = patients[pid]
        os_months = num(p["OS_MONTHS"])
        if os_months is None:
            counts["excluded: overall survival missing"] += 1
            continue
        follow = os_months - day / MONTH
        if follow < 0:
            counts["excluded: follow-up ends before time zero"] += 1
            continue
        before = [(d, s) for d, s in sites.get(pid, []) if d <= day]
        site_names = {s for _, s in before}
        status = last_within(ecog.get(pid, []), day, ECOG_LOOKBACK)
        ca = last_within(ca153.get(pid, []), day, CA_LOOKBACK)
        prior = [t for t in tx if num(t["START_DATE"]) < start]
        age = num(p["CURRENT_AGE_DEID"])
        cohort.append(dict(
            key=pid,
            a=int(kind == "chemotherapy"),
            time=max(follow, 1.0 / MONTH),
            event=int(p["OS_STATUS"].startswith("1")),
            ecog="missing" if status is None else ("2+" if status in ("2", "3", "4") else status),
            visceral=int(bool(site_names & VISCERAL)),
            liver=int("Liver" in site_names),
            cns=int("CNS/Brain" in site_names),
            log_ca153=None if ca is None else math.log(max(ca, 1.0)),
            cdk_months=min((end - start) / MONTH, CDK_CAP_MONTHS),
            progression=int(any(end - 60 <= d <= day for d in progression.get(pid, []))),
            de_novo=int(any(d is not None for d in stage4.get(pid, []))),
            prior_chemo=int(any(t["SUBTYPE"] == "Chemo" for t in prior)),
            prior_endocrine=int(any(t["SUBTYPE"] == "Hormone" and num(t["START_DATE"]) < start - 30 for t in prior)),
            outside={"Prior medications to MSK": "yes", "No prior medications": "no"}.get(p["PRIOR_MED_TO_MSK"], "unknown"),
            age=None if age is None else age - follow / 12.0,
            agents=agents,
            classified_late=late,
            descriptive=dict(gender=p["GENDER"], race=p["RACE"], ethnicity=p["ETHNICITY"],
                             smoking=p["SMOKING_PREDICTIONS_3_CLASSES"]),
        ))
    counts["cohort"] = len(cohort)
    for arm in ("chemotherapy", "endocrine-based"):
        counts["cohort {} lines classified by an agent starting after time zero".format(arm)] = sum(
            r["classified_late"] for r in cohort if r["a"] == int(arm == "chemotherapy"))
    flow.update(counts)
    flow["next-line classes"] = dict(classes)
    return cohort, flow


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out)
    if "artifacts" not in out.resolve().parts:
        raise SystemExit("refusing to write patient-level data outside the git-ignored artifacts/ folder")
    out.mkdir(parents=True, exist_ok=True)
    cohort, flow = build(args.raw)
    (out / "cohort.json").write_text(json.dumps(cohort, indent=1))
    (out / "flow.json").write_text(json.dumps(flow, indent=2))
    print(json.dumps(flow, indent=2))


if __name__ == "__main__":
    main()
