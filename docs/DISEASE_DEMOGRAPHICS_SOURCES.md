# US disease-population demographics: sources and acceptance rules

Scope update (2026-10-20): breast data remain in the project; the 18 brain/CNS
download products described in this historical guide and their cleanup archive
were permanently deleted locally at the user's request. Their checksum/deletion
receipt remains; archive restoration is unavailable. See the [retirement record](../data/public_oncology/2026-10-06/retirement_manifest.json)
and [longitudinal breast-data catalog](BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md).
Existing breast demographics still support composition scenarios, with the
original limitations below. New downloads default to breast only.

Reviewed and revised: 2026-10-07. Scope: demographic calibration for research
simulation in TreatmentRx, especially rheumatoid arthritis (RA), metastatic
breast cancer and adult glioblastoma. All project documentation remains English.

**Readiness verdict:** this is a source-selection and acquisition guide, not an
approved patient-population model. Public oncology downloads are already present;
none yet establishes the US joint distribution of patients eligible at the
specific treatment decision contemplated by the agent. Realistic composition
does not validate treatment effects, a dynamic treatment regime (DTR), individual
preferences, or clinical recommendations.

Related documents: [simulation plan](MULTI_DISEASE_SIMULATION_PLAN.md),
[patient-level resource acquisition](RESOURCE_ACQUISITION.md),
[oncology feasibility](ONCOLOGY_DATA_FEASIBILITY.md),
[oncology estimand draft](ONCOLOGY_ESTIMAND_SAP_DRAFT.md), and
[download inventory and interpretation rules](../data/public_oncology/README.md).

## 1. Evaluation of the original draft

| Priority | Finding | Correction incorporated here |
| --- | --- | --- |
| P0 | Incident, prevalent and treated populations were interchangeable in the suggested recipes | Declare the target population, decision time and source-to-target gap before sampling |
| P0 | Separate age, sex, stage and subtype summaries could be mistaken for a joint distribution | Require joint counts or label an assumption-based reconstruction |
| P0 | A historical metastatic recurrence fraction was proposed as a breast-cancer reweighting recipe | Do not infer recurrent-patient covariates or current treatment-line composition from one fraction |
| P0 | Acquisition was not distinguished from scientific acceptance | Record the actual local snapshot, blocked tables and permitted uses |
| P1 | MEPS age fields, CBTRUS scope and survey limitations were described inaccurately or too categorically | Use release-specific codebooks and distinguish self-report from validated diagnosis |
| P1 | Census weighting was treated as a remedy for insurance-coverage gaps | Require overlap, selection and transportability assumptions |
| P1 | Missingness, source uncertainty, sex semantics and permissions were underspecified | Preserve unknowns and provenance; separate population evidence from individual preferences |

P0 blocks an intended-use claim or a scientifically interpretable simulation;
P1 is required before a calibrated comparative study. An explicitly illustrative
engineering fixture can proceed without a representative cohort.

## 2. Define the population before choosing a source

| Population | Unit and index time | Appropriate use |
| --- | --- | --- |
| Incident disease | New qualifying diagnoses in a specified period | Age at diagnosis and disease-onset composition |
| Prevalent disease | People alive with the disease at a date or during a period | Background burden; not automatically treatment eligibility |
| Treated at a decision point | Eligible people at a specified line transition or clinical landmark | Primary population for treatment-policy evaluation |
| Trial enrolled | Participants meeting a trial's criteria at enrollment | Trial-specific calibration and transportability comparison |
| Selected research cohort | Participants selected for a project, such as TCGA | Reproduce that cohort, not the US disease population |

Freeze geography, calendar period, age eligibility, disease and molecular
definition, incident/recurrent setting, prior therapy, line, index date,
inclusion/exclusion and unit of analysis. Cancer counts may describe tumors
rather than unique people; define multiple-primary handling. Repeated visits
and diagnoses are not independent patients.

For a US treated-population claim, the desired input is a joint
`age_at_decision x source_recorded_sex` table conditional on that eligibility.
Race/ethnicity, payer, geography and site may be useful additional dimensions,
but sparse cells and incompatible definitions limit resolution. Source-recorded
sex, sex assigned at birth, administrative gender and gender identity are
different variables; retain the source's meaning and unknown categories.

### Counts, rates and denominators

- With exhaustive, mutually exclusive case counts `n[a,s]`, use
  `p[a,s] = n[a,s] / sum(n)`. No Census denominator is needed for case shares.
- With age/sex-specific rates `r[a,s]`, matched population denominators `N[a,s]`
  may yield proportional case counts `r[a,s] * N[a,s]`. Match period, geography,
  eligibility, rate units and person-time; model-based rates retain uncertainty.
  Commercial-insurance rates need an appropriate insured denominator, not an
  automatic substitution of all US residents.
- **Never normalize age-adjusted rates into a patient age or sex distribution.**
  Standardization weights are not observed disease-population weights.
- Marginals `p(age)` and `p(sex)` do not identify `p(age,sex)`. Independence,
  raking or iterative proportional fitting needs a declared seed distribution,
  structural-zero rules and sensitivity analyses. The result is a constructed
  joint distribution, not newly observed evidence.
- Sampling independently from age, subtype and stage tables imposes additional
  independence assumptions. Do not label the joint target registry-calibrated.

## 3. Data already in this project

The [2026-10-06 snapshot manifest](../data/public_oncology/2026-10-06/manifest.json)
records URLs, retrieval times, checksums and access gaps. On 2026-10-07, offline
verification passed for 39 files and the three TCGA cohort counts. Acquisition
status `complete` means the downloader completed its declared public resources,
not that every table is accepted for sampling or clinical analysis.

| Local resource | What is available | Acceptance boundary |
| --- | --- | --- |
| SEER female breast age distribution | Eight age bands; incident female cases, SEER 21, 2019-2023 | Descriptive age marginal only; not metastatic HR+/HER2-negative patients at a later decision, and not male breast cancer |
| SEER brain/nervous-system cancer age distribution | Eight age bands; both sexes combined, 2019-2023 | Not an age-by-sex joint table; not all non-malignant CNS tumors, brain metastases or molecularly confirmed glioblastoma |
| SEER breast subtype percentages | HR/HER2 categories including unknown | **Sampling blocked:** percentages total approximately 99.6936% despite high precision; discrepancy is unresolved and sampling weights are empty |
| TCGA-BRCA / TCGA-GBM / TCGA-LGG | 1,098 / 617 / 516 unique cases; case files, diagnosis files and age-by-sex counts; GDC release 46.0 | Selected research-cohort exploration only. Project labels do not establish current molecular or metastatic eligibility |
| CBTRUS 2024 report | Full-text HTML and 18 extracted tables; diagnoses 2017-2021, with some molecular tables using 2018-2021 | Header/footnote adjudication still required before deriving a specific histology-by-age-by-sex distribution |
| Registered SEER/USCS exports | Not acquired; access links recorded | User registration and applicable agreements are still needed; no agreement has been signed on the user's behalf |

The two SEER age tables total 100.1% and 99.9% because of displayed rounding;
their explicitly named `rounding_normalized_sampling_weight` preserves that
distinction. This limited correction does not justify normalizing the unexplained
subtype discrepancy. The downloaded CBTRUS report is a 2024 edition, not a claim
to have acquired the latest report; the [2025 report](https://doi.org/10.1093/neuonc/noaf194)
is separately listed as an acquisition gap.

TCGA case ages are `age_at_index` in years; diagnosis-level ages are in days.
Neither is automatically age at the proposed treatment decision. Keep missing
values, deduplicate by case, and do not treat multiple diagnosis rows as extra
patients. The current extraction uses GDC `sex_at_birth`; it must not be relabeled
as gender identity. Follow-up absence is not zero survival.

Verify without downloading or changing data, from the project root:

```bash
python3 scripts/download_public_oncology.py --snapshot-date 2026-10-06 --verify
```

Raw downloads and case-level TCGA files are retained locally and ignored by Git.
Do not commit credentials, agreements, restricted data or unapproved patient-level
exports. Public accessibility does not waive source-specific redistribution terms.

## 4. Resource catalog

Access descriptions are planning guidance, not permission to obtain restricted
data. Confirm the selected release, available variables and current terms before
an application or export. Candidate sources below are not all downloaded.

### 4.1 Cancer registries, surveillance and research cohorts

| Resource and link | Useful product | Limitation for TreatmentRx |
| --- | --- | --- |
| [SEER Explorer](https://seer.cancer.gov/statistics-network/explorer/), [SEER Stat Facts](https://seer.cancer.gov/statfacts/), [SEER research access](https://seer.cancer.gov/data/access.html) | Incidence, survival, prevalence and registered exports with demographic and tumor variables | Registry coverage is not the entire US; initial stage does not capture all later metastatic recurrence; check subtype availability by year |
| [USCS visualization](https://www.cdc.gov/united-states-cancer-statistics/dataviz/index.html) and [public-use access](https://www.cdc.gov/united-states-cancer-statistics/public-use/index.html) | NPCR plus SEER incidence with broad US coverage | Completeness depends on year and submission; not longitudinal regimen-and-dose histories |
| [CBTRUS reports](https://cbtrus.org/reports/) and [2024 full report](https://pmc.ncbi.nlm.nih.gov/articles/PMC11456825/) | Primary brain/CNS histopathology, age and sex statistics; incidence, mortality and survival information | Includes malignant and non-malignant primary tumors, not brain metastases. Some cross-tabs are unavailable; historical histology is not automatically current IDH-defined disease |
| [NCDB Participant User Files](https://www.facs.org/quality-programs/cancer-programs/national-cancer-database/puf/) | Hospital-based oncology cases and treatment details through an eligible application | Hospital selection and permitted uses; not population-based prevalence |
| [NCI GDC](https://gdc.cancer.gov/access-data) and [access policies](https://gdc.cancer.gov/access-data/data-access-policies) | Open clinical metadata for TCGA and other projects; controlled products separately governed | Research selection, missingness and changing classifications; no national representativeness or complete DTR history implied |
| [SEER-Medicare](https://healthcaredelivery.cancer.gov/seermedicare/) | Linked registry/claims for eligible research, potentially closer to treatment decisions | Application, fees and enrollment selection; therapy, dose and recurrence ascertainment require validation |

SEER, USCS and CBTRUS share registry inputs. They are useful consistency checks,
**not three independent cohorts to pool or three independent replications**.
Check overlap before triangulation or uncertainty calculations.

### 4.2 Broad disease estimates and federal surveys

| Resource and link | Useful product | Interpretation and access |
| --- | --- | --- |
| [IHME GBD Results](https://vizhub.healthdata.org/gbd-results/) and [release catalog](https://ghdx.healthdata.org/gbd-2021/results) | Modeled incidence/prevalence by location, age, sex and year, with uncertainty | Freeze release and disease hierarchy; availability varies. Model uncertainty and input-source overlap matter; check registration and terms |
| [NHIS](https://www.cdc.gov/nchs/nhis/index.html), [IPUMS NHIS](https://nhis.ipums.org/nhis/) | Weighted interviews on diagnosed conditions and demographics | The arthritis composite does not isolate RA. Inspect each year's questionnaire; do not assume pre-2019 data isolated RA. The 2019 redesign affects comparability |
| [NHANES](https://wwwn.cdc.gov/nchs/nhanes/default.aspx) | Interviews, examinations and selected labs; arthritis-type questions in relevant cycles | Self-reported RA is not clinical confirmation; small cells and complex survey design constrain inference |
| [BRFSS](https://www.cdc.gov/brfss/index.html) | State-level weighted self-report, including optional modules | Modules, wording and sampling change; verify disease specificity and design variables |
| [MEPS downloads](https://meps.ahrq.gov/data_stats/download_data_files.jsp), [IPUMS MEPS](https://meps.ipums.org/meps/) | Household condition, medication, utilization and expenditure files | Public disease codes may be truncated or suppressed. Link with correct person/event keys and weights; medication records do not by themselves establish a validated treatment line |
| [NAMCS/NHAMCS](https://www.cdc.gov/nchs/ahcd/index.htm) | Ambulatory/acute-care utilization products | Inspect survey and year; visit counts are not disease-population counts |

**MEPS correction:** public-use age is not limited to the coarse strata listed
in the original draft. HC-251 `AGE31X`, for example, is an edited/imputed numeric
age field; the codebook displays grouped frequency summaries. Inspect the
applicable round, top-coding and missing-value rules before deriving bins.
See the [official AGE31X codebook](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_codebook.jsp?PUFId=H251&varName=AGE31X).

Use survey weights, strata and clusters/replicate weights as specified by the
release, including valid cycle-pooling rules. Disease subsets require appropriate
domain estimation. An unweighted convenience subset is not a national estimate.

### 4.3 Claims, EHR networks and disease registries

| Resource and link | What to request | Main limitation |
| --- | --- | --- |
| [CMS public data](https://data.cms.gov/), including [Medicare disparities](https://data.cms.gov/tools/mapping-medicare-disparities-by-population) | Condition definitions and eligible demographic aggregates | Public arthritis categories may combine RA and OA; FFS products exclude Medicare Advantage. Check product/year |
| [CCW](https://www2.ccwdata.org/) via [ResDAC](https://resdac.org/) | Medicare/Medicaid research claims with validated disease and treatment algorithms | Agreements, fees, secure analysis, enrollment selection and coding error |
| [Merative MarketScan](https://www.merative.com/real-world-evidence), [Optum](https://www.optum.com/en/business/life-sciences.html), [IQVIA](https://www.iqvia.com/solutions/real-world-evidence) | Licensed claims feasibility counts and decision-time cohorts | Coverage differs; ingestion and dose are not always observed; redistribution is restricted |
| [All of Us browser](https://databrowser.researchallofus.org/) and [data access](https://www.researchallofus.org/data-tools/data-access/) | Aggregate exploration or approved Workbench analysis | Research cohort, not a national probability sample. Displays may be marginals; disclosure controls are version-specific |
| [Rochester Epidemiology Project](https://rochesterproject.org/) | Validated regional incidence studies or research collaboration | Geographic and historical transportability limits |
| [OHDSI](https://www.ohdsi.org/), institutional Epic Cosmos or TriNetX access | Multi-site EHR feasibility and agreed phenotype definitions | Participating systems, outside care and data-model mappings affect coverage |
| [ACR RISE](https://rheumatology.org/rise-registry) and [research opportunities](https://rheumatology.org/year-round-opportunities) | Current research request route, analytic support and allowable outputs | Governed access; neither unrestricted external downloads nor a blanket prohibition should be assumed. Practice exports and research products differ |
| [CorEvitas rheumatology registries](https://www.ppd.com/our-solutions/clinical/real-world-data/registries/rheumatology/) | Advanced-therapy cohort and decision-time feasibility | Licensed research and registry selection |
| [FORWARD](https://www.forwarddatabank.org/) | Rheumatic-disease patient-reported cohort collaboration | Volunteer participation and self-report |
| [HCUPnet](https://hcupnet.ahrq.gov/) | Hospital and emergency-care utilization | Encounters, not unique prevalent cases |
| [USRDS](https://usrds-adr.niddk.nih.gov/) | Kidney-failure surveillance if adding that disease later | Not an oncology or RA substitute |

A candidate RA claims rule such as repeated codes plus a DMARD is an algorithm
to validate, not a gold standard. Sensitivity, specificity and selection may
vary by age, payer and treatment. Combining commercial and Medicare data needs
overlap handling and target coverage; Census balancing cannot recover missing
uninsured patients or remove diagnosis/treatment selection by itself.

All of Us applies disclosure controls to displayed counts; rounded small counts
are not exact observations and suppressed cells do not imply absent disease.
See the [browser count explanation](https://www.researchallofus.org/faq/why-do-the-total-counts-in-the-sex-age-sources-and-values-graphs-differ-from-the-total-participant-count/).

### 4.4 Trials, denominators and communication research

| Resource and link | Appropriate role |
| --- | --- |
| [ClinicalTrials.gov API](https://clinicaltrials.gov/data-api/api) and [FDA Drug Trials Snapshots](https://www.fda.gov/drugs/drug-approvals-and-databases/drug-trials-snapshots) | Enrolled-participant demographics where reported; not everyone eligible for care |
| [Census Population Estimates](https://www.census.gov/programs-surveys/popest.html), [Census API](https://www.census.gov/data/developers/data-sets.html), [ACS microdata](https://www.census.gov/programs-surveys/acs/microdata/access.html) | Matched denominators or general-population context; not disease-specific counts |
| [CDC WONDER](https://wonder.cdc.gov/) and [SEER standard populations](https://seer.cancer.gov/stdpopulations/) | Mortality/population context and explicit rate standardization, respectively |
| [NCI HINTS public data](https://hints.cancer.gov/data/download-data.aspx) and [controlled access](https://hints.cancer.gov/data/controlled-access-data.aspx) | Communication and information-access research; cancer-linked products have their own selection and permissions |

Communication surveys can inform aggregate test scenarios. They do not establish
an individual's language, literacy, preferences or adherence. A Patient
Communication and Preference Profile (PCPP) needs attributed, time-stamped,
permission-controlled patient evidence. External persona generators may test
communication, not supply clinical ground truth.

## 5. Disease-specific acquisition plans

### 5.1 RA at a treatment decision

1. Freeze line/eligibility and obtain a validated claims/EHR or registry cohort.
   Request unique eligible counts jointly by decision-age and recorded sex,
   then prior treatment and major clinical strata where feasible.
2. Use [Hunter et al. 2017](https://doi.org/10.1007/s00296-017-3726-1) as historical
   commercially insured prevalence evidence, not an off-the-shelf under-65
   second-line joint distribution. Inspect actual tables and denominators.
3. Add RA-specific CMS research feasibility if appropriate; do not substitute
   an OA-plus-RA composite. Assess uninsured/Medicaid/Medicare Advantage coverage
   and overlapping membership before combining sources.
4. Compare with the selected GBD US release and clinically validated regional
   evidence, such as [Myasoedova et al.](https://pubmed.ncbi.nlm.nih.gov/20191579/)
   and [Crowson et al.](https://doi.org/10.1002/art.30155). Incidence, prevalence
   and lifetime risk are different quantities, not interchangeable weights.
5. Use NHANES with phenotype limitations explicit. Relevant studies include
   [Rasch et al.](https://doi.org/10.1002/art.10897),
   [Xu and Wu](https://pmc.ncbi.nlm.nih.gov/articles/PMC8348893/) and
   [Foster et al.](https://www.cdc.gov/pcd/issues/2025/24_0393.htm).

Foster et al. concern self-reported arthritis subtypes among adults aged 20 and
over, not clinically adjudicated RA. Differences from claims or incidence studies
cannot estimate a false-positive rate or prove the correct sex ratio: definitions,
standardization, ages and denominators differ. Do not use such comparisons to
“correct” a survey into a clinical RA distribution. NHIS
[combined arthritis estimates](https://www.cdc.gov/mmwr/volumes/72/wr/mm7241a1.htm)
also do not isolate RA. [GBD RA methodology](https://doi.org/10.1016/S2665-9913(23)00211-4)
provides a modeled comparison, not an independent treated cohort.

### 5.2 HR-positive/HER2-negative metastatic breast cancer

1. Use the existing female incident-breast age marginal only for a labeled
   descriptive or illustrative fixture. It does not describe all sexes,
   metastatic disease or later-line eligibility.
2. Request a registered joint export by age, recorded sex, period, stage and
   HR/HER2 subtype, preserving unknowns and coding versions. Resolve the subtype
   discrepancy before enabling its sampling.
3. Obtain a separate decision-time cohort with de novo versus recurrent
   metastatic status, subtype at the relevant time and prior therapy. Age and
   biomarkers at recurrence may differ from those at initial diagnosis.
4. Treat [Mariotto et al. 2017](https://pmc.ncbi.nlm.nih.gov/articles/PMC5833304/)
   as historical, model-based evidence that recurrent disease matters. Its
   approximately three-quarters recurrent estimate concerned women living with
   MBC in 2017, not current HR+/HER2-negative treatment-line composition.

For covariates `X`, a mixture needs both `p(X | de_novo, target)` and
`p(X | recurrent, target)` plus a target-specific mixing weight. One recurrence
fraction cannot identify the second distribution. Without these inputs, use
hypothetical recurrence/case-mix sensitivity scenarios, not “corrected SEER”
weights. Registry-based recurrence modeling is itself assumption-dependent; see
this [NCI-led methodological study](https://pubmed.ncbi.nlm.nih.gov/30337342/).

### 5.3 Adult IDH-wildtype glioblastoma

1. Separate primary brain/CNS tumors, malignant glioma, glioblastoma and current
   molecularly defined adult IDH-wildtype glioblastoma. Brain metastases are a
   different population; TCGA-LGG is not a glioblastoma demographic substitute.
2. Adjudicate CBTRUS histology/age/sex tables, diagnosis years, behavior and
   molecular coding. Request a compatible registry cross-tab if published
   marginals do not provide the desired joint counts.
3. Keep newly diagnosed and recurrent settings in separate recipes. Incident
   counts do not identify the recurrent population's age, functional status,
   steroid exposure or treatment history.
4. Inspect TCGA-GBM eligibility and biomarkers for research-cohort scenarios,
   without a national-representativeness claim. Event adjudication and the
   clinical target remain prerequisites in the
   [oncology feasibility guide](ONCOLOGY_DATA_FEASIBILITY.md).

## 6. Rules for an accepted demographic artifact

Derive tables offline and freeze a versioned JSON aggregate. If distributed with
the simulator, load that same artifact using standard-library package resources;
do not maintain an independent, manually copied Python-constant version.

| Required metadata | Contents |
| --- | --- |
| Identity and evidence | Schema and table versions, release, URLs, table/variable IDs, extraction code/version, retrieval date, hashes and reviewer |
| Population | Geography, years, case definition, unit, setting, treatment eligibility, index time, inclusion/exclusion and intended use |
| Variables | Source semantics, joint/marginal status, age bounds, top-coding, units, unknown categories and harmonization |
| Numbers | Counts or rates/denominators, raw percentages, derived proportions, rounding policy, suppression/missingness and available uncertainty |
| Assumptions | Within-band ages, constructed associations, source overlap, selection/transportability limitations and sensitivity alternatives |
| Governance | License/attribution, redistribution permission, location of restricted inputs and review status |
| Acceptance | Separate `evidence_status` (observed/model-based/constructed/illustrative), `sampling_status`, approved target/use and review trigger |

Validation rejects negative/non-finite masses, duplicate or overlapping cells,
unexplained totals, incompatible units and prohibited uses. A structural zero,
a suppressed count and an unknown value are different states. Unresolved cells
cannot become zero. Unknown-age/sex mass is retained or excluded with an explicit
change of target and sensitivity analysis.

Age bands declare inclusive/exclusive endpoints and allow an open upper band;
do not silently truncate at 105 or remove children. If an adult target's source
has a single under-20 bin, its 18-19 share is not identified. Within-band ages,
top-code tails and synthetic birth dates need labeled assumptions. Diagnosis-age
cannot become later decision-age without a disease-history model.

Separate source-estimation uncertainty, extraction ambiguity, transportability,
model uncertainty and finite simulation Monte Carlo error. Draw alternative
population parameters as coherent tables at the outer replicate/scenario level,
not a separate incompatible population truth for each patient. Do not invent
confidence intervals from percentages alone.

Runtime sampling is offline, reproducible and opt-in. Fields recorded in an
export are not automatically adjusted confounders. The default RA generator
stays unchanged. Reproducing source shares is a calibration check; external
validity requires independent data or settings.

## 7. Next actions in priority order

1. **P0: approve the target-population contract.** Name each disease's exact
   decision setting and classify every available table's allowable use.
2. **P0: audit current extracts.** Keep subtype sampling blocked; adjudicate
   CBTRUS headers and distinguish joint counts from marginals. Preserve raw
   snapshots and checksums.
3. **P1: acquire missing joint and decision-time summaries.** Use SEER/USCS
   registration for incidence counts and approved claims/EHR/registry access
   for treated populations. Do not bypass agreements or disclosure rules.
4. **P1: implement the artifact validator and illustrative sampler.** Software
   tests need no representative cohort, but an illustrative label is mandatory
   until target-specific acceptance.
5. **P2: calibrate and evaluate transportability.** Document unsupported cells,
   selection assumptions and uncertainty; keep composition, treatment effects
   and individual communication preferences as separate evidence domains.
