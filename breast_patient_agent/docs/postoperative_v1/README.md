# K-postoperative-1 • Historical research simulation

**15 December 2026 • Review pending**  
Keep this exercise separate from the clinical registry and from S1. It uses public aggregates and has no patient input or clinical decision interface. Review by a breast oncologist, a methods specialist and a patient representative remains pending.

## Question and estimand

How much of the time course of invasive disease-free survival (IDFS) is determined by three-year estimates? Our population of interest is the historical KATHERINE HR-negative subgroup with HER2-positive early breast cancer and residual invasive disease in the breast or axillary nodes after taxane- and trastuzumab-based neoadjuvant therapy and surgery. Time zero is randomization. The sole decision is assignment to trastuzumab or trastuzumab emtansine (T-DM1). We model remaining free of an IDFS event by time since assignment, regardless of subsequent treatment changes. Invasive local or regional recurrence, distant recurrence, contralateral invasive breast cancer and death from any cause count as events. The model cannot separate them or estimate functional state, overall survival or the effect of actual exposure.

The subgroup is ER negative with PgR negative or unknown in the [KATHERINE forest plot, Figure 4](https://www.medsafe.govt.nz/profs/datasheet/k/kadcylainj.pdf#page=22). We infer no stage II–III restriction. The present US setting includes the [May 2026 FDA indication and DESTINY-Breast05 comparison](https://www.fda.gov/drugs/cancer-approvals/fda-approves-two-separate-indications-fam-trastuzumab-deruxtecan-nxki-her2-positive-early-stage). This historical exercise cannot establish appropriate treatment choices today. The [metastatic HR-positive protocol](../../../examples/breast_focus_protocol_v1.json) concerns a different disease setting.

## Evidence matrix supplement

This version adds to the unmodified [November snapshot](../BREAST_PATIENT_AGENT_EVIDENCE_MATRIX_20261113.md). Each pair below is ordered trastuzumab then T-DM1. [Machine-readable inputs](../../postoperative/k_v1.json) include the data sheet SHA-256. Recheck the figure if the regulator replaces that PDF.

| Record | Population | Quantity | Source and use |
|---|---|---|---|
| K-22 update | HR negative | T-DM1 vs trastuzumab hazard ratio 0.50, 95% CI 0.33–0.74 | [Figure 4](https://www.medsafe.govt.nz/profs/datasheet/k/kadcylainj.pdf#page=22), reported estimate. Context only. |
| K-P1 | HR negative | 36-month IDFS 66.6% and 82.1%, n = 203 and 209 | Same figure, Kaplan–Meier calibration targets. The 61 and 38 events through cutoff have different follow-up. |
| K-P2 | HR positive | 36-month IDFS 80.7% and 90.7%, n = 540 and 534 | Same figure, separate calibration solely for the mixture comparison. |
| K-P3 | All HR | 36-month IDFS 77.0% and 88.3% | [Primary publication](https://pubmed.ncbi.nlm.nih.gov/30516102/), comparison only. Keep K-01/02 registry values of 77.1% and 88.4% separate. |
| K-P4 | All HR | 84-month IDFS 67.1% and 80.8% | [Later follow-up](https://pubmed.ncbi.nlm.nih.gov/39813643/), stress test only. Same trial, no independent validation. |
| K-P5 | Each arm and subgroup | Weibull shape 0.7, 1.0 or 1.4 | Assumed scenarios. No shape was fitted or selected from the follow-up comparison. |

## What the simulation found

We specify S(t) = S(36)^((t/36)^k) with time in months. The cumulative hazard at month 36 is calibrated as −log S(36). Four independent streams of 250,000 synthetic event times reuse draws across shape assumptions within each cell. Event times follow the inverse cumulative hazard. We simulate no censoring or treatment switches. The largest difference between sampled and analytic probabilities was 0.154 percentage points. Monte Carlo standard errors describe numerical precision only. Trial sampling error, subgroup multiplicity, possible informative censoring and transport uncertainty remain unmodeled.

| Assumed shape | HR-negative IDFS at month 6, % | Weighted all-HR IDFS at month 84, % |
|---|---|---|
| 0.7 | 89.05 / 94.53 | 62.40 / 79.92 |
| 1.0 | 93.45 / 96.77 | 54.65 / 74.99 |
| 1.4 | 96.75 / 98.41 | 43.23 / 66.95 |

**Each row fits the same month-36 subgroup data exactly.** At 36 months, weighting the subgroups by their arm-specific denominators gives 76.85% and 88.28%. This mixture need not reproduce a pooled Kaplan–Meier curve under censoring and rounding. At 84 months all three scenarios underpredict both all-HR estimates. The constant-hazard scenario misses by 12.45 and 5.81 percentage points. A single landmark is insufficient for a six-month transition model. These values cannot populate S1 or identify personal responses.

Run `PYTHONPATH=breast_patient_agent python3 -m postoperative.simulate` from the project root. Inspect [analytic and sampled values](scenarios.csv), [aggregate checks](overall_checks.csv) and [checksums](audit.json).

## Data contract for a future protocol

| Record | Required times and fields | Permitted use |
|---|---|---|
| Baseline | Pseudonymous study ID, site and era, test date, result availability, ER/PgR/HER2 assay and values, initial stage, nodal status, prior treatments with dates, surgery and pathology, residual burden, organ function, performance status, patient goals | Use only results available by decision time. Keep missing status explicit. |
| Decision | Eligibility, feasible alternatives and reason, report age, decision time, intent before advice, offer, recommendation, acceptance, order, override and reason | Estimate the advice strategy with observed uptake. Never infer receipt from an order. |
| Exposure | Administration time, dose and modifications, start, hold, stop or switch, reason and reporter | Distinguish preferences, clinician decisions, access failure, toxicity and missing documentation. Exposure effects require a separate estimand. |
| Follow-up | Scheduled and actual assessment, report release, toxicity grade and onset, patient-reported instrument and version, function score, symptoms, preferences, recurrence site and date, death, censor date and reason | Record event ascertainment and missingness independently. Exclude future information from earlier features. |

Next obtain clinician-reviewed eligibility, competing events, horizons and tolerances. Confirm feasibility and permissions, then freeze external checks before fitting further trajectories. Assess I-SPY coverage for preoperative response only where documented. Obtain longitudinal patient-reported function separately. Reserve an independent period or site with subgroup counts, risk sets and ascertainment details. Check calibration by arm and subgroup at prespecified times, uncertainty, function, missingness and exposure pathways. Withhold policy comparisons while these inputs remain unresolved.
