# Breast-cancer data feasibility: source-specific decisions

Search update (2026-10-20): the
[longitudinal-data catalog](BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md) adds
GENIE BPC breast (current release card: 1,130 patients), MSK-CHORD (original
breast cohort: 5,368), concrete NCTN trial products and other longitudinal
resources. Prioritize their dictionaries and released timeline fields before
assuming that only a new institutional cohort could support the study.
The [released-field audit](BREAST_SOURCE_FIELD_AUDIT_20261020.md) now inspects
GENIE's guide/synopsis and 20 actual MSK-CHORD headers. MSK has dated ECOG;
neither inspected release provides administered doses. Eligible patient counts,
completeness and treatment support remain unknown without a row-level audit.
The 18 non-breast acquisition files and their cleanup archive have been
permanently deleted locally with a checksum/deletion receipt; breast files remain intact.
The [official GENIE BPC breast description](https://aacrprojectgenie.org/data/bpc-brca-v1-0-public/)
confirms drug timing and response assessments but **no dosing information**;
patients were aged 18–56 at sequencing. A regimen-only question is a different
scope from dose optimization and needs explicit scientific review.


Reviewed 2026-10-20. This is an acquisition/eligibility matrix, not a claim that
data access or causal identification has been secured. No institution contacted,
restricted request submitted, agreement signed or bulk images downloaded.

| Source | Verified availability / local status | Potential role | Missing evidence and next action |
| --- | --- | --- | --- |
| Institutional oncology EHR/trial collaborator | No cohort supplied | Candidate source for one metastatic treatment-line comparison | Request dictionary and aggregate counts through the PI: receptor assays, prior regimens, response, doses, reasons for choice, event dates, decision-time availability and site/time coverage. Permissions first. |
| [NCI NCTN/NCORP archive](https://dctd.cancer.gov/research/networks/nctn/data-archive) | Official archive provides trial data for secondary studies; no study requested | Trial-specific policy/response research if relevant fields exist | Select an actual trial and inspect protocol/dictionary. Check treatment options, eligibility, assignment probabilities and subsequent decisions. Do not assume baseline randomization extends to switching. |
| [TCIA I-SPY2](https://www.cancerimagingarchive.net/collection/ispy2/) | Official indexed collection lists combined clinical XLSX for 985 imaging-cohort cases (719 plus 266 ACRIN-6698); workbook not acquired/field-audited in this implementation | Neoadjuvant response-data feasibility | Check treatment coding, serial response availability, missingness, overlapping subjects, actual choices and timing. Not a metastatic cohort and not proven sequential treatment-choice data. |
| [SEER-Medicare](https://healthcaredelivery.cancer.gov/seermedicare/) | Application-based linked registry/claims; not acquired | Selected utilization/treatment questions with validated ascertainment | Clinical test results, performance status and progression ascertainment are limitations; assess whether essential confounders/endpoints are observable. See [NCI limitations](https://healthcaredelivery.cancer.gov/seermedicare/considerations/measures.html). |
| Local SEER breast summaries | Existing 2026-10-06 snapshot, not changed | Incident female age marginal; contextual composition scenarios only | Not age at later treatment decision. Subtype sampling remains blocked by unresolved total discrepancy. Do not infer joint subtype/stage/age distribution. |
| Local TCGA-BRCA metadata | Snapshot documents 1,098 selected research cases; not changed | Molecular/cohort exploration | Does not establish metastatic eligibility, treatment-line histories, treatment choice or US representativeness. No training use authorized by acquisition alone. |

The public source availability above was checked through official web results.
An indexed catalog listing is not an inspection of the underlying workbook. The
985 I-SPY2 cases are not assumed to be 985 unique eligible decision trajectories;
clinical and imaging overlap must be resolved before analysis.

## Required custodian return

For each source: version, license/access approval, target population match,
unique eligible patients, explicit landmark, action-by-history counts, regimen
and dose detail, result-availability times, adverse events, outcome definition,
follow-up, loss/death ascertainment, missingness, site/calendar coverage and
overlap with other sources. Preserve absent fields as absent. Send aggregate
counts only under institutional disclosure rules; no PHI in Git or tool reports.

## Go/no-go rules

- **No line/eligibility ascertainment:** do not claim a line-specific cohort.
- **No post-baseline treatment alternatives:** do not claim sequential learning.
- **Only outcome-prediction labels:** use a separate response-prediction protocol.
- **Missing treatment reasons/important confounders:** document identification
  limitations and consider a different design; flexible learners cannot repair them.
- **Insufficient overlap/events:** narrow actions/population only through a
  prespecified amendment, or stop; do not hide the problem with clipping.
- **Only demographic data:** composition scenarios are allowed, causal clinical
  efficacy calibration is not.

Existing resources and checksums remain in
[`data/public_oncology`](../data/public_oncology/README.md). Acquisition is distinct
from acceptance. Clinical validation and a national representativeness claim
are not implied by either.
