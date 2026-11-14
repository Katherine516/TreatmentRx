# Patient agents from real data: references and detailed plan

Date: 2026-11-12; Tier 1 snapshot and evidence matrix added 2026-11-13 (Section 3.10). Status: discussion draft; nothing frozen; no simulator parameter set. All numbers below are quoted from the cited abstracts and must be checked against the full papers before any is used as a parameter.

## 0. The question

The next patient-agent population should have thousands of agents whose parameters come from real breast cancer data, not invention. It must also be honest about chance: some patients do well without the treatment change, some get worse despite it, and some never take the drug they are prescribed. This document lists the evidence that can supply those parts, then sets out how to build, calibrate and use such a population.

It complements, and does not repeat, `TreatmentRx_Virtual_Patient_Research.md` (40 papers on simulators, RL benchmarks, QSP platforms and LLM patient simulators). That review has almost no breast-specific clinical evidence; this one is mostly that.

How the list was built: web searches on breast cancer microsimulation, natural history, prognostic models, neoadjuvant response, adjuvant escalation trials, toxicity prediction, dose intensity, quality-of-life trajectories, adherence, lifestyle, digital twins, virtual-population calibration, and dynamic treatment regimes (DTRs) in oncology. Every entry was then looked up by DOI, PMID or arXiv ID in Europe PMC or arXiv, and its abstract read; two book chapters were read from their PDFs. Links use the DOI or the open-access copy.

## 1. Reference list

### A. Population-scale simulation and natural history

| # | Reference | What it gives | Use in the patient agent |
| --- | --- | --- | --- |
| A1 | Schechter CB, Near AM, Jayasekera J, et al. Structure, function, and applications of the Georgetown-Einstein (GE) breast cancer simulation model. *Med Decis Making* 2018. [doi:10.1177/0272989X17698685](https://doi.org/10.1177/0272989X17698685) · [PMC5862062](https://pmc.ncbi.nlm.nih.gov/articles/PMC5862062/) | A CISNET discrete-event microsimulation of single women's life histories, with ER/HER2-specific natural history, calibrated to US incidence and mortality trends. Natural history is phenomenological (dates, stage, age at detection), without explicit tumor growth. | Template for the overall architecture: simulate life histories first without treatment, then apply interventions. Shows that a phenomenological model is acceptable when tumor growth is not the question. |
| A2 | van den Broek JJ, van Ravesteyn NT, Heijnsdijk EA, de Koning HJ. Simulating the impact of risk-based screening and treatment on breast cancer outcomes with MISCAN-Fadia. *Med Decis Making* 2018. [doi:10.1177/0272989X17711928](https://doi.org/10.1177/0272989X17711928) · [PMC5862065](https://pmc.ncbi.nlm.nih.gov/articles/PMC5862065/) | Continuous tumor growth with a "fatal diameter"; treatment cures a fraction of cases rather than scaling a hazard. | The contrast between models is useful. In A1, treatment lowers a hazard; in A2, treatment cures a fraction. These two assumptions give different answers to "who benefits", so both should exist as declared scenarios. |
| A3 | van Ravesteyn NT, van den Broek JJ, Li X, et al. Modeling ductal carcinoma in situ (DCIS): an overview of CISNET model approaches. *Med Decis Making* 2018. [doi:10.1177/0272989X17729358](https://doi.org/10.1177/0272989X17729358) · [PMC5862063](https://pmc.ncbi.nlm.nih.gov/articles/PMC5862063/) | How five of the six CISNET models represent DCIS natural history, and which data inform each choice. | Shows how independent groups encode uncertain progression from one disease state to the next as declared, competing assumptions. |
| A4 | CISNET breast cancer model registry. [cisnet.cancer.gov](https://www.cisnet.cancer.gov/resources/model-registry/breast-models) | Model profiles for all six CISNET breast models (four microsimulations, one analytic, one hybrid), their inputs and their SEER calibration targets. | Source list of calibration targets and of how each established model parameterizes subtypes and treatment. |
| A5 | Weedon-Fekjær H, Lindqvist BH, Vatten LJ, Aalen OO, Tretli S. Breast cancer tumor growth estimated through mammography screening data. *Breast Cancer Res* 2008. [doi:10.1186/bcr2092](https://doi.org/10.1186/bcr2092) · [PMC2481488](https://pmc.ncbi.nlm.nih.gov/articles/PMC2481488/) | 395,188 women screened in Norway. Mean time from 10 to 20 mm was 1.7 years, but 5% of tumors took under 1.2 months and 5% over 6.3 years. Growth is faster in younger women; screen sensitivity rises from 26% at 5 mm to 91% at 10 mm. | Real between-patient variation in tumor growth: a growth-rate trait drawn per agent, varying with age. This is a measured heterogeneity, unlike our invented sensitivity split. |
| A6 | Zahl PH, Maehlen J, Welch HG. The natural history of invasive breast cancers detected by screening mammography. *Arch Intern Med* 2008. [doi:10.1001/archinte.168.21.2311](https://doi.org/10.1001/archinte.168.21.2311) | Screened women had a 22% higher 6-year cumulative incidence than controls even after the controls' prevalence screen (1,909 vs 1,564 per 100,000). The authors raise the possibility that some screen-detected cancers regress; critics offered other explanations. | The only population-level evidence for "some heal themselves" in invasive breast cancer, and it is disputed. Treat regression as a sensitivity scenario, not a default. |
| A7 | Rueda OM, Sammut SJ, Seoane JA, et al. Dynamics of breast-cancer relapse reveal late-recurring ER-positive genomic subgroups. *Nature* 2019. [doi:10.1038/s41586-019-1007-8](https://doi.org/10.1038/s41586-019-1007-8) · [PMC6647838](https://pmc.ncbi.nlm.nih.gov/articles/PMC6647838/) | A multistate model on 3,240 patients: locoregional recurrence, distant recurrence, breast-cancer death and other death as competing states, with individual risk predictions. About 26% of ER+/HER2− tumors fall in four late-recurring subgroups. | The disease-state skeleton for the agents, with transition structure taken from real data. METABRIC (B3) is the public part of this cohort. |
| A8 | Pan H, Gray R, Braybrooke J, et al. (EBCTCG). 20-year risks of breast-cancer recurrence after stopping endocrine therapy at 5 years. *N Engl J Med* 2017. [doi:10.1056/NEJMoa1701830](https://doi.org/10.1056/NEJMoa1701830) · [PMC5734609](https://pmc.ncbi.nlm.nih.gov/articles/PMC5734609/) | 88 trials, 62,923 women. Recurrence continued at a steady rate from year 5 to 20. Distant recurrence over years 5–20 ranged from 13% (T1N0) to 41% (T2N4–9); for T1N0 it was 10%, 13% and 17% by grade. | Calibration and validation targets for long-horizon recurrence. A warning that a 24-month horizon misses most ER+ events. |

### B. Prognosis from registries (who does well without the treatment change)

| # | Reference | What it gives | Use |
| --- | --- | --- | --- |
| B1 | Wishart GC, Azzato EM, Greenberg DC, et al. PREDICT: a new UK prognostic model that predicts survival following surgery for invasive breast cancer. *Breast Cancer Res* 2010. [doi:10.1186/bcr2464](https://doi.org/10.1186/bcr2464) · [PMC2880419](https://pmc.ncbi.nlm.nih.gov/articles/PMC2880419/) | Cox models for ER+ and ER− breast cancer mortality from 5,694 registry patients, externally validated on 5,468. | Baseline risk by age, size, nodes, grade and ER status: how many patients do well with surgery alone. |
| B2 | Candido dos Reis FJ, Wishart GC, Dicks EM, et al. An updated PREDICT breast cancer prognostication and treatment benefit prediction model with independent validation. *Breast Cancer Res* 2017. [doi:10.1186/s13058-017-0852-3](https://doi.org/10.1186/s13058-017-0852-3) · [PMC5440946](https://pmc.ncbi.nlm.nih.gov/articles/PMC5440946/) | Refit with age and smooth size/node effects; risk rises sharply below age 35 in ER+ disease. PREDICT combines this baseline with trial-based treatment effects. | The right decomposition for our agents: baseline risk from registries, multiplied by treatment effects from trials. |
| B3 | Curtis C, Shah SP, Chin SF, et al. The genomic and transcriptomic architecture of 2,000 breast tumours reveals novel subgroups. *Nature* 2012. [doi:10.1038/nature10983](https://doi.org/10.1038/nature10983) · data: [METABRIC on cBioPortal](https://datacatalog.mskcc.org/dataset/11457) | METABRIC: about 2,500 patients with clinical data and long survival follow-up, publicly downloadable (cohort sizes differ by download and filter). | The one real patient-level cohort we can use now without an access agreement: fit and check the baseline multistate model, and test the pipeline on real records. |

### C. Treatment response and randomized treatment effects

| # | Reference | What it gives | Use |
| --- | --- | --- | --- |
| C1 | Cortazar P, Zhang L, Untch M, et al. Pathological complete response and long-term clinical benefit in breast cancer: the CTNeoBC pooled analysis. *Lancet* 2014. [doi:10.1016/S0140-6736(13)62422-8](https://doi.org/10.1016/S0140-6736(13)62422-8) | 11,955 patients from 12 neoadjuvant trials. pCR was strongly prognostic in triple-negative disease (EFS HR 0.24) and HER2+/HR−, but the trial-level link between more pCR and better EFS was weak (R² 0.03). | Residual disease is a real, strong prognostic signal at decision 2. But raising pCR rates need not improve survival, so a simulator must not make pCR a perfect surrogate. |
| C2 | I-SPY2 Trial Consortium; Yee D, DeMichele AM, Yau C, et al. Association of event-free and distant recurrence-free survival with individual-level pathologic complete response… I-SPY2. *JAMA Oncol* 2020. [doi:10.1001/jamaoncol.2020.2535](https://doi.org/10.1001/jamaoncol.2020.2535) | 950 patients, 34.7% pCR; 3-year EFS 95% with pCR; HR for EFS 0.19, similar across subtypes. | Calibration target linking response at surgery to later events. I-SPY2 is also an adaptive multi-arm design worth knowing. |
| C3 | Masuda N, Lee SJ, Ohtani S, et al. Adjuvant capecitabine for breast cancer after preoperative chemotherapy (CREATE-X). *N Engl J Med* 2017. [doi:10.1056/NEJMoa1612645](https://doi.org/10.1056/NEJMoa1612645) | 910 HER2− patients with residual disease. 5-year DFS 74.1% vs 67.6% (HR 0.70); in triple-negative disease HR 0.58. Hand-foot syndrome in 73.4%. | A real version of our decision 2 (escalate after residual disease), giving both the benefit and the toxicity. |
| C4 | von Minckwitz G, Huang CS, Mano MS, et al. Trastuzumab emtansine for residual invasive HER2-positive breast cancer (KATHERINE). *N Engl J Med* 2019. [doi:10.1056/NEJMoa1814017](https://doi.org/10.1056/NEJMoa1814017) | 1,486 patients; 3-year invasive DFS 88.3% vs 77.0% (HR 0.50). | The same decision for HER2+ disease. It matches the checklist's current default setting (D2, HR−/HER2+). |
| C5 | Early Breast Cancer Trialists' Collaborative Group. Aromatase inhibitors versus tamoxifen in early breast cancer: patient-level meta-analysis of the randomised trials. *Lancet* 2015. [doi:10.1016/S0140-6736(15)61074-1](https://doi.org/10.1016/S0140-6736(15)61074-1) | 31,920 women. Recurrence RR 0.64 in years 0–1 and 0.80 in years 2–4 for AIs vs tamoxifen, little thereafter; 10-year breast cancer mortality 12.1% vs 14.2%. | Time-varying treatment effects from individual patient data: an effect that holds while treatment differs and fades afterwards. This is the pattern to use for endocrine decisions. |
| C6 | Yau C, Osdoit M, van der Noordaa M, et al. Residual cancer burden after neoadjuvant chemotherapy and long-term survival outcomes in breast cancer: a multicentre pooled analysis of 5161 patients. *Lancet Oncol* 2022. [doi:10.1016/S1470-2045(21)00589-1](https://doi.org/10.1016/S1470-2045(21)00589-1) · [PMC9455620](https://pmc.ncbi.nlm.nih.gov/articles/PMC9455620/) | Patient-level data from 12 cohorts. The continuous RCB score was prognostic in every subtype; adjusted EFS HR per unit RCB from 1.52 (HR+/HER2−) to 2.09 (HR−/HER2+). | A graded response at surgery rather than yes/no pCR, with subtype-specific strength for settings K and C. |
| C7 | Conte P, Schneeweiss A, Loibl S, et al. Patient-reported outcomes from KATHERINE: a phase 3 study of adjuvant trastuzumab emtansine versus trastuzumab in patients with residual invasive disease after neoadjuvant therapy for HER2-positive breast cancer. *Cancer* 2020. [doi:10.1002/cncr.32873](https://doi.org/10.1002/cncr.32873) · [PMC7317721](https://pmc.ncbi.nlm.nih.gov/articles/PMC7317721/) | QLQ-C30 and QLQ-BR23 at cycles 5 and 11 and at 6 and 12 months. Mean changes stayed below clinically meaningful thresholds, but 39% vs 34% had a meaningful drop in physical functioning at some point. 73 patients switched from T-DM1 to trastuzumab after adverse events. | Function under escalation in K: small averages hiding a deteriorating minority; the de-escalation switch as practised. |
| C8 | Swain SM, Macharia H, Cortes J, et al. Event-free survival in patients with early HER2-positive breast cancer with a pathological complete response after HER2-targeted therapy: a pooled analysis. *Cancers* 2022. [doi:10.3390/cancers14205051](https://doi.org/10.3390/cancers14205051) · [PMC9599862](https://pmc.ncbi.nlm.nih.gov/articles/PMC9599862/) | Patient-level data from five trials, 1,763 patients. pCR 55.4% in HR-negative disease; EFS HR 0.35 for pCR vs residual disease; 4-year EFS after pCR 86–95% by regimen. | pCR share and post-pCR baseline in setting K. |
| C9 | Li Z, Zheng J, Ji Z, et al. Addition of capecitabine to adjuvant chemotherapy may be the most effective strategy for patients with early-stage triple-negative breast cancer: a network meta-analysis of 9 randomized controlled trials. *Front Endocrinol* 2022. [doi:10.3389/fendo.2022.939048](https://doi.org/10.3389/fendo.2022.939048) · [PMC9358934](https://pmc.ncbi.nlm.nih.gov/articles/PMC9358934/) | Triple-negative subgroup sizes and hazard ratios from nine capecitabine trials, including CREATE-X's 139 vs 147. | A range for the capecitabine effect in setting C, so CREATE-X is not the only anchor. A secondary source; quality of included trials mostly low to moderate. |
| C10 | Geyer CE, Untch M, Huang CS, et al. Survival with trastuzumab emtansine in residual HER2-positive breast cancer. *N Engl J Med* 2025. [doi:10.1056/NEJMoa2406070](https://doi.org/10.1056/NEJMoa2406070) | KATHERINE final invasive-DFS analysis at 8.4 years: HR 0.54 (0.44–0.66); OS HR 0.66 (0.51–0.87); grade 3+ adverse events 26.1% vs 15.7%. | The long-term K escalation effect. |
| C11 | Mayer IA, Zhao F, Arteaga CL, et al. Randomized phase III postoperative trial of platinum-based chemotherapy versus capecitabine in patients with residual triple-negative breast cancer following neoadjuvant chemotherapy: ECOG-ACRIN EA1131. *J Clin Oncol* 2021. [doi:10.1200/JCO.21.00976](https://doi.org/10.1200/JCO.21.00976) · [PMC8577688](https://pmc.ncbi.nlm.nih.gov/articles/PMC8577688/) | Residual disease ≥1 cm; capecitabine six cycles. 3-year invasive DFS 49% with capecitabine against a design assumption of 67% at 4 years. | Setting C transportability: residual burden selects very different baselines. |
| C12 | Denkert C, Lambertini C, Fasching PA, et al. Biomarker data from the phase III KATHERINE study of adjuvant T-DM1 versus trastuzumab for residual invasive disease after neoadjuvant therapy for HER2-positive breast cancer. *Clin Cancer Res* 2023. [doi:10.1158/1078-0432.CCR-22-1989](https://doi.org/10.1158/1078-0432.CCR-22-1989) · [PMC10102844](https://pmc.ncbi.nlm.nih.gov/articles/PMC10102844/) | Baseline biomarker table: 27.7% of KATHERINE patients were HR-negative. T-DM1 benefit seen across HER2, PD-L1 and immune expression levels. | The HR− share of KATHERINE, and no biomarker that would make escalation benefit predictable. |

### D. Toxicity, dose and function (who is harmed, who recovers)

| # | Reference | What it gives | Use |
| --- | --- | --- | --- |
| D1 | Hurria A, Togawa K, Mohile SG, et al. Predicting chemotherapy toxicity in older adults with cancer: a prospective multicenter study. *J Clin Oncol* 2011. [doi:10.1200/JCO.2011.34.7625](https://doi.org/10.1200/JCO.2011.34.7625) · [PMC3624700](https://pmc.ncbi.nlm.nih.gov/articles/PMC3624700/) | 500 patients aged 65+; grade 3–5 toxicity in 53%. A geriatric-assessment score separates low (30%), intermediate (52%) and high (83%) risk. | Persona-to-toxicity link from real data: function, falls, social activity and lab values predict harm. |
| D2 | Magnuson A, Sedrak MS, Gross CP, et al. Development and validation of a risk tool for predicting severe toxicity in older adults receiving chemotherapy for early-stage breast cancer (CARG-BC). *J Clin Oncol* 2021. [doi:10.1200/JCO.20.02063](https://doi.org/10.1200/JCO.20.02063) · [PMC8189621](https://pmc.ncbi.nlm.nih.gov/articles/PMC8189621/) | 473 breast patients; 46% grade 3–5. Eight predictors, among them falls, limited walking and lack of social support; low, intermediate and high risk groups had 19%, 54% and 87% toxicity. | The closest real counterpart to our susceptibility trait. Persona attributes (fitness, support) map onto measured predictors. Validated only in women aged 65 and over. |
| D3 | Lyman GH, Dale DC, Crawford J. Incidence and predictors of low dose-intensity in adjuvant breast cancer chemotherapy: a nationwide study of community practices. *J Clin Oncol* 2003. [doi:10.1200/JCO.2003.05.002](https://doi.org/10.1200/JCO.2003.05.002) | Dose reductions of 15% or more in 36.5% and delays of 7+ days in 24.9%; 55.5% received under 85% relative dose intensity. Risk is higher with older age and higher body surface area. | Assigned dose is not delivered dose. The agent needs an exposure layer between the decision and the biology. |
| D4 | Di Meglio A, Havas J, Gbenou AS, et al. Dynamics of long-term patient-reported quality of life and health behaviors after adjuvant breast cancer chemotherapy. *J Clin Oncol* 2022. [doi:10.1200/JCO.21.00277](https://doi.org/10.1200/JCO.21.00277) · [PMC9509127](https://pmc.ncbi.nlm.nih.gov/articles/PMC9509127/) | CANTO, 4,131 patients: quality-of-life trajectories excellent 51.7%, very good 31.7%, deteriorating 10.0% and poor 6.6%. The deteriorating group fell from 78 to 58 at year 1 and stayed near 61 at year 4. Obesity, smoking, younger age, comorbidity, lower income and endocrine therapy were linked to worse groups. | Real "some recover, some get worse" for function: latent trajectory classes with known shares and predictors. |
| D5 | Vaz-Luis I, Cottu P, Mesleard C, et al. UNICANCER: French prospective cohort study of treatment-related chronic toxicity in women with localised breast cancer (CANTO). *ESMO Open* 2019. [doi:10.1136/esmoopen-2019-000562](https://doi.org/10.1136/esmoopen-2019-000562) | Design of CANTO: 12,012 patients enrolled by October 2018, with repeated clinical, biological and patient-reported data. | The best-matched real cohort for persona, toxicity and function over time. Access needs an application. |

### E. Behavior: who takes the drug, and lifestyle

| # | Reference | What it gives | Use |
| --- | --- | --- | --- |
| E1 | Hershman DL, Kushi LH, Shao T, et al. Early discontinuation and nonadherence to adjuvant hormonal therapy in a cohort of 8,769 early-stage breast cancer patients. *J Clin Oncol* 2010. [doi:10.1200/JCO.2009.25.9655](https://doi.org/10.1200/JCO.2009.25.9655) · [PMC2953970](https://pmc.ncbi.nlm.nih.gov/articles/PMC2953970/) | By 4.5 years 32% had discontinued, and 72% of those continuing were fully adherent; only 49% took therapy for the full duration on schedule. Women under 40 had the highest discontinuation risk (HR 1.51). | "Some use the drug, some don't", measured from pharmacy refills: an adherence trait drawn per agent, with age and other persona effects. |
| E2 | Hershman DL, Shao T, Kushi LH, et al. Early discontinuation and non-adherence to adjuvant hormonal therapy are associated with increased mortality in women with breast cancer. *Breast Cancer Res Treat* 2011. [doi:10.1007/s10549-010-1132-4](https://doi.org/10.1007/s10549-010-1132-4) · [PMC3462663](https://pmc.ncbi.nlm.nih.gov/articles/PMC3462663/) | 10-year survival 80.7% with continuation vs 73.6% after discontinuation; 81.7% vs 77.8% among adherent vs non-adherent continuers. | A target for the received-dose effect. It is observational: part of the gap is who chooses to stop. |
| E3 | Hershman DL, Kushi LH, Hillyer GC, et al. Psychosocial factors related to non-persistence with adjuvant endocrine therapy… (BQUAL). *Breast Cancer Res Treat* 2016. [doi:10.1007/s10549-016-3788-x](https://doi.org/10.1007/s10549-016-3788-x) | Prospective look at psychosocial predictors of stopping endocrine therapy. | Candidate predictors for the adherence trait (support, beliefs, side-effect experience). |
| E4 | Spei ME, Samoli E, Bravi F, et al. Physical activity in breast cancer survivors: a systematic review and meta-analysis on overall and breast cancer survival. *Breast* 2019. [doi:10.1016/j.breast.2019.02.001](https://doi.org/10.1016/j.breast.2019.02.001) | 10 cohort studies, 23,041 survivors. Highest vs lowest activity: all-cause mortality HR 0.58, breast cancer death 0.60, recurrence 0.79 (not significant). | Bounds for a lifestyle effect, observational and open to reverse causation. Use as a declared scenario, never as causal truth. |
| E5 | Lahart IM, Metsios GS, Nevill AM, Carmichael AR. Physical activity, risk of death and recurrence in breast cancer survivors: a systematic review and meta-analysis of epidemiological studies. *Acta Oncol* 2015. [doi:10.3109/0284186X.2014.998275](https://doi.org/10.3109/0284186X.2014.998275) | Pooled inverse associations of post-diagnosis activity with death and breast cancer events. | A second estimate for the same scenario range. |

### F. Patient-specific models and virtual-population calibration

| # | Reference | What it gives | Use |
| --- | --- | --- | --- |
| F1 | Wu C, Lima EABF, Stowers CE, et al. MRI-based digital twins to improve treatment response of breast cancer by optimizing neoadjuvant chemotherapy regimens. *npj Digit Med* 2025. [doi:10.1038/s41746-025-01579-1](https://doi.org/10.1038/s41746-025-01579-1) · [PMC11976917](https://pmc.ncbi.nlm.nih.gov/articles/PMC11976917/) | 105 triple-negative patients (ARTEMIS). A biology-based model calibrated to each patient's MRI predicted pCR (AUC 0.82); each twin's best of 128 A/C-T schedules projected a 21–25% higher pCR rate. | The opposite end from population models: per-patient calibration from imaging. Out of scope now, but it shows what a mechanistic tumor-response trait could later be grounded in. |
| F2 | Cheng YC, Stein S, Nardone A, et al. Mathematical modeling identifies optimum palbociclib-fulvestrant dose administration schedules for the treatment of patients with ER+ breast cancer. *Cancer Res Commun* 2023. [doi:10.1158/2767-9764.CRC-23-0257](https://doi.org/10.1158/2767-9764.CRC-23-0257) · [PMC10652811](https://pmc.ncbi.nlm.nih.gov/articles/PMC10652811/) | A cell-cycle pharmacodynamic model fitted by Bayesian inference, with a virtual cohort to compare schedules. | An example of drug-schedule decisions evaluated on virtual patients in ER+ breast cancer. |
| F3 | Allen RJ, Rieger TR, Musante CJ. Efficient generation and selection of virtual populations in quantitative systems pharmacology models. *CPT Pharmacometrics Syst Pharmacol* 2016. [doi:10.1002/psp4.12063](https://doi.org/10.1002/psp4.12063) | Generate plausible virtual patients, then select or weight a subset so the population matches observed clinical statistics. | The calibration method for our agents: many candidate parameter sets, selected to match targets. |
| F4 | Braniff N, Joshi T, Cassidy T, et al. An integrated QSP virtual population approach for calibration with oncology efficacy endpoints. *CPT Pharmacometrics Syst Pharmacol* 2025. [doi:10.1002/psp4.13270](https://doi.org/10.1002/psp4.13270) · [PMC11812934](https://pmc.ncbi.nlm.nih.gov/articles/PMC11812934/) | Extends F3 to match tumor dynamics and progression-free survival jointly, with censoring. | The extension we need for time-to-event targets such as DFS curves. |
| F5 | Guyot P, Ades AE, Ouwens MJ, Welton NJ. Enhanced secondary analysis of survival data: reconstructing the data from published Kaplan-Meier survival curves. *BMC Med Res Methodol* 2012. [doi:10.1186/1471-2288-12-9](https://doi.org/10.1186/1471-2288-12-9) · [PMC3313891](https://pmc.ncbi.nlm.nih.gov/articles/PMC3313891/) | An algorithm that recovers approximate patient-level event times from digitised Kaplan–Meier curves. Survival probabilities and medians are reproduced accurately; hazard ratios only when numbers at risk or event totals are reported. | Approximate patient-level recurrence times for each trial arm, without an access agreement (3.9). |

### G. Dynamic treatment regimes, trial designs and patient-level RL in oncology

| # | Reference | What it gives | Use |
| --- | --- | --- | --- |
| G1 | Zhao Y, Kosorok MR, Zeng D. Reinforcement learning design for cancer clinical trials. *Stat Med* 2009. [doi:10.1002/sim.3720](https://doi.org/10.1002/sim.3720) · [PMC2767418](https://pmc.ncbi.nlm.nih.gov/articles/PMC2767418/) | Q-learning on simulated randomized trajectories (tumor size and wellness, six decisions, N 1,000). | Already our closest design precedent (also in the earlier review). |
| G2 | Zhang Y, Laber EB, Tsiatis A, Davidian M. Using decision lists to construct interpretable and parsimonious treatment regimes. *Biometrics* 2015. [doi:10.1111/biom.12354](https://doi.org/10.1111/biom.12354) · [arXiv:1504.07715](https://arxiv.org/abs/1504.07715) | Short if-then regimes estimated robustly. The applied example uses NSABP breast cancer trial data, where the decision list nearly matched Q-learning. | An interpretable learner to add to the library, with an existing breast-trial benchmark. |
| G3 | Li X, Freeman NLB, Wang L. Q-learning based methods for dynamic treatment regimes (book chapter). [par.nsf.gov](https://par.nsf.gov/servlets/purl/10621118) | A tutorial on Q-learning for DTRs, with a breast cancer regime figure: surgery, chemotherapy and radiation with de-escalation for toxicity, then endocrine therapy or more treatment depending on residual disease. | A clean description of exactly the pathway we model, for the paper's background. |
| G4 | Thall PF. SMART design, conduct, and analysis in oncology (chapter preprint, 2014). [PDF](https://odin.mdacc.tmc.edu/~pfthall/main/Thall_SMART_oncology_chapter_preprint.pdf) | Practical lessons from two MD Anderson SMARTs (prostate, kidney). Physicians' "repeat a winner, switch away from a loser" rule; the gap between choosing a treatment and the patient actually receiving it (non-compliance, drop-out). | Design guidance: separate the decision from the delivered treatment, and compare whole regimes, not stage-wise arms. |
| G5 | Lorenzoni G, Petracci E, Scarpi E, Baldi I, Gregori D, Nanni O. Use of sequential multiple assignment randomized trials (SMARTs) in oncology: systematic review of published studies. *Br J Cancer* 2023. [doi:10.1038/s41416-022-02110-z](https://doi.org/10.1038/s41416-022-02110-z) · [PMC9792155](https://pmc.ncbi.nlm.nih.gov/articles/PMC9792155/) | 33 SMART records in solid tumors; most analyses treated stages separately rather than as embedded regimes. | Real randomized multi-stage oncology data is scarce, so learning from observational data with confounding is the realistic case. |
| G6 | Wang L, Rotnitzky A, Lin X, Millikan RE, Thall PF. Evaluation of viable dynamic treatment regimes in a sequentially randomized trial of advanced prostate cancer. *J Am Stat Assoc* 2012. [doi:10.1080/01621459.2011.641416](https://doi.org/10.1080/01621459.2011.641416) · [PMC3433243](https://pmc.ncbi.nlm.nih.gov/articles/PMC3433243/) | Re-analysis of a SMART where 47 of 150 patients did not complete therapy per the algorithm. | How deviation from the assigned regime changes the estimand. Our adherence layer will create the same issue. |
| G7 | Handorf EA, Beck JR, Geynisman DM. Modeling therapy sequence for advanced cancer: a microsimulation approach leveraging electronic health record data. [arXiv:2412.13234](https://arxiv.org/abs/2412.13234) (2024) | Microsimulation of treatment sequences from EHR data. One version uses multistate-model transition probabilities, the other resamples observed patient trajectories. Synthetic EHR-like data with covariate-dependent transitions test both. | The closest method to "build agents from real EHR trajectories", with a validation design we can copy. |
| G8 | Murphy B, Nasir-Moin M, von Oiste G, et al. Patient level simulation and reinforcement learning to discover novel strategies for treating ovarian cancer. [arXiv:2110.11872](https://arxiv.org/abs/2110.11872) (2021) | A patient-level environment for multi-line chemotherapy built from real-world outcomes data, with model-free RL on simulated patients. | A precedent for a real-data-derived environment in a cancer with multiple treatment lines. |

### H. Anchors for the month-0 and month-18 decisions (Phase A searches, 2026-11-14)

Found by a search agent through Europe PMC, with every quote checked automatically against the saved abstracts and texts; ten of the values below were re-checked at source by hand. Each month-0 trial randomized a whole regime that continues after surgery, and none gave KATHERINE- or CREATE-X-style escalation for residual disease, so its EFS mixes the month-0 contrast with later treatment. pCR is the cleanest month-0 outcome.

| # | Reference | What it gives | Use |
| --- | --- | --- | --- |
| H1 | Shao Z et al. PEONY. *JAMA Oncol* 2020. [doi:10.1001/jamaoncol.2019.3692](https://doi.org/10.1001/jamaoncol.2019.3692); Huang L et al. Final analysis of PEONY. *Nat Commun* 2024. [doi:10.1038/s41467-024-45591-7](https://doi.org/10.1038/s41467-024-45591-7) · [PMC10925021](https://pmc.ncbi.nlm.nih.gov/articles/PMC10925021/) | Neoadjuvant pertuzumab added to trastuzumab and docetaxel: total pCR 39.3% vs 21.8%; 5-year EFS 84.8% vs 73.7%, HR 0.53 (0.32–0.89); grade ≥3 AEs 70.6% vs 68.2%, diarrhoea 40.8% vs 17.3% (2024 Table 2). | Setting K month-0 anchor (dual HER2 blockade). Asian population; no T-DM1 for residual disease. |
| H2 | Gianni L et al. NeoSphere. *Lancet Oncol* 2012. [doi:10.1016/S1470-2045(11)70336-9](https://doi.org/10.1016/S1470-2045(11)70336-9) | Breast pCR 45.8% vs 29.0% with pertuzumab added; 5-year PFS HR 0.69 (0.34–1.40), descriptive. | Second K month-0 anchor; phase 2. |
| H3 | Wang C et al. Dual HER2 blockade in neoadjuvant treatment of HER2+ breast cancer: a meta-analysis. *Technol Cancer Res Treat* 2020. [doi:10.1177/1533033820960721](https://doi.org/10.1177/1533033820960721) · [PMC7534077](https://pmc.ncbi.nlm.nih.gov/articles/PMC7534077/) | HR-negative pCR: NeoSphere 36/57 vs 21/57, PEONY 47/102 vs 10/54; pooled RR 1.53 (1.34–1.76). | The only HR-negative month-0 split found. A secondary source with a known transcription error; not verified against the primary papers. |
| H4 | Loibl S et al. GeparSixto final results. *Ann Oncol* 2018. [doi:10.1093/annonc/mdy460](https://doi.org/10.1093/annonc/mdy460) | Carboplatin added in TNBC: pCR 53.2% vs 36.9% (2014 paper); DFS HR 0.56 (0.34–0.93). | Setting C month-0 anchor (platinum). Backbone included bevacizumab. |
| H5 | Shepherd JH et al. CALGB 40603 long-term outcomes. *J Clin Oncol* 2022. [doi:10.1200/JCO.21.01506](https://doi.org/10.1200/JCO.21.01506) · [PMC9015203](https://pmc.ncbi.nlm.nih.gov/articles/PMC9015203/) | Carboplatin raised pCR (54% vs 41%) but EFS HR 0.94 (0.67–1.32). pCR vs not: 5-year EFS 85.5% vs 56.6%, HR 0.29 (0.19–0.42). | Shows that a pCR gain need not reach EFS; calibrates the pCR–EFS link in C. |
| H6 | Geyer CE et al. BrighTNess 4-year follow-up. *Ann Oncol* 2022. [doi:10.1016/j.annonc.2022.01.009](https://doi.org/10.1016/j.annonc.2022.01.009) | Carboplatin vs paclitaxel alone: pCR 58% vs 31% (2018); post hoc EFS HR 0.57 (0.36–0.91). | Third platinum trial. |
| H7 | Felsheim BM et al. Impact of neoadjuvant carboplatin in early-stage TNBC: pooled analysis of BrighTNess, CALGB 40603 and GeparSixto. *JCO Oncol Adv* 2026. [doi:10.1200/OA-26-00101](https://doi.org/10.1200/OA-26-00101) | 1,084 patients: pCR OR 1.89 (1.41–2.55); EFS HR 0.71 (0.54–0.93); no OS difference. | The summary platinum anchor for setting C. |
| H8 | Schmid P et al. Event-free survival with pembrolizumab in early TNBC (KEYNOTE-522). *N Engl J Med* 2022. [doi:10.1056/NEJMoa2112651](https://doi.org/10.1056/NEJMoa2112651) | EFS at 36 months 84.5% vs 76.8%, HR 0.63 (0.48–0.82); both arms received carboplatin. | Immunotherapy on top of platinum: a different month-0 contrast from H4–H7. |
| H9 | Dent R et al. KEYNOTE-522 quality-of-life results. *J Natl Cancer Inst* 2024. [doi:10.1093/jnci/djae129](https://doi.org/10.1093/jnci/djae129) · [PMC11461162](https://pmc.ncbi.nlm.nih.gov/articles/PMC11461162/) | QLQ-C30 physical functioning, difference in change to week 21: −2.85 (−5.11 to −0.60); baseline about 92. | The function cost of month-0 intensification, on the B24 scale. |
| H10 | Lahart IM et al. Physical activity for women with breast cancer after adjuvant therapy. *Cochrane Database Syst Rev* 2018. [doi:10.1002/14651858.CD011292.pub2](https://doi.org/10.1002/14651858.CD011292.pub2) | 63 RCTs: perceived physical function SMD 0.33 (0.18–0.49); adherence about 77%; few minor adverse events; durability of the function gain not established. | The month-18 anchor. |
| H11 | Buffart LM et al. Effects and moderators of exercise on QoL and physical function: an IPD meta-analysis of 34 RCTs. *Cancer Treat Rev* 2017. [doi:10.1016/j.ctrv.2016.11.010](https://doi.org/10.1016/j.ctrv.2016.11.010) | Physical function β 0.18 (0.13–0.23); not moderated by demographic or clinical factors; larger when supervised. | Who benefits: not age or diagnosis. |
| H12 | Buffart LM et al. Targeting exercise interventions to patients with cancer in need: an IPD meta-analysis. *J Natl Cancer Inst* 2018. [doi:10.1093/jnci/djy161](https://doi.org/10.1093/jnci/djy161) | Larger physical-function effect with worse baseline physical function (P for interaction .003). | Who benefits: those whose function has fallen. The slope is not in the abstract. |
| H13 | Kampshoff CS et al. REACT trial. *BMC Med* 2015. [doi:10.1186/s12916-015-0513-2](https://doi.org/10.1186/s12916-015-0513-2) · [PMC4625937](https://pmc.ncbi.nlm.nih.gov/articles/PMC4625937/) | QLQ-C30 physical functioning +3.1 (0.7–5.5) and +4.1 (1.6–6.6) points vs wait list; 37% of eligible patients took part; six withdrew because two sessions a week were too much. | Effect in B24's points; uptake and burden, the declared cost the plan requires. |
| H14 | Sweegers MG et al. Which exercise prescriptions improve QoL and physical function? *Br J Sports Med* 2018. [doi:10.1136/bjsports-2017-097891](https://doi.org/10.1136/bjsports-2017-097891) | Supervised g 0.27 (0.20–0.33); unsupervised g 0.09 (−0.01 to 0.19). | Program type changes the effect size. |

Also relevant, and covered in the earlier review: EpiCare (offline RL fails at low N; off-policy evaluation is unreliable), Synthea ([Walonoski et al. 2018, doi:10.1093/jamia/ocx079](https://doi.org/10.1093/jamia/ocx079)), MatrAIx personas, and Oberst–Sontag counterfactual coupling.

## 2. What the evidence says about chance, in plain terms

The request names four kinds of patient: those who improve on their own, those who get worse, those who take the drug and those who don't. The evidence supports each, but in different ways.

1. **Improving on their own.** True spontaneous regression of invasive breast cancer is rare and disputed (A6). What is common is *not needing the treatment change*: many patients never recur after standard care (B1, B2, A8). Function also holds up for most: 83% of CANTO patients fall in the excellent or very good quality-of-life groups (D4). In the agent this becomes a baseline cure or low-risk fraction plus spontaneous functional recovery, not tumor regression. Regression stays a sensitivity scenario.
2. **Getting worse.** Disease worsens through recurrence with a time-varying hazard that, for ER+ disease, never falls to zero (A7, A8). Function worsens through toxicity, which is predictable from age, falls, walking and support (D1, D2), and for about 10% persistently (D4).
3. **Taking the drug or not.** About half of patients take endocrine therapy fully and on schedule (E1). In chemotherapy, more than half receive under 85% of the planned dose intensity (D3). The decision a policy makes is therefore not the exposure the biology sees.
4. **Chance itself.** Two patients with identical records can have different outcomes. That is real randomness, and the simulator must keep it (event draws per patient and interval), separate from heterogeneity (traits fixed per patient) and from our ignorance about parameters (uncertainty across plausible worlds).

There is one consequence that matters most for the project. **Real data pin down averages and marginal distributions, not who is helped.** Trials give average effects and a few subgroup effects. Registries give baseline risk. Cohorts give toxicity and adherence rates. None of them reveals which individual patients a treatment helps and which it harms, because each patient is observed under one treatment only. Many different "who benefits" structures fit the same data equally well. Our headroom failures came from exactly this joint structure. The simulator should therefore provide a *family* of worlds, all calibrated to the same real targets but differing in who benefits, and judge learners across that family.

## 3. Detailed plan

### 3.1 Agent anatomy

Each agent is drawn once and keeps its draws across every policy (common random numbers, as now).

| Layer | Contents | Source of its parameters |
| --- | --- | --- |
| Persona | Age, menopausal status, comorbidity, BMI class, smoking, physical activity, function and falls history, social support, income band | Registry and cohort marginals (SEER-type age/stage tables, CANTO, METABRIC), joined through the declared dependency graph |
| Tumor at diagnosis | Subtype (ER, HER2), stage (size, nodes), grade | Registry distributions (METABRIC, PREDICT cohorts) |
| Hidden traits | Tumor growth/sensitivity, toxicity susceptibility, recovery speed, adherence propensity | Growth variation (A5); susceptibility tied to CARG-BC predictors (D2); recovery classes (D4); adherence by age and support (E1, E3). Sensitivity stays persona-independent unless a reviewer approves a link |
| Disease state | No evidence of disease, residual disease, locoregional recurrence, distant recurrence, breast-cancer death, other death | Multistate structure from A7; baseline hazards from B1/B2 and METABRIC; long-horizon checks from A8 |
| Function and toxicity | Function score, grade 3+ toxicity episodes | D1, D2, D4 |
| Exposure | Delivered dose and persistence, given the decision | D3, E1 |
| Observation | What the record shows: imaging response, residual disease at surgery, toxicity grade, patient-reported function, refills | Measurement error as declared scenarios (as W2) |

Time runs in monthly steps, so time-to-event data can be matched, and decisions sit at fixed visits. Two-decision and four-decision variants share the same agent, so the professor's choice (two vs four decisions, R24 vs B24) changes only the decision schedule.

### 3.2 How treatment acts

- Hazard = baseline hazard (registry) × treatment effect (randomized trials) × delivered-exposure factor. This is the PREDICT decomposition (B2) with an exposure layer (D3, E1) added.
- Effects can be time-varying where the evidence says so (C5).
- Escalation after surgery is anchored to KATHERINE (C4) in setting K and to CREATE-X (C3) in setting C (Sections 3.8 and 4).
- Two declared alternatives for how benefit arises: hazard reduction (A1) and cure fraction (A2). Their difference is itself a heterogeneity scenario.

### 3.3 Calibration

- **Targets** (each with its source and uncertainty): stage and subtype mix; overall and disease-free survival curves by subgroup; pCR rate and pCR–EFS hazard ratio (C1, C2); trial hazard ratios (C3–C5); grade 3+ toxicity by risk group (D2); dose-intensity distribution (D3); adherence curves (E1); quality-of-life trajectory shares (D4).
- **Method:** generate many candidate parameter sets from priors around the published values, then select or weight those that reproduce the targets (F3, F4). Keep the whole accepted set, not one best fit.
- **In-silico trial replication:** simulate CREATE-X or KATHERINE inside the agent population, with its eligibility, randomization and endpoint, and check that the trial's hazard ratio comes back within its confidence interval. This is the strongest check that the treatment layer is right.
- **Held-out validation:** calibrate on some targets and check others never used, for example calibrate on PREDICT-type survival and check against METABRIC recurrence timing.

### 3.4 A family of worlds with the same averages

After calibration, build worlds that all match every target but differ in who benefits:
1. **Null heterogeneity:** everyone gets the same relative benefit; personalization gains only from baseline risk.
2. **Tumor-driven:** benefit concentrated in fast-growing or poorly responding tumors.
3. **Constitution-driven:** harm concentrated in susceptible or slow-recovering patients.
4. **Adherence-driven:** benefit depends on who actually takes the treatment.
5. **Mixed.**

Before any learner runs, each world's headroom is computed against targets fixed in advance (the lesson of H1/H4 and S1/S4). The professor's gate is then judged across the family: a combination of learners should beat every single learner in most plausible worlds, not in one tuned world.

### 3.5 Training data and learners

- Generate observed records under logging clinicians: randomized (a SMART-like design) and standard of care (confounded, as now). Real multi-stage randomized oncology data is rare (G5), so the confounded case is the realistic one.
- Learner library: the existing ridge Q-learner, decision lists (G2), and the TreatmentRx terminal library and Stack-11 once an adapter exists.
- Estimands are explicit: the effect of a *decision rule* given realistic adherence (intention-to-treat), with per-protocol effects reported separately (G4, G6).

### 3.6 Scale and exactness

Thousands of agents are easy to produce: the current sampler draws 1,000 patients in about a second. A realistic world with monthly steps and competing risks cannot be enumerated exactly. Therefore:
- Keep the exact engines (W, H, S worlds) as fixtures for checking code.
- Value policies in realistic worlds by Monte Carlo on large paired evaluation cohorts (for example 100,000 agents), with a precision budget set before running. This follows the score-audit lesson: the scoring error must be smaller than the differences being judged.

### 3.7 Phases

| Phase | Work | Done when |
| --- | --- | --- |
| A | Evidence matrix for settings K and C: every parameter with source, value, uncertainty and transportability note; full-text reads of the K and C subgroups and course lengths; a search for month-0 anchors and for randomized exercise or rehabilitation trials on function (month 18); Kaplan–Meier curves of both trials rebuilt into approximate records (F5); Tier 2 data applications started (3.9) | The matrix is reviewed; both settings confirmed by the professor and a breast oncologist |
| B | Agent generator v2 (layers in 3.1), with the setting supplied as a data table; no tuning yet | Unit checks; null world reproduces baseline survival exactly in both settings |
| C | Calibration and in-silico replication of KATHERINE and CREATE-X | All targets inside their intervals in both settings; both trial results replicated; held-out checks reported |
| D | World family and headroom check, per setting | Headroom per world computed against the expectations in 3.8 |
| E | Learners and the gate, per setting | Prespecified analysis; results reported whether or not the gate passes |
| F | First real-data contact: METABRIC now; CANTO or an institutional EHR cohort later | Pipeline runs on real records; differences from the simulator documented |

### 3.8 Two settings on one engine (proposed 2026-11-12)

The agent generator, the persona layer, the visit schedule, the endpoint, the learners and the reporting are built once. A setting is a data table: the population at diagnosis, the treatment menu, and the calibration targets with their sources. Nothing in the engine branches on the setting's name.

**The two settings.** Values marked "full text" must be read from the paper before use; none is set yet.

| | Setting K: HR−/HER2+ | Setting C: triple-negative |
| --- | --- | --- |
| Population at month 0 | Stage II–III, HR−/HER2+, planned neoadjuvant therapy | Stage II–III, triple-negative, planned neoadjuvant chemotherapy |
| Response at surgery | pCR rate and pCR–EFS link from the CTNeoBC HER2+/HR− subgroup (C1) | pCR rate from CTNeoBC; pCR–EFS HR 0.24 (C1) |
| Escalation anchor (month 6) | KATHERINE (C4), T-DM1 vs trastuzumab with residual disease: overall HR 0.50; HR− subgroup from full text | CREATE-X (C3), capecitabine vs none with residual disease: triple-negative subgroup HR 0.58 |
| Baseline for residual disease | KATHERINE trastuzumab arm | CREATE-X control arm |
| Escalation toxicity | T-DM1 adverse events and discontinuations, from full text | Hand-foot syndrome 73.4% overall (C3); dose reductions from full text |
| Patient-level data available | None public. METABRIC HER2+ patients were mostly treated before trastuzumab, so they cannot serve as a modern baseline | METABRIC triple-negative patients, as a held-out check on recurrence timing only |
| Expected role | Near-null control | Headroom world |

**Decision schedule (proposed 2026-11-12; needs the professor's approval).** Visits stay at 0, 6, 12 and 18 months, with benefit at 24. The real pathway does not offer an equally well-evidenced choice at every visit, so each decision is labelled by the evidence behind it.

Where each patient is in treatment, as read from the trial designs (course lengths and timing to be checked in the full texts):

| Month | Setting K | Setting C |
| --- | --- | --- |
| 0–6 | Neoadjuvant chemotherapy with trastuzumab, then surgery | Neoadjuvant chemotherapy, then surgery |
| 6 | Escalation: T-DM1 or trastuzumab, 14 three-weekly cycles (about 10 months) | Escalation: capecitabine or none, six to eight three-weekly cycles (about 4–6 months) |
| 12 | About halfway through T-DM1 | Capecitabine course finishing |
| 18 | All systemic therapy finished; HR− disease has no endocrine therapy | All systemic therapy finished |

| Visit | Decision | Evidence status |
| --- | --- | --- |
| 0 | Neoadjuvant intensity: standard or intensified | Anchored on pCR, partly on EFS (references H1–H9; matrix K-32 to K-35, C-18 to C-22). K: dual HER2 blockade (PEONY, NeoSphere; HR-negative pCR only from a secondary source). C: platinum (pooled pCR OR 1.89, EFS HR 0.71) or immunotherapy on platinum (EFS HR 0.63); the binary action must pick one contrast. Every EFS is a whole-regime effect, so the month-0 by month-6 interaction is not anchored |
| 6 | After surgery: escalate or not. Patients with pCR are not escalated | Anchored by randomized trials in both settings (above) |
| 12 | For escalated patients: continue, or de-escalate. K: continue T-DM1, or finish the remaining cycles on trastuzumab (the switch KATHERINE allowed after side effects, to be checked in full text). C: finish the last capecitabine cycles, or stop now | Toxicity side anchored (D1–D3). No trial measures what de-escalating costs in recurrence risk, so that cost is a declared scenario range (below). In C the choice is weaker: the trial gave six to eight cycles, and no trial compares the two |
| 18 | Offer a supervised exercise program, or not | Anchored (H10–H14; matrix S-06, S-10 to S-13): physical-function SMD 0.33 (0.18–0.49), about +3 to +4 QLQ-C30 points; larger with worse baseline function; not moderated by demographics; 37% uptake and a burden that made some withdraw supply the declared cost. Acts on function only. Still needs the professor's approval as a non-treatment decision, and no breast-only HER2+ or triple-negative trial starts at month 18 |

**Why month 12 matters for the gate.** Toxicity accumulates between months 6 and 12 and is observed by month 12, so the right choice depends on what happened since the last visit. That is a genuinely sequential decision, where a learner can beat a fixed rule. It also gives setting K its own source of headroom; K's expectation below is unchanged, and month 12 is recorded as the one place K could exceed it.

**The cost of de-escalating, as a world-family axis.** Three declared scenarios, each kept within the escalation effect calibrated at month 6:
- Benefit proportional to the cycles actually delivered.
- Most of the benefit already gained by month 12, so stopping costs little.
- Benefit lost entirely if the course stops early.

These cross the three heterogeneity structures, giving up to nine worlds per setting. Phase D fixes in advance which combinations are run.

**Month 18 rehabilitation, if adopted.** It changes the function component of B24, so it keeps the rule that lifestyle never reaches the tumor. Persona attributes (activity, fitness, support) may change uptake and benefit, which gives the persona a role after the history is observed; the S worlds showed it had almost none. If the program has no downside, "always offer" is optimal and the decision adds nothing, so it needs a declared cost: a burden for low-fitness patients or a capacity limit on places. Either is a modeling assumption, not evidence, and is labelled as one.

**Endpoint and horizon.** B24 is scored at month 24 as in the four-decision draft: function times disease status, on 0–1. Distant recurrence or death before month 24 scores 0, so there is no censoring, as the professor's design requires. Agents keep living to month 60 so that KATHERINE's 3-year and CREATE-X's 5-year endpoints can be replicated. Months 25–60 are used only for calibration, never for scoring a policy.

**Calibration in each setting.**
1. Fit the accepted parameter set by virtual-population selection (F3, F4) to that setting's targets: response rate at surgery, the pCR–EFS link, the control-arm event-free curve, the escalation hazard ratio, toxicity rates, and the shared toxicity and function targets (D2–D4).
2. **In-silico trial replication:** run the population under standard care to month 6, apply the trial's eligibility, randomize 1:1, follow to the trial's landmark, and compare. Acceptance: each arm's landmark event-free proportion within the published 95% interval, and the hazard ratio (from a small stdlib Cox fit) within its interval. Subgroup intervals (HR−, triple-negative) are used where those are the targets.
3. **Held-out check:** in C only, compare simulated recurrence timing with METABRIC triple-negative patients, which were not used to calibrate.

Neither setting moves to Phase D until both pass, so the two are compared at the same stage of validation.

**World family per setting.** Start with three of the five structures in 3.4: null heterogeneity, tumor-driven and constitution-driven, crossed with the de-escalation cost scenarios above where Phase D selects them. Adherence-driven and mixed worlds are added only if those pass.

**Expectations, fixed before any run.**

| | Setting K | Setting C |
| --- | --- | --- |
| Best same-information minus simple rule ("escalate if residual disease") | Below .010 | At least .020 (T1) |
| Other headroom targets | Not expected to be met | T2–T4 as in the four-decision draft |
| Learner-combination gate | The combination is not worse than the best single learner by more than a tolerance fixed in Phase D | The combination beats every single learner |

At most three tuning rounds per setting, each recorded. A shortfall is reported, and the world is not used for the gate.

**Known limits.**
- **Subgroup evidence is thinner than the headline results.** The HR− subgroup of KATHERINE and the triple-negative subgroup of CREATE-X are fractions of each trial, so their intervals are wide. The family of worlds will be wider in both settings.
- **Transportability.** CREATE-X enrolled patients in Japan and Korea. Phase A should add the other adjuvant capecitabine trials, or a meta-analysis, to the evidence matrix.
- **Trial-era pathways, not current care.** Both settings model the pathway the anchoring trials tested, not today's guideline, which now includes newer neoadjuvant and post-surgery options. That is acceptable for methods research and must be stated wherever results appear.
- **Cost.** Two calibrations, two trial replications, and up to nine worlds per setting, compared with one setting and three worlds. The engine work is shared; the evidence and calibration work doubles.
- **Three of the four decisions rest on declared assumptions.** Only month 6 has a randomized anchor in both settings. Month 0 awaits Phase A; month 12's efficacy cost and month 18's program cost are scenarios. Results must say which decisions drove any gain.

### 3.9 Data inventory (added 2026-11-13)

**Three kinds of data.**

| Kind | What it gives | Example | Enough for |
| --- | --- | --- | --- |
| Published summaries | Averages, rates, survival curves, hazard ratios | KATHERINE 3-year iDFS by arm; CREATE-X hand-foot syndrome rate | Calibrating each layer on its own |
| Patient-level records | How things go together within one patient | Whether older patients have both more residual disease and more toxicity | The links between layers, and validation |
| Nothing | Each patient's outcome under the treatment they did not get | Whether this patient would have relapsed without capecitabine | Never available; who benefits stays a declared scenario (3.4) |

The links between layers produce headroom, and only patient-level data can measure them. Without such data, the links are declared assumptions like the benefit structure.

**What each layer needs.**

| Layer | Minimum (published) | Better (patient-level) | Gap |
| --- | --- | --- | --- |
| Persona (age, comorbidity, fitness, support) | Registry age and stage tables; CANTO and CARG-BC cohort descriptions (D2, D5) | CANTO records | Fitness and social support are rarely recorded outside geriatric studies; CARG-BC covers ages 65+ only |
| Tumor at diagnosis, per setting | Registry distributions; trial baseline tables | METABRIC (B3) | Modest |
| Response at surgery | pCR rates and pCR–EFS links (C1, C2); residual cancer burden (RCB) by subtype (C6) | I-SPY2 records | A continuous RCB score predicts better than yes/no pCR, so the agent's response variable should be RCB-like |
| Recurrence after surgery | Control-arm curves of KATHERINE and CREATE-X (C3, C4) | Trial records; METABRIC triple-negative patients for timing | A modern HER2+ baseline exists only in trials |
| Escalation effect | Trial hazard ratios and subgroup results | Trial records | Wide subgroup intervals |
| Toxicity over time | Grade 3+ rates, discontinuations and dose reductions from trial full texts | Trial records with event dates | Papers give totals, not when toxicity occurs; the month-12 decision needs the timing |
| Function | CANTO quality-of-life classes (D4); KATHERINE patient-reported outcomes (to be located) | CANTO and trial patient-reported records | B24 needs one fixed function scale. Proposed: EORTC QLQ-C30 physical functioning, to be confirmed |
| Exposure | Dose intensity (D3); trial dose reductions | Trial records | Modest |
| De-escalation cost (month 12) | None | Trial records of patients who stopped early, which are confounded | Stays a declared scenario |
| Rehabilitation effect (month 18) | Randomized exercise trials, Phase A search | — | Unknown until searched |

**Rebuilding records from published curves.** The Guyot algorithm (F5) turns a published Kaplan–Meier curve and its numbers at risk into approximate patient-level event times. It is used on each arm of KATHERINE and CREATE-X to calibrate monthly event timing and to run the in-silico trial check (3.8). It recovers timing, not the links between layers.

**Access tiers.**

| Tier | Sources | Timing | Supports |
| --- | --- | --- | --- |
| 1: now, no agreement | Published papers and supplements; rebuilt Kaplan–Meier records; METABRIC (cBioPortal); SEER summary statistics | Immediate | Phases B and C |
| 2: application | Trial patient records through data-sharing platforms (for example Vivli or Project Data Sphere; whether KATHERINE or CREATE-X is available must be checked); CANTO; I-SPY2 | Usually months; needs an institution and a data use agreement | Measured links between layers; validation |
| 3: partnership | An institutional EHR cohort with neoadjuvant therapy, surgery, adjuvant cycles, toxicity and function over time | Needs a clinical partner and IRB approval | Phase F: no public cohort follows patients through the same decision points |

Proposed: build on Tier 1, and start Tier 2 applications in parallel because access takes months. CANTO comes first in Tier 2, since it is the only source with persona, toxicity and function measured in the same patients.

**Handling rules.**
- **Parameters, not people.** Patient-level data held under an agreement stays outside the repository. Only fitted parameters and summary targets enter it. Agents are drawn from those parameters, never by resampling real trajectories (as G7 does), which could leak individual records.
- **Provenance for every number:** source, table or figure, value, interval, and whether it came from an abstract, a full text or rebuilt records. This is the Phase A evidence matrix.
- **Every link labelled measured or assumed**, so results can say how much of any gain rests on assumptions.

**The three main gaps** are toxicity timing, the links between persona, toxicity and outcome, and the de-escalation cost. Rebuilt curves address recurrence timing, CANTO would address the links, and the de-escalation cost stays declared whatever is obtained.

### 3.10 Tier 1 snapshot, 2026-11-13: what the downloads show

Downloaded from public endpoints, about 1.2 MB in all, with hashes in `data/2026-11-13/manifest.json`:
- METABRIC clinical files (cBioPortal datahub).
- The posted ClinicalTrials.gov results of KATHERINE (NCT01772472).
- The posted results of EA1131 (NCT02445391), a US trial of capecitabine or platinum in residual basal-type triple-negative disease.

CREATE-X is registered only in Japan's UMIN registry, which holds no structured results, so its numbers still come from the paper. The evidence matrix (`BREAST_PATIENT_AGENT_EVIDENCE_MATRIX_20261113.md`) is generated from these tables and from the papers. After the full-text reads below it has 57 entries: 50 measured, 2 pending, 3 assumed and 2 missing.

What changed in the plan's picture:
1. **The KATHERINE effect to calibrate must be named.** The registry posts the long-term invasive-DFS hazard ratio, 0.54 (0.44–0.66), not the primary paper's 0.50. Control-arm 3-year invasive DFS is 77.1% (74.0–80.3%).
2. **The month-12 decision has a measured counterpart in K.** 18.1% of T-DM1 patients stopped for side effects, against 2.1% on trastuzumab. Low platelets (27.8% vs 2.4%), raised AST (28.4% vs 5.6%) and neuropathy (18.4% vs 6.9%) separate the arms. The median T-DM1 exposure was 10 months, so most patients are still on therapy at month 12. The registry does not say *when* during the course patients stopped (matrix S-09).
3. **T-DM1's average function cost is small.** QLQ-C30 physical functioning changed by −1.6 points at cycle 5 on T-DM1 and +0.3 on trastuzumab (SD about 13), from a baseline of about 85. The averages cannot show whether a minority lose a lot. That is exactly the "who is harmed" structure the world family has to declare.
4. **Residual triple-negative risk varies widely between trials.** EA1131's capecitabine arm had 3-year invasive DFS of 49.4% (39.0–59.0%) in basal-type disease with residual tumor. That is well below CREATE-X's 5-year DFS of 74.1% on capecitabine across all HER2− patients, even allowing for the different endpoint and time point. CREATE-X's own triple-negative patients had 5-year DFS of 69.8% on capecitabine and 56.1% without it (C3 abstract). EA1131 required at least 1 cm of residual tumor and had assumed 67% at 4 years (C11). Hand-foot syndrome was 56.2%, against CREATE-X's 73.4%. EA1131 has no untreated arm, so it gives no escalation effect. It does show that the setting-C baseline depends heavily on who is selected: residual burden, subtype and population. The residual-disease variable therefore needs to be graded (RCB-like), and CREATE-X's transportability is a live question, not a footnote.
5. **The early-relapse shape is confirmed in both settings.** In unselected, surgery-first METABRIC patients, triple-negative relapse peaks in year 2 (16.7 per 100 person-years) and falls to 1.3 in years 5–10. HR−/HER2+ relapse, mostly before trastuzumab, peaks in years 2–3 (about 20) and then falls. Relapse-free at 24 months is about 76% in both. These are timing shapes, not residual-disease baselines.

**Full-text reads, 2026-11-13.** The primary KATHERINE, CREATE-X and CTNeoBC papers have no open full text, and the EA1131 paper sits behind a bot check that was not bypassed. The reads below use the open papers C6–C9 and C12, and the abstracts of C3, C10 and C11.
6. **Few patients in K reach the escalation decision.** HR−/HER2+ pCR was 68.9% with HER2-targeted therapy in the RCB pooled analysis (C6) and 55.4% in five HER2 trials (C8). So 31–45% of K agents have residual disease at month 6; the share is a declared range. RCB classes 1/2/3 were 11.3/15.6/4.3%, and each RCB unit carries an adjusted EFS HR of 2.10 (1.68–2.62). In setting C, 57% have residual disease (RCB-0 43.4%), with an HR of 1.93 (1.74–2.13) per unit.
7. **The KATHERINE effect is now dated and named.** The final analysis (C10) confirms 0.54 for invasive DFS and gives OS HR 0.66 (0.51–0.87). Grade 3+ adverse events were 26.1% vs 15.7%.
8. **De-escalation is real practice in K, and harm is concentrated.** 73 patients switched from T-DM1 to trastuzumab after side effects (C7). Mean function barely moved, but 39% on T-DM1 and 34% on trastuzumab had a clinically meaningful drop in physical functioning at some point (role functioning: 49% vs 41%). By the 6-month follow-up the between-arm differences had gone, except in role functioning (23% vs 16%). The minority-harm structure is visible in the data, though not who the minority is.
9. **The capecitabine effect has a range, not a point.** In triple-negative disease, trials adding capecitabine report DFS HRs from 0.53 to 0.81 (C9); CREATE-X's 0.58 (0.39–0.87, n = 139 vs 147) is near the strong end. Setting C's escalation effect should be calibrated as a range spanning these, with CREATE-X as the residual-disease anchor.
10. **No biomarker predicts the T-DM1 benefit** (C12), and only 27.7% of KATHERINE patients were HR-negative. The HR− subgroup effect remains unread (matrix K-22).

Still open:
- **Closed full texts.** The KATHERINE HR− subgroup result and CREATE-X's grade 3+ toxicity, dose reductions and cycles completed (matrix K-22 and C-06). These need the closed papers or their supplements, which the user or the professor could download through a library.
- **Phase A searches:** done 2026-11-14 (references H1–H14). Open: HR-negative EFS for dual blockade (PEONY supplement), the slope of the baseline-function moderator (H12 full text), and whether the exercise gain lasts.
- **Rebuilt curves:** the Kaplan–Meier curves of both trials, which need the published figures.

## 4. Decisions to make before Phase B

1. **Setting. Proposed (2026-11-12): both, as two separate worlds on one engine.** Awaiting the professor and a breast oncologist.
   - **Setting K, HR−/HER2+**, with KATHERINE (C4) as the escalation anchor. This matches checklist D2. The benefit is large and fairly uniform, so "escalate if residual disease" should be close to optimal. K is the near-null control: a combination of learners should match the best single learner here and not invent a gain.
   - **Setting C, triple-negative**, with the CREATE-X triple-negative subgroup (C3) as the anchor. The benefit is modest, and hand-foot syndrome affects most patients, so who benefits genuinely varies. C is the world where the gate's headroom should exist.
   - **Not one mixed world.** HER2 status is measured at diagnosis and drives treatment in practice. In a mixed population most of the "who benefits" signal would be HER2 status itself, which any policy reads, so the headroom would be artificial.
   - **Not all HER2−.** Restricting the second setting to triple-negative keeps both settings hormone-receptor negative. Both recur early, both fit a 24-month endpoint, and neither needs an endocrine-therapy or adherence model. HR+/HER2− (late recurrence, A7, A8) is deferred.
   - Section 3.8 gives the detailed design.
2. **Horizon.** With both settings HR−, a 24-month endpoint captures most events. Agents are still simulated to 60 months so that the trials' 3- and 5-year endpoints can be replicated (Section 3.8). HR+/HER2− would need a longer horizon and a different endpoint.
3. **Regression scenario.** Include a small spontaneous-regression fraction as a sensitivity world (A6), or exclude it.
4. **Lifestyle effects.** Whether activity and BMI affect outcomes only through declared scenarios bounded by E4/E5, or not at all.
5. **Data access.** Proposed (2026-11-13): build on Tier 1 data, and start Tier 2 applications in parallel, CANTO first; check whether KATHERINE or CREATE-X records are available on a data-sharing platform. A Tier 3 clinical partner is needed before Phase F. Applications need an institution and the professor's agreement (Section 3.9).
6. **Decisions at months 12 and 18. Proposed (2026-11-12); needs the professor's approval.** Only the month-6 escalation has a randomized anchor in both settings.
   - **Month 12:** continue or de-escalate the escalated therapy, in both settings (K: T-DM1 or switch to trastuzumab; C: finish capecitabine or stop). What de-escalating costs in recurrence risk is a declared scenario range, which becomes a world-family axis.
   - **Month 18:** offer a rehabilitation or exercise program or not, acting on function only. This is adopted only if Phase A finds randomized evidence for its effect on function and a declared cost (burden or capacity) is accepted. Otherwise month 18 is a visit with no decision, and the design is reported as three decisions, not four.
   - The professor needs to approve two departures: month 18 is not a treatment decision like the others, and under the fallback there are three real decisions instead of four. See Section 3.8.
7. **Judging the gate per setting.** The gate is judged separately in K and C, against the expectations fixed in Section 3.8 before any run. A small gain in K is then the predicted result, not a failure explained afterwards.
8. **Function scale for B24.** Proposed: EORTC QLQ-C30 physical functioning, to be confirmed with the professor and an oncologist.

## 5. What this plan does not establish

Calibrating to published averages does not make the agents valid for individual decisions. The structure of who benefits is not identifiable from these sources and remains a declared scenario. Observational estimates (adherence, lifestyle) are not causal. Every value above comes from an abstract and needs a full-text check and, before any clinical use, review by a breast oncologist and a biostatistician.
