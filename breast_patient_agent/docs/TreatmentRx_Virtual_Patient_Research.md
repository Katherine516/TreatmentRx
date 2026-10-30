# TreatmentRx: Virtual Patient Populations, Disease Evolution, and Personalized Sequential Treatment

*Search cutoff: October 15, 2026 · Research precedents and technical positioning · English translation of the Chinese analysis, with original English titles retained*

A comparison of 40 highly relevant papers, platforms, and methods, intended to define existing work, select baselines, and discuss research directions. This is not a systematic review, a patent novelty opinion, or clinical advice.

**Core assessment:** The concept you describe—“a heterogeneous population with a single disease → treatment changes patients’ dynamic states → personalized decisions at each stage → comparison of long-term outcomes”—already has several very close precedents. There is no evidence to support claiming that this high-level concept, or “million-scale” by itself, is being proposed for the first time. This does not mean TreatmentRx has no value: specific problems in disease modeling, policy learning, model uncertainty, and rigorous validation can still yield research contributions. Novelty must be assessed through further searches focused on a precisely defined technical contribution.

<a id="scope"></a>

## 1. Search scope and assessment criteria

This search covered intersecting topics including dynamic treatment regimes, medical reinforcement learning, virtual patients/cohorts, in silico trials, QSP/PBPK, digital twins, microsimulation, and LLM/persona patients. It checked original journal/conference papers, arXiv/medRxiv versions, author repositories, and official product documentation, tracing both early work and work from 2026.

This is not a list of “everything on the internet.” No preregistered systematic review, complete database deduplication, or patent search was performed. Unpublished, unindexed, or paywalled and inaccessible technologies may have been missed. The 40 items are curated research/tool entries, not 40 entirely independent software products; some share underlying simulators. Commercial product information consists of official capability descriptions and must not be equated with independent clinical validation. None of the listed software was installed or benchmarked.

Your concept can be broken down into five comparable elements:

1. A population distribution for the same disease, with persistent individual differences.
2. Treatment actions that can change subsequent states, rather than merely generate realistic-looking medical records.
3. Multistage feedback decisions based on individual histories.
4. Explicit efficacy, toxicity, long-term outcomes, and evaluation strategies.
5. Reproducible large-scale execution, with scale distinguished from strength of evidence.

Suggested reading order for the closest precedents: De Carlo 2024 → Gallagher 2024 → MedGym 2026 → DTR-Bench / EpiCare → Maier 2021. If RA remains the focus, also prioritize Bedathuru 2024 and Paul 2024. The corresponding entries and direct sources follow.

- [Closest papers combining disease models and personalized sequential treatment](#g0)
- [Executable environments and standardized benchmarks](#g1)
- [RA-specific work and its connection to your existing project](#g2)
- [Large-scale virtual populations, QSP, and dosing platforms](#g3)
- [Synthetic medical records and dialogue: related, but not interchangeable](#g4)
- [Methodological foundations: not patient simulators](#g5)

<a id="g0"></a>

## 2. Closest papers combining disease models and personalized sequential treatment

### 01. De Carlo et al. — Reinforcement Learning and PK-PD Models Integration to Personalize the Adaptive Dosing Protocol of Erdafitinib in Patients with Metastatic Urothelial Carcinoma

*2024*

**What it already does / overlap with your concept:** 141 heterogeneous virtual patients, each with PK-PD parameters and its own Q-learning agent; doses are selected and simulated states updated in each cycle over a five-month period, with comparison against a uniform population-level policy.

**Limitations and distinctions:** Very close to your high-level architecture. The problem is limited to dose adjustment for a specific cancer and drug, rather than a general treatment pathway involving multiple drugs. The reported advantages are in silico results.

[Original paper / official source](https://ascpt.onlinelibrary.wiley.com/doi/10.1002/cpt.3176)

### 02. Gallagher et al. — Mathematical Model-Driven Deep Learning Enables Personalized Adaptive Therapy

*2024*

**What it already does / overlap with your concept:** A heterogeneous virtual prostate cancer population, with dynamically evolving drug-sensitive and drug-resistant tumor subpopulations and RL deciding when to turn treatment on or off; the approach moves from a general policy to individual fine-tuning on patient-fitted models.

**Limitations and distinctions:** Substantial overlap with your dynamic states plus personalized feedback-based treatment. The action space is relatively narrow and the physiological model simplified; simulated advantages must not be treated as proven clinical efficacy.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/PMC11148552/)

### 03. Petersen et al. — Deep Reinforcement Learning and Simulation as a Path Toward Precision Medicine

*2019; preprint 2018*

**What it already does / overlap with your concept:** Uses an agent-based model of the innate immune response in sepsis as the environment, with measurement feedback driving interventions involving multiple cytokines; evaluated across 500 patient parameterizations.

**Limitations and distinctions:** Training frames, stochastic repetitions, and independent patients are different quantities. The treatment is a proof of concept within a mechanistic model, not a validated clinical prescription.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/PMC6590719/)

### 04. Zhao, Kosorok & Zeng — Reinforcement learning design for cancer clinical trials

*2009*

**What it already does / overlap with your concept:** Simulates tumor size, health status, and toxicity in cancer patients; uses a simulated training sample of 1,000 patients and six monthly treatment decisions, with Q-learning used to fit personalized rules.

**Limitations and distinctions:** One of the earliest and most direct high-level precedents. Learning is primarily from fixed simulated trajectories rather than unlimited online queries to an environment; a hypothetical chemotherapy model is not validation of real-world efficacy.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/PMC2767418/)

### 05. Yauney & Shah — Reinforcement Learning with Action-Derived Rewards for Chemotherapy and Clinical Trial Dosing Regimen Selection

*2018*

**What it already does / overlap with your concept:** Learns dosing regimens in simulated chemotherapy/radiotherapy trials, balancing tumor outcomes, the number of administrations, and drug concentration, with evaluation at both cohort and individual levels.

**Limitations and distinctions:** The focus is reward design and specific treatment models, not a multi-disease engine covering the full disease course.

[Original paper / official source](https://proceedings.mlr.press/v85/yauney18a.html)

### 06. Eastman et al. — Reinforcement learning derived chemotherapeutic schedules for robust patient-specific therapy

*2021*

**What it already does / overlap with your concept:** Combines tumor and bone marrow toxicity states to make repeated dosing decisions, perturbs individual parameters, and analyzes robustness in 200 test virtual patients.

**Limitations and distinctions:** Patient heterogeneity and adaptive dosing already have precedents; this remains a simulation study within a narrow mechanistic model.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/PMC8429726/)

### 07. Wang et al. — Optimized glycemic control of type 2 diabetes with reinforcement learning: a proof-of-concept trial

*2023*

**What it already does / overlap with your concept:** Learns a transition model from 12,981 hospitalized patients with type 2 diabetes and 119,941 treatment-days, then interacts with the model to optimize a multistep insulin policy; also includes a 16-person, single-arm feasibility trial.

**Limitations and distinctions:** This is not a purely randomly generated virtual population. It adds a layer of clinical evidence beyond simulation alone, but a small single-arm trial does not establish broad comparative efficacy.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/PMC10579102/)

### 08. Maier et al. — Reinforcement learning and Bayesian data assimilation for model-informed precision dosing in oncology

*2021*

**What it already does / overlap with your concept:** Combines an ensemble of virtual patients, PK-PD, dose selection across treatment cycles, and Bayesian updating of individual states; uses data assimilation and model-based RL to guide subsequent dosing.

**Limitations and distinctions:** Highly relevant to personalized multistage dosing under uncertainty. Code and licensing were not verified in this review; there is no evidence of execution at a scale of one million patients.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/PMC7965840/)

<a id="g1"></a>

## 3. Executable environments and standardized benchmarks

### 09. MedGym — A Unified Continuous-Time Benchmark for Dynamic Medical Treatment Reinforcement Learning

*2026; v4 updated 2026-10-09*

**What it already does / overlap with your concept:** Continuous time, patient-specific dynamics, treatment intervals, individual policies, and trajectory safety, with environments constructed using physics-informed neural networks (PINNs). The sepsis experiment includes 770 patient models, with 70 patients held out for testing.

**Limitations and distinctions:** Very close. The authors explicitly distinguish fitting factual trajectories from validity under arbitrary counterfactual treatments. The author-linked code could not be retrieved during this review, so its contents and license were not verified.

[Original paper / official source](https://arxiv.org/html/2606.01028v4) · [Author-linked code / tool](https://github.com/kawanoKen/Medgym)

### 10. DTR-Bench / DTRGym

*2024*

**What it already does / overlap with your concept:** Four types of environments: chemotherapy, chemotherapy/radiotherapy, sepsis, and diabetes. ODE/structural models drive post-treatment states, explicitly incorporating PK/PD heterogeneity, noise, and missingness.

**Limitations and distinctions:** One of the baseline families most worth integrating first. The paper's 5,000 evaluation episodes are trajectories, not 5,000 independently clinically validated models. DTRGym uses the MIT license.

[Original paper / official source](https://arxiv.org/abs/2405.18610) · [Author-linked code / tool](https://github.com/GilesLuo/DTRGym)

### 11. EpiCare: A Reinforcement Learning Benchmark for Dynamic Treatment Regimes

*NeurIPS 2024*

**What it already does / overlap with your concept:** A longitudinal medical POMDP with hidden disease states, symptoms, treatment-dependent transitions, remission, and adverse events. Each environment has 131,072 training episodes; additional experiments introduce patient-specific modifiers.

**Limitations and distinctions:** Medically inspired, rather than a calibrated twin of a particular real disease. Patient-specific modifiers are an additional experiment and should not all be treated as part of the default configuration. The code uses Apache-2.0.

[Original paper / official source](https://papers.nips.cc/paper/2024/file/eb86863306d17c58d18315b5261a4520-Paper-Datasets_and_Benchmarks_Track.pdf) · [Author-linked code / tool](https://github.com/Grosenick-Lab-Cornell/EpiCare)

### 12. UVA/Padova T1D simulator / simglucose

*Since 2008; Python implementation under ongoing maintenance*

**What it already does / overlap with your concept:** Disease-specific glucose–insulin dynamics, meals, and repeated dosing. The original simulator has 300 virtual parameterized individuals; the separate open-source simglucose implementation provides 30 profiles and a Gym interface.

**Limitations and distinctions:** Regulatory acceptance of the original simulator for a specific preclinical use does not transfer to approval of simglucose or your new policy. The open-source implementation uses MIT; this does not support a claim of one million independent models.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/4454102/) · [Author-linked code / tool](https://github.com/jxx123/simglucose)

### 13. Oberst–Sontag — Counterfactual Off-Policy Evaluation with Gumbel-Max Structural Causal Models

*ICML 2019*

**What it already does / overlap with your concept:** A synthetic sepsis world with vital signs, diabetes-related heterogeneity, and eight treatment combinations; infers alternative treatment trajectories under explicit structural causal model (SCM) assumptions.

**Limitations and distinctions:** Especially suitable as a baseline for counterfactual auditing. Knowing state-transition probabilities does not automatically identify individual counterfactuals; the SCM coupling remains an assumption. The code uses MIT.

[Original paper / official source](https://proceedings.mlr.press/v97/oberst19a.html) · [Author-linked code / tool](https://github.com/clinicalml/gumbel-max-scm)

### 14. ICU-Sepsis: A Benchmark MDP Built from Real Medical Data

*RLC 2024*

**What it already does / overlap with your concept:** Builds an executable transition/reward environment with 716 states and 25 actions, along with a clinical behavior-policy table, from MIMIC-III.

**Limitations and distinctions:** Clustered states do not mean that each person has an independent mechanistic model. Substitute transitions for poorly supported actions are engineering choices, not causal evidence for those actions. The code uses MIT.

[Original paper / official source](https://arxiv.org/abs/2406.05646) · [Author-linked code / tool](https://github.com/icu-sepsis/icu-sepsis)

### 15. PhysiCell / PhysiGym

*2018 / beta 2025*

**What it already does / overlap with your concept:** Multicellular mechanistic simulation and a Gymnasium control interface, supporting repeated drug interventions in a tumor–immune environment.

**Limitations and distinctions:** Million-scale usually refers to cells, not patients; a patient-population layer must be built separately. The PhysiGym beta documentation states that each runtime supports only one environment, so it cannot be described as ready-made orchestration for one million patients. BSD-3-Clause.

[Original paper / official source](https://pmc.ncbi.nlm.nih.gov/articles/PMC5841829/) · [Author-linked code / tool](https://github.com/Dante-Berth/PhysiGym)

### 16. VirtualPatients (HIT / Dnurse)

*Related studies 2022–2024*

**What it already does / overlap with your concept:** Differentiable physiological simulation of diabetes, including diet, insulin, and combined interventions, with individual- and population-level control evaluation; the repository provides 39 parameter profiles.

**Limitations and distinctions:** The code is visible, but its license was not verified in this review. The platform description cannot be generalized to clinical validity across multiple diseases or to a claim that one million patients have already been simulated.

[Original paper / official source](https://github.com/yuxuehui/VirtualPatient)

<a id="g2"></a>

## 4. RA-specific work and its connection to your existing project

### 17. Bedathuru et al. — Multiscale, mechanistic model of Rheumatoid Arthritis to enable decision making in late stage drug development

*2024-11-04*

**What it already does / overlap with your concept:** A public multiscale QSP model of rheumatoid arthritis (RA), including immune cells/mediators, responses to MTX/ADA/TCZ, and DAS28/ACR endpoints. Approximately 200,000 initial parameterized individuals → approximately 50,000 plausible candidates → a calibrated virtual population (Vpop) of 300 individuals.

**Limitations and distinctions:** These are not 200,000 independent clinical patients. The focus is stable RA and trials lasting several months; the authors explicitly do not cover long-term progression, flares, or individual details such as age and sex. The code is public but depends on MATLAB/SimBiology.

[Original paper / official source](https://www.nature.com/articles/s41540-024-00454-1)

### 18. Paul et al. — Building virtual patients using simulation-based inference

*2024-09-12*

**What it already does / overlap with your concept:** Uses simulation-based inference to infer distributions of QSP parameters from individual RA records, represent between-patient heterogeneity, and generate alternative virtual populations.

**Limitations and distinctions:** A particularly useful reference for parameter distributions rather than single point-estimate patients. The underlying RA QSP model is proprietary: the paper does not provide a complete, directly downloadable, reproducible engine, nor is it a paper on multistage DTR optimization.

[Original paper / official source](https://www.frontiersin.org/journals/systems-biology/articles/10.3389/fsysb.2024.1444912/full)

### 19. Zerrouk, Augé & Niarakis — Building a modular and multi-cellular virtual twin of the synovial joint in Rheumatoid Arthritis

*2024-12-24*

**What it already does / overlap with your concept:** Builds a multicellular reaction network with more than 1,000 biomolecules and an executable Boolean model, tested against knowledge and expression data and used to explore therapeutic targets.

**Limitations and distinctions:** The simulation scale is the cellular network of a joint, not a multistage treatment system for one million patients. Its biological mechanism layer may be useful, but individual-population, observation, and decision layers must be built separately.

[Original paper / official source](https://www.nature.com/articles/s41746-024-01396-y) · [Author-linked code / tool](https://github.com/Sanofi-Public/Large_Scale_Multicellular_Modelling_For_RA)

<a id="g3"></a>

## 5. Large-scale virtual populations, QSP, and dosing platforms

### 20. Sinisi et al. — Optimal Personalised Treatment Computation through In Silico Clinical Trials on Patient Digital Twins

*Journal 2020; arXiv 2021*

**What it already does / overlap with your concept:** The GynCycle reproductive endocrinology model uses a candidate library of approximately ten million precomputed, admissible physiological parameter combinations. These are matched to retrospective records from 21 people, followed by a search over multiday dosing sequences for each person's compatible model ensemble.

**Limitations and distinctions:** The ten-million scale refers to a candidate parameter library, emphatically not separate treatment optimization completed for ten million people. The final compact twin ensembles average approximately 11 models. Searching for a fixed multiday regimen is also not the same as a DTR that updates in real time as new observations arrive.

[Original paper / official source](https://arxiv.org/html/2106.10684v1)

### 21. Nova / Jinkō

*Commercial platform; accessed 2026-10-15*

**What it already does / overlap with your concept:** Combines disease and drug mechanisms, heterogeneous virtual populations, parameter calibration, and trial protocols. The basic unit is one virtual patient running one model under one experimental setup.

**Limitations and distinctions:** This is closely related simulation infrastructure, but platform capabilities and vendor descriptions do not establish clinical validity for a new disease, therapy, or policy.

[Original paper / official source](https://doc.jinko.ai/docs/platform/concepts/modeling/part-3-novas-modeling-and-simulation-approach/)

### 22. Certara Simcyp

*Commercial platform; accessed 2026-10-15*

**What it already does / overlap with your concept:** Population PBPK/PK-PD modeling covering variation in demographics, disease states, physiological parameters, and drug exposure, for virtual trials and dosing studies.

**Limitations and distinctions:** Primarily a physiological pharmacokinetic/pharmacodynamic engine; it should not be described as an off-the-shelf, general-purpose learner of optimal multistage treatment policies.

[Original paper / official source](https://www.certara.com/software/simcyp-pbpk/)

### 23. Simulx

*Commercial software; documentation 2024R1*

**What it already does / overlap with your concept:** Can sample individual covariates and random effects and simulate longitudinal trajectories, individual dosing, missed doses, multiple trial arms, and parameter uncertainty.

**Limitations and distinctions:** Simulation of individual differences and repeated dosing already exists. Adaptive policy optimization must be defined and validated separately; configurable simulation must not be equated with clinical efficacy.

[Original paper / official source](https://monolixsuite.slp-software.com/r-functions/2024R1/simulx)

### 24. MS TreatSim — InSilicoTrials

*Commercial platform; accessed 2026-10-15*

**What it already does / overlap with your concept:** A disease-specific model of relapsing-remitting multiple sclerosis, combining heterogeneous disease courses, immune dynamics, and disease-modifying treatments, with cohort and individual digital-twin workflows.

**Limitations and distinctions:** This entry records the vendor's feature description. Effects of new drugs, use across populations, or new treatment policies cannot be inferred from a product page.

[Original paper / official source](https://insilicotrials.com/mstreatsim/)

### 25. hesim

*Open-source R framework*

**What it already does / overlap with your concept:** Individual-level continuous-time state-transition/semi-Markov microsimulation, including population heterogeneity, parameter sampling, probabilistic sensitivity analysis, and health-economic endpoints.

**Limitations and distinctions:** Suitable for cost/effectiveness decision simulation, but does not automatically supply cellular biological mechanisms or learn optimal policies. It can serve as a statistical microsimulation baseline.

[Original paper / official source](https://github.com/hesim-dev/hesim)

### 26. mrgsolve + evtools

*Open-source R/C++ ecosystem*

**What it already does / overlap with your concept:** Can change or pause doses, or adjust dosing intervals, during simulation according to current dynamic readings such as platelet counts.

**Limitations and distinctions:** Demonstrates that tools already support updating the state and then adjusting medication. Executing a rule and identifying a clinically grounded optimal rule are different tasks.

[Original paper / official source](https://mrgsolve.org/user-guide/plugins.html#evtools)

### 27. Allen, Rieger & Musante — Efficient Generation and Selection of Virtual Populations in Quantitative Systems Pharmacology Models

*2016*

**What it already does / overlap with your concept:** Generates physiologically plausible QSP parameter combinations, then selects virtual populations that match empirical joint distributions; in the example, approximately 2% are selected from roughly 300,000 candidates.

**Limitations and distinctions:** A library of plausible candidates is not the same as a population matching real disease prevalence. Matching observed distributions does not uniquely identify all underlying physiological mechanisms.

[Original paper / official source](https://ascpt.onlinelibrary.wiley.com/doi/10.1002/psp4.12063)

<a id="g4"></a>

## 6. Synthetic medical records and dialogue: related, but not interchangeable

### 28. Synthea

*Open-source project under ongoing maintenance*

**What it already does / overlap with your concept:** Rule-/module-driven generation of patients and longitudinal medical records from birth to death, with configurable demographics, output in formats such as FHIR/CSV, and a specified population size.

**Limitations and distinctions:** It is not merely a set of static tables, but its default modules are not a trustworthy counterfactual model for arbitrary treatment interventions. Suitable for testing data interfaces, records, and workflows; it cannot directly serve as ground truth for optimal treatment policies.

[Original paper / official source](https://github.com/synthetichealth/synthea)

### 29. Agent Hospital: A Simulacrum of Hospital with Evolvable Medical Agents

*2024; verified version v3, 2025-01-17*

**What it already does / overlap with your concept:** LLM doctors, patients, and nurses simulate examinations, diagnosis, treatment, recovery, and follow-up visits. Version v3 covers 339 diseases and 32 departments, with an additional respiratory-department scale experiment involving 50,000 people.

**Limitations and distinctions:** Conceptually close to an agent-based closed loop, but health changes are generated by LLMs and a knowledge base. Evaluation focuses primarily on diagnostic/treatment decisions and question-answering accuracy, rather than identified causal physiological treatment effects. Official code was not verified.

[Original paper / official source](https://arxiv.org/html/2405.02957v3)

### 30. AgentClinic: a multimodal benchmark for tool-using clinical AI agents

*Preprint 2024; journal 2026*

**What it already does / overlap with your concept:** Uses patient, doctor, testing, and moderator agents in simulated clinical encounters with limited information, supporting multimodal information and behavioral biases.

**Limitations and distinctions:** The multiple steps are primarily information gathering during a single diagnostic process, not a disease course and dosing response spanning months. Suitable for the interaction/observation layer.

[Original paper / official source](https://www.nature.com/articles/s41746-026-02674-7) · [Author-linked code / tool](https://github.com/SamuelSchmidgall/AgentClinic)

### 31. PatientSim: A Persona-Driven Simulator for Realistic Doctor-Patient Interactions

*NeurIPS 2025*

**What it already does / overlap with your concept:** Constructs 37 persona combinations from medical-record material, including differences in expression, memory, and cognition; evaluates factual consistency, persona consistency, and realism in dialogue.

**Limitations and distinctions:** Not a physiological transition or causal intervention model. MIMIC-derived data remains subject to access conditions. Useful as a reference for the patient-communication layer.

[Original paper / official source](https://arxiv.org/abs/2505.17818) · [Author-linked code / tool](https://github.com/dek924/PatientSim)

### 32. SynthAgent: A Multi-Agent LLM Framework for Realistic Patient Simulation — A Case Study in Obesity with Mental Health Comorbidities

*Preprint 2026-02-09*

**What it already does / overlap with your concept:** For obesity with mental health comorbidities, five agents generate, enhance, evaluate, and revise profiles, including narratives about personality and adherence; 30 base profiles × four model configurations = 120 records.

**Limitations and distinctions:** The title and description sound very close, but the empirical work generates profiles/narratives rather than a credible action → pathological-state closed loop. LLM scores and embedding diversity cannot replace clinical validation.

[Original paper / official source](https://arxiv.org/html/2602.08254v1) · [Author-linked code / tool](https://github.com/KlickInc/klickhealth-synthagent_public)

### 33. MatrAIx: Simulating the World with 8.3 Billion Persona Agents

*Preprint 2026-08-04*

**What it already does / overlap with your concept:** Generation of correlated personas and population attributes; approximately one million public persona records and 18,189 trials in application evaluations. A possible reference for population schemas and behavioral simulation.

**Limitations and distinctions:** 8.3 billion is the number of records, not 8.3 billion people who have completed full simulations. No disease-physiology/drug-causality engine is provided; personas cannot directly serve as treatment-outcome ground truth.

[Original paper / official source](https://arxiv.org/abs/2608.04205) · [Author-linked code / tool](https://github.com/MatrAIx-ai/MatrAIx-Persona-8B)

### 34. Akagi et al. / Watcher — High-Fidelity Longitudinal Patient Simulation Using Real-World Data

*Preprint 2026-01-24*

**What it already does / overlap with your concept:** An autoregressive model of structured events generates future clinical trajectories; 103,579 input timelines each receive 256 seven-day rollouts, with 26,516,222 rollouts completed.

**Limitations and distinctions:** There genuinely are tens of millions of trajectories, not tens of millions of independent patients. This is single-institution, short- to medium-term observational prediction; the authors note that intervention/trial applications still require rigorous causal inference.

[Original paper / official source](https://arxiv.org/html/2601.17310v1) · [Author-linked code / tool](https://yuakagi.github.io/Watcher/)

### 35. LLM-based generation of synthetic patients with Parkinson’s Disease: towards a digital twin paradigm for in silico studies

*medRxiv preprint 2026-04-29*

**What it already does / overlap with your concept:** Fine-tunes Qwen3 to generate longitudinal, multimodal records for the same disease from PPMI, testing statistical and clinical plausibility and reproduction of disease-progression models.

**Limitations and distinctions:** The authors acknowledge that the output at inference time is static cohort sampling, not continuously updated individual twins. A closed loop that progressively incorporates an external treatment policy is not demonstrated.

[Original paper / official source](https://www.medrxiv.org/content/10.64898/2026.04.28.26351471v1.full) · [Author-linked code / tool](https://github.com/aindo-com/ppmi-llm)

### 36. Pharmacokinetics-Informed Agentic Architecture for Drug Dynamics with LLM-Driven In Silico Patients

*2026-05-11*

**What it already does / overlap with your concept:** Pharmacokinetic/concentration–effect equations govern patient states, LLM doctors and patients handle reasoning and dialogue, and an orchestrator closes the loop.

**Limitations and distinctions:** Very close to your mechanistic-engine-plus-agent concept, but tested in only a small number of synthetic scenarios: the methods section says 11 and the abstract says 12. Clinical reliability and large-scale populations have not been validated.

[Original paper / official source](https://www.mdpi.com/2227-7390/14/10/1627)

### 37. The Health Gym: synthetic health-related datasets for the development of reinforcement learning algorithms

*2022*

**What it already does / overlap with your concept:** Provides synthetic longitudinal datasets for conditions including hypotension, sepsis, and HIV, supporting prototyping of offline RL methods.

**Limitations and distinctions:** The datasets themselves cannot answer what counterfactual state would follow each new treatment action. Do not confuse this with DTRGym as though they were the same platform.

[Original paper / official source](https://www.nature.com/articles/s41597-022-01784-7)

<a id="g5"></a>

## 7. Methodological foundations: not patient simulators

### 38. Murphy — Optimal dynamic treatment regimes

*2003*

**What it already does / overlap with your concept:** Decision rules in which an individual's treatment changes with state and history, potential outcomes, and the optimal DTR framework.

**Limitations and distinctions:** Shows that multistage personalized policies already have a mature statistical definition; does not provide a disease-specific simulation engine.

[Original paper / official source](https://people.seas.harvard.edu/~samurphy/papers/optimal.pdf)

### 39. Wallace & Moodie — Doubly-robust dynamic treatment regimen estimation via weighted least squares

*2015*

**What it already does / overlap with your concept:** dWOLS estimates treatment rules from longitudinal trajectories and is a policy estimator against which TreatmentRx can be compared.

**Limitations and distinctions:** dWOLS is not a patient generator. Double robustness does not mean reliability under arbitrary simulator errors, treatment-effect model misspecification, or unmeasured confounding.

[Original paper / official source](https://pubmed.ncbi.nlm.nih.gov/25854539/)

### 40. PerSim

*NeurIPS 2021*

**What it already does / overlap with your concept:** Learns personalized simulators from sparse histories of heterogeneous individuals, then learns individual policies; a method with a similar architecture.

**Limitations and distinctions:** Public experiments are mainly control benchmarks, not validated clinical patient models.

[Original paper / official source](https://papers.nips.cc/paper_files/paper/2021/hash/9a3f263a5e5f63006098a05cd7491997-Abstract.html) · [Author-linked code / tool](https://github.com/AbdullahO/PerSim)

<a id="scale"></a>

## 8. What does “million-scale” actually mean?

| Source | Verified scale | What this does not justify claiming |
| --- | --- | --- |
| Sinisi 2020 | A candidate library of approximately 10^7 admissible parameter combinations; compact model ensembles are constructed and optimized against records from 21 people. | Personalized multiday treatment searches have been completed for all 10 million independent patients. |
| Watcher 2026 | 103,579 input timelines × 256 seven-day simulations, with approximately 26.52 million completed rollouts. | 26.52 million independent patients, or 26.52 million validated treatment-intervention experiments. |
| RA QSP 2024 | Approximately 200,000 initial parameterized individuals, approximately 50,000 plausible candidates, and 300 calibrated Vpop individuals. | 200,000 actual clinical observations, or validated simulation of the complete long-term disease course. |
| MatrAIx 2026 | 8.3 billion internal persona records; approximately one million public records; 18,189 application evaluations. | Long-term treatment simulations have been run for 8.3 billion patients. |
| PhysiCell | Cell counts in one or more tissue simulations. | The same number of complete patients. |

An engineering report should therefore separately state at least the following: the number of independent patient parameter profiles; the number of alternative futures per person; the number of treatment decisions per future; the number of independent disease models/parameter worlds; the number of real calibration samples; concurrency; hardware; time; and cost. Original sources for the table are provided in the corresponding entries.

## 9. My recommendations for research positioning

The following recommendations are based on the search, not on proof that nobody has already pursued these ideas.

### A testable question is stronger than “building a million-patient world”

Within a clearly defined disease and multistage decision task, can explicitly distinguishing shared mechanistic uncertainty, persistent patient heterogeneity, and within-person stochastic variation enable treatment policies with shared or partially shared parameters to achieve more reliable policy value, interval coverage, and safety performance in new patients and under new mechanisms?

This is more coherent with your Q-shared, stage-specific Q-learning, dWOLS, and uncertainty evaluation work. It requires comparisons with existing robust control, Bayesian dosing, DTR, and RL methods. Simply combining known modules is not sufficient grounds to claim methodological innovation.

### Recommended system layers

1. **Population/patient generation:** Jointly sample baseline characteristics, persistent latent variables, and drug-response parameters; record provenance, calibration, and uncertainty. Do not independently sample each variable without regard to their relationships.
2. **Disease–treatment dynamics:** Use an auditable mechanistic model, structural causal model, or tested learned model to describe post-treatment state evolution, cumulative effects, and adverse reactions.
3. **Observation process:** Separate true latent states from the tests/symptoms available to clinicians. True model parameters and future states must not leak into the policy.
4. **TreatmentRx decisions:** Take observable history as input and return the stage-specific action/dose with a rationale or abstention. The policy module must not directly rewrite patient outcomes.
5. **Independent evaluation:** Compare standard rules, fixed regimens, Q-learning, dWOLS, and other policies under the same information and action conditions. New random seeds test only stochastic generalization within the same model; held-out mechanisms and real external evidence are also needed.
6. **Optional persona layer:** Use for description, communication, preferences, and adherence behavior. If these factors alter physiological trajectories, they must connect through evidence-based numerical mechanisms, not through an LLM freely inventing treatment effects.

### A more defensible scope for a first paper

Start with one disease, one clearly defined endpoint, and a small number of treatment stages. Learn policies using a moderate amount of real calibration data and simulated training data. Use independent, large-scale simulation primarily to reduce Monte Carlo error in evaluation conditional on the model. First answer why the method is more reliable than strong baselines, then measure whether it can scale to one million.

Very large simulated training sets may mask some finite-sample issues and the benefits of shared parameters. Vary the real calibration sample size, policy-training sample size, and number of evaluation rollouts separately; do not collapse all three into a single N.

## 10. The most important risks and experimental-design considerations

- **Real-world causal uncertainty:** A single model can output outcomes for all candidate treatments, but these are counterfactual ground truth only under that model’s assumptions. Good observational fit does not guarantee correct responses when treatment changes.
- **A model validating itself:** If the generator, policy, and evaluator share the same externally untested assumptions, the model may learn to exploit simulator loopholes rather than reliable treatment relationships.
- **More virtual patients do not wash away uncertainty:** Increasing simulation runs can reduce conditional Monte Carlo error; it cannot create clinical information or eliminate mechanistic bias.
- **Individual heterogeneity must persist:** Resampling completely different patient-response parameters at every stage can undermine the concept of the same person. Stable traits and time-varying factors must be distinguished explicitly.
- **Treatment support:** Uncertainty must be shown for patient–treatment combinations outside the coverage of the original data. The double robustness of dWOLS does not solve arbitrary model misspecification or unmeasured confounding.
- **Evaluation completeness:** Report policy value/regret, interval coverage, toxicity and constraint violations, subgroup results, abstention coverage, and computational cost. Include strong simple baselines and failure cases.
- **Progressive complexity:** First validate simple, identifiable settings, then add loss to follow-up, delayed toxicity, adherence, resistance, and irregular follow-up one at a time. Adding everything at the outset makes failure diagnosis difficult.

## 11. How to describe the project honestly

> “TreatmentRx is being developed as a disease-specific, uncertainty-aware simulation and evaluation framework for personalized sequential treatment policies. It separates heterogeneous patient generation, treatment-responsive dynamics, policy learning, and independent evaluation.”

This is a research positioning that can be refined further. It does not imply clinical efficacy, that million-scale execution has already been achieved, or that the high-level architecture is being proposed for the first time. More specific methodological innovations must subsequently be expressed as hypotheses, comparators, and experiments.

The most valuable question to discuss with your supervisor is this: given that prior work has already combined patient simulation and sequential decision-making, should TreatmentRx’s contribution focus on the patient model itself, or on shared-parameter policies, robustness under model misspecification, interval calibration, and evaluation? Clarify this first, before investing in million-scale generation engineering.

*Sources checked: 2026-10-15. This report is a targeted investigation of public literature and official technical materials; it does not include software reproduction or comprehensive clinical/patent validation. Predictions, preclinical acceptance, and product marketing in the original sources do not automatically become validation conclusions for TreatmentRx. Commercial product pricing and licensing were outside the scope of this review. Stated open-source licenses apply only to the code repositories that were checked; data-access requirements are separate.*
