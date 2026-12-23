# TreatmentRx All-Layer Evaluation and Breast Cancer and Brain Tumor Expansion Plan

Review date: October 3, 2026. Code baseline: `87ad5be060cb1f58097b1b87221798ef8d17cbf9`. Uncommitted edits to the professor email were already present when the review began. This review covered all six code layers, executable evaluations, malformed-input reproductions, prior research results, and primary oncology references. The review itself did not change recommendation algorithms or clinical rules.

> Historical scope: This document preserves the findings and priorities at the reviewed baseline, before subsequent implementation. Statements about defects and readiness below describe that baseline, not a fresh assessment of the latest code. See [P0 remediation results](P0_REMEDIATION_RESULTS.md) for subsequent fixes, verification, and remaining limitations. Source line references below also refer to the reviewed baseline.

The most appropriate characterization is a reproducible sequential-treatment research prototype. It has clear interlayer interfaces, a research model library, some strict fail-closed mechanisms, and substantial simulation evaluations. However, the evidence does not support treatment selection for real patients or direct reuse as a breast cancer or brain tumor decision system. Disease expansion should combine data-feasibility work with separate disease-specific protocols, while prioritizing the reproduced input and evaluation defects.

## Evaluation Scope and Evidence

Software tests establish whether implementation satisfies the constraints encoded in the tests. Simulations characterize performance only under their data-generating mechanisms, patient populations, and statistical targets. Neither replaces causal identification or clinical-validity evaluation in real cohorts.

| Evaluation | Results and interpretation |
| --- | --- |
| Complete unittest regression | 921/921 passed in 609.245 seconds; additional probes found issues not covered by the original tests |
| Six-layer audit | All 40 input cases were reconstructed; 120 decisions produced 13 recommendations and 107 equipoise outcomes, an abstention rate of 89.17% |
| Estimation and calibration | Worst terminal-stage blip parameter error: 0.0251; observed-outcome ECE: 0.011. Neither establishes individual treatment-effect calibration |
| Decision quality | Oracle agreement was 100% among the 13 recommended cases, versus 92.5% if selection was forced for all 120 cases. The former reflects substantial selection effects |
| Safety rules | 20 prespecified cases with 12 expected removals; recall and precision were both 100%. Only 1 case actually removed the initially top-ranked treatment, so coverage was limited |
| Explanation and memory | Attributions for 30 cases agreed with their source models; memory changed neither Q values nor recommendations; limited privacy probes on 31 cards found no leaks |
| Deployment gates | Status remained silent, with promotion blocked; no independent final test or real data, and sequential IPW ESS was approximately 15, below the software threshold of 30 |
| Distribution-shift tests | 8 synthetic sites with 400 patients each; across 7 effect-preserving sites, abstention ranged from 80.25%–98% and fixed-probe coverage from approximately 94.58%–97.08% |
| Omitted effect modifier | 25 independent refits per level; at omitted-modifier strength 0.2, pooled probe coverage fell from a baseline of 98% to 27%, with 0% at the worst probe |
| Fresh-seed subgroup test | Seed 20261003, 240 patients; 214 equipoise outcomes, or 89.17%. The anti-CCP-negative, TNF-naive, and highest-DAS28 strata still had 100% abstention. These strata overlap |
| Dose-aware workflow | N=360, 16 candidate models, 216/72/72 partitions, and 20 bootstrap resamples without failure; the winner was Q-pooled/history. Clinical output remained review, with recommended_action set to null |
| Dose final test | Frozen research-policy cumulative utility estimate: 1.09975, SE 0.03395, N=72, sequential ESS 10.46. This is not the value of the actual all-abstention clinical workflow |
| Combined coverage runs | 100 refits per individual model; 40 each for ensemble, stage sweep, and candidate set; joint bootstrap used 20 datasets with 120 resamples each. Terminal ensemble coverage across six fixed probes was 95%, and joint coverage was 91.67%; neither is simultaneous coverage for the complete clinical workflow |

All cross-site experiments used simulated data. Effect-preserving scenarios deliberately held the true blip structure unchanged. ECE was 0.0514 in the amplified-effect scenario, demonstrating that calibration can fail. The online calibration gate at the reviewed baseline read a training-time holdout summary; it should not be assumed to detect this shift automatically at a new hospital. Warm model inference of approximately 4.76 ms was a single local research measurement, not a clinical deployment throughput or reliability test.

Most commands used the repository's established seeds, so these runs were repeat verification of the reviewed code. Only the subgroup diagnostic above explicitly used a fresh seed. Previously inspected test cases were not relabeled as an independent confirmatory cohort, and the historical large-scale dose study with 1400 datasets was not rerun.

Coverage experiments also reproduced stage 0 coverage of 77.5%, with 37.5% at the worst probe; stage 1 coverage of 96.67%; and terminal-stage coverage of 95%. The RA entry point at the reviewed baseline served only indices 1 and 2, not index 0, but new entry points such as initial breast cancer treatment cannot inherit that workaround. Candidate sets contained the optimal arm at all six probes across 40 refits, with a mean set size of 1.967. The six probes within each fitted training dataset are correlated and cannot be treated as 240 independent trials.

## Newly Reproduced Issues

The following issues were present at the reviewed baseline. This review recorded findings and recommendations without implementing functional fixes. The reproduction script and full results are available as [probes.py](../artifacts/review_20261003_probes.py) and [probes.json](../artifacts/review_20261003_probes.json). Consult the subsequent remediation report linked above for their updated status.

| Issue | Reproduction evidence and impact | Recommendation and acceptance criteria |
| --- | --- | --- |
| Missing laboratory values became 0 | Removing the demo ALT value and adding dataAbsentReason produced a parsed value of 0.0, while still yielding a rituximab recommendation without a safety flag. Entry point: `data/fhir.py:167` | Preserve explicit missingness and support dataAbsentReason; missing values must not pass present/valid checks. Add distinct tests for missing, null, and valid 0 values |
| Refuted or negated diagnoses still routed | A Condition with verificationStatus=refuted, or text reading No rheumatoid arthritis, was recognized as RA and produced a recommendation. `data/fhir.py:56` discarded diagnosis status, while `diseases.py` used substring matching | Preserve coding system, diagnosis status, dates, primary disease, and request purpose. Negated or unconfirmed cases should require human confirmation. Do not equate every inactive condition with absence; the disease protocol must define the distinction |
| Missing FHIR dates defaulted to day 0 | ALT records with missing dates or only effectiveDateTime=2099-01-01 both parsed as day 0. Consequently, `feature_days` could not distinguish an unknown date from a genuine baseline date | Support standard timestamps and intervals; explicitly define baseline and timezone. Record measurement and result-availability times. Never substitute baseline for an unknown date; add negative tests for future results and missing dates |
| Subgroup precision attribution did not reproduce the decision rule | Even with each patient's own SE unchanged, the counterfactual function changed abstention status for 39/240 patients. It checked only one contrast and interval width, omitting minimum-benefit and all-comparison rules | Reuse the actual decision function and replace only the prespecified precision component. Unchanged inputs must reproduce the original decision. Until fixed, do not use precision_excess to attribute the principal causes of high abstention |
| The aleatoric label overstated the statistical interpretation | Two completed outcomes of 1.0 gave SD=0; adding an unobserved pending=0.5 placeholder changed this to 0.2357. `decision/uncertainty.py:78` treated the placeholder as an observed outcome | Exclude pending/missing outcomes and call historical variation descriptive trajectory variability. Estimating irreducible noise requires a conditional residual model and independent validation |
| ITT and per-protocol labels were not justified | ITT in `feedback/offline_evaluation.py:168` was a per-decision, policy-matching Hájek-weighted value; per-protocol merely selected records without treatment switching; `feedback/estimands.py:23` called it an upper bound | Use accurate descriptive or policy-value labels. No general upper-bound guarantee exists. Genuine ITT requires a defined randomized assignment and complete denominator; PP requires a clear adherence strategy and corresponding identification methods |
| Pooled-coverage Monte Carlo SE treated correlated probes as independent | `feedback/coverage.py:426` multiplied training repetitions by probe count, and `:261` applied a binomial SE. Duplicating the same probe six times artificially reduced SE without adding training information | Retain the probe-coverage vector for each independent fit; estimate Monte Carlo SE with the training dataset as the cluster. Report whole-family coverage separately. Do not automatically accept a verdict of being within Monte Carlo error |
| Coverage benchmarks differed from the complete serving rule | `_averaged_contrast` used fixed equal weights and alpha=0.05 for a prespecified oracle top-two comparison; serving used fitted weights, selected the leader, corrected 15 pairs, and imposed a minimum-benefit threshold | Label this as a fixed-probe contrast benchmark. Add full-orchestrator refit evaluation that reselects weights and leaders, and report whole-comparison-family coverage and false recommendations |

Two additional limitations become more consequential for oncology. `estimation/features.py:106` mapped treatment lines beyond the fitted horizon to the last stage. Actions in `regimens.py` allowed only fixed mg doses, not mg/m², mg/kg, infusion rates, multiday dosing within cycles, or radiotherapy fractions. Rejecting complex doses is an appropriate boundary until these exposures are explicitly modeled; approximate string conversion must not bypass it.

## Six-Layer Evaluation

| Layer | Existing capabilities and review evidence | Remaining gaps | Assessment at the reviewed baseline |
| --- | --- | --- | --- |
| 1 Data | Single-patient linkage checks, unit conversion, temporal reconstruction, DAG, leakage assertions, and laboratory-date provenance; 40/40 synthetic inputs succeeded | Missing-value, date, and diagnosis defects above; real FHIR/OMOP mapping; temporal availability; sufficient confounder adjustment including age and comorbidity; real endpoints | Engineering interfaces were usable, but real-data ingestion was not yet reliable |
| 2 Estimation | Four RA models fitted, with Q-pooled and dWOLS in the serving ensemble; dose research included 16 algorithm/feature combinations and independent partitions | First-stage target alignment, residual bias, rare-dose support, model-selection uncertainty, and reliable survival-value estimation | Usable for simulation research; conditional-effect inference had not passed comprehensive validation |
| 3 Decision | Feasible menu, candidate sets, Bonferroni simultaneous contrasts, a minimum-benefit lower-bound gate, and review/abstention | Clinical interpretation of thresholds; patient-level overlap; effect calibration at new sites; post-selection error; distinguishing probability from effect calibration; correcting noise labels | Rules were reasonably clear, but validity depended on insufficiently established inferential assumptions |
| 4 Safety | Code-enforced filtering; no silent substitution for an infeasible leader; missing ALT/eGFR could block output; 20 rule cases passed | Missing-input bypass; the 90-day rule was only an unapproved warning; drug combinations and cumulative toxicity; oncology course/cycle/organ rules; independent expert labels | Protective structure existed, but not a complete clinical safety knowledge base |
| 5 Agent | Deterministic explanations, model attribution, separate memory, and no rewriting of numerical results by prose | No LLM or actual multi-agent implementation; retrieval contained only five unverified placeholder passages; patient comprehension, evidence versions, and guideline applicability were unvalidated | The explanation framework was reusable; the medical evidence service needed rebuilding |
| 6 Feedback | Recommendations and abstentions logged separately; full-system track; automatic retraining disabled; promotion gates rejected the model | Persistent outcome registry, actual clinician actions, decision IDs, observed adverse events; corrected estimand labels; independent external and prospective validation | A research feedback framework existed, but not a real-world clinical learning loop |

### Cross-Cutting Components

Disease registration and estimand fingerprints provide a useful foundation, but RADataContract, the feature basis, the global training cache, DecisionLayer, FeedbackLayer, and explanatory knowledge still had RA dependencies. Adding a DiseaseDefinition alone cannot complete migration. Models, thresholds, knowledge, data adapters, and validation status should all be bound to disease, study protocol, endpoint, horizon, and version.

The implementation named BayesianModelAverager used softmax weights based on policy value minus a fixed complexity penalty. These were not derived from posterior model probabilities. Reports should describe a performance-weighted ensemble and validate its selection process through nested evaluation.

The survival module was a separate research implementation of Weibull AFT/dWOLS, using Buckley–James censoring handling by default; its documentation still reported residual bias. It was not connected to the main recommendation workflow and had not validated cancer OS, PFS, or RMST. A log-hazard contrast must not be directly substituted for the existing higher-is-better Q value.

The biomarker module included frozen-model, timing, and applicability-domain constraints, but only a prognostic adapter, not a validated predictive cancer biomarker. The randomized-trial precision module primarily addressed continuous outcomes; it should not be assumed to support binary pCR, censored survival, or a complete ITT analysis.

The HTTP service was for local research, without authentication or TLS. Feedback and memory were primarily in memory; a stable short hash is not proof of anonymization. Clinical use would require institution-approved identity mapping, permissions, persistent audit logs, and recoverable event storage. At the reviewed baseline, README also reported 107/120 as 87.5%; the correct value is 89.17%. Reports should be generated from a common run artifact to reduce documentation/code drift.

## Key Conclusions on Sequential Inference

The historical [v3 results](UNCERTAINTY_V3_RESULTS.md) included seven scenarios with 200 independent datasets each and 499 bootstrap resamples per estimable dataset. Full-family coverage in the recorded-modifier scenarios was only 48%/44%; the rare-high-dose scenario had 0/200 usable datasets. Increasing N previously made an incorrect first-stage model more confident, demonstrating that more patients or bootstrap resamples alone cannot repair bias.

The later [contrast-selection results](CONTRAST_SELECTION_RESULTS.md) introduced sequential-target selection and boundary-aware continuation, but the new comparison had only three independent training runs per scenario. Both selectors chose the same models on usable data; all initial rare-dose fits failed; and local profiles still showed bias signals. This suggested directions for improvement without overturning the earlier conclusion that validation remained insufficient.

The next modeling study should prioritize low-dimensional residual models, partially pooled and shrunken dose corrections, and immediate reward plus a separately shrunken continuation correction. Select against training-only, cross-fitted sequential contrast targets, retaining both population-risk and prespecified-profile diagnostics. Do not directly average raw Q values corresponding to different continuation policies, or redefine a favorable final test after observing failures in this audit.

A new protocol should specify meaningful benefit δ, the complete comparison family, acceptable false-recommendation rates, interval-coverage targets, denominator handling for insufficient support, and Monte Carlo precision. Simulation repetition counts should follow the desired precision of these rates. For example, at coverage near 0.95, a simple binomial approximation with a 95% Monte Carlo interval half-width of 0.02 requires approximately 457 independent dataset repetitions. This is an illustrative repetition-count calculation, not a patient sample size, and does not account for simultaneous precision across multiple scenarios.

## Breast Cancer Expansion

Breast cancer tasks must be defined by stage, treatment intent, and receptor status. ER, PR, HER2, stage, and menopausal status affect treatment selection; see [NCI Breast Cancer PDQ](https://www.cancer.gov/types/breast/hp/breast-treatment-pdq). A general breast_cancer label therefore cannot define a single treatment menu.

The project recommendation is to begin with a breast cancer data and endpoint pilot. This is an engineering judgment based on available resources and reusable components. If sequential treatment optimization remains the goal, first assess cohort feasibility for one clearly defined line-of-therapy transition in adults with HR+/HER2-negative metastatic breast cancer. Specific treatment comparisons must follow clinical-team input and actual overlap in the data, not a premature designation of an optimal treatment.

If only public imaging cohorts are available, begin with pCR or treatment-response prediction during neoadjuvant therapy. This can evaluate data interfaces and incremental feature value, but cannot directly establish that switching treatment at each intermediate time point improves outcomes.

Required additional data and definitions include:

1. Primary and metastatic lesions, stage, histology, and raw ER/PR/HER2 assays with report times. Specify the HER2 classification version and do not merge unconfirmed categories.
2. Menopausal status, performance status, organ function, concomitant medications, prior treatment lines, and resistance/relapse information. Molecular results may enter the patient history only after they become available.
3. Regimen-level actions: drug combinations, cycles, dose units, actual administrations, delays, reductions, discontinuations, and supportive care. Distinguish treatment-line changes from dose adjustments alone.
4. Task-specific selection of pCR, PFS, OS, quality of life, or toxicity. pCR is not automatically a substitute for long-term benefit; PFS must specify the handling of death and imaging-assessment intervals.
5. Explicit imaging-response rules such as [RECIST 1.1](https://recist.eortc.org/recist-1-1/) under the applicable protocol, retaining raw lesion-level measurements. Prediction scores must not be interpreted directly as RECIST categories.
6. For long-term regimen comparisons, consider interpretable absolute survival probabilities or RMST differences over a prespecified horizon. Statistical and clinical reviewers must jointly choose the target; proportional hazards must not be assumed.
7. Keep all imaging, slides, spatial omics, and follow-up from the same patient in the same data partition. Establish a clinical-variable baseline before evaluating the incremental value of additional modalities.

## Brain Tumor Expansion

Brain tumors must first be separated into primary CNS tumors, brain metastases, and specific molecular subtypes. WHO classification distinguishes IDH-mutant astrocytoma, IDH-mutant/1p19q-codeleted oligodendroglioma, and IDH-wildtype glioblastoma; see [WHO CNS classification](https://whobluebooks.iarc.who.int/structures/central-nervous-system-tumours/). Breast cancer brain metastases must retain both the breast primary and intracranial disease information, rather than routing as primary glioma.

The recommended first brain tumor study is restricted to adult IDH-wildtype glioblastoma, beginning with longitudinal follow-up, MRI response, and event adjudication. Newly diagnosed and recurrent disease require separate definitions of time zero, eligibility, and treatment options. Pediatric tumors, lower-grade gliomas, and brain metastases need separate protocols.

Priority requirements are:

1. Molecular/pathological diagnosis and classification version, IDH, MGMT, extent of resection, tumor location and residual volume, performance and neurological status, and corticosteroid and antiepileptic medication histories. Prognostic and treatment-modifying roles of fields such as MGMT require separate validation; see [NCI CNS PDQ](https://www.cancer.gov/types/brain/hp/adult-brain-treatment-pdq).
2. Surgery, radiotherapy dose and fractionation, systemic therapy, cycles, interruptions, and cumulative exposure. Fixed oral mg actions cannot adequately represent these strategies.
3. Implement and manually review the applicable [RANO 2.0](https://pmc.ncbi.nlm.nih.gov/articles/PMC10860967/) rules for baseline imaging, longitudinal changes, corticosteroid/clinical conditions, and progression confirmation. Early post-radiotherapy pseudoprogression particularly requires distinguishing first suspicion from confirmation dates.
4. Preserve raw MRI and processing versions; validate registration, acquisition protocols, segmentation, and lesion measurement. Segmentation accuracy cannot establish treatment-policy effectiveness when treatment counterfactuals are unknown.
5. Encode death, progression, pseudoprogression, loss to follow-up, and rescue therapy separately. Death may be part of the PFS composite or a competing event for progression cumulative incidence; it must not invariably be treated as ordinary censoring.
6. Enter policy learning only when genuine alternative treatments and adequate support exist. If most patients receive the same regimen, begin with prognosis and response evaluation. Imaging and OS alone do not identify which alternative drug would be better.

## Available Data Resources and Appropriate Uses

Resource information was checked during the original review. Listed cohort sizes describe the resources; they are not effective sample sizes satisfying this project's complete covariate, dose, and follow-up requirements.

| Resource | Potential uses | Limitations and recommended first step |
| --- | --- | --- |
| [TCIA I-SPY2](https://www.cancerimagingarchive.net/collection/ispy2/) | Longitudinal breast MRI, receptor and treatment information, and pathological outcomes; suitable for response prediction and data-interface validation | The collection has 719 patients, or 985 when combined with ACRIN-6698, without double counting. Inspect clinical tables and dictionaries first. Adaptive randomization requires assignment-probability/era information; do not assume later stages were rerandomized |
| [TCIA CFB-GBM](https://www.cancerimagingarchive.net/collection/cfb-gbm/) | 264 patients with pre/post-treatment MRI, radiotherapy information, follow-up, and RANO tables; suitable for GBM timeline and endpoint prototypes | At review, the page listed Version 4, with RANO-table and some directory-number corrections dated 2026-09-11. Pin the version and inspect structured tables before deciding on imaging downloads. Do not assume adequate alternative-treatment comparators |
| TCGA-BRCA, GBM, and LGG through [GDC](https://portal.gdc.cancer.gov/) | Molecular features, pathology, and some clinical survival information; useful for classification mapping, prognosis, and omics research | The [GDC FAQ](https://gdc.cancer.gov/about-gdc/gdc-faqs) describes project-dependent treatment/follow-up completeness, with some information in clinical supplements. Inspect fields first; do not assume line-specific doses or decision-time histories are available |
| [Project Data Sphere](https://data.projectdatasphere.org/) | Shared oncology trial individual-level data, searchable for specific breast cancer or brain tumor trials | Register and inspect each protocol, arm, endpoint, and dictionary. Control-arm-only data or reconstructed survival curves are insufficient to validate individual sequential decisions |
| [Vivli](https://vivli.org/resources/requestdata/) | Requests for specific trial IPD, protocols, SAPs, and related materials | Requires a research plan, provider review, and a DUA; download and analysis conditions depend on the source. Select the scientific question and trials before applying |
| Partner-hospital oncology EHR, pharmacy, radiotherapy systems, PACS, pathology, and mortality follow-up | Most likely to support linked longitudinal treatments, decision covariates, doses, and subsequent outcomes | Obtain stratified feasibility counts, field-missingness rates, event counts, and external-site availability before defining the study scope and sample size |

The original review did not download large imaging datasets, apply for controlled data, or contact external institutions. Public imaging and omics collections are development resources; suitability for causal policy learning requires separate assessment.

## Implementation Priorities and Dependencies

P0 denotes foundational issues to resolve before expansion; P1 denotes the next core research phase; P2 denotes validation and product engineering after the preceding requirements are met. Feasibility work can proceed alongside software repairs. These are the original review priorities; the subsequent remediation report records completed work.

| Priority and order | Work | Deliverables and completion criteria |
| --- | --- | --- |
| P0 1 | Repair input fidelity | Missing values must not become 0, unknown dates must not become day 0, and negated/refuted diagnoses must not be accepted automatically; standard FHIR, malformed-input, and regression tests must pass |
| P0 2 | Repair evaluation semantics | Reduce the unchanged-SE subgroup discrepancy from 39/240 to 0; duplicated probes must not reduce Monte Carlo SE; exclude pending outcomes from variability reports; correct ITT/PP/upper-bound labels; validate complete serving separately from benchmarks |
| P0 3 | Define the first oncology question and data feasibility | Breast oncology, neuro-oncology, and statistical reviewers confirm the relevant population, time zero, actions, endpoint, horizon, and intercurrent events; produce action/stage counts, event counts, missingness, follow-up, and overlap tables |
| P1 4 | Isolate disease dependencies | Each profile owns its data contract, state, endpoint, DAG, regimen, models, thresholds, knowledge, and validation status; cross-disease model/cache/version mixing must fail, with regression protection for RA behavior |
| P1 5 | Build oncology time and action models | Separate line, cycle, day, landmark, and actual administration; support valid combinations, normalized doses, holds, and resumptions; explicitly handle histories beyond the horizon; pass expert-labeled cases |
| P1 6 | Rebuild survival and sequential targets | First establish single-decision survival/RMST baselines using validated approaches such as censoring-aware likelihoods or discrete-time hazards, then extend to sequential targets; compare residual-shrinkage candidates; evaluate bias and coverage under correct/misspecified models, nonproportional hazards, and competing events |
| P1 7 | Conduct the first breast cancer data pilot | With public data alone, establish clinical-variable and response-prediction baselines; with longitudinal clinical data, investigate prespecified policies. Require an untouched patient-level final test and complete failure denominators |
| P1 8 | Conduct a GBM event and imaging pilot | Complete RANO timelines, progression confirmation, censoring/death handling, and treatment mapping; require manual agreement review and external imaging-domain checks before policy comparisons |
| P2 9 | Independently evaluate under a new protocol | Use fresh training seeds, sufficient independent repetitions, patient/event-count grids, and explicit support floors; meet prespecified criteria for whole-family coverage, false recommendations, regret, abstention, and subgroup metrics |
| P2 10 | Establish external validation and a real-world feedback loop | Disease-specific final tests, second-site/temporal validation, a persistent decision-outcome registry, and records of actual clinician actions and adverse events; only then conduct an approved prospective silent/shadow study |
| P3 | Add multimodal inputs and more complex models | Add imaging, pathology, and spatial omics after the clinical baseline; evaluate incremental value, measurement error, and cross-center transfer. Initially use LLMs for source-grounded explanation assistance, not as substitutes for effect estimation |

Oncology toxicity fields should pin the CTCAE version and preserve historical mappings. At review, the [NCI adverse-event page](https://dctd.cancer.gov/research/ctep-trials/for-sites/adverse-events) listed CTCAE v6.0 (2025) and related materials. Actual studies must retain the version they used; relabeling historical data does not convert them into a newer version.

The statistical software baseline can retain the standard-library constraint. If mature survival, imaging, or omics tools are introduced, first run them in an external validation environment and integrate through a protocol-defined frozen-artifact interface. Relaxing the dependency constraint is a later architectural decision; no dependencies were installed during this review.

### Initial Deliverables

The three recommended immediate deliverables were input/evaluation defect fixes with regression tests; a breast cancer and GBM data-feasibility dictionary; and an estimand/SAP draft covering one explicit clinical decision. In parallel, organizing public-data metadata and dictionaries is more informative about identifiability and evaluability than immediately training a larger pan-cancer model.

Patient sample size should be planned after obtaining action frequencies, event rates, censoring rates, site heterogeneity, and the expected minimum benefit, using simulations that reproduce the complete training/selection/inference workflow. There is not enough evidence to specify a fixed clinical N for breast cancer or GBM, or to reuse RA thresholds or the dose-audit sample size of 61,440.

## Review Artifacts

- [Run summary and source/artifact checksums](../artifacts/review_20261003_summary.json)
- [Six-layer audit](../artifacts/review_20261003_audit.json)
- [Complete test log](../artifacts/review_20261003_unittest.log)
- [Coverage evaluation](../artifacts/review_20261003_coverage.json)
- [Distribution-shift evaluation](../artifacts/review_20261003_transfer.json)
- [Omitted-modifier evaluation](../artifacts/review_20261003_misspecification.json)
- [Fresh-seed subgroup evaluation](../artifacts/review_20261003_subgroups.json)
- [Complete dose case report](../artifacts/review_20261003_dose_case.html)
- [Dose study metadata](../artifacts/review_20261003_dose_case.json)
- [New-issue reproduction script](../artifacts/review_20261003_probes.py)
