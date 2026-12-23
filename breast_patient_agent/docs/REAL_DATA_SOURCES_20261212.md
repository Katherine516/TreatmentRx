# Breast patient agents · Real-data sources and feasibility audit

12 December 2026 · [Project review](../../docs/TREATMENTRX_PROJECT_REVIEW_20261212.md) · [Study E1 plan](TREATMENT_SELECTION_AND_TIMING_PLAN_20261212.md) · [Prior evidence matrix](BREAST_PATIENT_AGENT_EVIDENCE_MATRIX_20261113.md)

**Decision.** Run E1 on synthetic histories. For disease-specific work, start with stage II–III non-metastatic HR-negative/HER2-positive disease. Use the public I-SPY tables to test data extraction, investigate CANTO for longitudinal function and toxicity, and investigate KATHERINE for a more closely defined postoperative population. Neither an image collection nor a trial response table contains the full decision process.

## 1. Public data checked directly

I inspected three public clinical workbooks in memory, including sheet layouts, field names and aggregate counts. No patient-level records or images were saved to the project. Counts refer to these specific releases. The subtype counts below are feasibility screens before clinical eligibility checks. They must not be treated as estimates of treatment effectiveness.

| Priority | Verified release | What we can use | What remains missing |
|---|---|---|---|
| 1 | [I-SPY 2 on TCIA](https://www.cancerimagingarchive.net/collection/ispy2/) · [Clinical workbook](https://www.cancerimagingarchive.net/wp-content/uploads/ISPY2-Imaging-Cohort-1-Clinical-Data.xlsx) | 985 unique IDs, 13 arm labels, HR, HER2, MammaPrint field, pathological complete response (pCR), age and demographic fields | No stage column in this workbook, no longitudinal function, ordered versus taken drug history, timing of recommendations or recurrence times |
| 2 | [I-SPY 1 / ACRIN 6657](https://www.cancerimagingarchive.net/collection/ispy1/) · [Clinical and outcome workbook](https://www.cancerimagingarchive.net/wp-content/uploads/I-SPY-1-All-Patient-Clinical-and-Outcome-Data.xlsx) | 221 linked IDs across clinical and outcome sheets, receptor fields, four MRI measurement columns, pCR, residual cancer burden (RCB) class, recurrence-free survival (RFS) and event indicator | Historical treatment context, incomplete response labels and no repeated patient-reported function in these sheets |
| 3 | [Post-NAT-BRCA](https://www.cancerimagingarchive.net/collection/post-nat-brca/) · [Clinical features](https://www.cancerimagingarchive.net/wp-content/uploads/FINAL-BreastPathQ_TrainTest_Clinical_Features.xlsx) | 96 scans from 54 patients. Slide-level clinical features include treatment categories, receptor tests, residual tumor size, nodes and cellularity. Expert annotations and images are listed separately | Selected for residual invasive disease. Cannot estimate pCR prevalence, test a complete pCR classifier or determine the preferred treatment |

### I-SPY 2 · first extraction task

The [collection documentation](https://www.cancerimagingarchive.net/collection/ispy2/) describes 719 cases in the core collection plus 266 from ACRIN 6698 in Imaging Cohort 1. The linked 985-row table already includes both. Do not add the 266 again. Use the clinical workbook before considering any MRI downloads.

Filter the sheet `ISPY2_n985_TCIA_clinical` to `HR = 0` and `HER2 = 1`. I counted **88 unique patients across six arm labels**, with 55 coded `pCR = 1` and 33 coded `pCR = 0`. Confirm codes, missing labels and population definitions against the release documentation before calibration. The 88 are not a verified stage II–III cohort. Adaptive assignment, differing arm availability and small subgroups preclude interpreting crude arm proportions as causal effects. The spreadsheet's arm label also cannot establish all doses actually received.

First output should be an aggregate table of denominators, missingness and response by receptor category, with any small strata handled under the applicable reporting policy. Use that table to check ranges for simulated surgical response. Keep post-treatment labels outside preoperative features.

### I-SPY 1 · linked outcome exercise

Join `TCIA Patient Clinical Subset` and `TCIA Outcomes Subset` on `SUBJECTID` within this release. There were 221 matched IDs. Of 221 outcome rows, 215 had a nonblank PCR value, 201 had a nonblank RCBClass value and all 221 had nonblank RFS and rfs_ind cells. Nonblank cells still need coding and range checks. The archive lists 222 imaging subjects. Use the denominator appropriate to the table.

Read the workbook's two dictionary tabs and the [I-SPY 1 data dictionary](https://www.cancerimagingarchive.net/wp-content/uploads/ISPY-1-DCE-MRI-Data-Sharing-Dictionary_v2.pdf). Verify origin, event definition, censoring and measurement dates. Use these data for an independently reported response-to-event association, with risk sets and uncertainty. Do not assign a patient with short follow-up to the recovered group. Do not treat RFS as B24.

### Post-NAT-BRCA · optional pathology work

Start with the workbook's Definitions tab. Map slides to patient IDs before splitting. Retain the archive's annotation partitions and check for patient overlap before evaluation. A suitable task is estimating residual cellularity on annotated tissue and comparing error with inter-rater variation. Cellularity alone does not supply a full RCB classification. A future clinical workflow would need reviewed specimen-level findings, linked chronology, a separate validation set and a clinician-defined decision. Keep imagery out of E1.

### Provenance of the inspected workbooks

| Workbook | SHA-256 | Attribution and reuse |
|---|---|---|
| I-SPY 2 | `c016962d2d1e23686746ad3e74a58caeb2d1362f6393fd6209c10723f87c3a53` | TCIA lists CC BY 4.0. Credit [I-SPY 2](https://doi.org/10.7937/TCIA.D8Z0-9T85) and [ACRIN 6698](https://doi.org/10.7937/TCIA.KK02-6D95) for the combined cohort |
| I-SPY 1 | `ebf524908c8b945670f7a1551f5943baa69ed1fc87a0ebe6388981422bea8318` | TCIA lists CC BY 3.0. [Dataset citation](https://doi.org/10.7937/K9/TCIA.2016.HdHpgJLK) |
| Post-NAT-BRCA | `57d82fb08354ff414a7bccac95f08d8e7611484fed1d3040d9ad17933a10c56c` | TCIA lists CC BY 3.0. [Dataset citation](https://doi.org/10.7937/TCIA.2019.4YIBTJNO) |

Record release date, retrieval date, URL, hash, sheet, code map, filter and exclusions for each analysis. Recheck the collection terms and citation requirements on reuse. Keep source IDs local to their own study. Never join unrelated participants across cohorts.

## 2. Longitudinal sources requiring access checks

### First inquiry · CANTO

The [Unicancer program](https://www.unicancer.fr/fr/programmes/etude-canto/), [cohort design](https://pmc.ncbi.nlm.nih.gov/articles/PMC6735667/) and [longitudinal quality-of-life study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9509127/) make CANTO a priority for studying how baseline characteristics, activity, symptoms and function evolve together. Its assessments are tied to diagnosis and follow-up after primary treatment. Its surveillance month zero does not correspond to S1's baseline.

A [published data-availability statement](https://academic.oup.com/jnci/article/117/1/89/7754082) describes requests to the study's executive committee. Start with a feasibility inquiry through Unicancer. Seek an item dictionary, follow-up rules, participant counts in the intended subgroup, timing relative to surgery and repeated measures of physical function, activity, toxicity and treatment changes. Ask how recurrence, death and missing questionnaires affect retention. Availability of each proposed field and exact treatment dates requires confirmation.

Use first for associations and plausible measurement schedules. A questionnaire score requires an explicit mapping and validation before conversion to simulated function levels. Aggregate symptom trajectories do not identify individual hidden recovery traits.

### Second inquiry · KATHERINE

[Trial record NCT01772472](https://clinicaltrials.gov/study/NCT01772472) and the [patient-reported outcome analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC7317721/) are relevant to patients with HER2-positive residual invasive disease following neoadjuvant therapy. The report describes QLQ-C30 and QLQ-BR23 assessments at screening, during treatment, around treatment completion and follow-up. This selected postoperative population differs from an entire cohort enrolled at diagnosis.

For participant-level access, search by `NCT01772472` and `BO27938` under [Roche's Vivli process](https://vivli.org/ourmember/roche/). A [prior Vivli request](https://search.vivli.org/doiLanding/dataRequests/PR00006499) references the study. Confirm current availability, permissible analysis, date transformations, exposure records, adverse-event dates, patient-reported measures, subgroup variables and follow-up before relying on it. Approval and the requested file contents are unconfirmed.

Use published arm-level findings to check comparable endpoints and time windows. Randomization of one postoperative treatment decision cannot identify the effects of later clinician-driven dose changes or patient adherence.

### Existing project evidence

The [local evidence pipeline](../patient_agents/evidence/fetch.py) already covers [METABRIC via cBioPortal](https://github.com/cBioPortal/datahub/tree/master/public/brca_metabric), KATHERINE and [EA1131](https://clinicaltrials.gov/study/NCT02445391). Use the [existing evidence plan](BREAST_PATIENT_AGENT_EVIDENCE_AND_DATA_PLAN_20261112.md) for provenance and limitations. METABRIC serves historical case-mix and follow-up checks. EA1131 belongs to a different subtype. Keep those analyses distinct. No public summary supplies the joint transition model.

## 3. What the clinical collaborator should check

Request a data dictionary and aggregate linked counts before a patient-level extract. The first table should show how many patients remain after each successive requirement, overall and by site and treatment era where permitted.

| Domain | Fields or counts to request | What they support |
|---|---|---|
| Eligibility and baseline | Pseudonymous patient key, site, stage, receptor tests, diagnosis date, prior therapy, age, comorbidity, baseline function and activity | Define population, time zero and persona distribution |
| Decision opportunity | Encounter timestamp, available alternatives, eligibility constraints, information already available, clinician rationale and missed visits | Define the denominator of possible interventions |
| Advice and order | Timestamped offer or recorded silence, suggestion, clinician acceptance or override, order, reason and model version | Distinguish recommendation timing, selection and clinician behavior |
| Actual exposure | Administration date, intended and received amount, treatment interruptions, discontinuation, reason and patient refusal if documented | Separate prescribing from receipt for Study F |
| Course and surgery | Dated response, pathology, toxicity, function instrument and score, missingness reason | Validate trajectories, observation error and assessment timing |
| Follow-up | Recurrence definition and date, vital status, death date, last known follow-up and censoring | Estimate outcome observability and prevent false recovery labels |

**Critical limitation for timing.** An absent alert entry may mean that no tool was running. An order does not reveal whether advice was offered or accepted. None of the three inspected workbooks supplies these logs. A later silent evaluation can measure proposed opportunities and disagreement with recorded practice. Actual clinician response to delivered advice needs separately governed exposure data and an appropriate comparison design.

## 4. Handoff and readiness

1. **Research engineer** prepares public aggregate tables with checksums, missingness and unit tests for joins. Avoid importing any patient rows into the code repository.
2. **Clinical collaborator** reviews the proposed population, which decision is observable, the action definitions and outcome timing. Check whether a linked institutional source can capture exposure, function and follow-up for the same patients.
3. **Biostatistician** checks available action overlap by history, missingness, censoring, effective sample size and whether a treatment comparison can be identified. Reserve an independent cohort or time period for validation.
4. **Data custodian** confirms permitted use, required reviews, access environment and export rules before controlled records enter the project.

Proceed with descriptive checks even if linkage is partial. If only response labels are available, limit the real-data task to response modeling. If repeated exposure and outcomes are absent, retain hypothetical sequential transitions and report their sensitivity. No access requests have been sent and no clinical parameters were changed.
