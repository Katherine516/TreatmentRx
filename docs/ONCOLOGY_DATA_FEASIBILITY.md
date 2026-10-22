# Oncology Data Feasibility and Review Requirements

Current application priority (2026-10-20): breast-focused research preparation;
see [the staged protocol](BREAST_FOCUS_PROTOCOL_20261020.md) and
[source feasibility matrix](BREAST_DATA_FEASIBILITY_20261020.md). Brain-tumor
materials below are retained but not an active expansion priority. No clinical
approvals or eligible longitudinal cohort have been obtained.

This document prepares the first breast cancer and glioblastoma studies. It is
for the biostatistics professor, disease specialists and data custodians. No real
cohort has been supplied, no cancer model is trained, and neither disease is
registered for treatment recommendations. The immediate objective is to decide
whether an identifiable treatment question can be supported by obtainable data.

## Implemented feasibility check

The checker is independent of clinical scoring and never opens a release gate.
It accepts structured JSON, preserves requested record counts, reports unique
patients and decisions separately, and flags unknown or post-decision covariate
availability, duplicate decisions and patient overlap across data partitions.
Missingness and site/line/action counts do not establish positivity, adequate
power, valid diagnosis or causal identification.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.oncology_readiness --profile breast_hr_positive_her2_negative_metastatic
PYTHONPATH=src python3 -m treatmentrx.feedback.oncology_readiness --profile adult_idh_wildtype_glioblastoma
PYTHONPATH=src python3 -m treatmentrx.feedback.oncology_readiness --profile breast_hr_positive_her2_negative_metastatic --input examples/oncology_breast_cohort_template.json
```

The templates are intentionally empty synthetic containers, not acquired data.
Use local pseudonymous identifiers; do not enter direct identifiers. Reports
omit patient IDs and covariate values, but small aggregate cells still require
institutional disclosure review. No data are uploaded by this command.

## Cohort structure

Each record represents one decision, not one image or one prescription fill.
All records and modalities from a patient must share one partition. The root
requires `schema_version=oncology-feasibility-v1`, the exact `profile_id`,
`provenance` (synthetic, deidentified_observational or randomized_trial), and
`records`. A trial label is provenance, not proof of randomization at each stage.

| Field | Meaning and requirement |
| --- | --- |
| patient_id, decision_id | Pseudonymous patient token and globally unique decision token |
| site_id, partition | Site; development, calibration, final_test or external |
| line, decision_day | Positive treatment line number; landmark relative to a defined baseline |
| action_id | Versioned regimen/dose strategy identifier; catalog requires specialist approval |
| covariates | Map from field name to value, measured_day and available_day |
| actual_exposure | Components, cycle, administration_day; planned and administered therapy must eventually be separately represented |
| followup_days, outcome_event | Observed follow-up from the decision and event label; not a derived PFS or OS endpoint |

Current event labels are progression, death, response, toxicity, censored and
ongoing. An endpoint adjudicator must subsequently determine event definitions,
confirmation requirements and competing events. The checker only describes
their counts. Actual exposure is currently a presence check, not validation of
units, combinations, schedules or prescribing safety.

All covariates require observed value and measurement/availability times.
An explicit zero or false is not missing. For values such as prior treatment,
an explicitly adjudicated “none” should be recorded, not an ambiguous empty list.
Categorical coding, assay thresholds and clinical eligibility are not certified
by this structural checker.

## Disease specific dictionary

| Group | Required structured fields | Additional collection before policy learning |
| --- | --- | --- |
| Both | age, performance_status, organ_function, comorbidity, prior_treatments | Time zero, actual treatment intent, decision reason, concurrent drugs, observation process, loss to follow-up and death source |
| Breast candidate | stage, er, pr, her2, menopausal_status, disease_setting | Assay values and versions, metastatic sites, resistance, prior line outcomes, dose intensity, pCR or progression adjudication, toxicity and quality of life |
| Adult GBM candidate | diagnosis, idh, mgmt, resection_extent, steroid_dose, disease_setting | Pathology classification version, residual volume, neurofunction, surgery/RT dates and fractions, MRI baseline and suspected/confirmed progression |

The breast draft concerns HR-positive/HER2-negative metastatic disease, but its
exact line transition and actions are unresolved. The GBM draft concerns adult
IDH-wildtype disease; newly diagnosed and recurrent cohorts must not be pooled
into one target without a prespecified justification. Breast brain metastases
are not eligible merely because an intracranial tumor is present.

## Acquisition order

Start with metadata and small clinical dictionaries, not bulk images. The
[full review](AGENT_REVIEW_ONCOLOGY_20261003.md) records the inspected resources
and their limitations. Candidate sources are [TCIA I-SPY2](https://www.cancerimagingarchive.net/collection/ispy2/)
for breast response data, [TCIA CFB-GBM](https://www.cancerimagingarchive.net/collection/cfb-gbm/)
for GBM follow-up, [GDC](https://portal.gdc.cancer.gov/) for molecular/clinical
data, and trial-level applications through [Vivli](https://vivli.org/resources/requestdata/)
or [Project Data Sphere](https://data.projectdatasphere.org/).

Those are candidate sources, not claims that their schemas meet this contract.
For each source, record version, access conditions, eligible patients, regimen
detail, events, follow-up, covariate timing, missingness and patient overlap with
other collections. A public response-prediction cohort cannot be silently
substituted for a longitudinal treatment-choice cohort. Controlled-access
applications, agreements and hospital extracts require the appropriate human
authorization; none has been submitted.

## Required review decisions

1. The professor and disease specialist select one population, decision point,
   treatment comparison, endpoint and horizon.
2. The data custodian produces counts and a dictionary, including fields that
   are absent rather than guessed or backfilled from later information.
3. The professor assesses confounding, treatment support, events, censoring and
   realistic sample-size simulations; no fixed clinical sample size is asserted.
4. The clinical team approves safety and freshness rules, event adjudication,
   and a versioned action catalog. A code-level feasibility pass is insufficient.
5. After these decisions, implement the disease-specific adapters and models,
   freeze the analysis plan and reserve external and final-test patients.
