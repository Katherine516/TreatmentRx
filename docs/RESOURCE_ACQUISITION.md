# TreatmentRx evidence and data acquisition pack

Checked 2026-09-22. This is an access plan, not evidence that TreatmentRx is clinically validated. Do not place patient-level data, credentials, or signed agreements in this repository. The [validation protocol](VALIDATION_PROTOCOL.md) remains the study specification to be approved before data are analyzed.

## 1. What must be obtained

| Priority | Missing asset | Minimum requirement | Best acquisition route |
| --- | --- | --- | --- |
| 1 | Longitudinal RA treatment cohort | Stable pseudonymous person key; repeated decision visits; actual treatment, dose/route and dates; baseline disease activity, CRP, anti-CCP, ALT/eGFR; prior drugs, steroids, comorbidities; outcome and assessment date; discontinuation, rescue, adverse events, and loss to follow-up | Partner health system's rheumatology EHR/registry or BSRBR-RA data request. Assess All of Us feasibility before relying on it. |
| 1 | Approved clinical definitions | RA eligibility; unambiguous, mutually exclusive drug strategies; primary endpoint and horizon; lab freshness, contraindications, abstention, safety rules; minimum benefit and harm trade-off | Rheumatologist, pharmacist, biostatistician, patient representative, safety lead. Use ACR/EULAR guidance and current local drug labels as inputs, not automatic rules. |
| 1 | Ethics and data governance | Institutional determination, consent/waiver if applicable, data use agreement, security and retention plan, prospective protocol | Institutional IRB/privacy office and data steward. |
| 2 | Untouched external/temporal test | Participant-disjoint and preferably site- or time-held-out cohort; versions and analyses frozen before opening outcomes | Reserve within a negotiated dataset or use a separate partner site. Cannot be bought as a generic benchmark. |
| 2 | Prospective silent/shadow cohort | Clinician action recorded without model exposure, agent outputs, follow-up outcomes, adverse-event adjudication | Create with a clinical site after ethics/governance approval. No public dataset substitutes for this. |
| 3 | Biomarker/spatial validation | Linked patient-specimen-slide IDs, assay/image/segmentation QC, treatment outcomes, platform/site information | ImmPort/AMP data for method development; local or consortium prospective linkage for treatment-predictive validation. |
| 3 | Trial IPD / independent prognostic score | Pre-specified RA trial outcome, baseline covariates, randomization and missingness documentation | Vivli or YODA data request; useful for trial analysis, not a substitute for sequential observational care. |
| 3 | Survival-path validation | Independently ascertained event dates, competing events, censoring and follow-up dates in a second RA cohort | Obtain through the cohort routes above; independently reproduce the estimator and resolve the documented bias before use. No terminology file or public expression atlas can supply this validation. |

The current code's six estimator inputs are DAS28, CRP, anti-CCP, prior TNF exposure, eGFR, and ALT. Merely finding those columns is insufficient: treatment assignment, longitudinal outcomes, censoring, and the important confounders must also be present. The present `rituximab` arm also groups abatacept with rituximab; a clinical lead must split or explicitly redefine that strategy before real-data fitting.

## 2. Cohort access routes

| Resource | Link | What to do / caveat |
| --- | --- | --- |
| Your institution's rheumatology EHR + pharmacy/claims + lab warehouse | [HL7 FHIR Bulk Data specification](https://hl7.org/fhir/uv/bulkdata/en/index.html); [OHDSI OMOP CDM](https://ohdsi.github.io/CommonDataModel/) | Ask the data warehouse/clinical informatics team for a **feasibility count and field-availability report first**, then an IRB-approved extract in a secure enclave. FHIR or OMOP is a transport/model, not permission to obtain data. Obtain actual dispensing/administration or linked claims when possible. |
| BSRBR-RA, UK | [Requesting registers data](https://www.rheumatology.org.uk/improving-care/registers/requesting-registers-data); [application PDF](https://www.rheumatology.org.uk/Portals/0/Documents/Practice_Quality/Registers/BSR-data-access-request-form.pdf?ver=i5TKXmjZWd3IaNWk13g_uQ%3D%3D); [database content/tutorials](https://www.bsrbr.org/database/training-help/tutorials/) | First email `biologics.register@manchester.ac.uk` to verify variables and eligible cohorts. Then submit signed form to `bsrbr@rheumatology.org.uk`, with CV/publications, GCP certificates, project description, analysis and governance plans. Allow at least six months; external extraction/admin charges may apply. A signed data-sharing agreement is needed before transfer. |
| ACR RISE, US | [RISE for Discovery](https://rheumatology.org/rise-for-discovery); [propose a project](https://rheumatology.org/propose-rise-project); [2026 request guide](https://assets.contentstack.io/v3/assets/bltee37abb6b278ab2c/blta3567a733696ed6f/rise-data-request-user-guide.pdf) | Contact `RISE@rheumatology.org` for a preliminary feasibility discussion and use the publication/preliminary-data track if appropriate. RISE can link EHR, claims, pharmacy, and other sources, but **does not release its dataset to outside investigators**; approved work is carried out with its analytic centers under an SOW, with scope-dependent costs. Useful for cohort feasibility or an independent analysis, not direct local model training unless a separate approved arrangement exists. |
| NIH All of Us, US | [Public aggregate Data Browser](https://www.researchallofus.org/data-tools/data-snapshots/); [registration/DURA](https://www.researchallofus.org/register/); [data dictionaries](https://support.researchallofus.org/hc/en-us/articles/360033200232-Data-Dictionaries) | Check institution eligibility/DURA, complete identity verification/training/code of conduct, then work in the Researcher Workbench. First count RA patients with repeated drug exposures **and recorded DAS28/CDAI, safety labs, and follow-up**. Its generic EHR/OMOP tables do not establish that RA-specific disease activity is complete enough. Public tier is aggregate only. |

## 3. Public/controlled molecular and trial sources

| Resource | Link | Access and fit |
| --- | --- | --- |
| ImmPort SDY2213, RA synovial fibroblast heterogeneity/spatial data | [Study/download page](https://immport.org/shared/study/SDY2213/download); [ImmPort download instructions](https://docs.immport.org/download/guide/) | Register for ImmPort and use the current browser/download client. Review the manifest, study design, and clinical linkage **before** downloading the multi-GB files. Useful for spatial method development; not a sequential treatment cohort. |
| ImmPort AMP RA/SLE Phase 1 (SDY998) | [Study page](https://immport.org/shared/study/SDY998); [AMP program](https://www.immport.org/resources/amp-ra-sle) | Register for ImmPort, inspect available assays and clinical metadata, and download only relevant files. Confirm patient-level treatment-response linkage; do not infer it from molecular samples alone. |
| NIH dbGaP AMP-RA/SLE, `phs001457` | [Study/access page](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001457.v1.p1) | Controlled access through an authorized institutional requester and NIH data-use certification. Relevant for richer molecular/phenotypic material; consent limits and data security apply. |
| NCBI GEO / BioProject | [GEO browser](https://www.ncbi.nlm.nih.gov/geo/); [GSE296117 paired pre/post TNF/JAK synovial-fluid single-cell data](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE296117); [PRJNA580481 RA/SpA synovial spatial data](https://www.ncbi.nlm.nih.gov/bioproject/580481); [PRJNA794338 3D RA synovial spatial data](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA794338) | These are concrete public accession pages to screen. GSE296117 has treatment-linked pre/post samples but is single-cell, not spatial; the BioProjects are spatial but do not establish sequential clinical outcomes. Inspect sample count, metadata, platform, and linkage before downloading. |
| Vivli trial IPD | [Study search/home](https://vivli.org/); [request guides and worksheet](https://vivli.org/resources/resources/) | Create account, identify specific RA trials, request de-identified IPD and protocol/SAP/CRFs. Check each contributor's AI/ML and export restrictions before promising model training. |
| YODA trial IPD | [How to request](https://yoda.yale.edu/request/); [trial availability](https://yoda.yale.edu/jj-available-data/) | Select RA trials, submit research proposal and conflict disclosures, complete DUA training and agreement. YODA says access is free but scientific review and restrictions apply. |

## 4. Clinical, technical, and governance references

| Purpose | Primary resource | Action |
| --- | --- | --- |
| RA treatment strategy review | [ACR RA guideline](https://rheumatology.org/rheumatoid-arthritis-guideline); [EULAR management recommendations](https://www.eular.org/recommendations-management) | Clinical lead to version the relevant recommendations and resolve arm definitions; do not substitute guidelines for individualized safety assessment. |
| Current drug-specific warnings, contraindications, dose and monitoring | [NLM DailyMed](https://dailymed.nlm.nih.gov/dailymed/); [FDA drug databases](https://www.fda.gov/drugs/development-approval-process-drugs/drug-approvals-and-databases) | Pharmacist/clinician to curate each exact product/route/combination and review on a documented schedule. |
| Lab and drug terminology | [LOINC access](https://loinc.org/get); [NLM RxNorm files](https://www.nlm.nih.gov/research/umls/rxnorm/docs/rxnormfiles.html) | Map local codes and units, record terminology version, verify ambiguous mappings with a clinician. LOINC requires free login; full RxNorm requires a free UMLS license, while its prescribable subset is available without one. |
| Data-model/ETL quality | [OHDSI OMOP CDM](https://ohdsi.github.io/CommonDataModel/); [OHDSI Data Quality Dashboard](https://github.com/OHDSI/DataQualityDashboard); [HL7 FHIR Bulk Data](https://hl7.org/fhir/uv/bulkdata/en/index.html) | Build source-to-variable lineage, run data-quality checks, chart-review a prespecified sample. |
| Human-subjects/privacy process | [HHS research/HIPAA guidance](https://www.hhs.gov/hipaa/for-professionals/privacy/guidance/research/index.html); [HHS de-identification guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html) | Institutional IRB/privacy office decides the applicable pathway. De-identification is not simply hashing patient IDs. |
| Prospective study registration | [OSF Registries guide](https://help.osf.io/article/330-welcome-to-registrations); [ClinicalTrials.gov PRS account guidance](https://clinicaltrials.gov/submit-studies/prs-accounts/how-to-apply) | Prespecify outcome, estimand, split, thresholds, safety and subgroup analyses. Use ClinicalTrials.gov if applicable; determine registration obligations with the sponsor/IRB. |
| Clinical-decision software regulatory assessment | [FDA 2026 CDS guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software) | Obtain formal regulatory review before exposing recommendations to clinicians; research-only/silent operation is not a deployment clearance. |

## 5. Ready-to-send feasibility inquiry

Send from your institutional account to the appropriate registry/data office after filling in the brackets. This is a **feasibility request**, not a request to transfer patient data by email.

> Subject: Feasibility inquiry — longitudinal RA treatment-sequencing research
>
> Dear [RISE/BSRBR/data-warehouse] team,
>
> I am [name, role, institution]. We are planning a protocol-led, research-only evaluation of rheumatoid-arthritis treatment sequencing. Before a formal application, could you advise whether your data can support a cohort of adults with at least two documented treatment decision points, actual treatment start/stop/switch dates, repeated DAS28 or CDAI (including components if available), CRP, anti-CCP/RF, ALT, eGFR, prior biologic/JAK/csDMARD exposure, steroids, major comorbidities, response at a defined follow-up horizon, rescue/discontinuation, adverse events, and follow-up/loss-to-follow-up dates?
>
> Please provide, if possible, aggregate counts by treatment class and calendar year, completeness by variable/visit, median follow-up, site coverage, and whether dispensing/administration or claims linkage is possible. We would also like to know whether a participant-disjoint temporal/site holdout and external validation are permitted; what level of patient-level access or analytic-center collaboration is available; expected review, ethics, DUA, security, and cost requirements; and any restrictions on AI/ML modeling or publication.
>
> We will not request identifiers or patient-level records until the protocol and governance are approved. A brief feasibility call or data dictionary would be very helpful.
>
> Sincerely, [name/contact]

## 6. Decision rule before any download/model fit

1. Get aggregate counts and a data dictionary. If repeated decision visits and measured disease activity are absent, do **not** claim the source trains a sequential RA treatment policy.
2. Have clinical/statistical leads approve the intervention definitions and a single primary estimand/endpoint/horizon. Resolve the current rituximab/abatacept grouping.
3. Obtain institutional ethics/privacy and any repository DUA approvals. Keep source data in the authorized enclave.
4. Lock a participant-level split, including a final test not used for tuning. Do not relax overlap or safety gates to make results pass.
5. Only after retrospective external validation, pursue a prospective silent/shadow study; only after that consider clinician-facing evaluation.

No applications, DUAs, IRB submissions, accounts, or downloads have been submitted or obtained by this document.
