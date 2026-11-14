# Breast patient-agent simulation: feasible first version

Created: 2026-10-23. Revised: 2026-10-26 to narrow scope and record the recommended working defaults, trade-offs and remaining professor decisions. Reviewed and revised 2026-10-30 (Section 0): restores a structured persona layer, moves to two adaptive decisions, aligns the core world and endpoint with the professor's simple-world direction, and connects the study to the existing learner library.

**Status: working-default planning document; professor review pending. No simulator, calibrated clinical model, accepted patient cohort or clinical recommendation is produced by this revision.** The user selected non-metastatic breast cancer, treatment, recovery and possible recurrence. The first version below supersedes the broader implementation scope of the October 23 draft; the filename is retained for existing links.

## 0. Review of the October 26 plan (2026-10-30)

**What the October 26 plan gets right, and keeps.** It is honest about evidence: every clinical-effect parameter is fictional until sourced, and calibration is a separate workstream with explicit data requirements. It builds an exact finite fixture before anything stochastic, separates latent truth from observed exports, keeps one common safety rule, puts all baseline patients in the denominator, and plans null and adverse worlds. It keeps language models out of the physiology. None of that changes.

**Where it falls short of the request and of the project.**

1. **The persona idea was removed rather than made safe.** The request is a population of patients who differ in physical constitution and lifestyle. The plan reduces this to three hidden traits, defers lifestyle to an optional world, and makes the persona a narrative template with no effect. That avoids invented effects, but it also removes the scientific question the persona layer could answer: *which patient differences does a learned policy use correctly, and what happens when they are unobserved or misreported?* Section 3A restores the persona layer with declared causal roles instead.
2. **One decision is not a multi-stage treatment problem.** The professor's design and the TreatmentRx engine are sequential, and the plan itself notes that one decision is "not yet evidence for a learned multi-decision treatment regime." Breast cancer offers a natural, minimal second decision: the adjuvant choice after surgery, informed by residual disease that the first phase produces. Version 1 now has two binary decisions; the exact one-decision fixture stays as the first build step.
3. **The core world is more complex than the professor asked for, in the wrong places.** The professor asked for a simple world while the method is developed: a continuous benefit at 24 months and no death or censoring at first. The plan puts death into the core and uses an integrated endpoint. The revision makes the core professor-compatible (no death or loss to follow-up; a terminal 24-month recovery score) and moves death and censoring to extension worlds.
4. **It is disconnected from the project's main result.** It allows "one regularized learner" and rules out the learner library, while the professor's gate is whether a combination of learners beats every individual learner. Patients who differ in constitution create exactly the structure in which different learners are right for different people, where stacking found its headroom. The revision adds the existing library and Stack-11 as comparators, behind an adapter and an endpoint audit.
5. **"Some patients recover" has no explicit outcome.** The revision defines recovery at 24 months directly.
6. **The MatrAIx reference needs correcting.** "Persona-8B" refers to 8.3 billion persona records, not a model; the public release is a roughly one-million-persona coreset whose data carries a research-only license tag. Its personas are general-population and have no clinical fields. Section 3A states what to borrow (its schema and dependency-graph sampling, and its adherence-testing idea) and what not to (LLM agents generating patient events).

**What did not change:** the clinical context (D2) as a provisional, user-selected default; the fictional-first claim (D1); the data requirements and evidence separation in Section 7; reporting rules (D12); and every rule that keeps the breast route closed and the work opt-in. Revised defaults are marked "(revised 30 Oct)" and remain working defaults, not professor decisions.

## 1. First-version decision and intended claim

Build a **fictional methods prototype** of persistent individual patients, who differ in constitution and lifestyle, following one non-metastatic treatment pathway. Simulate several treatment and recovery phases with **two adaptive treatment decisions** (revised 30 Oct): an interim intensity choice and a post-surgery adjuvant choice. Build an exact one-decision fixture first. Investigate clinical data access separately for a later calibrated version.

Primary question:

> In a declared synthetic world of patients who differ in constitution and lifestyle, when does adapting treatment at two decision points to observed response, toxicity and patient characteristics improve 24-month recovery compared with a fixed protocol, and when do noisy, missing or hidden patient information remove that advantage?

The study may establish how an algorithm behaves under stated assumptions. It cannot establish that a real regimen, dose change, lifestyle or patient group has the simulated clinical effect. Real drug names and clinical efficacy claims require a separate evidence and validation protocol.

### Scope at a glance

| Include in version 1 | Defer |
| --- | --- |
| Provisional adult stage II–III HR-negative/HER2-positive context, subject to clinical review | Pooling multiple subtypes or claiming all breast cancer is represented |
| One abstract preoperative pathway, fixed local-treatment transition, fixed postoperative care and follow-up | Optimizing surgery/radiation or postoperative treatment |
| Two adaptive decisions: interim intensity, then the adjuvant choice after surgery (revised 30 Oct) | A third decision (for example a survivorship rehabilitation program) and full sequential-policy optimization |
| Tumor response, one reversible toxicity process, function/recovery and recurrence; death and loss to follow-up in extension worlds only (revised 30 Oct) | Detailed organ-system models, multiple resistance compartments and population PK |
| Individual sensitivity, susceptibility and recovery variation | A large catalogue of weakly supported latent traits |
| A structured persona layer: four to six constitution and lifestyle attributes with declared causal roles, including one adherence mechanism (Section 3A, revised 30 Oct) | Diet, sleep and smoking micro-models, social networks and shared resource queues |
| Structured histories and deterministic narrative templates | LLM-generated physiology, LLM patients at scale and communication interventions |
| Simple rules, one regularized learner, and the existing learner library with Stack-11 through an adapter (revised 30 Oct) | New learner families |
| 24-month engineering horizon, pending endpoint review | Five-year extrapolation and detailed treatment after recurrence |

Non-metastatic scope and incorporating these defaults are user decisions. The defaults below now guide planning; professor endorsement, clinical eligibility review and the detailed scientific freeze remain outstanding. Do not present the proposed preoperative pathway as appropriate for every non-metastatic patient; treatment sequencing depends on the clinical setting. [NCI treatment by stage](https://www.cancer.gov/types/breast/treatment/by-stage)

**Immediate work:** settle the decision register, inspect dictionaries, define fictional parameters and build an exact finite-state fixture. Obtaining real patient records is not a prerequisite for that fictional fixture. Clinical calibration has additional prerequisites in Section 7.

## 2. What must be decided before starting

The user requested incorporation of the recommendations below. Treat them as **working defaults**, not evidence of professor endorsement or clinical approval. Record each final decision with its owner, date and rationale. “Needs professor input” means a research-scope or value judgment remains; “team specification” means the team can prepare the technical details within that agreed scope.

A brief meeting checklist is available in [Professor decision checklist](BREAST_PATIENT_AGENT_PROFESSOR_CHECKLIST_20261026.md).

### A. Before implementing the first study generator

| ID | Working default | Why this is a useful first choice / trade-off | Remaining decision and owner |
| --- | --- | --- | --- |
| D1 — Claim | Fictional methods study: test when observed patient differences improve a two-decision policy | Feasible without patient records and supports controlled experiments; cannot establish real treatment benefit or individual prognosis | **Professor:** confirm a methods-first contribution is sufficient for version 1 |
| D2 — Population | Provisionally adults with stage II–III, non-metastatic, HR-negative/HER2-positive breast cancer; no prior systemic therapy for the current cancer; one abstract preoperative pathway | Restricting subtype and prior therapy reduces incompatible pathways. It limits generalizability and shrinks any later eligible clinical sample; a different subtype may have better linked data | **Professor + breast oncologist:** confirm or replace the clinical context and complete eligibility. Use a generic unlabeled fixture until this is reviewed |
| D3 — Landmarks (revised 30 Oct) | **Two decision points:** (1) the interim assessment after interval 2 of 6 abstract preoperative intervals; (2) after surgery, when pathologic residual disease has been observed. All policies share intervals 1–2 and the surgical transition | The second decision uses information the first phase creates (residual disease), which is the minimum that makes this a sequential problem; response-guided adjuvant choice is also a recognizable clinical pattern. Two binary decisions give four action paths, still exactly enumerable | **Professor/clinician:** confirm both questions are useful. **Team:** define interval-to-calendar mapping, assessment and pathology availability, eligibility and delays; these are not clinical cycles |
| D4 — Actions (revised 30 Oct) | Decision 1: continue intensity **1.0** or lower to **0.75** for the remaining preoperative intervals. Decision 2: fictional adjuvant course **standard** or **escalated** for one abstract adjuvant block. Identical mandatory hold/restart/stop rules throughout | Binary actions keep attribution and support manageable; both contrasts are arbitrary, omit other options and are not real doses or regimens | **Professor/clinician:** approve the abstract intensity and escalation questions. **Team:** specify units, safety thresholds, fallback, fixed continuation and delivery mechanics |
| D5 — Outcome (revised 30 Oct) | Primary **R24**: synthetic function at 24 months if the patient is free of a defined disease event at 24 months, else 0 (range 0–1). Report **recovered at 24 months** (R24 at or above a declared recovery threshold), function-weighted event-free time **U**, disease events, function and toxicity separately | A terminal score like the professor's B24, so the existing terminal learners apply, and it answers directly who recovered. It ignores the path, including transient toxicity, so U is a required secondary; it embeds value judgments and misses late recurrence | **Professor + statistician:** approve R24 or prefer U or event-free status with separate function/toxicity constraints; confirm the event set, function mapping, recovery threshold and horizon |
| D6 — Patient state | Three latent traits: sensitivity, toxicity susceptibility, recovery rate. Four dynamic quantities: disease state, one acute toxicity process, function and cumulative delivered exposure. Persona attributes act only through these and through adherence and measurement (Section 3A) | Small enough to inspect and validate; cannot represent organ-specific toxicity, detailed resistance or full multimorbidity | **Team specification:** causal diagram, transition tables and parameter ledger; professor input only if these mechanisms cannot answer the chosen question |
| D7 — Population (revised 30 Oct) | **2 sensitivity × 2 susceptibility × 2 recovery levels = 8 combinations** as the exact verification base. In study worlds, the traits are drawn from the persona layer through declared finite conditional tables, so constitution and lifestyle are the source of trait differences | Finite support keeps exact checks possible; every table is fictional and does not represent population prevalence | **Team specification:** trait levels, persona-to-trait tables, baseline burden/function distribution and alternative joint mixtures. Professor may identify a clinically important missing dimension |
| D8 — Observation/training | Known **50:50 randomized assignment** at each decision when both actions are feasible; probability 1 for the sole feasible action. Core worlds have no death and no loss to follow-up (revised 30 Oct; professor's simple-world direction). Begin with accurate, complete observations, then add noise, delay and missingness separately | Separates learning from observation failure and avoids confounding in the first experiment; does not demonstrate validity with observational treatment records | **Team specification:** schedules, noise scales, availability and missingness models. **Professor:** input only if observational causal inference is required in version 1 |
| D13 — Persona layer (new 30 Oct) | Four to six structured attributes (Section 3A), each with a declared causal role and observed, noisy or hidden status, sampled from a declared dependency graph; an inert world and a null-effect world for every attribute | Makes constitution and lifestyle testable sources of heterogeneity without inventing evidence; every effect is a declared scenario, not a finding | **Team specification:** attribute list, levels, dependency tables and role grid. **Professor:** confirm which roles matter scientifically (hidden modifier and adherence are proposed first) |

D2 is a provisional research context, not a treatment recommendation. Stage, subtype and patient factors affect real treatment pathways. Historical HER2-positive preoperative trial dictionaries, such as [CALGB 40601](https://nctn-data-archive.nci.nih.gov/system/files/dataset/NCT00770809-D4/NCT00770809-D4-Data-Dictionary.pdf), provide a starting point for a field audit; their availability does not validate our HR-negative subset, abstract intensity contrast or transition parameters. Retain this context only if the scientific question and later data feasibility support it. [NCI treatment by stage](https://www.cancer.gov/types/breast/treatment/by-stage)

### B. Before a comparative evaluation run

| ID | Working default | Benefit / trade-off | Remaining decision and owner |
| --- | --- | --- | --- |
| D9 — Comparators/learners (revised 30 Oct) | Fixed reference (continue intensity, standard adjuvant); always-lower and always-escalate policies; a simple observed response/residual-disease rule; **one regularized expected-outcome learner**; the **existing terminal learner library and Stack-11**, ported through a two-decision adapter after an endpoint and feature audit; same-information finite-class benchmark | The simple learner is the transparent baseline; the library and Stack-11 test the professor's gate in a world where persona differences make different learners right for different patients | **Team specification:** rule cutoffs, features, penalties, adapter, tie/failure rules and endpoint audit. **Professor:** confirm both emphases: patient heterogeneity, and the ensemble gate on this world |
| D10 — Benefit/precision (revised 30 Oct) | Illustrative worthwhile synthetic gain **δ = 0.01 on the R24 scale** (about the same relative size as the earlier 0.25 of 24 months); frozen-policy paired evaluation **Monte Carlo SE ≤ 0.001** | Gives a concrete sizing target, with evaluation noise small relative to the proposed gain, and matches the 0.01 margin used in the terminal studies; values are engineering choices, not clinical minimum important differences or proof of safety | **Professor + statistician:** accept/change the gain criterion and define acceptable overall/subgroup losses and disease-control trade-offs. **Team:** separate Monte Carlo error from training variation and set verification tolerances |
| D11 — Size/partitions | **20–50 traces**, **1,000 training patients per replicate**, **20 development replicates per core world**, independent evaluation initially around **10,000 patients**; validation partition only if tuning | Affordable starting workload; 20 replicates do not support precise tail-risk or coverage claims, and 10,000 evaluation patients may not meet the precision target | **Team specification after pilot:** final training size, replications, evaluation size and disjoint seed namespaces; no automatic conversion of pilot counts into a final powered study |
| D12 — Reporting | Retain every planned world/run, harmful and null outcomes, fit failures and fallback usage; report operational policy value including fallback | Prevents favorable-result selection and exposes reliability; more failures may weaken the final conclusion | **Team specification:** tables, failure dispositions and stopping rules. Professor review of claims before dissemination; no choice to discard unfavorable seeds |

### C. Decisions reserved for clinical calibration

**Professor/clinical collaborator input:** identify the intended clinical question, clinical reviewer and likely anchor data source. Before named-drug comparisons, resolve regimen/subtype applicability, access to linked records, evidence identifying effects of the treatment change, measurement definitions, transport assumptions, an independent validation source, and institutional data-use/ethics requirements. Assign a data custodian and clinical/statistical reviewers. None of these approvals is implied by this plan.

**Start rule:** design and dictionary work can begin now. A generic fictional finite fixture can proceed with explicitly synthetic definitions. A breast-labeled study generator requires D1–D8 and D13 to be fully specified and the outstanding context/endpoint decisions recorded. Comparative evaluation requires D9–D12 to be frozen after development, including loss criteria still missing from the defaults. If clinical data requirements fail, retain the methods-only claim or narrow the clinical question.

## 3. How the first patient agents work

Each agent is a persistent structured record, not an independent LLM. The cohort shares simulator code while individuals have different baseline values, latent parameters and random events. No patient is assigned a recovery outcome in advance.

| Layer | Minimum representation | Boundary |
| --- | --- | --- |
| Fixed context | Synthetic ID, fixed subtype/context label, baseline function and disease burden | Same patient throughout follow-up |
| Latent parameters | Treatment sensitivity, toxicity susceptibility and recovery rate | Evaluator/simulator only; never exported as observed clinical truth |
| Dynamic biology | Tumor/response state, acute toxicity, function, accumulated delivered exposure | Updated by declared stochastic transitions |
| Behavior/context | Attendance and adherence driven by declared persona attributes (access, support, symptom burden) | Affects attendance/exposure through explicit arrows, never intrinsic tumor sensitivity |
| Observed history | Noisy response/toxicity/function measures, residual disease after surgery, earlier delivered treatment, observed persona attributes and timestamps | Only results available before each decision reach the policy |
| Persona (revised 30 Oct) | Structured constitution and lifestyle attributes with declared causal roles (Section 3A), plus dated narrative templates | Attributes act only through declared arrows into traits, adherence or measurement; templates describe recorded experiences and never change a number |

Use one measured function score and a related symptom summary. Fatigue and activity should initially be observations/consequences of modeled function, not additional independent penalties on the same physiology. A causal diagram must prevent double-counting vulnerability.

Age, comorbidity, fitness and activity enter through the persona layer (Section 3A), each with a declared, fictional role that is varied across worlds, including a null world. They are scenario parameters for testing policies, not estimates of real effects. No race/ethnicity-to-response coefficients are introduced, and no lifestyle-to-recurrence effect is assumed by default: the evidence is observational and mixed.

Core causal structure, with time indices to prevent instantaneous feedback:

```text
persona attributes (declared dependency graph)          -> latent traits [declared finite tables]
latent sensitivity + prior disease + delivered exposure -> next disease state
latent susceptibility + prior toxicity + exposure       -> next toxicity
recovery rate + prior function + disease + toxicity      -> next function
persona access/support + previous symptoms              -> attendance/adherence
attendance + prescribed action + safety rule            -> delivered exposure
disease state at surgery                                -> observed residual disease
current clinical state + reporting style                -> noisy, delayed observations
available observation history                           -> decision 1, then decision 2
```

Begin with eight equally weighted latent-trait combinations: two sensitivity levels, two susceptibility levels and two recovery levels. Equal weighting makes these traits independent in the reference mixture; it does not assume that real traits are independent. Vary joint cell weights to test specified correlations and population mixtures. Baseline burden/function and all transition probabilities still require explicit definitions. These groups are analysis strata, not outcome classes. Continuous trait variation is an extension after the finite version works. Distinguish baseline traits from post-treatment variables when comparing subgroups.

Patient outcomes are conditionally independent in version 1. No patient-to-patient interaction or queue model is implied.

## 3A. Persona layer: constitution and lifestyle with declared roles (new 30 Oct)

The request is a population of people who differ in physical constitution and lifestyle, some of whom recover by the end of treatment. A persona layer can deliver that without inventing clinical evidence, if every attribute has a declared causal role, those roles vary across worlds, and a null role is always one of them. The scientific question it then answers is: *which patient differences does a learned policy use correctly, and what does it lose when an attribute is hidden or misreported?*

### What to borrow from MatrAIx, and what not

[MatrAIx-Persona-8B](https://github.com/MatrAIx-ai/MatrAIx-Persona-8B) ([technical report](https://arxiv.org/abs/2608.04205)) is a framework for evaluating AI products with simulated users. "8B" refers to 8.3 billion persona records described by 1,290 categorical dimensions (background, psychology, capability, behavior), not to a model. The public release is a quality-filtered coreset of about one million personas (599,847 human-grounded, 400,000 synthetic); its [Hugging Face card](https://huggingface.co/datasets/MatrAIx2026/MatrAIx_Persona_1M_Public_Release) carries a research-only data license tag, while the code is MIT. Personas are run as LLM agents in survey, chatbot, web and app environments. Its validation checks whether agents express declared behaviors (366 of 400 trials, 91.5%); the abstract reports no validation against real human outcomes.

| Borrow | How it is used here |
| --- | --- |
| A typed, versioned categorical schema | Each attribute has a name, levels, version, role, observed status and evidence status |
| Sampling from a dependency graph that preserves correlated attributes | Attributes are drawn from a small declared DAG of finite conditional tables (for example, age band affects comorbidity), so personas stay internally coherent and the state space stays enumerable |
| A deterministic, filtered coreset | Finite persona strata with declared weights replace random sampling in the exact fixture |
| Adherence testing of declared behavior | "Role-adherence" tests check that each attribute does what its role declares, and nothing else (below) |

**Not borrowed:** LLM agents generating events, behaviors or physiology in the generator. They are nondeterministic, which breaks the project's determinism rule, and their validation shows instruction-following, not clinical behavior. MatrAIx records are not patients either: they carry no clinical fields, describe a general population rather than people with breast cancer, and joining them to clinical states would need an invented joint distribution. Two optional uses remain: drawing purely descriptive, inert background fields from the coreset for narrative realism (after the data license is reviewed), and testing the patient-facing explanations with persona readers, as already planned for communication testing.

### Attributes and default roles (all fictional until sourced)

| Attribute | Levels | Default role in the reference world | Observed by the policy? | Evidence lead (not calibration) |
| --- | --- | --- | --- | --- |
| Age band | under 50 / 50 and over | Prognostic for toxicity susceptibility and recovery rate | Yes | Demographic context only |
| Comorbidity burden | none / some | Raises toxicity susceptibility | Yes | None sourced |
| Baseline fitness and strength | low / high | Modifies recovery rate and tolerance; raises adherence | Yes (measured); hidden in W4 | [START trial](https://pure.athabascau.ca/en/publications/effects-of-aerobic-and-resistance-exercise-in-breast-cancer-patie/): resistance exercise raised chemotherapy completion (secondary, exploratory) |
| Physical-activity habit | low / high | Affects recovery and adherence; **no effect on recurrence** by default | Self-reported, noisy | [After Breast Cancer Pooling Project](https://pmc.ncbi.nlm.nih.gov/articles/PMC3169084) (four pooled survivor cohorts); in [WHEL](https://link.springer.com/article/10.1007/s10552-010-9714-3), activity was associated with lower mortality but not with additional breast cancer events. Observational only |
| Access and support | good / limited | Drives attendance and delivered exposure | Partly | [Pathways](https://thepathwaysstudy.org/study_description) (later) |
| Symptom-reporting style | under / typical / over | Measurement only: biases reported toxicity, no biological effect | Reports only | Tests whether a policy confuses reporting with biology |

Every link is a declared conditional table in the parameter ledger. No link uses race or ethnicity.

### Role worlds

Each attribute can take one of six roles across worlds: **inert** (no effect anywhere), **prognostic** (affects outcomes under every action equally), **effect modifier** (changes which action is better), **adherence driver** (changes delivered exposure), **measurement bias** (changes what is reported, not what happens) and **hidden** (a modifier the policy cannot see). Section 9 uses these roles to define the worlds. An all-inert persona world must reproduce the eight-cell reference exactly.

### Role-adherence tests

- Making an attribute inert changes no outcome, decision or score, for every patient.
- Changing a modifier's level changes only its declared descendants in the causal diagram.
- Changing the reporting style changes observations only; latent states and true outcomes are identical on shared draws.
- Removing the narrative layer changes no number.
- Persona marginals and pairwise associations match the declared dependency tables within Monte Carlo error.

### Narratives

Narratives stay deterministic templates over each patient's own structured events, and they are added last. An optional offline LLM rendering, for presentation only, must be checked event by event against the structured history and must never feed back into the simulator, the learners or the reference values.

## 4. Exact treatment-decision contract

The initial treatment segment is identical across compared policies. At the single landmark, each policy chooses between two **fictional actions**, subject to the same observable feasibility and safety rules.

| Contract element | First-version specification to freeze |
| --- | --- |
| Time zero | Before the common initial treatment segment; all baseline patients enter the denominator |
| Landmarks (revised 30 Oct) | Decision 1 after interval 2 of 6 abstract preoperative intervals; decision 2 after surgery, once pathologic residual disease is available. Calendar mapping and assessment deadlines must be specified before rollout |
| Eligible histories | Still on the modeled pathway and meeting explicit decision criteria; in extension worlds, also alive |
| Information | Decision 1: available response/toxicity/function observations, observed persona attributes, earlier exposure, holds and elapsed time. Decision 2: all of that, plus decision 1, delivered preoperative exposure and residual disease |
| Actions | Decision 1: `continue_intensity` = 1.0 or `lower_intensity` = 0.75 for the remaining preoperative intervals. Decision 2: `adjuvant_standard` or `adjuvant_escalated` for one abstract adjuvant block. All subject to common safety rules; fictional units, not real doses or regimens |
| Safety | Identical mandatory hold/restart/stop rules for all policies; these fixed rules are not additional learned decisions |
| Ineligibility | Death, earlier progression or forced discontinuation follows the specified common care pathway; no invented action |
| Missing decision measurements | Missing optional tailoring information: use the fixed reference only when required safety information permits. Missing required safety information: follow a common hold/assessment rule to be specified; never consult hidden truth |
| Continuation | Fixed within-line dose rules and local-treatment transition between the two choices; fixed follow-up after decision 2 |
| Recurrence | Continue the clinical trajectory under a simple fixed post-event course; no learned rescue-treatment policy |

The 0.75 action is a fictional 25% reduction in the abstract intensity variable; it does not imply 25% less efficacy, toxicity or recurrence risk. Define those exposure-response relationships independently. Six abstract intervals do not define a six-cycle clinical regimen. Calendar durations, holds, local-treatment timing and follow-up must form a coherent schedule within the 24-month horizon.

Keep policy recommendation, prescription and delivered exposure separate. Later safety responses can differ because patients have different states, but the safety rule itself is common across policies.

The simulator follows common treatment -> assessment/decision 1 -> continued treatment -> fixed local treatment when eligible -> residual-disease assessment/decision 2 -> adjuvant block -> follow-up. Phases may be skipped after progression under defined rules. Surgery does not imply elimination of occult disease. No detectable disease can be followed by recurrence.

A permanent treatment stop, missed visit and recurrence are distinct states. Core worlds have no death and no loss to follow-up. In extension worlds, death is absorbing (observations and treatment cease) and loss to follow-up is missing observation, not death.

With two adaptive choices, the second informed by what the first phase produced, this is the smallest genuinely sequential problem. It tests sequential learning; it does not claim a clinically complete regime. The exact one-decision fixture remains the first build step.

## 5. One primary endpoint and limited secondary outcomes

Working engineering target, pending professor review of D5 (revised 30 Oct):

```text
R24_i = f_i(24) * I(patient i has had no defined disease event by 24 months)   [primary]
Recovered_i = I(R24_i >= r*)                                                    [reported]
U_i = integral from 0 to 24 months of
      I(patient i is alive and has had no defined disease event at time t)
      * f_i(t) dt                                                               [secondary]
```

Here `f_i(t)` is a declared synthetic function score between 0 and 1 and `r*` a declared recovery threshold. `R24_i` is a terminal 24-month recovery score, the counterpart of the professor's B24 benefit, so it suits the existing terminal learners and states directly who recovered. Its limitation is that it ignores the path: a patient with severe but resolved toxicity scores the same as one with none, which is why `U_i` (function-weighted event-free time, 0 to 24 months) remains a required secondary. In extension worlds with death, both are zero after death. None of these is a validated quality-adjusted life-year measure, cure probability or clinical utility scale.

Default disease-event set for review: progression preventing planned local treatment, locoregional recurrence or distant recurrence; death terminates accumulation. Define operational criteria and event ordering before freezing the model. Once a disease event occurs, future contribution to this endpoint is zero, but the patient trajectory continues. This endpoint therefore does not value recovery after recurrence; that limitation must appear in results.

Primary comparison: mean `R24` under the complete adaptive policy minus mean `R24` under the fixed reference, averaged over **all baseline patients**, including those who never reach a decision. Both policies share the initial segment and eligibility rules. A separate decision-eligible result is secondary and has its own denominator.

Report alongside the primary endpoint:

- The proportion recovered at 24 months, overall and by persona stratum.
- Mean `U`, and whether policy rankings agree under `R24` and `U`.
- Disease-event probability through the horizon, and death probability in extension worlds.
- Acute-toxicity burden (severity and duration), plus unresolved impairment at the horizon.
- Absolute function and change from baseline, including how death/missingness is handled.
- Delivered exposure, holds/discontinuations, decisions and fallback use.

Do not add a second toxicity penalty to `U` when that harm already lowers function without explicitly reviewing double-counting. Check robustness to alternative function mappings and report whether policy rankings change. A positive composite gain cannot be reported as better cancer control or better survival unless those components also support it.

No clinical non-inferiority or safety claim follows from these synthetic comparisons. Real utility weights, worthwhile-benefit margins and outcome definitions require a separate review. Pathologic response is descriptive where modeled, not a guarantee of cure. [FDA pCR guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/pathological-complete-response-neoadjuvant-treatment-high-risk-early-stage-breast-cancer-use)

## 6. Inputs needed before the fictional prototype

**No real patient dataset is required to implement a transparently fictional first version.** It does require a complete, auditable input specification; missing empirical evidence must remain labeled as an assumption.

| Required input | Contents | Current status |
| --- | --- | --- |
| Scope/decision sheet | D1–D8, complete action/continuation contract | Working defaults recorded; professor choices and technical specifications remain |
| State/event dictionary | Variables, types, units, ranges, observed versus latent status, event and availability timestamps | To write |
| Population recipe | Joint distribution of burden, function, sensitivity, susceptibility and recovery; correlations | To specify as fictional |
| Persona specification (new 30 Oct) | Attribute list and levels, dependency-graph tables, persona-to-trait tables, role grid per world, observed/noisy/hidden status | To specify as fictional (Section 3A) |
| Transition specification | Response, toxicity, recovery, local treatment, recurrence and death equations/tables | To specify as fictional; no fitted parameters claimed |
| Parameter ledger | Value/distribution, units, rationale, evidence status, uncertainty range and linked transitions | To write; every first-version clinical-effect parameter must be marked fictional unless documented otherwise |
| Observation/assignment specification | Measurement timing/noise, availability, treatment randomization and fallback | To freeze |
| Hand-built examples | Cases covering response, toxicity, recovery, progression, recurrence, missing assessment and death | To define before generator QA |
| Evaluation specification | D9–D12, comparators, metrics, seeds and numerical tolerances | Required before comparative runs |

Background literature can inform the shape of a mechanism without validating its numerical parameters. Do not select a parameter because it makes TreatmentRx outperform its comparator. Maintain the null and adverse worlds even if they produce no advantage.

## 7. Data needed before clinical calibration

This is a distinct workstream. Start with dictionaries and a feasibility extract, not a bulk imaging/genomics download. No suitable linked cohort has been accepted for this revised first-version contract.

### Minimum linked records

| Data package | Required fields and timing | What is blocked if absent |
| --- | --- | --- |
| Eligibility/context | Patient/site ID, subtype/stage, diagnosis and treatment start, prior therapy, era, source inclusion rules | Defining the target and transport population |
| Decision-time health | Relevant toxicity/lab measure, response and function, with baseline and pre-landmark values and result-availability times | Calibrating the policy's observations and confounding model |
| Actual exposure | Treatment components, administered dose/unit/date, schedule, holds/reductions and their reasons; dispensing separately | Dose/intensity comparisons; prescribed dose alone is insufficient |
| Serial response | Assessment method, result, assessment and availability dates | Response dynamics and decision-time information |
| Serial toxicity/recovery | Event type/grade, onset/resolution, repeated function and observation schedule | Timing of susceptibility, recovery and harm |
| Local/postoperative treatment | Surgery/pathology/residual disease and subsequent treatments/dates relevant to the fixed pathway | Continuation and residual-risk calibration |
| Follow-up | Recurrence type/date, death/date, last known alive, observation gaps and missingness reasons | Recurrence, survival, censoring and the horizon endpoint |
| Treatment-choice context | Feasible alternatives, rationale and relevant prescribing factors before the decision | Credible observational treatment comparisons |
| Independent validation | Compatible outcomes from separate patients/site/time period, reserved before calibration | External validity claims |

A monthly or annual survey cannot identify a daily recovery process without additional assumptions. Either align the model's resolution to the evidence or retain the fine-scale process as a sensitivity model. Quantify eligible patients, event counts and action-by-history support; a large overall N does not solve sparse treatment comparisons.

Lifestyle/access fields are **not prerequisites for the core fictional experiment**. Before calibrating the adherence world (W3) against real data, obtain dated attendance, transport/access measures, preceding symptoms, actual treatment delivery and reasons for missed visits. Distinguish access failure, intolerance, clinician-directed holds and patient choice. Rich diet, sleep, smoking, alcohol and preference models remain deferred.

### Source-to-parameter evidence matrix

For each candidate source, record exact variable names, units, frequency, pre/post-decision availability, eligible N, event counts, missingness, subtype/era, overlap with other sources, license/access status, and the parameter it can inform. Mark a field `verified`, `absent` or `not yet inspected`. No acquisition or approval is implied by a catalog listing.

Use one anchor cohort that links as many required dimensions as possible within patients. Supplement it with specific external components only under stated transport assumptions. Never combine unrelated people's lifestyle and response records to create a supposedly observed trajectory.

### Intervention evidence, separate from prediction evidence

| Relationship to estimate | Evidence required | If insufficient |
| --- | --- | --- |
| Changing treatment intensity -> response/recurrence | Applicable comparative evidence or justified causal identification and support | Keep treatment effects hypothetical; no real policy superiority claim |
| Delivered exposure -> toxicity | Exposure records, timed adverse events and relevant susceptibility factors | Narrow the exposure claim or remain synthetic |
| Treatment/toxicity -> function and recovery | Repeated linked function/toxicity/exposure with appropriate adjustment | Use structural alternatives; do not treat correlation as intervention truth |
| Access/support change -> attendance/exposure | Evidence for the specific intervention and setting | Descriptive modeling or hypothetical zero/alternative effects |

Matching survival or response rates under usual care does not validate what happens under a different policy. Retain multiple parameter/structure configurations that fit observed targets when they are not distinguishable, and evaluate how their recommended policies differ.

## 8. Resource priorities, reduced to the first question

These are candidate uses, not accepted datasets. Descriptions draw on the source checks in the October 23 plan and October 26 review; access, release contents and patient-level completeness still require verification. The broader inventory remains in [the longitudinal catalog](../../docs/BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md); previously audited gaps are in [the field audit](../../docs/BREAST_SOURCE_FIELD_AUDIT_20261020.md).

| Priority | Resource | Immediate task and limit |
| --- | --- | --- |
| 1 | Clinical collaborator: linked oncology/infusion/pharmacy, pathology and patient-report records | Ask which required fields can be linked at the proposed decision. This is the best route to resolving the full exposure–toxicity–recovery requirement, but availability is unestablished |
| 2 | [I-SPY2 / TCIA](https://www.cancerimagingarchive.net/collection/ispy2/) | Audit clinical/response tables for a compatible subtype/pathway before images. Response data alone do not calibrate intensity changes, access or functional recovery |
| 2 | [CANTO](https://www.unicancer.fr/fr/programmes/etude-canto/) | Inspect access and repeated toxicity/function definitions and frequency. Clinical-era and measurement-resolution compatibility need assessment |
| 2 | [NCTN/NCORP archive](https://dctd.cancer.gov/research/networks/nctn/data-archive) or [Vivli](https://vivli.org/resources/faqs/) | Identify a specific trial relevant to the chosen action, rather than treating the portal as evidence. Check actual arms, exposure, outcomes and terms |
| 3 | [Pathways](https://thepathwaysstudy.org/study_description) | Later lifestyle/access/survivorship extension; not a mandatory dependency for core version 1 |
| 3 | [After Breast Cancer Pooling Project](https://pmc.ncbi.nlm.nih.gov/articles/PMC3169084) | Four pooled survivor cohorts (LACE, WHEL, NHS, SBCSS; 18,314 cases diagnosed 1976–2006) for lifestyle–outcome associations that can shape persona role scenarios. Observational; no access route identified; contact the investigators |
| 3 | [START trial](https://pure.athabascau.ca/en/publications/effects-of-aerobic-and-resistance-exercise-in-breast-cancer-patie/) and similar exercise trials | Randomized evidence that exercise during adjuvant chemotherapy can change delivered dose (completion was a secondary, exploratory outcome). Informs the adherence-driver role, not tumor biology |
| Reference | [MatrAIx-Persona-8B](https://github.com/MatrAIx-ai/MatrAIx-Persona-8B) | Schema and dependency-graph design reference only (Section 3A). General-population personas, no clinical fields, research-only data license; not a patient data source |
| 3 | [SEER](https://seer.cancer.gov/data/) | Optional population/survival context; not longitudinal dose/recurrence calibration |
| Deferred | I-SPY1, SEER–Medicare, GENIE BPC, MSK-CHORD, NHANES, TCGA-BRCA | Revisit only for an explicit remaining parameter or validation need; see existing catalog and field audit |

Clinical definitions/resources for later calibration: reviewed institutional pathway and [NCI PDQ](https://www.cancer.gov/types/breast/hp/breast-treatment-pdq); [DailyMed](https://dailymed.nlm.nih.gov/dailymed/) and selected trial protocols for named drugs; [CTCAE](https://dctd.cancer.gov/research/ctep-trials/for-sites/adverse-events) and [PRO-CTCAE](https://healthcaredelivery.cancer.gov/pro-ctcae/) for distinct clinician/patient symptom definitions; one coherent function instrument from [EORTC](https://qol.eortc.org/questionnaires/) or [PROMIS](https://www.healthmeasures.net/explore-measurement-systems/promis/obtain-administer-measures), respecting versions, scoring and permissions. Do not require every instrument or detailed PK study for the fictional core.

Minimal people/resources: a methods/statistics lead and simulation engineer, plus breast-oncology review for the intended clinical context. Add data stewardship for patient records and pharmacology review before named-drug dose research. Patient/nursing input improves symptom portrayal. Use CPU-first local development for synthetic data, approved storage for protected records and the existing core runtime conventions. No GPU, LLM service, paid cohort or new mandatory dependency is needed to begin the fictional prototype.

## 9. Evaluation: a small, falsifiable experiment

Use aims, data-generating mechanisms, estimands, methods and performance measures explicitly, following the [ADEMP framework](https://pmc.ncbi.nlm.nih.gov/articles/PMC6492164/).

### World sequence

1. **W0: no useful personalization.** Every persona attribute is inert or prognostic only; no observed characteristic changes the best feasible action at either decision. The method should not invent benefit.
2. **W1: constitution changes the benefit–harm balance.** Observed attributes (age band, comorbidity, fitness) act as effect modifiers through susceptibility and recovery. Include parameter alternatives where lower intensity or standard adjuvant loses disease control.
3. **W2: imperfect observation.** Same biology with prespecified measurement noise, delay or missingness, and the reporting-style bias. Change one mechanism at a time first; combined degradation is optional after these effects are understood. Evaluate fallback and information loss.
4. **W3: lifestyle and adherence.** Access, support and activity drive attendance and delivered exposure; no direct access-to-tumor or lifestyle-to-recurrence effect.
5. **W4: hidden constitution.** As W1, but fitness is hidden from the policy. Measures what an unobserved modifier costs.

The core is W0–W3 (revised 30 Oct: lifestyle is no longer optional, because it is the point of the persona layer); W4 is the first robustness world. Death and loss to follow-up, confounded (observational) assignment, site shift and multiple subtypes are later extensions. Training assignment is randomized among feasible actions in the core; this deliberately does not establish validity for confounded clinical records.

### Comparators and information

Use the fixed reference (continue intensity, standard adjuvant) with common safety modifications, always-lower and always-escalate feasible policies, a simple observed response/residual-disease rule, and one regularized expected-outcome learner fitted backward over the two decisions. The learner predicts `R24` under each feasible action from available history, using prespecified action-by-observation and action-by-persona interactions. Choose the larger predicted value; freeze tie, unsupported-history and fit-failure fallbacks before evaluation. Specify remaining features, penalty and any tuning rule in the study contract.

Add the existing terminal learner library and Stack-11 (revised 30 Oct). They currently require exactly four decisions and the terminal-benefit history format, so they need a two-decision adapter that maps the observed breast history onto their features, plus an endpoint and feature audit and tests, before they are used. Do not import an RA target. This is where the persona layer meets the professor's gate: if patients of different constitution are best served by different learners, stacking has room to beat every single learner, and the hidden-constitution world shows what that costs when the key attribute is unseen.

Compute a same-observed-history benchmark in a declared finite policy class. A hidden-parameter oracle is optional and separately labeled; its advantage is not attainable from the exported data. The primary policy includes fallback, not just its argmax among supported cases. With two binary decisions, every policy can be valued on shared draws along all four action paths per simulated patient (the particle-tree method of the terminal track), which makes paired comparisons exact for a given set of draws.

### Partitions, uncertainty and size

- Review 20–50 hand-built traces. Start development with 1,000 training patients per replicate, 20 replicates per core world and approximately 10,000 independent evaluation patients per frozen-policy comparison. These are engineering defaults, not power calculations; 20 replicates cannot precisely characterize rare failures or interval coverage.
- Use the pilot to choose final replications and evaluation size. Add a second training size only if sample-size sensitivity is a study question. Increasing evaluation patients reduces scoring error; it does not remove variation from fitting a policy on finite training data.
- Separate training, any model selection and final evaluation patients/seeds. Final worlds, policies and parameter settings must be fixed before their comparative outcomes are inspected.
- Evaluate policies on shared exogenous draws where valid, with precision computed for the paired contrast. The pairing is a simulation coupling, not observed individual counterfactual evidence.
- Target a paired frozen-policy Monte Carlo SE no greater than 0.001 on the R24 scale, relative to the proposed worthwhile mean gain of 0.01. Freeze the independent evaluation size/precision rule using pilot results. If precision is inadequate, report inconclusive rather than silently rerunning seeds until significance appears.
- Distinguish outcome randomness, finite-training-sample variation and uncertain model parameters/structures. A Monte Carlo interval for a frozen policy in a fixed world is not a clinical prediction interval or evidence of calibrated patient-level treatment effects.
- Retain failures and all planned worlds. Report gains/losses by prespecified baseline susceptibility/recovery groups and fallback usage; avoid survivor-only subgroup claims.

## 10. Implementation sequence and acceptance checks

Keep the default breast route closed, existing studies unchanged and the new work opt-in. Reuse TreatmentRx's `simulation/population/streams.py` and exact-world testing patterns; the sub-project depends on the main package only for those streams. Existing RA observation/feature filters are not breast models.

| Step | Deliverable | Acceptance check |
| --- | --- | --- |
| 0 | Decision register, dictionaries, parameter ledger and finite-world specification | Relevant D1–D8 fields complete; each numerical mechanism labeled fictional or sourced |
| 1 | Small finite one-decision fixture | Exhaustive enumeration agrees with a separately implemented reference within a frozen numerical tolerance; all policies share eligibility and safety rules |
| 1b | The same fixture with the second decision (revised 30 Oct) | Exact backward recursion over both decisions agrees with exhaustive enumeration of all four action paths |
| 2 | Eight-combination cohort generator, then the persona layer on top; fixed-care rollout; continuous traits deferred | Hand-reviewed edge cases pass; reproducible IDs, unit/state checks, no future-data leakage, no impossible transitions; all Section 3A role-adherence tests pass, and the all-inert persona world reproduces the eight-cell reference exactly |
| 3 | Observed export and rule/learner comparison in W0–W3, then W4 | Endpoint-compatible adapter for the regularized learner and for the existing library and Stack-11; D9–D12 frozen; independent paired evaluation reaches its precision requirement or is reported inconclusive |
| 4 | Tables and sampled narrative templates | Every statement derives from the correct patient's observed event history; disabling templates changes no numerical output |
| 5, separate | Optional extension worlds (death and loss to follow-up, confounded assignment) or clinical feasibility report | No automatic promotion to clinical calibration; additional inputs/evidence explicitly checked |

**Demo status (2026-10-30).** A working-defaults demo implements most of Steps 1b–2 and the policy side of Step 3, with fictional parameters and nothing frozen. It is a self-contained sub-project in `breast_patient_agent/`: the `patient_agents` package (persona, world, engine, policies, exports, narratives, demo), its tests and these documents; see `breast_patient_agent/README.md` for how to run it. It has:
- persona agents drawn from the declared dependency graph;
- worlds W0–W4 and the two decisions;
- exact policy values, checked against an independent forward reference to about 1e-15;
- the best same-information policy and a privileged oracle;
- sampled patients that agree with the exact values within Monte Carlo error;
- deterministic patient stories;
- role-adherence and observed/truth boundary tests.

Not yet built:
- a separate one-decision fixture (Step 1);
- the all-inert persona check;
- an exact value for U (sampled only);
- the library and Stack-11 adapter.

Under these fictional parameters the best same-information policy raises R24 from 0.490 to 0.535 in W1, and hiding fitness (W4) costs only 0.0003, because activity and reported symptoms stand in for it. None of these numbers is evidence.

**Learning from data (2026-10-30, working defaults, not frozen).** `datasets.py` adds two logging clinicians, randomized 50:50 and a confounded standard of care that uses only recorded fields with every action kept at 10% or more; records carry only observed fields and the logged propensities. `learners.py` is a ridge-penalized backward Q-learner (linear, every history feature interacted with the action, penalty by 5-fold CV), and `learning.py` values each learned policy exactly. Over 20 training cohorts per cell, regret against the best same-information policy was:

| N | W0 | W1 | W2 | W3 | W4 |
| --- | --- | --- | --- | --- | --- |
| 1,000, randomized | .017 | .011 | .015 | .013 | .012 |
| 1,000, standard of care | .015 | .016 | .017 | .016 | .016 |
| 4,000, randomized | .010 | .006 | .007 | .007 | .006 |
| 4,000, standard of care | .012 | .010 | .009 | .008 | .009 |

The learned policy beat the fixed reference in every cohort of W1–W4, but at N = 1,000 it beat the simple observed rule in at most 1 of 20 cohorts in each of W1–W4, and at N = 4,000 in at most 4 of 20. The simple rule already captures about 90% of the available gain (0.531 of 0.535 in W1), leaving 0.004 of headroom above it. In W0, where the fixed reference is optimal, learning costs 0.010–0.017. In W1–W4 the confounded clinician's data cost a further 0.001–0.005 of regret. As configured, this world rewards the obvious rule and leaves little room to tell learners apart; a world meant for the learner-combination gate needs more headroom above the simple rule.

**Headroom worlds: targets fixed before tuning (2026-10-30).** Two worlds are added for the learner-combination gate; W0–W4 stay unchanged. H1 has every modifier visible; H4 has the same mechanics with fitness hidden. They keep W1's mechanics and add two declared, fictional mechanisms:
- *Who benefits from escalation.* For high residual risk, escalated adjuvant helps tumors that responded poorly before surgery (low sensitivity) much more than those that responded well. Sensitivity is never observed; the decision-1 scan response is its proxy, so the right stage-2 choice depends on decision-1 and decision-2 observations together.
- *Who is harmed by escalation.* Escalated adjuvant adds lasting function decline for patients with high toxicity susceptibility or slow recovery. Those traits follow age, comorbidity, fitness and activity, so the right choice also depends on the persona.

Targets, all computed exactly, before any learner is run:

| | Target | Why |
| --- | --- | --- |
| T1 | H1: best same-information policy beats the simple observed rule by at least 0.020 | Twice the plan's gain worth detecting (D10), so the gap is not just learner noise |
| T2 | H1: best same-information policy beats every fixed policy by at least 0.030 | Personalization pays overall |
| T3 | Best same-information value in H1 minus that in H4 at least 0.010 | Hiding fitness has a real cost |
| T4 | H1: the best persona-blind policy (observations only) is at least 0.010 below the best same-information policy | The headroom needs the persona, not only the observations |

Guardrails: W0–W4 values unchanged; tumor sensitivity still independent of the persona; H1 and H4 pass the forward-reference check. At most three tuning rounds; every round's parameters and results are recorded here. If the targets are not met after round three, the shortfall is reported and the worlds are not used for the gate.

**Headroom rounds and outcome (2026-10-30).** Escalation benefit is the recurrence multiplier for high risk with low sensitivity (high sensitivity and low risk stayed at .95); harm is the extra function decline per adjuvant step.

| Round | Benefit | Harm: susceptible / slow | T1 (≥.020) | T2 (≥.030) | T3 (≥.010) | T4 (≥.010) | Privileged − best |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | .35 | .20 / .10 | .0052 | .0345 | .0007 | .0022 | .0100 |
| 2 | .35 | .30 / .30 | .0119 | .0237 | .0032 | .0064 | .0123 |
| 3 | .25 | .15 / .45 | .0145 | .0284 | .0057 | .0095 | .0138 |

**The targets were not met.** Round 3 is kept in code (H1, H4) with the ledger marked accordingly; by the rule above, these worlds are not used for the learner-combination gate. W0–W4 are unchanged, and both H worlds pass the forward-reference check (2e-15).

Why the ceiling is low: even the privileged oracle gains only .044 over the fixed reference in H1. Escalation matters only for patients with residual disease. Function has three levels, fast recoverers undo most harm during follow-up, and a single preoperative scan is a weak proxy for sensitivity. Two binary decisions on this endpoint leave little to personalize. Raising harm moved value from the best policy to the fixed ones, so T1 and T2 trade against each other.

Descriptive only, not the gate: the ridge backward Q-learner at N = 1,000 (20 cohorts) had regret .015–.017 in H1 and H4, about equal to the whole headroom. It beat the simple rule in 9/20 (randomized) and 5/20 (standard of care) H1 cohorts. Its contrast is additive in the history, so it cannot represent the residual-by-persona interaction that drives the headroom.

Options, for discussion rather than more tuning: more decisions, as in the professor's four-visit design; a finer function scale; or a decision that affects every patient.

Proposed minimal files (the demo implements most of `patient_agents/`; the study runner and world configuration remain to do), all inside the `breast_patient_agent/` sub-project:

```text
patient_agents/
  contracts.py      state, action, event and observation definitions
  persona.py        attribute schema, dependency-graph tables and role grid
  world.py          population, transitions and common care rules
  engine.py         time/event handling and rollouts
  exports.py        observed histories; evaluator-only truth kept separate
  narratives.py     deterministic rendering, added last
  study.py          the prespecified study runner (to do)
config/
  breast_agent_world_v1.json
```

Record numerical thresholds in the study configuration before execution: exact-reference agreement, time-step agreement in a continuous version, simulation precision, meaningful synthetic gain/loss and subgroup reporting tolerances. They are not clinical acceptability thresholds. Do not declare passing merely because code runs or a favorable narrative looks realistic.

For eventual calibration, add independent checks of component models, joint trajectories, subgroup/time calibration and intervention evidence. Calibration data must not also be presented as independent validation. [ISPOR–SMDM validation guidance](https://www.ispor.org/publications/journals/value-in-health/abstract/Volume-15--Issue-6/Model-Transparency-and-Validation--A-Report-of-the-ISPOR-SMDM-Modeling-Good-Research-Practices-Task-Force-7)

Replace the earlier broad 4–8-week expectation with milestone-based estimates after the exact fixture and timing pilot. Data access and clinical calibration are separate schedules with no completion date asserted here.

## 11. Ready-to-start checklist and professor summary

### Professor decisions for the next meeting

These are the choices that still need substantive input; none is marked approved. The separate [brief checklist](BREAST_PATIENT_AGENT_PROFESSOR_CHECKLIST_20261026.md) is formatted for the meeting.

- [ ] **Aim (D1):** Is a fictional methods result sufficient for version 1?
- [ ] **Population (D2):** Use the provisional stage II–III HR-negative/HER2-positive context, or choose another setting with stronger scientific/data fit? Identify a breast-oncology reviewer.
- [ ] **Decisions (D3–D4):** Are two decisions the right questions: intensity 1.0 versus 0.75 after interval 2, then standard versus escalated adjuvant after surgery, informed by residual disease? Or change the contrasts/timing?
- [ ] **Outcome (D5):** Keep the terminal 24-month recovery score R24 as primary, with recovery status and function-weighted event-free time reported, or prioritize disease control with separate function/toxicity constraints? Approve the event set, function interpretation and recovery threshold.
- [ ] **Persona roles (D13):** Which constitution and lifestyle roles matter most to test? Proposed first: a hidden effect modifier (fitness) and an adherence driver (access and support).
- [ ] **Learners (D9):** Test the ensemble gate (existing library and Stack-11) on this world as well as the simple learner?
- [ ] **Success and harm (D10):** Keep 0.01 on the R24 scale as the gain worth detecting? Specify acceptable overall/subgroup losses and disease-control trade-offs before evaluation.
- [ ] **Data route (Section 7):** Name a clinical collaborator/anchor source to audit in parallel, or explicitly keep this phase methods-only without a clinical calibration schedule.

The team can prepare D6–D8, D11–D12 and the D13 tables within the agreed scope. Exact transition values, observation errors, safety/fallback thresholds, learner settings, final sample sizes and verification tolerances remain work to complete; professor endorsement alone does not make the generator ready.

### Fictional prototype prerequisites

- [ ] One-page intended claim and population/context, with D1–D8 and D13 recorded.
- [ ] Exact two-decision, feasibility, fallback and fixed-continuation contract, with the one-decision fixture as its first stage.
- [ ] Persona specification: attributes, dependency tables, persona-to-trait tables, role grid and role-adherence tests.
- [ ] One primary endpoint and its event set, function mapping and horizon.
- [ ] Minimal causal diagram, state dictionary and synthetic joint population recipe.
- [ ] Complete parameter/transition and observation/assignment specifications.
- [ ] Edge-case traces and an exact-reference verification plan.

### Comparative-study prerequisites

- [ ] D9–D12: comparator definitions, one compatible learner and required precision.
- [ ] Untouched evaluation seeds/patients, fixed world configurations and failure accounting.
- [ ] Prespecified primary/secondary tables and limits on the claims.

### Clinical-calibration prerequisites, not blockers for a fictional fixture

- [ ] Exact subtype, regimen, care setting and clinical decision reviewed.
- [ ] Linked exposure, response, toxicity, function and follow-up fields verified.
- [ ] Adequate treatment-by-history support and event counts documented.
- [ ] Intervention evidence separated from prognostic associations.
- [ ] Access/ethics/data-use requirements resolved and independent validation reserved.
- [ ] Missing parameters handled through narrower scope or explicit uncertainty, not invented clinical values.

**Professor summary (revised 30 Oct):** We propose a fictional methods study of patients who differ in constitution and lifestyle. Each patient has a structured persona (age band, comorbidity, fitness, activity, access and support, symptom-reporting style) whose attributes act through declared roles: affecting toxicity susceptibility and recovery, adherence, or only what is reported. A null world and a hidden-attribute world are always included, and no language model generates events. A provisional stage II–III HR-negative/HER2-positive context keeps the clinical question narrow. Each patient follows several care phases with two decisions: intensity 1.0 versus 0.75 after two of six abstract intervals, then standard versus escalated adjuvant after surgery, informed by residual disease. The core world follows your simple-world advice: no death or censoring, N = 1,000, and a terminal 24-month recovery score, so we can also report who recovers. We compare simple policies, one regularized learner, and the existing learner library with Stack-11, which tests your ensemble gate on a breast-flavored population. These are working defaults, not clinical claims. We need your input on the aim, population, decisions, endpoint, persona roles, benefit–harm trade-offs and a possible data collaborator. Real linked patient records are needed for later calibration, not the initial fictional fixture.
