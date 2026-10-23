# TreatmentRx discussion outline — English

Review date: October 23, 2026. Repository snapshot: `9757b81`.
Audience: principal investigator, biostatistics professor, breast-oncology collaborator and data custodian.
Companion: [English–Chinese version](TREATMENTRX_DISCUSSION_OUTLINE_BILINGUAL_20261023.md).

This outline reflects inspected code, protocols and stored results. It distinguishes implemented software, completed simulation evidence, draft designs and unresolved decisions. The research studies were not rerun for this review.

## 1. Opening: what the project currently is

**Suggested opening statement:**

> TreatmentRx is a research framework for sequential treatment-policy learning and evaluation. Our primary question is when sharing treatment-effect parameters across decision stages improves reliability under patient heterogeneity, model misspecification and population change. We also investigate whether a learned combination of complementary algorithms improves policy value. Breast cancer is the intended clinical application; its workflow is currently closed pending scientific, data and implementation requirements.

- The six-layer software architecture exists. Its executable patient-level reference is the legacy rheumatoid-arthritis (RA) workflow.
- Breast cancer became the **only default registered disease on October 22**, with status `target_closed`. Registration does not mean it can score a patient.
- The default registry currently reports **17 open gates**: 12 unresolved clinical decisions, three undocumented reviewer records, approval-authenticity verification and the absence of a breast workflow implementation.
- New research includes a pooling-strength study, a mechanism probe, an ensemble headroom screen and a completed learned-weight Stack-11 study.
- No eligible longitudinal breast treatment cohort has been integrated. There is no clinically validated breast recommendation, autonomous prescribing, online learning or LLM-based decision agent.

**Discussion prompt:** Is the main paper about the conditions favoring parameter sharing, about learning ensemble weights, or a coordinated program with separate primary claims?

## 2. Current architecture

```text
PATIENT-LEVEL INTERFACE
FHIR-style Bundle / PatientRecord
  -> parse and resolve disease
  -> readiness check
       Default breast target: stop with open gates; no model scoring
       Explicit legacy RA: run the six-layer reference below

L1 Data -> L2 Estimation -> preliminary feasible-action filter
        -> L3 Decision -> L4 Safety -> L5 Explanation -> L6 Feedback
        -> Recommendation + provenance + audit receipt

OFFLINE RESEARCH
Frozen protocol + seeded simulator
  -> observed trajectories -> patient-level fitting / CV / selection
  -> freeze or refit the selected policy
  -> independent policy evaluation -> stored records and summaries
     Simulator truth is available only to evaluation/reference calculations.

DATA / FUTURE BREAST APPLICATION
SEER / TCGA context + GENIE / MSK dictionaries
  -> cohort feasibility and clinical specification
  -> breast history, endpoint and action adapters [not implemented]
  -> reviewed breast workflow [not available]
```

The orchestrator controls execution order; statistical and clinical logic lives in the corresponding layers. The HTTP service is transport. Research modules are separate from the serving path. The seven proposed virtual-population responsibilities are simulator components, not seven additional operational agents.

Core contracts: `PatientRecord` / `StageRecord` -> `PatientState` -> `RegimeEstimate` -> `Decision` -> `SafeDecision` -> `Recommendation` -> `FeedbackReceipt`.

## 3. Layer-by-layer discussion

| Component | Implemented current state | Limitation / missing item | Discussion decision |
| --- | --- | --- | --- |
| Registry and orchestration | Breast-only default, live readiness checks, unknown diagnoses rejected. Explicit `legacy_ra()` / `serve --legacy-ra` retains the RA reference. | Breast has no action menu, estimand, model, safety library or workflow factory. The input may be parsed before the readiness rejection. | What evidence and implementation are required to open a research-only breast workflow? |
| **L1 — Data and history** | Limited FHIR ingestion; RA contract; stage construction; measured/available timing; leakage checks; switching and event annotations; handcrafted features. A separate breast research-record checker exists. | No GENIE/MSK patient-data adapter, reviewed breast line builder or accepted cohort. Structural validation does not establish clinical eligibility or confounding control. | Fix population, time zero, allowable history and source-specific temporal rules. |
| **L2 — Estimation** | Legacy Q-Pooled and dWOLS-Shared; incompatible immediate-response dWOLS excluded before the final stage. Offline: shared/stage-specific Q, a nine-penalty pooling grid plus shared endpoint, and an 11-learner library. | No breast-trained model. Current studies use fictional outcomes and mostly known randomization. Survival modules exist but are not an integrated breast endpoint. | Choose the primary estimator comparison and endpoint; decide which nuisance/continuation models need new validation. |
| **L3 — Decision and uncertainty** | Legacy `PolicyScoreEnsemble`, simultaneous comparisons, candidate set and benefit threshold. Offline CV argmax/one-SE pooling selection; learned contrast stacking and weighted voting. | Legacy weights are heuristic, not Bayesian posterior probabilities. Stack-11's overall gate failed. Selected CV score errors do not provide calibrated clinical intervals. | Primary comparator, loss margin, interval target, multiplicity and whether the clinical output may abstain. |
| **L4 — Safety and feasibility** | Legacy composite drug/dose/route filtering, lab freshness, contraindication and block/review rules. No automatic promotion of an unsafe leader's runner-up. | RA rules cannot serve breast patients. No reviewed oncology safety catalog, toxicity endpoint or dose-response evidence. Statistical value loss is not clinical toxicity. | Define feasible regimens, required labs, toxicity handling and the clinician fallback. |
| **L5 — Explanation and memory** | Deterministic recommendation text, clinician/patient summaries, prototype evidence retrieval and episodic memory. Memory cannot change statistical outputs. | No LLM calls or independent planning agents. No verified oncology evidence library or complete permission-controlled communication/preference profile. | Keep deterministic rendering first; specify evidence provenance and any later presentation-only persona work. |
| **L6 — Feedback and evaluation** | Separate audit, action-policy and human–agent tracks; research studies, stored seeds/provenance, overrides and validation ladder. Automatic retraining disabled. | In-memory feedback is not a durable clinical outcome system. No real-world clinician-action/outcome loop or prospective evaluation. | Define actual actions/outcomes to collect, independent evaluation roles and rules for later model updates. |
| Simulation and population support | Exact finite-state references for the sharing study; particle-based terminal evaluations; seeded demographic utilities; fictional one-decision breast fixture. | Breast mechanistic simulator remains a draft; demographics do not identify clinical effects. General early-stage conditional-reference precision remains unresolved. | Decide whether a new mechanistic simulator is needed for the first paper or should follow the methods study. |

## 4. Workflows to explain at the meeting

### A. Current patient request

1. Parse the record and resolve its disease.
2. The default breast route returns its open gates and stops before any scoring layer runs.
3. Only an explicitly selected legacy RA workflow continues: validate history -> estimate compatible targets -> filter feasible alternatives -> make the statistical decision -> apply safety -> compose explanation -> record feedback.
4. A public treatment recommendation exists only for `RECOMMEND`; a diagnostic top score is not an action recommendation. Feedback does not automatically refit the model.

### B. Parameter-sharing study

1. Generate four-decision synthetic cohorts with controlled immediate-effect stage heterogeneity (`kappa`), an omitted interaction and sample size.
2. Fit the same Y-tailoring basis over nine departure penalties `{0.1, 1, 3, 10, 30, 100, 300, 1000, 3000}`, plus an exactly fitted shared model; report backward stage-specific Q separately.
3. Use five patient-level folds to choose pooling by sequential policy-value scores; CV argmax is the frozen primary selector and one-SE is secondary.
4. Evaluate each fitted policy by exact finite-state recursion, including a prespecified shifted baseline population. Truth does not choose the deployable selector.
5. Report regret, value differences, loss frequency, selected penalties and descriptive selected-score coverage.

### C. Learned Stack-11 study

1. Use N=1,000, observations at months 0/6/12/18/24, four decisions, two actions, B24 benefit, known randomization, no death/censoring.
2. Fit 11 learners: stage/shared Q with X or Y, pooled Q with Y, nonlinear Q, random-forest Q, shared/pooled nonlinear Q, boosted Q and a DR forest.
3. Search 854 nonnegative weight vectors using two repeats of five-fold patient-level CV. Stacking takes the sign of the weighted treatment-contrast sum; voting combines action choices.
4. Score each candidate's complete policy using policy-specific fitted-Q evaluation and sequential augmentation. Refit learners on all 1,000 patients and apply the selected weights, shared across stages in this study.
5. Evaluate on separate 8,000-particle assessment trees. Simulator-selected combinations use a different selection tree and are references only.

**Interpretation boundary:** learners' intermediate contrasts may use different learned continuations. Stack-11 can use them as inputs to a policy construction rule evaluated on common B24 value; their weighted sum is not automatically one identified patient-level causal contrast or a calibrated confidence interval.

## 5. Evidence to present, with its limits

| Study | Verified/documented status | Discussion meaning |
| --- | --- | --- |
| Sharing development | 320/320 datasets; 20 per cell; zero reported failures; exact policy values. Four of eight predictions held. | A sharing-versus-separate crossover appears and moves with N. CV recovers 58–99% of the sharing-to-hindsight gap in the stronger-heterogeneity cells studied. Development evidence. |
| Sharing mechanism probe | 84 large-N fits and 480 fresh datasets; zero reported failures; six predictions held. | Supports a structural interaction between omitted modifiers and the cost of sharing. N=40,000 approximates a large-sample regime; it does not eliminate all estimation error. |
| Sharing confirmation | Manifest frozen for 4,540 datasets / 24 cells; marked not launched; expected output directory absent. | CV argmax and the 0.25 H3 loss-frequency tolerance are already recorded. One small-N omitted-modifier cell is a prespecified likely failure. Decide launch and paper priority, not whether to hide that cell. |
| Headroom screen | 160/160 datasets; simulator-selected weights. | Stack-11 has approximately 0.022–0.060 mean headroom in four worlds. Vote-11 also qualifies in three worlds; “all voting has no room” is too broad. |
| Learned Stack-11 | 1,680/1,680 datasets; zero fit failures; **4/8 hypotheses rejected; overall gate failed**. One of five predictions held. | Positive average gains in four worlds, but the four non-inferiority tests did not pass. No universal superiority or clinical claim. |
| Breast engineering fixture | 80 fictional one-decision datasets; voting equals selected-single in 78/80. | Checks software boundaries; cannot test multi-stage sharing or establish breast efficacy. |

Stack-11 results reconstructed from the 1,680 stored records:

| World | Gain vs hindsight-best fixed learner | Gain vs CV-selected single | Prespecified result |
| --- | ---: | ---: | --- |
| Complementary | +0.02936 | +0.05321 | Superiority null rejected after Holm |
| Region specialists | +0.01807 | +0.03978 | Superiority null rejected after Holm |
| Stage specialists | +0.00419 | +0.02116 | Superiority null rejected after Holm |
| Nonlinear | +0.00371 | +0.01010 | Superiority null rejected after Holm |
| Shared | -0.01299 | +0.00212 | Non-inferiority not established |
| Delayed | -0.01082 | -0.00451 | Non-inferiority not established |
| Near ties | -0.00860 | +0.00131 | Non-inferiority not established |
| Stage varying | -0.01596 | -0.00012 | Non-inferiority not established |

These are synthetic benefit units. The hindsight comparator is chosen by the highest mean assessment value within each world; it is not a patient-level oracle. The CV-single comparisons are secondary summaries. Non-inferiority failure is not, by itself, proof of inferiority: the near-tie mean is inside the 0.01 margin, but its test did not establish non-inferiority.

### Points requiring careful interpretation

- **Numerical status:** `numerical_pass=false` for Stack-11. Two records exceed the three-MCSE oracle check: `near_ties/68` (+3.072 MCSE) and `stage_varying/49` (-3.144 MCSE). All direct-versus-vectorized checks pass. Stochastic exceedances are plausible across 1,680 checks, but disposition of the failures must be documented; “all numerical checks passed” would be false.
- **Reliability:** 11.9–27.6% of Stack-11 datasets lose more than 0.02 to their world's hindsight-best fixed learner. A mean gain does not establish a small loss tail. Selected CV scores are optimistic in every world.
- **Hypothesis wording:** the stored Holm calculation tests eight contrasts with retrospectively selected best-mean comparators. Review how this supports an “every individual learner” claim and any required comparator-selection/multiplicity treatment before publication. Changing the primary comparator requires a new prospective study, not relabeling this result.
- **Sharing terminology:** `kappa=0` makes the immediate treatment effect stage-invariant, not necessarily the full sequential Q contrast. At `(x,y,state,prior)=(-1,-1,-1,0)`, exact optimal-continuation contrasts are `[-0.399054, -0.403100, -0.415000, -0.450000]`. Describe the generator accurately or add a genuinely shared-Q control in a separately specified study.
- **Penalty interpretation:** the dial uses an unnormalized `X'X + penalty` fit; a fixed lambda weakens relative to the data as N increases. The smallest lambda is “least pooled,” not exactly unpenalized. Review a normalized-loss sensitivity to separate sample-size effects from effective regularization.
- **Coverage scope:** sharing-study naive selected-CV intervals are descriptive. Legacy RA frozen-policy inference results do not validate Stack-11 or breast intervals. Reliable interval coverage under the new primary question remains an open study aim.
- **Documentation:** the historical architecture document still describes RA-only default registration and an older ensemble name. `CLAUDE.md` still says learned Stack-11 is the next study, although it has finished. Use current code and stored results for the meeting. The unsent professor draft's claim that no data-driven method can pass a hindsight-best comparison is too absolute.

## 6. Data inventory and what we still need

| Resource | What is actually available here | What it cannot yet supply / required next evidence |
| --- | --- | --- |
| Synthetic methods cohorts | Complete simulated histories, known assignment and evaluation truth. | Breast disease validity, real confounding, real toxicity or clinical efficacy. |
| SEER breast summaries | Incident-population demographic marginals. | Decision-time joint population distribution; subtype sampling remains blocked by an unresolved table-total discrepancy. |
| TCGA-BRCA metadata | Selected research-cohort metadata; snapshot documents 1,098 cases. | A complete metastatic sequential treatment-choice cohort or US representativeness. |
| GENIE BPC breast | Public guide and variable synopsis audited; published cohort 1,130. | No patient-level breast cohort integrated. Need access, linkage, regimen-to-line rules, completeness and support. No administered doses; curated regimen PFS censors at the next regimen. |
| MSK-CHORD | Twenty released file headers audited, including dated ECOG, treatment, progression and marker schemas; original report lists 5,368 breast patients. | Eligible subgroup N is unknown. No administered doses in inspected schema. Audit sequencing-based time origin and future-leaking global stage/metastasis summaries. |
| Institutional collaborator / trial extract | No longitudinal extract supplied. | Dictionary and aggregate feasibility counts, then an appropriate patient-level extract; clinical annotations and permissions. |
| Breast mechanistic simulator | Draft virtual-population protocol. | No implemented simulator or calibrated parameter distribution; D1–D4 unresolved. |
| Communication profile / MatrAIx | Proposed presentation-only testing. | No implemented PCPP evidence/permission lifecycle or validated clinical probabilities. Optional, not a prerequisite for the methods paper. |

The 18 brain/CNS acquisition files and their cleanup archive were permanently deleted; breast resources and historical research records remain. Demographic calibration cannot create treatment effects or confounding information. MSK contributes to GENIE: demonstrate patient disjointness before calling them independent validation cohorts.

**Minimum data request to the collaborator/custodian:**

- Unique patient IDs, site/calendar period, eligibility, diagnosis and metastatic dates; de novo versus recurrent disease; reviewed treatment line.
- ER/PR/HER2 and other selected biomarkers, with specimen, measurement and result-availability dates; prior regimens and responses.
- Regimen components, start/stop dates, intended/received treatment, switching and discontinuation reasons; dose/unit/route/schedule if dose optimization is retained.
- Predecision disease burden, metastatic sites, ECOG, relevant organ function/comorbidity and recorded reasons for treatment choice; do not infer absence from missing fields.
- Dated response/progression, death, last known alive, follow-up contacts, toxicity and observation gaps; endpoint adjudication and missingness definitions.
- Aggregate eligible unique-patient counts by stage/action/history, later-stage retention, event counts, missingness/freshness, overlap across sources and candidate validation partitions. Total cohort N alone is insufficient.

## 7. Decisions to leave the meeting with

### Research decisions

| ID / priority | Decision | Current position / proposed discussion | Owner |
| --- | --- | --- | --- |
| R1 / P0 | Primary paper question | Recommend sharing reliability as the primary methods claim; Stack-11 as a separate aim or paper. Explicitly resolve the competition for confirmation effort. | PI + professor |
| R2 / P0 | Ensemble comparator and success criterion | Decide fixed learner, CV-selected single or best-in-hindsight benchmark. Retain all as secondary references; the completed gate remains failed. | Professor |
| R3 / P0 | Meaning of stability and safety | Define acceptable average loss and loss frequency; distinguish statistical loss from toxicity. Sharing confirmation already records its margins. | Professor; oncologist for clinical margins |
| R4 / P0 | Interval target and evaluation design | Prefer frozen learned-policy value and paired differences on independent audit patients first; specify training/selection uncertainty, failures, widths and coverage. | Professor |
| R5 / P1 | Confirmation and follow-up | Sharing confirmation is frozen, unlaunched. Resolve numerical/terminology caveats before publication; any altered method needs a versioned protocol and fresh seeds. | PI + professor |
| R6 / P1 | Meaning of new patients | Existing sharing study covers one baseline-distribution shift. Decide additional same-population validation, response-mechanism shifts and later refitting studies separately. | Professor |

### All twelve unresolved clinical protocol items

| ID | Item to decide | Main owner |
| --- | --- | --- |
| C1 | Population and eligibility; candidate HR+/HER2-negative metastatic setting remains provisional | Oncologist + professor |
| C2 | Treatment-line transition and whether at least two decisions are supportable | Oncologist |
| C3 | Time zero and assignment window | Oncologist + professor |
| C4 | Feasible action catalog and reference; regimen-only versus dose-specific scope | Oncologist |
| C5 | Endpoint, direction and horizon | Oncologist + professor |
| C6 | Progression, death, switching, discontinuation and other intercurrent events | Oncologist + professor |
| C7 | Confounding adjustment and observation/missingness model | Professor + custodian |
| C8 | Safety rules, required measurements and freshness | Oncologist |
| C9 | Primary comparator and acceptable loss | Professor + oncologist |
| C10 | Sample size and stage/action/history support | Professor + custodian |
| C11 | Data source and access | Custodian + PI |
| C12 | Development, selection, audit and final-evaluation partitions | Professor |

Also required: documented breast-oncologist, biostatistician and custodian reviews; verification of their authenticity; and an implemented breast workflow. Completing a checklist alone does not make the model ready.

**Virtual-population D1–D4:** fictional versus named/calibrated actions; regimen-line versus cycle-level decisions; allowed simulator dependencies; endpoint/horizon and toxicity treatment. These are separate from C1–C12 and should stay secondary unless simulation of breast mechanisms becomes a primary aim.

## 8. Recommended sequence and meeting outputs

1. **P0 — Agree on the scientific claim and evidence language.** Record R1–R4; retain the Stack-11 failed gate, two numerical flags and clinical closure. Write an objective results report without waiting for a preferred interpretation.
2. **P0 — Resolve breast feasibility.** Obtain a source-specific dictionary and aggregate eligible/support counts; choose one clinically defensible decision and identify whether a second is possible.
3. **P1 — Complete the selected methods study.** Decide whether to launch the existing sharing confirmation. Plan calibrated independent-audit inference and targeted robustness work; do not treat the current CV interval as the answer.
4. **P1 — Review simulation interpretation.** Address Q-contrast sharing, penalty normalization, common-continuation interpretation and numerical reference disposition through explicit follow-up analyses/amendments.
5. **P2 — Build breast adapters when the target/data are known.** Implement and test history, endpoint, action and safety components; start with an auditable retrospective research workflow.
6. **P3 — Consider mechanistic simulation and communication testing.** Keep clinical truth, observed histories and presentation profiles separate.

Suggested 60-minute agenda: current state (5 min), architecture/workflows (10), research evidence (15), clinical/data feasibility (15), decisions and owners (10), next deliverables (5).

Leave with: one primary claim; comparator and margins; interval target; confirmation decision; named clinical/data reviewers; a concrete data request; and a dated action list. No email was sent and no confirmation study was launched during this review.

## 9. Review evidence and source index

Review checks: 8 routing tests and 4 baseline/import tests passed. The Stack-11 summary was reconstructed from all 1,680 records and matched, excluding wall-time/worker annotations. Sizing-input checks passed. Live default capabilities returned `can_score=false` and 17 gates. No full regression suite was rerun; the repository advertises 1,586 tests, which is not a new pass claim.

- Architecture: [orchestrator](../src/treatmentrx/orchestrator/__init__.py), [registry](../src/treatmentrx/diseases.py), [historical architecture](TREATMENTRX_ARCHITECTURE_WORKFLOW_AND_PATIENT_SIMULATION.md).
- Sharing: [protocol](TERMINAL_SHARING_PROTOCOL_20261021.md), [results](TERMINAL_SHARING_RESULTS_20261021.md), [probe](TERMINAL_SHARING_PROBE_RESULTS_20261021.md), [confirmation](TERMINAL_SHARING_CONFIRMATION_PROTOCOL_20261022.md), [launch manifest](results/terminal_sharing_confirmation_manifest.json).
- Ensemble: [headroom](TERMINAL_HEADROOM_RESULTS_20261022.md), [family amendment](TERMINAL_HEADROOM_AMENDMENT_20261022.md), [learned-weight protocol](TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md), [stored summary](../artifacts/terminal-stack-learning-v1/summary.json), [unsent draft](PROFESSOR_NOTE_STACK_RESULTS_20261022.md).
- Breast: [clinical checklist](../examples/breast_focus_protocol_v1.json), [field audit](BREAST_SOURCE_FIELD_AUDIT_20261020.md), [data feasibility](BREAST_DATA_FEASIBILITY_20261020.md), [virtual-population draft](BREAST_VIRTUAL_POPULATION_PROTOCOL_20261021.md).
- Stack-11 summary SHA-256: `2d55ea1f08a0b9cc8bfe07e8014fd3296d68770d5864525582eb14b127c39634`.
- Stack-11 stored protocol SHA-256: `20eeb05230cccf015668b65987fbde25f6b6832b767cb7283ef2f7a6f40ea66b`.
