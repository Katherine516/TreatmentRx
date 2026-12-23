# GENIE BPC breast and MSK-CHORD: released-field audit

Date: 2026-10-20. Scope: public dictionaries, file headers and data definitions.
Evidence snapshot: `artifacts/breast_field_audit_20261020/`. No patient records
were retained and no models were trained. Schema availability does not establish
row completeness, eligible sample size, treatment overlap or causal identification.

## Assessment

Both resources can support serious treatment-history feasibility work. Neither
inspected release supports administered-dose optimization. MSK-CHORD has dated
performance-status records, an advantage for treatment-confounding assessment.
GENIE BPC provides richer manually curated response/end-point definitions and
breast pathology information, but no ECOG, organ-function panel or graded toxicity
fields were found in its synopsis. Those differences matter more than raw N.

Neither resource is a direct replacement for the complete-follow-up continuous
B24 simulator. Clinical endpoints, death, observation and treatment changes need
their own protocol. A numeric tumor marker is not automatically a validated
surrogate or the appropriate benefit endpoint.

## Evidence acquired and verification

- GENIE BrCa 1.0-public: the official **162-page analytical guide** and variable
  synopsis workbook were acquired and checksummed. The workbook has **872 field
  entries / 839 distinct names**, grouped into eight categories. The guide lists
  nine analytic files because index and non-index cancers have separate files.
  Field counts describe the dictionary, not populated columns in patient records.
- MSK-CHORD: metadata and **20 actual released file headers** were inspected,
  including **18 timeline files**. Only comment metadata/header lines were saved.
  Genomic matrices and patient rows were not retained. Headers were fetched from
  Git commit `eb53cc4a9b69fac59e3fa8db9d5204b2d25ba73e` rather than a moving branch.
- All seven requested dictionary/metadata resources and all 20 header requests
  succeeded. Saved-source sizes and checksums were independently verified before
  producing the field inventory. Guide pages 89 and 145 were also visually reviewed.
- `genie_field_inventory.json` preserves every variable's sheet/cell reference;
  `verified_field_mapping.json` checks the names used below against that inventory.
  MSK header files preserve exact case and spelling.

Source documents: [GENIE cohort overview](https://aacrprojectgenie.org/data/bpc-brca-v1-0-public/),
[analytical guide](https://www.aacr.org/wp-content/uploads/2025/12/GENIE-BPC-BrCa_v1.0-public-Analytic-Data-Guide.pdf),
[variable synopsis](https://www.aacr.org/wp-content/uploads/2025/12/GENIE-BPC-BrCa_v1.0-public-Variable-Synopsis.xlsx),
[MSK public file inventory](https://github.com/cBioPortal/datahub/tree/eb53cc4a9b69fac59e3fa8db9d5204b2d25ba73e/public/msk_chord_2024),
[MSK clinical-attribute API](https://www.cbioportal.org/api/studies/msk_chord_2024/clinical-attributes).

## GENIE BPC: mapping to TreatmentRx

The official cohort is 1,130 patients aged 18–56 at sequencing, selected from
MSK, DFCI and VICC with sequencing in 2013–2018. Eligibility includes stage I–IV
and a wider breast histology list than ordinary invasive carcinoma. The two-year
criterion is **possible follow-up after sequencing**, not a requirement that
everyone survived two years or has complete measurements. The eligible N for
one metastatic HR+/HER2-negative line transition remains unknown.

| Requirement | Actual documented fields / file | Interpretation and required handling |
| --- | --- | --- |
| Patient and cancer linkage | `cohort`, `record_id`, `ca_seq`; patient, diagnosis, regimen and panel-test files | Patient key alone can mix multiple primaries. `ca_seq` distinguishes diagnoses, and a regimen can appear in more than one cancer-associated row. |
| Site | `institution` | MSK/DFCI/VICC; useful for ascertainment checks, but not three independent cohorts when patients overlap. |
| Demographics | `birth_year`, `naaccr_sex_code`, `naaccr_race_code_primary`, `naaccr_ethnicity_code` | Preserve source categories and unknowns. Age at a later decision must be tied to that event, not age at sequencing or last follow-up. |
| Breast subtype and stage | `ca_bca_er`, `ca_bca_pr`, `ca_bca_her_summ`, `bca_subtype`, `stage_dx` | Diagnosis summaries; do not assume they capture the receptor status available at every later decision. |
| Dated receptor evidence | `path_er_1`…`path_er_5`, `path_pr_1`…`path_pr_5`, HER2 IHC/ISH fields and `path_erprher_add1_int`…`path_erprher_add5_int` | Link report/procedure records and use results available by the landmark. Preserve irregular source spellings, including `path_herihc_1` and `path_herish_1`. |
| Metastatic transition | `dmets_post_dx`, `dx_to_dmets_days`, site-specific metastasis intervals | Separate de novo stage IV from later metastasis. Future metastatic summaries cannot become earlier covariates. |
| Drug components | `regimen_drugs`, `drugs_drug_1`…`drugs_drug_5`, `drugs_num` | Up to five drugs per curated regimen. Investigational drugs and their durations are masked. |
| Ordering | `regimen_number`, `regimen_number_within_cancer` | Chronological regimen order, **not an adjudicated metastatic line of therapy**. |
| Treatment times | `drugs_startdt_int_1`…`_5`, `dx_drug_start_int_1`…`_5`, `dx_reg_start_int` | Two clocks coexist: days from birth and days from the associated diagnosis. Never join different origins without rebasing. |
| Treatment end | `dx_drug_end_int_1`…`_5`, `dx_drug_end_or_lastadm_int_1`…`_5`, `dx_reg_end_any_int`, `dx_reg_end_all_int` | First drug stopped, all drugs stopped and last known administration are different events. |
| Discontinuation | `drugs_dc_ynu`; `drugs_ct_yn` for trial participation | Discontinuation status exists; a structured reason for discontinuation was not found. No causal treatment-assignment probability is supplied. |
| Imaging response | `image_scan_int`, `dx_scan_days`, `image_ca`, `image_overall`; `imaging_level_dataset.csv` | Dated evidence/change assessments. Not RECIST measurements or a continuous response scale. Missing or uncertain assessments remain unknown. |
| Oncology assessments | `md_onc_visit_int`, `dx_md_visit_days`, `md_ca`, `md_ca_status` | Approximately one curated assessment per month, not all visits or decision records. Impression/plan curation can include addenda; availability lag needs assessment. |
| Serum markers | `tm_type`, `tm_num_result`, `tm_result_units`, `tm_normal_range_lower`, `tm_normal_range_upper`, `tm_spec_collect_int`, `dx_tm_days` | A real repeated numeric field exists, with units and collection timing. The guide lists CA15-3, CA19-9, CA2729, CEA, PSA and testosterone; actual breast-specific availability is unknown. |
| Death / follow-up | `hybrid_death_int`, `hybrid_death_source`, `dob_lastalive_int`, `last_oncvisit_int` | Separate death, last known alive and last oncology visit; institution-dependent death ascertainment. |
| Regimen-level endpoints | `os_g_status`, `tt_os_g_days`, `pfs_i_g_status`, `tt_pfs_i_g_days`, and medical-oncology / combined PFS variants | These derived endpoints have specific time origins and censoring rules; they are not automatically whole-policy outcomes. |
| Molecular result timing | `cpt_genie_sample_id`, `dob_cpt_report_days`, `dx_cpt_rep_days`, `cpt_report_post_death` | Sequencing availability is report-based, not biopsy-based. The schema explicitly permits reports after death. |
| Dose, organ function, ECOG, toxicity, preferences | No matching dose/ECOG/routine-organ-function/graded-toxicity field in the synopsis; official overview explicitly excludes dosing and patient-reported outcomes | Do not infer dose from drug names or labels. A treatment-safety or preference-based policy needs additional data. |

### Three consequential curation rules

1. **Regimen is not line.** Guide page 89 defines a new regimen after an eight-week
   treatment gap and records LHRH agonists separately even with concurrent drugs.
   `regimen_number_within_cancer = 2` can therefore be an overlapping component
   or a restart rather than second-line metastatic treatment. Build and review a
   line-construction algorithm from components, timing and disease setting.
2. **Masked duration is not zero exposure.** For investigational drugs, the guide
   specifies a generic drug label and end interval matching the start interval.
   This must be flagged as redaction, not interpreted as an actual one-day course.
3. **Precomputed PFS changes at switching.** Pages 98–102 describe censoring at
   the next regimen or follow-up end and distinguish imaging, oncology-note,
   either-source and both-source progression. Some text also differs on whether
   mixed disease counts. Validate against raw assessments. A next-treatment-censored
   endpoint does not directly answer a policy estimand that follows patients
   through switching; reconstruct an endpoint or explicitly choose that estimand.

The imaging guide (page 130) also documents an institution-specific difference
in how complete resolution at a metastatic site was classified. Assess response
definitions by site before pooling. Monthly note curation follows the hierarchy
and occasional scan-related exceptions in Appendix 3; note counts do not equal
the number of treatment opportunities.

## MSK-CHORD: actual public fields

The original report describes 5,368 breast-cancer patients within a mixed-cancer
cohort of 24,950. The currently queried study API lists 25,040 tumor samples;
sample counts are not patients. No current eligible breast-subgroup count was
derived from headers. The study uses CC BY-NC-ND 4.0 terms; an institutional
agreement with MSK may be needed for additional or differently licensed products.

| Requirement | Actual released file and fields | Interpretation and required handling |
| --- | --- | --- |
| Patient/sample linkage | `data_clinical_patient.txt`: `PATIENT_ID`; sample file: `SAMPLE_ID`, `PATIENT_ID` | Deduplicate patients across samples; keep all their records in the same partition. |
| Breast selection | Sample file: `CANCER_TYPE`, `CANCER_TYPE_DETAILED`, `ONCOTREE_CODE`; patient file: `HR`, `HER2` | `HR` and `HER2` have minimal released descriptions and no receptor-result timestamp in these headers. Do not silently treat them as historical decision-time assays. |
| Demographics | `GENDER`, `RACE`, `ETHNICITY`, `CURRENT_AGE_DEID` | The age field is current age, capped at 89, not age at regimen initiation. Preserve the source's gender-at-birth description without relabeling identities. |
| Timed staging | `data_timeline_diagnosis.txt`: `START_DATE`, `AJCC`, `CLINICAL_GROUP`, `PATH_GROUP`, `STAGE_CDM_DERIVED`, `SOURCE` | Prefer eligible pre-landmark evidence with a validated staging rule. |
| Unsafe global stage summary | Patient file: `STAGE_HIGHEST_RECORDED` | Highest stage across the record; can contain post-landmark information. Exclude from an earlier history unless time-bounded provenance is obtained. |
| Drug exposure | `data_timeline_treatment.txt`: `PATIENT_ID`, `START_DATE`, `STOP_DATE`, `EVENT_TYPE`, `SUBTYPE`, `AGENT`, `RX_INVESTIGATIVE`, `FLAG_OROTOPICAL` | Actual eight-column header verified. No administered dose, dose unit, cycle, discontinuation reason or adjudicated line field. Do not infer adherence from a treatment interval. |
| Prior outside treatment | `data_timeline_prior_meds.txt`: `Treatment_TYPE`, `INFERRED_TX_PROB`, `PRIOR_MED_TO_MSK` | NLP-derived evidence of prior care, not complete outside regimens. `INFERRED_TX_PROB` is **not** a propensity score for current treatment assignment. |
| ECOG | `data_timeline_performance_status.txt`: `START_DATE`, `STOP_DATE`, `ECOG` plus event metadata | Useful potential time-varying confounder. Breast-specific observation rates, coding, freshness and meaning of stop dates remain unmeasured. |
| Progression | `data_timeline_progression.txt`: `START_DATE`, `PROGRESSION`, `NLP_PROGRESSION_PROBABILITY`, `PROCEDURE_TYPE` | Classifier-derived progression evidence. Probability is not outcome uncertainty calibration or causal assignment probability. Empty intervals do not prove no progression. |
| Cancer presence | `data_timeline_cancer_presence.txt`: `HAS_CANCER`, `NLP_HAS_CANCER_PROBABILITY`, scan-region indicators | An observation stream; ascertainment depends on imaging and NLP. Model the observation process where relevant. |
| Timed metastatic sites | `data_timeline_tumor_sites.txt`: `TUMOR_SITE`, `SOURCE`, `SOURCE_SPECIFIC`, `START_DATE` and scan regions | Use dated entries. Patient-level `BONE`, `LIVER`, `LUNG`, `CNS_BRAIN`, etc. summarize history across follow-up and can leak future sites. |
| Numeric serum markers | CA15-3, CEA, CA19-9 and PSA timeline files: `TEST`, `RESULT`, `LR_UNIT_MEASURE`, `START_DATE` | Real numeric measurement schemas; availability for breast patients and regularity at a chosen horizon are unknown. These are not routine organ-function panels. |
| Molecular specimen/report context | Specimen file: `SAMPLE_ID`; specimen-surgery file: `SAMPLE_ID`, `START_DATE`, `SEQ_DATE` | Specimen acquisition and sequencing differ. A sequencing timestamp alone does not certify when a result was available to the clinician. |
| Survival | Patient file: `OS_MONTHS`, `OS_STATUS` | Header explicitly anchors OS at the **first sequenced sample**, not diagnosis or treatment start. Death before sequencing is encoded with OS=0; some alive patients with earlier last contact have NA. |
| Safety, comorbidity, dose and treatment rationale | No dedicated released timeline file or header field for general safety labs, graded adverse events, administered drug doses or rationale | Classify as unavailable in the inspected public schema; do not claim raw MSK records lack these data. |

### Time origins and retrospective summaries

The [maintainer clarification](https://groups.google.com/g/cbioportal/c/yEow4jNwPvE/m/89uz89JaBQAJ)
states that timeline values are relative to tumor sequencing. The OS header
independently establishes the first-sequenced-sample anchor for survival.
`START_DATE` and `STOP_DATE` are relative day coordinates, not actual calendar
dates. Confirm the exact anchor if mixing releases or adding external samples.

For a treatment start at relative day `s`, evaluate events at `t-s`. Reconstruct
death/censor timing consistently before using OS measured from zero. Do not
interpret `OS_MONTHS` directly as survival from treatment initiation, and do not
silently treat a sequencing-origin zero as proof of zero treatment benefit.
Patient selection requires surviving/being observed to sequencing in most
analyses. Re-anchoring arithmetic alone does not remove delayed-entry selection.

The metadata descriptions explicitly say "highest recorded" stage and "history
of" tumor sites. Those are evidence of retrospective aggregation. `HISTORY_OF_PDL1`
has the same risk. Even a predictive improvement from these fields would not
justify their use in a prospective treatment history. `STYLE_COLOR` fields are
display attributes and must never be model features.

## Feasibility decisions

| Intended claim | GENIE BPC breast | MSK-CHORD |
| --- | --- | --- |
| Describe treatment/response trajectories | Promising, after access and row audit | Promising, after patient-level row audit |
| Construct regimen-level decision histories | Needs cancer-linked deduplication and reviewed line rules | Needs component grouping, setting/line adjudication and timing checks |
| Estimate causal policy value | Important measured-confounder gaps; not established | Dated ECOG helps, but important confounders/availability remain unresolved |
| Learn administered-dose strategies | Unsupported by current extract | Unsupported by inspected treatment header |
| Optimize a continuous biomarker at 24 months with no death/loss | Not supported by the dictionary alone | Not supported by the headers alone |
| Validate a clinical safety/recommendation layer | Insufficient public fields | Insufficient public fields |

The next concrete task is a **row-level cohort feasibility audit**, not a model
fit. For each candidate decision, count eligible HR+/HER2-negative patients,
metastatic evidence dated before treatment, candidate regimen alternatives,
pre-treatment ECOG/receptor/marker availability, follow-up, deaths and missing
events. Quantify the impact of masking and uncertain dates. Without patient
records, none of those completeness/support counts is known from this audit.

Prefer one post-sequencing, clinically reviewed regimen comparison if data
support it, with an explicitly defined endpoint. Choose the availability rule
for genomic results before constructing covariates. If adequate confounding
information cannot be obtained, report descriptive/predictive results or a
simulation methods study rather than assert individualized causal benefit.
MSK appears attractive for the first public-data feasibility extract because it
has dated ECOG; GENIE is valuable for curated outcome definitions and a separate
site-sensitivity analysis. MSK contributes to GENIE, so patient disjointness must
be demonstrated before calling one an independent external validation cohort.

### Ordered next steps

1. **Freeze a feasible clinical question with an oncologist.** Specify disease
   setting/subtype, landmark, regimen alternatives, eligibility and endpoint.
   Do not carry the synthetic no-death/no-loss B24 target into these records.
2. **Audit rows before fitting.** Under the applicable access terms, count unique
   patients per action, pre-landmark measurements, observation gaps, events and
   later decisions. Report each exclusion and missingness denominator. Start
   with MSK's dated ECOG feasibility; inspect GENIE through its permitted access
   route if its richer curated outcomes are needed. No requests were submitted.
3. **Validate the history builder.** Test clock rebasing, last-available results,
   regimen-component grouping, masked intervals, multiple primaries and patient
   partitioning on reviewed records. Exclude global future summaries. Record
   sequencing selection and external-cohort overlap explicitly.
4. **Choose the permitted analysis.** Proceed to an observational policy protocol
   only if essential confounders, alternatives and follow-up are credible. If
   not, retain a descriptive/predictive feasibility analysis and the synthetic
   methods benchmark. Obtain a supplemental clinical extract before any dose
   or treatment-safety claim; neither schema closes those gaps.

## Verification of this change

All **40 targeted tests** passed: 14 retirement/purge tests, 23 documentation
tests and three serving baseline/import tests. All 31 acquired evidence files
match their manifest sizes/hashes, and all 20 retained MSK header hashes
reconstruct. Every simple field identifier displayed above was checked against
the GENIE inventory or actual MSK headers. `git diff --check` passes. This is
not a full regression rerun or patient-level evaluation; prior independent
evaluations were not rerun or edited.

## Permanent cleanup

At the user's explicit request, the 18 retired brain/CNS files totaling
4,235,309 bytes and their cleanup archive were **permanently deleted locally**.
The original acquisition manifest and a checksum/deletion receipt remain.
Restoration from that cleanup archive is unavailable. This operation does not
rewrite Git history or control copies in external backups or public repositories.

The updated offline verifier checks **21 retained acquisition files and one
TCGA breast cohort**, reporting the 18 intentional deletions separately. It does
not claim to verify bytes that no longer exist. Breast files and study artifacts
were not deletion targets. Fourteen archive/purge tests cover exact targets,
modified files, unrelated contents, receipt validation and restoration failure.
