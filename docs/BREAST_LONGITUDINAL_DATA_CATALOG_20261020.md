# Longitudinal breast-cancer data for TreatmentRx

Search and local-data review: 2026-10-20. This is a broad catalog of resources
identified through official repositories, custodians and original study reports;
it is not an exhaustive census of every breast-cancer dataset on the internet.
The 24 study/cohort products and four access portals below overlap and must not
be counted as 28 independent populations. No patient-level longitudinal cohort
was downloaded, no access terms accepted and no data request submitted here.

## Recommended order

1. **MSK-CHORD and GENIE BPC breast:** inspect the public clinical/timeline
   schemas and release documentation first. These are the strongest immediately
   identifiable leads for a retrospective treatment-history study.
2. **CALGB 40502 through NCTN:** inspect its regimen/cycle, adverse-event and
   efficacy dictionaries. This is a concrete trial-data route rather than just
   a general request to an unspecified collaborator.
3. **Clinical collaborator, ESME or Flatiron:** pursue clinically relevant
   treatment-line comparisons when the public extracts omit necessary variables.
4. **I-SPY1/I-SPY2:** accessible alternatives for a separately specified serial
   response study. Serial scans do not establish sequential treatment assignment.

The ranking is a feasibility judgment based on available documentation. None is
accepted as satisfying the TreatmentRx causal or dose-specific data contract.
Do not force an HR+/HER2-negative metastatic target onto a neoadjuvant cohort.

## A. Treatment histories, clinical outcomes and metastatic research

| ID | Resource and direct links | Longitudinal content / setting | Access and TreatmentRx assessment |
| --- | --- | --- | --- |
| 1 | **[AACR GENIE BPC breast, BrCa 1.0-public](https://www.synapse.org/Synapse:syn71825332)**; [official cohort description](https://aacrprojectgenie.org/data/bpc-brca-v1-0-public/); [release notes](https://www.synapse.org/Synapse:syn71825210); [file guide](https://genie.synapse.org/Help) | **1,130 patients / 1,223 samples**, age 18–56 at sequencing (2013–2018), including male patients. Drug start/stop intervals, serial imaging/oncology response, pathology and survival. | Account/terms required; complete post-processed extract on Synapse, subset on cBioPortal. **High-priority regimen-history lead. No dosing or patient-reported outcomes; investigational drugs masked.** Exact dates masked but intervals retained. Not a national or all-age cohort. |
| 2 | **[MSK-CHORD](https://www.cbioportal.org/study/summary?id=msk_chord_2024)**; [original report](https://www.nature.com/articles/s41586-024-08167-5); [public study metadata API](https://www.cbioportal.org/api/studies/msk_chord_2024) | Original study includes **5,368 breast-cancer patients** within 24,950 patients across five cancers. Curated treatment/outcome and metastatic-course information linked to sequencing. | Public cBioPortal resource; original report describes CC BY-NC-ND 4.0 terms. **High-priority lead.** Audit the released timeline files, subtype/line counts, doses, available-time fields and missingness. Raw EHR information used internally is not automatically present in the public release. |
| 3 | **[Count Me In Metastatic Breast Cancer Project](https://gdc.cancer.gov/about-gdc/contributed-genomic-data-cancer-research/count-me-cmi)**; [dbGaP phs001709.v2.p2](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001709.v2.p2); [cBioPortal 2022 study](https://www.cbioportal.org/study/summary?id=brca_mbcproject_2022) | Patient-partnered metastatic cohort with linked clinical information and tumor specimens; record and sample dates may support disease-course reconstruction. | Public summaries/selected data; protected products require dbGaP. Release-specific completeness of regimen histories must be established. Patient self-enrollment and availability of specimens select the population. |
| 4 | **[Unicancer ESME metastatic breast cancer](https://www.unicancer.fr/fr/programmes/esme/)** | French real-world metastatic care trajectories with clinical, administrative and pharmacy information. | Custodian collaboration/application. Strong clinical lead; ascertain the exact available line, dose, outcomes and observation variables. Geography and practice patterns differ from US targets. The program-wide total is not the breast-specific eligible N. |
| 5 | **[Flatiron breast-cancer clinical data](https://flatiron.com/real-world-evidence/real-world-data)**; [breast research description](https://resources.flatiron.com/how-scaled-real-world-evidence-insights-advance-breast-cancer-research) | Longitudinal EHR-derived treatment, biomarker, progression/response and mortality products covering early and metastatic settings. | Licensed/collaborative access; confirm price, institutional availability and exact product. Vendor network counts are not eligible cohort counts. Suitable clinically, subject to important confounding and missingness checks. |
| 6 | **[Flatiron–Foundation Medicine clinico-genomic database](https://resources.flatiron.com/with-real-world-evidence-the-whole-is-greater-than-the-sum-of-its-parts)** | Linked longitudinal care and molecular profiling, including breast-cancer subcohorts. | Licensed/collaborative. Overlaps Flatiron clinical products; sequencing creates selection and potential time-zero problems. Genomic results may only be used after their availability dates. |
| 7 | **[Hartwig Medical Database](https://www.hartwigmedicalfoundation.nl/en/data/database/)**; [application](https://www.hartwigmedicalfoundation.nl/data/aanvragen-data/); [clinical methods](https://hartwigmedical.github.io/documentation/data-access-request-methods.html) | Metastatic cancers, including breast, with genomes, treatment histories and prospectively collected post-biopsy treatment response. | Research application and institutional agreement. Request only the relevant breast subset. Pre-biopsy and post-biopsy variables differ in ascertainment; molecular timing, clinical completeness and all requested dose fields need review. |
| 8 | **[AURORA Europe](https://aurora.bigagainstbreastcancer.org/)**; [study report](https://pmc.ncbi.nlm.nih.gov/articles/PMC10205751/); [access policy](https://aurora.bigagainstbreastcancer.org/docs/AURORA_access%20policy.pdf) | Metastatic study with paired primary/metastatic specimens and clinical follow-up. | Governed application. Potential for molecular evolution and treatment-context work; verify that the requested extract has enough sequential decisions and alternatives for policy learning. Paired biopsies alone do not establish that. |
| 9 | **[AURORA US, phs002622.v1.p1](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002622.v1.p1)**; [original report](https://www.nature.com/articles/s43018-022-00491-x) | Retrospective matched primary/metastatic multiomics; published final cohort **55 patients**. | Protected products through dbGaP; some expression/methylation products are public. Useful for temporal biology/feature exploration; size and specimen selection limit treatment-policy comparisons. |
| 10 | **[SEER-Medicare](https://healthcaredelivery.cancer.gov/seermedicare/)**; [limitations](https://healthcaredelivery.cancer.gov/seermedicare/considerations/measures.html) | Linked cancer registry and longitudinal Medicare treatment/utilization, mortality and prescription information. | Application, agreement, costs and suitable computing arrangement. Claims can support selected treatment questions, but performance status, test results, progression/recurrence and reasons for treatment choice may be absent or inadequately ascertained. |
| 11 | **[Unicancer CANTO](https://www.unicancer.fr/fr/programmes/etude-canto/)** | Prospective stage I–III breast cohort with repeated toxicity, quality-of-life and clinical/biological assessments; historical breast cohort exceeds **12,000 patients**. | Custodian/consortium application. Strong lead for a patient-centered benefit–harm or survivorship question; it concerns localized cancer and must not be substituted for the metastatic target. |

The MSK-CHORD breast count comes from its original report. GENIE BPC's 1,130 is
the current release-card count, not the 1,045 in the earlier analysis. Different
definitions and releases must stay separate. Neither implies 1,000 eligible,
independent HR+/HER2-negative patients at the eventual decision point.

The [official breast release description](https://aacrprojectgenie.org/data/bpc-brca-v1-0-public/)
explicitly confirms dose absence and early-onset eligibility. This makes a
regimen-only research question more plausible than dose optimization with that
resource alone. Serial imaging and oncology-note assessments offer candidate
progression outcomes; adjudication and confounder completeness remain to assess.

## B. Open serial imaging and molecular-response studies

| ID | Resource and direct link | Repeated information / approximate release size | Access and intended use |
| --- | --- | --- | --- |
| 12 | **[I-SPY1 / ACRIN 6657](https://www.cancerimagingarchive.net/collection/ispy1/)** | Up to four MRI landmarks during neoadjuvant therapy, clinical/response and recurrence follow-up; complete imaging set **222**, subsets differ. | Public TCIA clinical workbooks and images. Good response/feature pilot; incomplete scans and treatment variation need audit. |
| 13 | **[I-SPY2](https://www.cancerimagingarchive.net/collection/ispy2/)** | Serial neoadjuvant MRI and clinical/outcome data; combined listed cohort **985 cases**, including 266 ACRIN-6698 cases. | Public TCIA. Inspect clinical tables first. Adaptive allocation across trial enrollment is not within-patient sequential randomization. This is not a metastatic cohort. |
| 14 | **[ACRIN-6698](https://www.cancerimagingarchive.net/collection/acrin-6698/)** | Four scheduled diffusion/DCE MRI points and pCR. Collection lists **385 subjects**; treated, analyzable and primary-analysis Ns differ. | Public TCIA. Overlaps I-SPY2; do not add their counts or use overlapping patients as independent validation. |
| 15 | **[QIN-BREAST](https://www.cancerimagingarchive.net/collection/qin-breast/)** | Serial PET/CT and quantitative MRI at three therapy landmarks; catalog summary 67 subjects, access table 68. | Public TCIA. Reconcile inconsistent catalog counts against subject-level metadata. Small imaging-development resource. |
| 16 | **[QIN-BREAST-02](https://www.cancerimagingarchive.net/collection/qin-breast-02/)** | Baseline plus two to three planned subsequent MRI sessions; **13 subjects**, incomplete visits. | Public TCIA; page records embargo lifted June 2025. Useful for interface/imaging tests, too small alone for a flexible treatment-policy study. |
| 17 | **[QIN-BREAST-DCE-MRI](https://www.cancerimagingarchive.net/collection/qin-breast-dce-mri/)** | Released imaging-analysis challenge has **10 patients / 20 studies**, principally baseline and first-cycle data. | Public TCIA. Underlying protocol describes four visits, but do not assume all four are in the public release. Technical quantitative-imaging validation. |
| 18 | **[Breast-MRI-NACT-Pilot](https://www.cancerimagingarchive.net/collection/breast-mri-nact-pilot/)** | Serial neoadjuvant MRI, treatment information and recurrence follow-up in **64 patients**. | Public TCIA. Historical treatment era and exclusions limit transport. Small response/survival-prediction pilot. |
| 19 | **[PROMIX, GEO GSE87455](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE87455)** | Expression profiles at baseline, after two cycles and surgery; GEO lists **275 samples**, not 275 independent patients. | Public GEO. Single-arm phase II therapy; useful for molecular response trajectories, insufficient alone to identify competing treatment policies. |

TCIA datasets can contain multiple contrast phases within one MRI exam. Those
are not separate treatment visits. Different scans, samples, tumors and visits
must not inflate patient N. I-SPY derivatives and challenge subsets often reuse
the same underlying participants.

## C. Specific trial-data leads

| ID | Study and access evidence | Why relevant | Constraint before use |
| --- | --- | --- | --- |
| 20 | **CALGB 40502, NCT00785291**: [NCTN official dictionary](https://nctn-data-archive.nci.nih.gov/system/files/dataset/NCT00785291-D3/NCT00785291-D3-Data-Dictionary.pdf) | Dictionary names associated adverse-event (`c40502_ae_all`), cycle (`c40502_cycles_all`) and efficacy (`c40502_efficacy_all`) datasets. Concrete lead for treatment/exposure/outcome linkage in advanced disease. | Request the complete relevant extract and inspect arms, dates, actual dose fields and linkage. Repeated cycles are not repeated randomized treatment decisions. A single comparator-arm extract cannot compare all regimens. |
| 21 | **CALGB 40601, NCT00770809**: [NCTN official dictionary](https://nctn-data-archive.nci.nih.gov/system/files/dataset/NCT00770809-D8/NCT00770809-D8-Data-Dictionary.pdf); [trial](https://clinicaltrials.gov/study/NCT00770809) | HER2-positive neoadjuvant randomized-treatment study with response and follow-up products. | Different subtype/setting from the metastatic candidate. Confirm requested datasets, follow-up and any molecular-release overlap; baseline randomization does not justify later adaptive decisions. |
| 22 | **ROSE/TRIO-12, NCT00703326**: [Project Data Sphere catalog](https://data.projectdatasphere.org/projectdatasphere/html/access), record `Breast_EliLill_2008_168` | Advanced HER2-negative trial; catalog lists comparator patient-level data and documentation. | Catalog specifies comparator arm only. Useful for response/toxicity modeling; not a two-arm randomized policy comparison. Record distinguishes full trial N from available arm counts. |

## D. Four portals for additional trial products

| ID | Portal | Access and discovery action |
| --- | --- | --- |
| 23 | **[NCI NCTN/NCORP Data Archive](https://dctd.cancer.gov/research/networks/nctn/data-archive)** | Browse breast studies, then request publication-linked clinical datasets. IDs 20–21 are concrete leads, not additional independent datasets. |
| 24 | **[Project Data Sphere](https://data.projectdatasphere.org/)**; [search catalog](https://data.projectdatasphere.org/projectdatasphere/html/access) | Registration; portal states no fee or research proposal. Check arms and files for each breast study. Catalog also contains CALGB 40502 products; overlaps NCTN are possible. |
| 25 | **[Vivli](https://vivli.org/resources/requestdata/)** | Search by breast indication, drug and trial identifier; request selected participant-level datasets with a defined analysis plan. Specific availability and environment terms depend on the contributor. |
| 26 | **[ClinicalStudyDataRequest](https://www.clinicalstudydatarequest.com/Help/Help.aspx)** | Search sponsor/study listings; requests and agreements determine access. A portal listing is not a downloaded cohort or a guaranteed grant of access. |

Trial registrations alone usually provide protocols and aggregate results, not
the participant-level longitudinal histories TreatmentRx needs. YODA was also
searched, but no specific qualifying breast treatment-history extract was verified
in this review, so it is not counted as a confirmed resource above.

## E. Two additional molecularly selected clinical cohorts

| ID | Resource | Use and limitation |
| --- | --- | --- |
| 27 | **[AACR GENIE AKT1 cohort](https://genie.cbioportal.org/study/summary?id=brca_akt1_genie_2019)**; [official catalog](https://aacrprojectgenie.org/data/) | AACR lists **428 breast-cancer patients with AKT1 E17K** and additional longitudinal annotation. Account access; treatment fields and follow-up require inspection. Mutation-selected population; not a general breast cohort or an independent replicate of overlapping GENIE/MSK patients. |
| 28 | **[AACR GENIE ERBB2 cohort](https://genie.cbioportal.org/study/summary?id=erbb2_genie_public)**; [official catalog](https://aacrprojectgenie.org/data/) | AACR lists **135 breast-cancer patients with selected ERBB2 mutations**. Account access; verify clinical annotation. ERBB2 mutation selection is not equivalent to HER2-positive classification by IHC/ISH. |

## Lower-priority resources retained for breast research

- **[TCGA-BRCA / GDC](https://portal.gdc.cancer.gov/projects/TCGA-BRCA)**:
  existing local metadata remain useful for selected-cohort exploration. The
  current extract does not contain a complete treatment-decision trajectory.
- **[Duke Breast Cancer MRI](https://www.cancerimagingarchive.net/collection/duke-breast-cancer-mri/)**:
  922 pre-operative MRI cases with clinical/treatment/follow-up information.
  Contrast phases within its baseline DCE scan are not longitudinal treatment visits.
- **[MSK Breast Cancer 2018](https://www.cbioportal.org/study/summary?id=breast_msk_2018)**:
  public genomic/clinical context; 1,756 patients and 1,918 samples in the portal.
  Complete serial decision histories were not verified here.
- Existing SEER breast summaries: population-context scenarios only. Unknown
  subtype weights remain blocked. Incident-case marginals cannot identify a
  metastatic treatment-line population or treatment effects.

These resources are not worthless because they cannot support a DTR by
themselves. Their limited but specific breast-research uses justify retaining
the already acquired breast files.

## Next acquisition work

For GENIE BPC and MSK-CHORD, first record release/license, patient linking keys,
subtype and setting, treatment start/stop and component fields, actual dose/unit,
line construction, reasons for changing therapy, decision-time ECOG/labs,
response/progression/death, observation gaps and result-availability timestamps.
Do not infer administered dose from the label or standard prescribing schedule.
If doses are absent, a dose-optimization claim is unsupported; an explicitly
reviewed regimen-only question may still be feasible.

Quantify unique eligible patients, action-by-history counts and missingness after
defining one landmark. Audit selection into genomic testing. MSK contributes to
GENIE, and some portal releases reuse patients, so cross-source validation must
first establish participant disjointness. No open cohort here automatically
provides a national US sample, sequential exchangeability or a calibrated outcome
simulator. Preserve an untouched final-test role before comparative fitting.

## Data cleanup completed

The non-breast acquisition products were retired from the project: 18 files,
**4,235,309 bytes**, covering TCGA-GBM, TCGA-LGG, SEER brain/nervous-system
statistics and CBTRUS. At the user's subsequent explicit request, these files
and their external cleanup archive were **permanently deleted locally**.
Restoration from that archive is unavailable. Git history and external backups
were not rewritten or erased.
The [retirement receipt](../data/public_oncology/2026-10-06/retirement_manifest.json)
lists every original path, byte count and SHA-256. Original acquisition manifest
bytes remain unchanged; verification reports intentional deletions separately
and verifies only retained bytes.

Breast raw/derived files and shared GDC dictionary/release metadata remain.
RA and generic simulation fixtures remain because serving and regression tests
depend on them. Study artifacts and research history are retained.
Future public downloads now default to breast only; `--include-nonbreast` is
an explicit opt-in for the historical wider scope.

Verification: fourteen archive/purge tests cover the retirement lifecycle.
Offline verification checks 21 retained files and one TCGA breast cohort,
reporting 18 intentional permanent deletions separately. The earlier archive
verification covered all 39 original entries before permanent deletion.
The active data directory decreased from approximately 6.0 MB to 1.9 MB in
filesystem-reported sizes. The full regression suite was not rerun for this
data-maintenance change; the previous completed study records remain untouched.

```bash
# Verify retained bytes and validate the intentional-deletion inventory offline.
python3 scripts/download_public_oncology.py --snapshot-date 2026-10-06 --verify
```

The [released-field audit](BREAST_SOURCE_FIELD_AUDIT_20261020.md) supersedes the
dictionary-inspection recommendations for GENIE BPC breast and MSK-CHORD above.
It does not establish patient-level completeness or eligible cohort size.
