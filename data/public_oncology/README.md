# Public Breast Cancer Data and Historical Acquisition Record

## Current scope and retirement, 2026-10-20

Active data are breast-focused. Eighteen brain/CNS acquisition files (4,235,309
bytes) and their external cleanup archive were permanently deleted locally at
the user's explicit request. Restoration from that archive is unavailable.
This includes TCGA-GBM/LGG, SEER brain and CBTRUS raw/derived files.
The [retirement receipt](2026-10-06/retirement_manifest.json) records original
paths and hashes. The original acquisition manifest is unchanged, and the offline
verifier checks the 21 retained acquisition files and reports the 18 intentional
deletions separately. It does not verify deleted bytes. Check retained data with:

```bash
python3 scripts/download_public_oncology.py --snapshot-date 2026-10-06 --verify
```

Breast files and shared GDC metadata remain local. The tables below describe the
**historical acquisition**, not an assertion that retired brain files are still
inside the project. New downloads default to breast only; historical all-disease
downloads require `--include-nonbreast`. The new
[longitudinal breast-data catalog](../../docs/BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md)
identifies more relevant treatment-history resources.
The [released-field audit](../../docs/BREAST_SOURCE_FIELD_AUDIT_20261020.md)
documents actual GENIE and MSK-CHORD fields and their limitations.

This folder contains public oncology data for offline patient-simulation design
and clinical data exploration. SEER case percentages describe incident cancer
in its registry population. TCGA clinical records describe selected research
cohorts. Keep these populations separate when interpreting their distributions.

The first snapshot is `2026-10-06`. Each snapshot contains a `manifest.json`
with source URLs, retrieval times, GDC release, cohort counts, missingness,
access gaps, and SHA-256 checksums. All project documentation is in English.

## Historical Acquisition Inventory

| Source | Files in the snapshot | Appropriate use |
| --- | --- | --- |
| SEER female breast cancer | `derived/seer_female_breast_age_distribution.csv` and complete extracted tables | Registry age distribution at diagnosis for female incident breast cancer |
| SEER female breast subtypes | `derived/seer_female_breast_subtypes_subtype_distribution.csv` and complete extracted tables | Case proportions by HR/HER2 subtype, including unknown subtype |
| SEER brain and nervous system cancer | `derived/seer_brain_nervous_system_cancer_age_distribution.csv` and complete extracted tables | Age distribution of incident cancer, both sexes combined |
| TCGA-BRCA | `derived/tcga_brca_cases.csv`, `derived/tcga_brca_diagnoses.csv` and `derived/tcga-brca_age_sex_counts.csv` | Open breast research cohort metadata and its observed age and sex distribution |
| TCGA-GBM | Corresponding `tcga_gbm` case/diagnosis files and `tcga-gbm_age_sex_counts.csv` | Glioblastoma research cohort exploration |
| TCGA-LGG | Corresponding `tcga_lgg` case/diagnosis files and `tcga-lgg_age_sex_counts.csv` | Lower grade glioma research cohort exploration |
| CBTRUS 2024 report | `raw/cbtrus/report_2024_diagnoses_2017_2021.html`, `derived/cbtrus_2024_tables.json` and `derived/cbtrus_2024_table_cells.csv` | Primary malignant and non-malignant brain/CNS tumor counts and demographic statistics by histopathology |

The raw folder preserves source responses and HTTP response headers. The
derived folder contains machine-readable extracts. Raw downloads and case-level
TCGA exports are ignored by Git but retained locally in this project. Small
aggregate tables and the acquisition manifest can be versioned. No downloaded
data are imported into TreatmentRx training, serving or synthetic validation.

## Interpretation Rules

SEER percentages concern newly diagnosed cases. They do not describe all living
patients, metastatic recurrences, patients starting a particular treatment line,
or age at a later clinical decision. Female breast statistics exclude male
breast cancer. The brain cancer page does not represent every non-malignant
brain tumor or brain metastasis. CBTRUS covers primary brain/CNS tumors,
including non-malignant tumors, and uses different periods and definitions.

SEER age, stage and subtype tables are separate distributions. They do not
identify an age-by-stage-by-subtype joint distribution. The downloaded brain
cancer age distribution combines sexes; its sex-specific age-adjusted incidence
rates cannot be normalized into a patient sex distribution. A registry export
of case counts is still needed for population age-by-sex calibration.

Distribution CSVs preserve the source percentages. For valid age distributions,
`rounding_normalized_sampling_weight` divides by their reported sum to remove
small rounding discrepancies; it is a derived weight rather than a new
population estimate. The downloaded breast subtype table has high-precision
percentages totaling approximately 99.6936%, an unexplained source discrepancy.
Its sampling weights are empty and its status disables sampling. Preserve the
reported values and the unknown category; obtain a consistent registry export
before using subtype weights. No confidence intervals or unobserved joint
relationships are invented.

TCGA proportions are empirical distributions of selected cohorts. They are not
estimates of US disease-population prevalence or patient composition. Keep BRCA,
GBM and LGG separate. TCGA project labels do not certify current molecular
eligibility, such as IDH-wildtype glioblastoma or metastatic HR-positive,
HER2-negative breast cancer. Validate pathology, biomarkers and disease setting
before selecting such a cohort.

The case CSV uses GDC `demographic.age_at_index` in years and
`demographic.sex_at_birth`, retaining missing age and sex as `unknown` in
aggregate counts. Age at index is not relabeled as decision-time age. The
diagnosis CSV preserves every returned diagnosis, its primary-disease flag and
`age_at_diagnosis` in days. Joining it to cases produces multiple rows per case;
those rows are not independent patients. No diagnosis is arbitrarily selected
and no missing clinical value is imputed. Missing follow-up is not zero and
vital status alone does not establish a valid survival endpoint.

The CBTRUS table-cell CSV preserves row/column positions and HTML row/column
spans. Interpret its multilevel headers and table footnotes in the original
article before deriving a demographic distribution. Rates, counts, medians and
percentages are different measures. Suppressed cells must remain unknown.

These sources do not provide individual communication preferences or a complete
sequential treatment dataset with dose, assignment, decision-time covariates,
toxicity and outcomes. Use demographic aggregates for simulation calibration;
use TCGA for data exploration. Existing oncology readiness requirements remain
in [the feasibility guide](../../docs/ONCOLOGY_DATA_FEASIBILITY.md).

## Download and Verification

From the project root, run the downloader with a new snapshot date:

```bash
python3 scripts/download_public_oncology.py --snapshot-date 2026-10-06
```

The command uses public HTTPS endpoints, Python standard-library modules and
`curl`. It queries the current GDC field dictionary, checks query warnings,
retrieves all pages, and checks unique case counts. It never overwrites an
existing snapshot. Failed downloads retain an explicit partial manifest and
the files already obtained.

Verify the downloaded snapshot without any network requests:

```bash
python3 scripts/download_public_oncology.py --snapshot-date 2026-10-06 --verify
```

Verification checks file hashes, byte sizes, case uniqueness, cohort totals,
the age-by-sex aggregate cells, diagnosis links and the SEER percentage checks.
Clinical eligibility and statistical representativeness require additional review.

After a change to extraction code, rebuild the script-owned extracts offline:

```bash
python3 scripts/download_public_oncology.py --snapshot-date 2026-10-06 --rebuild
```

Rebuilding first checks existing file hashes and retains original raw files.
It regenerates the derived tables and acquisition manifest, retaining original
download timing when available.

## Sources and Access

- [SEER female breast Cancer Stat Facts](https://seer.cancer.gov/statfacts/html/breast.html)
- [SEER female breast subtype statistics](https://seer.cancer.gov/statfacts/html/breast-subtypes.html)
- [SEER brain and other nervous system Cancer Stat Facts](https://seer.cancer.gov/statfacts/html/brain.html)
- [GDC public data access](https://gdc.cancer.gov/access-data)
- [GDC API documentation](https://docs.gdc.cancer.gov/API/Users_Guide/Search_and_Retrieval/)
- [GDC data access policies](https://gdc.cancer.gov/access-data/data-access-policies)
- [CBTRUS 2024 report](https://pmc.ncbi.nlm.nih.gov/articles/PMC11456825/)
- [CBTRUS 2025 report](https://doi.org/10.1093/neuonc/noaf194)
- [SEER registration and data access](https://seer.cancer.gov/data/access.html)
- [USCS public use access](https://www.cdc.gov/united-states-cancer-statistics/public-use/index.html)

Source-specific attribution and use conditions apply. Downloaded third-party
material does not acquire the TreatmentRx software license. Preserve the
article's copyright notice and source attribution. Review redistribution terms
before sharing raw archives or case-level records.

SEER/USCS registry data requiring registration have not been downloaded and no
agreement has been signed. A registered export should contain case counts by
age, recorded sex, histology, diagnosis period and, where relevant, stage and
breast subtype, using a fixed case definition. The manifest distinguishes these
pending resources from successfully downloaded files.
