"""The Phase A evidence matrix: every candidate parameter with its source, value, interval and status.

Values from the registry and METABRIC are read from the derived tables, never
retyped, so the matrix cannot drift from the downloads. Values read from papers
are typed once here, each with the reference ID used in the evidence plan and
the place in the paper it came from. Rendering writes the reviewed Markdown
document; `--check` fails when the document is stale.

    PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.matrix
    PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.matrix --check

Entry IDs (K-01, C-01, S-01) are stable and distinct from the plan's reference
IDs (C1, D2, ...), which appear only in the Source column.

Where a value came from ("From"):
    registry   ClinicalTrials.gov posted results, read from the derived table
    derived    computed here from METABRIC, read from the derived table
    abstract   the paper's abstract
    full text  the paper's text or tables (location given in the source)
    secondary  another paper's report of the value

Status:
    measured  a number from a named source, with its interval where one exists
    pending   the number exists but has not yet been read
    assumed   no data can supply it; it will be a declared scenario
    missing   no source found yet
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from patient_agents.evidence import fetch, registry

DOC = Path(__file__).resolve().parents[2] / "docs" / "BREAST_PATIENT_AGENT_EVIDENCE_MATRIX_20261113.md"
QLQ = ("Change From Baseline in European Organization for Research and Treatment of Cancer (EORTC) "
       "Quality of Life Questionnaire - Core 30")
STATUSES = ("measured", "pending", "assumed", "missing")


def load(snapshot=fetch.SNAPSHOT):
    base = fetch.root(snapshot) / "derived"
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(base.glob("*.json"))}


def pct(x, digits=1):
    return "{:.{}f}%".format(x, digits)


def share(affected, at_risk):
    return "{}/{} ({:.1f}%)".format(int(affected), int(at_risk), 100 * affected / at_risk)


def ci(lower, upper, scale=1.0, digits=1, unit=""):
    if lower is None or upper is None:
        return ""
    return "{:.{d}f}{u}–{:.{d}f}{u}".format(lower * scale, upper * scale, d=digits, u=unit)


def row(entry_id, setting, layer, quantity, value, interval, source, provenance, status, note=""):
    return {"id": entry_id, "setting": setting, "layer": layer, "quantity": quantity, "value": value,
            "interval": interval, "source": source, "provenance": provenance, "status": status, "note": note}


def pair(table, title, arms, klass=None):
    return [registry.value(table, title, arm, klass) for arm in arms]


def setting_k(t):
    k = t["katherine_registry"]
    reg = "C4; registry NCT01772472"
    arms = ("Trastuzumab", "Trastuzumab Emtansine")
    out = []
    a, b = pair(k, "Invasive Disease-free Survival (IDFS) Rate at 3 Years", arms)
    out.append(row("K-01", "K", "Recurrence after surgery", "3-year invasive DFS, trastuzumab (control) arm, all HR status",
                   pct(a["value"]), ci(a["lower"], a["upper"], unit="%"), reg, "registry", "measured",
                   "n = {}. The residual-disease baseline for setting K.".format(int(a["n"]))))
    out.append(row("K-02", "K", "Recurrence after surgery", "3-year invasive DFS, T-DM1 arm, all HR status",
                   pct(b["value"]), ci(b["lower"], b["upper"], unit="%"), reg, "registry", "measured", "n = {}.".format(int(b["n"]))))
    hr = registry.measure(k, "Invasive Disease-free Survival (IDFS) Rate at 3 Years")["analyses"][0]
    out.append(row("K-03", "K", "Escalation effect", "Invasive DFS hazard ratio, T-DM1 vs trastuzumab, final analysis",
                   "{:.2f}".format(hr["value"]), ci(hr["lower"], hr["upper"], digits=2), reg + "; C10", "registry", "measured",
                   "Final analysis at 8.4 years' median follow-up (C10 abstract). The primary analysis gave 0.50 (0.39–0.64; C4 abstract)."))
    a, b = pair(k, "Distant Recurrence-free Interval (DRFI) Rate at 3 Years", arms)
    dh = registry.measure(k, "Distant Recurrence-free Interval (DRFI) Rate at 3 Years")["analyses"][0]
    out.append(row("K-04", "K", "Recurrence after surgery", "3-year distant recurrence-free interval, trastuzumab / T-DM1",
                   "{} / {}".format(pct(a["value"]), pct(b["value"])),
                   "{} / {}; HR {:.2f} ({})".format(ci(a["lower"], a["upper"], unit="%"), ci(b["lower"], b["upper"], unit="%"),
                                                    dh["value"], ci(dh["lower"], dh["upper"], digits=2)),
                   reg, "registry", "measured", "Distant events are what B24 scores as 0."))
    a, b = pair(k, "Overall Survival (OS) Rate at 5 Years", arms)
    out.append(row("K-05", "K", "Recurrence after surgery", "5-year overall survival, trastuzumab / T-DM1",
                   "{} / {}".format(pct(a["value"]), pct(b["value"])),
                   "{} / {}".format(ci(a["lower"], a["upper"], unit="%"), ci(b["lower"], b["upper"], unit="%")),
                   reg, "registry", "measured", "A month-60 calibration check, not a scored endpoint."))
    out.append(row("K-06", "K", "Escalation effect", "Overall survival hazard ratio, T-DM1 vs trastuzumab", "0.66", "0.51–0.87",
                   "C10", "abstract", "measured", "Second interim OS analysis; 7-year OS 89.1% vs 84.4%."))
    a, b = pair(k, "Number of Participants Who Discontinued Treatment Due to AEs", arms)
    out.append(row("K-07", "K", "Toxicity and exposure", "Stopped study drug for adverse events, trastuzumab / T-DM1",
                   "{} / {}".format(share(a["value"], a["n"]), share(b["value"], b["n"])), "", reg, "registry", "measured",
                   "Safety population. The observed counterpart of the month-12 de-escalation decision."))
    out.append(row("K-08", "K", "Toxicity and exposure", "Switched from T-DM1 to trastuzumab after adverse events",
                   "73 of 743", "", "C7, text and Table 1", "full text", "measured",
                   "The month-12 de-escalation option as practised in the trial. When during the course they switched is not reported."))
    exposure = registry.value(k, "Median Duration of Trastuzumab Emtansine Exposure", "Trastuzumab Emtansine")
    out.append(row("K-09", "K", "Toxicity and exposure", "Median T-DM1 exposure", "{:g} months".format(exposure["value"]),
                   "range {:g}–{:g}".format(exposure["lower"], exposure["upper"]), reg, "registry", "measured",
                   "Fourteen planned three-weekly cycles; most patients are still on therapy at month 12 of the agent timeline."))
    for i, term in enumerate(("PLATELET COUNT DECREASED", "ASPARTATE AMINOTRANSFERASE INCREASED",
                              "PERIPHERAL SENSORY NEUROPATHY", "FATIGUE")):
        a, b = registry.events(k, term, "Trastuzumab"), registry.events(k, term, "Trastuzumab Emtansine")
        out.append(row("K-{:02d}".format(10 + i), "K", "Toxicity and exposure",
                       "{} (any grade), trastuzumab / T-DM1".format(term.capitalize()),
                       "{} / {}".format(share(a["affected"], a["at_risk"]), share(b["affected"], b["at_risk"])), "",
                       reg, "registry", "measured", "Non-serious events at the registry's 5% threshold; grades not posted."))
    out.append(row("K-14", "K", "Toxicity and exposure", "Grade 3 or higher adverse events, trastuzumab / T-DM1",
                   "15.7% / 26.1%", "", "C10", "abstract", "measured", "Final analysis."))
    for i, (klass, label) in enumerate((("Baseline: Physical Functioning", "baseline mean (SD)"),
                                        ("Change at Cycle 5: Physical Functioning", "change at cycle 5, mean (SD)"),
                                        ("Change at Cycle 11: Physical Functioning", "change at cycle 11, mean (SD)"),
                                        ("Change at FU Month 12: Physical Functioning", "change at follow-up month 12, mean (SD)"))):
        a, b = pair(k, QLQ, arms, klass)
        out.append(row("K-{:02d}".format(15 + i), "K", "Function",
                       "QLQ-C30 physical functioning (0–100), {}, trastuzumab / T-DM1".format(label),
                       "{:g} ({:g}) / {:g} ({:g})".format(a["value"], a["spread"], b["value"], b["spread"]), "",
                       reg, "registry", "measured", "n = {} / {}. The proposed B24 function scale.".format(int(a["n"]), int(b["n"]))))
    out.append(row("K-19", "K", "Function",
                   "Clinically meaningful deterioration in physical functioning at any assessment, trastuzumab / T-DM1",
                   "206/612 (34%) / 247/640 (39%)", "difference 5 points (0–10)", "C7, Table 2", "full text", "measured",
                   "About a third deteriorate at some point although mean change is small: the minority-harm structure the worlds declare."))
    out.append(row("K-20", "K", "Function",
                   "Clinically meaningful deterioration in role functioning at any assessment, trastuzumab / T-DM1",
                   "253/612 (41%) / 315/640 (49%)", "difference 8 points (2–13)", "C7, Table 2", "full text", "measured",
                   "The only function scale still worse on T-DM1 at follow-up month 6 (23% vs 16%)."))
    out.append(row("K-21", "K", "Tumor and persona at diagnosis", "Share of KATHERINE patients with HR-negative disease",
                   "412/1486 (27.7%)", "", "C12, Table 1", "full text", "measured",
                   "ER-negative and PgR-negative or unknown. Setting K is this minority of the trial."))
    out.append(row("K-22", "K", "Escalation effect", "Invasive DFS hazard ratio in the HR-negative subgroup", "", "",
                   "Mamounas et al. 2021 (Ann Oncol) or C4 supplement", "full text", "pending",
                   "Not in any open text read; open papers state only that benefit was consistent across subgroups."))
    out.append(row("K-23", "K", "Response at surgery", "pCR (RCB-0) after neoadjuvant chemotherapy with HER2-targeted therapy, HR−/HER2+",
                   "336/488 (68.9%)", "", "C6, Table 1", "full text", "measured",
                   "Pooled cohorts 1994–2019. Only the remaining 31% reach the month-6 escalation decision."))
    out.append(row("K-24", "K", "Response at surgery", "pCR after neoadjuvant HER2-targeted therapy, HR-negative HER2+",
                   "434/783 (55.4%)", "", "C8, Table 2", "full text", "measured",
                   "Five randomized trials, mixed trastuzumab and pertuzumab regimens. With K-23, the pCR share is a range, not a point."))
    out.append(row("K-25", "K", "Response at surgery", "RCB class shares RCB-0 / 1 / 2 / 3, HR−/HER2+ with HER2-targeted therapy",
                   "68.9% / 11.3% / 15.6% / 4.3%", "", "C6, Table 1", "full text", "measured", "n = 488."))
    out.append(row("K-26", "K", "Response at surgery", "EFS hazard ratio per unit RCB, HR−/HER2+ with HER2-targeted therapy, adjusted",
                   "2.10", "1.68–2.62", "C6, Table 2", "full text", "measured", "All HR−/HER2+ patients: 2.09 (1.73–2.53)."))
    out.append(row("K-27", "K", "Response at surgery", "EFS hazard ratio, pCR vs residual disease, HER2+", "0.35", "0.27–0.46",
                   "C8", "abstract", "measured", "Unadjusted; all HR status."))
    out.append(row("K-28", "K", "Recurrence after surgery", "4-year EFS after pCR, trastuzumab-only neoadjuvant and adjuvant",
                   "86%", "81%–89%", "C8, text", "full text", "measured",
                   "Baseline for agents with pCR, who are not escalated. 95% with dual blockade throughout."))
    out.append(row("K-32", "K", "Month-0 effect", "Total pCR, pertuzumab added vs trastuzumab and docetaxel, all HR status",
                   "39.3% / 21.8%", "difference 17.5 points (6.9–28.0)", "H1 (2020)", "abstract", "measured",
                   "PEONY; Asian population."))
    out.append(row("K-33", "K", "Month-0 effect", "5-year EFS, pertuzumab added vs not (regime continued after surgery)",
                   "84.8% / 73.7%", "HR 0.53 (0.32–0.89)", "H1 (2024)", "abstract", "measured",
                   "A whole-regime effect; no T-DM1 for residual disease. Bounds, not equals, the month-0 blip."))
    out.append(row("K-34", "K", "Month-0 effect", "pCR in HR-negative disease, dual blockade vs trastuzumab",
                   "NeoSphere 36/57 vs 21/57; PEONY 47/102 vs 10/54", "pooled RR 1.53 (1.34–1.76)", "H3, Table 1 and Results",
                   "secondary", "measured", "Not verified against the primary papers; the source has a known transcription error."))
    out.append(row("K-35", "K", "Toxicity and exposure", "Grade 3+ AEs / any-grade diarrhoea, pertuzumab added vs not, whole regime",
                   "70.6% vs 68.2% / 40.8% vs 17.3%", "", "H1 (2024), Table 2", "full text", "measured", ""))
    return out


def setting_c(t):
    e = t["ea1131_registry"]
    reg = "C11; registry NCT02445391"
    out = [
        row("C-01", "C", "Escalation effect", "DFS hazard ratio, capecitabine vs none, triple-negative subgroup", "0.58", "0.39–0.87",
            "C3", "abstract", "measured", "Subgroup n = 139 / 147 (C9, Table 1)."),
        row("C-02", "C", "Recurrence after surgery", "5-year DFS, triple-negative, capecitabine / none (control is the baseline)",
            "69.8% / 56.1%", "", "C3", "abstract", "measured", "Japan and Korea."),
        row("C-03", "C", "Escalation effect", "Overall survival hazard ratio, triple-negative subgroup", "0.52", "0.30–0.90",
            "C3", "abstract", "measured", "5-year OS 78.8% vs 70.3%."),
        row("C-04", "C", "Escalation effect", "DFS hazard ratio for adding capecitabine in triple-negative disease, across trials",
            "0.53 to 0.81", "FinXX 0.53 (0.31–0.92); CREATE-X 0.58; CBCSG-010 0.66 (0.44–0.99); USO-01062 0.81 (0.57–1.15)",
            "C9, Table 1", "secondary", "measured",
            "Trials that added capecitabine; only CREATE-X selected residual disease. CREATE-X is near the strong end."),
        row("C-05", "C", "Toxicity and exposure", "Hand-foot syndrome, capecitabine arm (any grade)", "73.4%", "",
            "C3", "abstract", "measured", ""),
        row("C-06", "C", "Toxicity and exposure", "CREATE-X grade 3+ toxicity, dose reductions and cycles completed", "", "",
            "C3 full text", "full text", "pending", "NEJM full text is not openly accessible."),
        row("C-07", "C", "Response at surgery", "EFS hazard ratio, pCR vs residual disease, triple-negative", "0.24", "",
            "C1", "abstract", "measured", ""),
        row("C-08", "C", "Response at surgery", "RCB class shares RCB-0 / 1 / 2 / 3, triple-negative",
            "43.4% / 12.0% / 33.3% / 11.4%", "", "C6, Table 1", "full text", "measured",
            "n = 1774. RCB-0 is pCR; 57% reach the month-6 escalation decision."),
        row("C-09", "C", "Response at surgery", "EFS hazard ratio per unit RCB, triple-negative, adjusted", "1.93", "1.74–2.13",
            "C6, Table 2", "full text", "measured", "Grades the residual-disease signal at month 6."),
    ]
    out += [
        row("C-18", "C", "Month-0 effect", "Carboplatin added to neoadjuvant chemotherapy: pCR odds ratio / EFS hazard ratio",
            "1.89 / 0.71", "1.41–2.55 / 0.54–0.93", "H7", "abstract", "measured",
            "Pooled patient-level data from three trials, 1,084 patients; no OS difference."),
        row("C-19", "C", "Month-0 effect", "Carboplatin EFS hazard ratio by trial: GeparSixto / CALGB 40603 / BrighTNess",
            "0.56 / 0.94 / 0.57", "0.34–0.93 / 0.67–1.32 / 0.36–0.91", "H4; H5, Results; H6", "abstract", "measured",
            "CALGB 40603 raised pCR (54% vs 41%) without an EFS gain; BrighTNess is post hoc."),
        row("C-20", "C", "Month-0 effect", "EFS hazard ratio, pembrolizumab added to carboplatin-based chemotherapy", "0.63",
            "0.48–0.82", "H8", "abstract", "measured", "A different contrast from C-18; the binary month-0 action must pick one."),
        row("C-21", "C", "Function", "QLQ-C30 physical functioning, change to week 21, pembrolizumab minus placebo",
            "-2.85 points", "-5.11 to -0.60", "H9", "abstract", "measured",
            "From a baseline of about 92; the function cost of month-0 intensification."),
        row("C-22", "C", "Response at surgery", "5-year EFS, pCR vs residual disease (CALGB 40603)", "85.5% / 56.6%",
            "HR 0.29 (0.19–0.42)", "H5, Results", "full text", "measured", "Compare C-07 (CTNeoBC, 0.24)."),
    ]
    i0, i1 = pair(e, "3-year Invasive Disease-Free Survival", ("Arm B", "Arm C"))
    hr = registry.measure(e, "3-year Invasive Disease-Free Survival")["analyses"][0]
    out.append(row("C-10", "C", "Recurrence after surgery",
                   "3-year invasive DFS, basal-type residual disease ≥1 cm, platinum / capecitabine",
                   "{} / {}".format(pct(i0["value"]), pct(i1["value"])),
                   "{} / {}; HR {:.2f} ({})".format(ci(i0["lower"], i0["upper"], unit="%"), ci(i1["lower"], i1["upper"], unit="%"),
                                                    hr["value"], ci(hr["lower"], hr["upper"], digits=2)),
                   reg, "registry", "measured",
                   "US, n = {} / {}. No untreated arm. The design assumed 67% 4-year invasive DFS with capecitabine (C11 abstract); "
                   "the residual-burden threshold selects a much higher-risk group.".format(int(i0["n"]), int(i1["n"]))))
    s0, s1 = pair(e, "3-year Overall Survival", ("Arm B", "Arm C"))
    out.append(row("C-11", "C", "Recurrence after surgery", "3-year overall survival, basal type, platinum / capecitabine",
                   "{} / {}".format(pct(s0["value"]), pct(s1["value"])),
                   "{} / {}".format(ci(s0["lower"], s0["upper"], unit="%"), ci(s1["lower"], s1["upper"], unit="%")),
                   reg, "registry", "measured", ""))
    for i, term in enumerate(("Palmar-plantar erythrodysesthesia syndrome", "Diarrhea")):
        a = registry.events(e, term, "Arm C")
        out.append(row("C-{:02d}".format(12 + i), "C", "Toxicity and exposure", "{} (any grade), capecitabine arm".format(term),
                       share(a["affected"], a["at_risk"]), "", reg, "registry", "measured",
                       "Six cycles, 14 of 21 days (C11). Compare CREATE-X's 73.4%." if i == 0 else ""))
    stops = {r["label"]: r["count"] for r in e["flow"] if r["arm"].startswith("Arm C") and r["kind"] == "not completed"}
    started = [r["count"] for r in e["flow"] if r["arm"].startswith("Arm C") and r["label"] == "Started protocol therapy"][0]
    out.append(row("C-14", "C", "Toxicity and exposure", "Did not complete capecitabine: adverse event / disease progression",
                   "{:g} / {:g} of {:g} who started".format(stops["Adverse Event"], stops["Disease progression"], started), "",
                   reg, "registry", "measured", "Participant flow; reasons are per patient."))
    return out


def metabric_rows(t, setting, first):
    s = t["metabric_settings"]["settings"][setting]
    rfs = {l["month"]: l for l in s["relapse_free"]["landmarks"]}
    age = s["age_at_diagnosis"]["quantiles"]
    ids = ["{}-{:02d}".format(setting, first + i) for i in range(3)]
    return [
        row(ids[0], setting, "Tumor and persona at diagnosis", "Age at diagnosis, median (10th–90th percentile)",
            "{:.1f}".format(age["p50"]), "{:.1f}–{:.1f}".format(age["p10"], age["p90"]),
            "B3 (METABRIC)", "derived", "measured", "n = {}; surgery-first cohort.".format(s["n"])),
        row(ids[1], setting, "Recurrence after surgery", "Relapse-free at 24 months, unselected surgery-first patients",
            "{:.1f}%".format(100 * rfs[24]["survival"]), ci(rfs[24]["lower"], rfs[24]["upper"], 100, unit="%"),
            "B3 (METABRIC)", "derived", "measured",
            "Historical care{}; not a residual-disease population. Timing shape only.".format(
                ", mostly before trastuzumab" if setting == "K" else "")),
        row(ids[2], setting, "Recurrence after surgery", "Relapse events per 100 person-years by interval (months)",
            ", ".join("{} {:.1f}".format(r["months"], r["per_100_person_years"]) for r in s["relapse_free"]["intervals"]), "",
            "B3 (METABRIC)", "derived", "measured", "The early-recurrence shape the 24-month horizon relies on."),
    ]


def shared():
    return [
        row("S-01", "Both", "Toxicity and exposure", "Grade 3–5 toxicity by CARG-BC risk group, low / intermediate / high",
            "19% / 54% / 87%", "", "D2", "abstract", "measured", "Ages 65+ only; the persona-to-susceptibility link."),
        row("S-02", "Both", "Toxicity and exposure", "Received under 85% of planned chemotherapy dose intensity", "55.5%", "",
            "D3", "abstract", "measured", "Community practice, early 2000s."),
        row("S-03", "Both", "Function", "Quality-of-life trajectory shares: excellent / very good / deteriorating / poor",
            "51.7% / 31.7% / 10.0% / 6.6%", "", "D4", "abstract", "measured",
            "CANTO, mostly HR+; a different measure from QLQ-C30 physical functioning."),
        row("S-04", "Both", "Recurrence after surgery", "3-year EFS by RCB class 0 / 1 / 2 / 3, all subtypes",
            "94% / 91% / 82% / 66%", "93–95 / 89–93 / 81–84 / 63–70", "C6, text", "full text", "measured",
            "Subtype-specific class curves are in the appendix, not read."),
        row("S-05", "Both", "Escalation effect", "Recurrence cost of de-escalating at month 12", "", "",
            "None", "—", "assumed", "Declared scenarios (plan 3.8)."),
        row("S-06", "Both", "Function", "Effect of an exercise program on perceived physical function after adjuvant therapy",
            "SMD 0.33", "0.18–0.49", "H10", "abstract", "measured",
            "63 trials; adherence about 77%. Durability of the function gain is not established. The month-18 anchor."),
        row("S-07", "Both", "Who benefits", "Which patients gain from escalation", "", "",
            "None", "—", "assumed", "Not identifiable from any source; the world family (plan 3.4)."),
        row("S-08", "Both", "Links between layers", "Persona–toxicity–outcome dependence within a patient", "", "",
            "CANTO (Tier 2)", "—", "assumed", "Declared until patient-level data are obtained."),
        row("S-09", "Both", "Toxicity and exposure", "Timing of toxicity and of stopping within the course", "", "",
            "Trial patient-level data (Tier 2)", "—", "missing",
            "Needed for the month-12 decision; registries and open papers give totals only."),
        row("S-10", "Both", "Function", "QLQ-C30 physical functioning gain vs wait list, high / low-to-moderate intensity",
            "+3.1 / +4.1 points", "0.7–5.5 / 1.6–6.6", "H13, Table 4", "full text", "measured",
            "About two-thirds breast cancer; 37% of eligible patients took part. The program's declared cost."),
        row("S-11", "Both", "Who benefits", "Exercise effect on physical function by baseline physical function",
            "larger with worse baseline", "P for interaction .003", "H12", "abstract", "measured",
            "Supports a month-18 effect that grows as function falls; the slope is pending (full text not open)."),
        row("S-12", "Both", "Who benefits", "Exercise effect moderated by demographic or clinical factors",
            "no", "physical function β 0.18 (0.13–0.23)", "H11", "abstract", "measured",
            "Persona should change uptake, not the effect, unless a reviewer approves otherwise."),
        row("S-13", "Both", "Function", "Supervised / unsupervised program effect on physical function",
            "g 0.27 / 0.09", "0.20–0.33 / -0.01 to 0.19", "H14", "abstract", "measured", ""),
    ]


def entries(snapshot=fetch.SNAPSHOT):
    tables = load(snapshot)
    return (setting_k(tables) + metabric_rows(tables, "K", 29)
            + setting_c(tables) + metabric_rows(tables, "C", 15) + shared())


def render(snapshot=fetch.SNAPSHOT):
    items = entries(snapshot)
    lines = [
        "# Patient-agent evidence matrix",
        "",
        "Generated by `patient_agents/evidence/matrix.py` from snapshot `{}`; do not edit by hand. "
        "Regenerate with `PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.matrix`.".format(snapshot),
        "",
        "Phase A of `BREAST_PATIENT_AGENT_EVIDENCE_AND_DATA_PLAN_20261112.md`. Entry IDs (K-01, C-01, S-01) are this "
        "matrix's own; the Source column uses that plan's reference IDs (C1, D2, ...). Registry and METABRIC values are "
        "read from `data/{}/derived/`; values from papers are typed once in the generator with their location. "
        "Nothing here is a simulator parameter yet, and nothing has been reviewed by a clinician.".format(snapshot),
        "",
        "From: **registry** posted trial results; **derived** computed from METABRIC; **abstract**; **full text** "
        "(location given); **secondary** another paper's report. Status: **measured** has a named source; **pending** "
        "exists but is not yet read; **assumed** cannot be measured and becomes a declared scenario; **missing** has no "
        "source yet.",
        "",
    ]
    tally = {}
    for item in items:
        tally[item["status"]] = tally.get(item["status"], 0) + 1
    lines.append("Entries: {} ({}).".format(
        len(items), ", ".join("{} {}".format(tally[s], s) for s in STATUSES if s in tally)))
    for setting, heading in (("K", "Setting K: HR−/HER2+"), ("C", "Setting C: triple-negative"), ("Both", "Both settings")):
        lines += ["", "## " + heading, "",
                  "| ID | Layer | Quantity | Value | Interval | Source | From | Status | Note |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for item in items:
            if item["setting"] == setting:
                lines.append("| {id} | {layer} | {quantity} | {value} | {interval} | {source} | {provenance} | {status} | {note} |".format(**item))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--snapshot", default=fetch.SNAPSHOT)
    parser.add_argument("--check", action="store_true", help="fail if the document is stale")
    args = parser.parse_args(argv)
    text = render(args.snapshot)
    if args.check:
        stale = not DOC.exists() or DOC.read_text(encoding="utf-8") != text
        print("Evidence matrix is stale." if stale else "Evidence matrix is current.")
        return 1 if stale else 0
    DOC.write_text(text, encoding="utf-8")
    print("Wrote", DOC.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
