# TreatmentRx: Architecture, End-to-End Workflow, and Patient-Population Simulation

Current-scope addendum (2026-10-20): new application development is breast-focused.
The historical architecture below is retained; use the
[breast-focused protocol](BREAST_FOCUS_PROTOCOL_20261020.md) and
[implementation results](BREAST_FOCUS_IMPLEMENTATION_RESULTS_20261020.md) for the
current priority/gate state. The generic terminal-policy engine is a separate
methods benchmark, and no breast-cancer treatment workflow is registered.

Consolidated: 2026-10-07. Language: English. Intended readers: biostatisticians,
disease specialists, software engineers, data stewards and research collaborators.

This document combines the original six-layer TreatmentRx architecture, its
current executable workflows, and the revised patient-population simulation
design into one technical reference. It reflects source inspection and existing
study reports; this consolidation is not a new benchmark or clinical validation.
Original documents and source files are retained.

**TreatmentRx is research scaffolding, not a clinically validated medical device.**
Synthetic patients and fictional effects support software and statistical-method
evaluation. They do not establish treatment efficacy, clinical safety or national
representativeness. A research output labeled `recommend` is not authorization
to direct real patient care.

## Contents

1. [System purpose and current scope](#1-system-purpose-and-current-scope)
2. [Scientific targets and contracts](#2-scientific-targets-and-contracts)
3. [Overall architecture](#3-overall-architecture)
4. [The six operational layers](#4-the-six-operational-layers)
5. [End-to-end workflows](#5-end-to-end-workflows)
6. [Patient-population simulation architecture](#6-patient-population-simulation-architecture)
7. [Demographic evidence and available data](#7-demographic-evidence-and-available-data)
8. [Disease-specific simulation specifications](#8-disease-specific-simulation-specifications)
9. [Communication profiles and external persona testing](#9-communication-profiles-and-external-persona-testing)
10. [Worked sequential-treatment example](#10-worked-sequential-treatment-example)
11. [Evaluation, uncertainty and sample-size requirements](#11-evaluation-uncertainty-and-sample-size-requirements)
12. [Implementation priorities and release gates](#12-implementation-priorities-and-release-gates)
13. [Code map, commands and maintenance](#13-code-map-commands-and-maintenance)

## 1. System purpose and current scope

TreatmentRx is designed to use longitudinal patient history to compare treatment
strategies, quantify uncertainty, enforce a separate safety gate, explain the
result and retain feedback for governed evaluation. Its central statistical
question is not merely which treatment predicts the best next observation, but
which action has the greatest value under a specified future treatment policy.

Three distinctions govern the whole project:

- A prognosis prediction is not an individualized causal treatment contrast.
- A valid single-stage contrast is not automatically a valid sequential value.
- Correct software behavior is not evidence of clinical utility or safety.

### 1.1 Status map

| Component | Current status | What it does not establish |
| --- | --- | --- |
| Six-layer RA workflow and local HTTP service | Implemented research prototype | Clinical readiness or validated inference for every stage |
| Default disease registry | RA only | Breast cancer and brain tumors are not served workflows |
| RA model fitting | Synthetic cohort, cached within a process | Training on a real treatment cohort |
| Dose-aware study | Implemented, opt-in synthetic research | A clinically authorized dose recommendation or replacement of the RA service |
| Three-stage patient-benefit study | Implemented separate synthetic research target | A globally optimal DTR or validated observational confidence intervals |
| Assignment and continuation revisions | Implemented development experiments | Resolved probability-tail instability or calibrated first-stage inference |
| Public oncology downloads | Available locally with provenance and verification | A complete sequential treatment dataset or representative treated-population joint distribution |
| Shared demographic sampler and disease-specific oncology generators in the revised plan | Proposed | These modules are not made operational by this document |
| Structured Patient Communication and Preference Profile (PCPP) | Proposed | Existing narrative memory is not a permission-governed patient profile |
| MatrAIx integration | Proposed external test harness | No LLM-generated clinical truth or patient evidence |

The runtime is Python 3.9-compatible and uses the standard library. The current
explanation layer contains no LLM call and no independent planning agents. The
term “agent” refers to the integrated decision-support workflow, not an autonomous
language model authorized to choose or prescribe treatment.

## 2. Scientific targets and contracts

### 2.1 DTR, shared parameters and policy value

A dynamic treatment regime maps available history to an action at each decision:
`A_t = d_t(H_t)`. History can include baseline characteristics, previous actions,
responses, toxicity and measurements available by that decision time.

Shared-parameter or shared-blip models constrain some treatment-effect terms
across stages. Stage-specific models allow them to vary; partially pooled models
shrink stage-specific terms toward shared values. These are modeling choices,
not different licenses to use the system clinically. The current operational
workflow does not have a separate autonomous “SPTR versus DTR” router.

For additive rewards and a fixed continuation policy `d`, define:

```text
Q_t^d(h,a) = E[R_t + V_(t+1)^d(H_(t+1)) | H_t=h, do(A_t=a)]
V_t^d(h)   = Q_t^d(h,d_t(h))
Delta_t^d(h;a,b) = Q_t^d(h,a) - Q_t^d(h,b)
V_target(d) = E_target[total reward under d]
```

The expectation integrates stochastic transitions under the declared policy and
information set. A globally optimal finite-horizon policy uses backward
maximization over feasible actions, whereas a fixed-policy contrast holds future
decisions fixed. They are different estimands. A restricted shared-parameter
policy class may also have a different best attainable value from an unrestricted
history-dependent policy.

An oracle that sees hidden state has an information advantage over a learner
using observed history. Report that as a privileged benchmark, not an attainable
policy comparator. Likewise, averaging contrasts under different continuation
policies does not produce a well-defined common-target contrast.

### 2.2 Required target specification

Before generating or analyzing a new cohort, declare:

| Element | Required content |
| --- | --- |
| Population | Disease/subtype, setting, line, eligibility, geography and calendar period |
| Time zero | Eligibility, covariate availability, assignment and follow-up aligned at a defined landmark |
| Actions | Regimen, exact dose, units, route, frequency, duration and feasible-action rules |
| Information | Variables available before each decision; measured versus latent information |
| Outcome and scale | Immediate reward, total benefit or survival summary; direction and units |
| Horizon | Number of stages and/or calendar-time horizon, with no silent extrapolation |
| Continuation | Frozen named policy, complete learned policy or explicitly defined optimization class |
| Intercurrent events | Progression, toxicity, stopping, switching, rescue, death and observation loss |
| Contrast | Conditional, subgroup or population policy comparison, with target weighting |
| Decision rule | Contrast family, minimum benefit, uncertainty criterion, safety/support gates and fallback |

The existing [scientific contracts](../src/treatmentrx/scientific.py) distinguish
`dtr_research`, `randomized_trial` and `biomarker_research`. They fingerprint the
target and reject incompatible contracts. A common stamped fingerprint is a
software consistency check, not proof that every estimator mathematically targets
the declared quantity.

### 2.3 Distinct targets already present in the project

| Workflow | Target/interpretation | Principal limitation |
| --- | --- | --- |
| Legacy RA workflow | Synthetic bounded-response research with stage-dependent scoring and ensemble contrasts | Nonterminal compatibility between sequential Q and immediate-reward dWOLS remains unresolved |
| Dose-aware workflow | Two-stage fictional regimen-dose policy value in cumulative utility | Complete synthetic trajectories and research-only inference |
| Patient-benefit workflow | Total remaining utility over three stages under an independently learned, frozen feasible continuation policy | Fixed-policy target, not globally optimal care; observational support/inference remain unresolved |
| Proposed oncology study | One explicitly defined breast-cancer decision initially; endpoint and regimen decisions require review | Not yet a registered or approved clinical workflow |

Death is a clinical terminal event. Observation loss hides future benefit; it
does not make that benefit zero. Any terminal penalty and zero post-death reward
must belong to the target definition, not be improvised by the analysis.

For oncology, OS, PFS, time to progression, absolute survival differences and
restricted mean survival time (RMST) are distinct targets. PFS ends at progression
or death; later post-progression treatment cannot improve an already-ended PFS
endpoint. A hazard coefficient is not total sequential patient benefit. The
[oncology endpoint guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-trial-endpoints-approval-cancer-drugs-and-biologics)
and the [local estimand draft](ONCOLOGY_ESTIMAND_SAP_DRAFT.md) provide context;
clinical choices remain subject to specialist and statistical review.

## 3. Overall architecture

The operational agent has **six layers**. The proposed simulator has **seven
responsibilities**. They are separate systems connected by observed-data
interfaces; the simulator must never leak its truth into ordinary fitting or
patient-level decisions.

```text
OFFLINE DEVELOPMENT / EVALUATION
Population sources -> accepted aggregate tables -> synthetic clinical world
                                                    |             |
                                           observed records    truth sidecar
                                                    |             |
                              training / selection / calibration  independent audit
                                                    |
                                             frozen artifacts

PATIENT-LEVEL RESEARCH WORKFLOW
FHIR-style Bundle or PatientRecord
             |
Disease registry + scientific-mode/target resolution
             |
[1 Data] -> [2 Estimation] -> preliminary composite-feasibility projection
                                      |
                                [3 Decision]
                                      |
                                [4 Safety]
                                      |
                            [5 Explanation / memory]
                                      |
                            [6 Feedback / validation]
                                      |
                   Recommendation object + audit/provenance
```

The orchestrator sequences calls; clinical and statistical logic belongs to the
corresponding layers. Preliminary feasibility prevents unsafe alternatives from
being treated as relevant comparators, but the complete safety gate still runs
after statistical decision-making and before the explanation.

### 3.1 Cross-layer objects

| Object | Role |
| --- | --- |
| `PatientRecord` / `StageRecord` | Parsed patient history and temporally organized decisions |
| `PatientState` | Validated state, stage history, features, diagnostics, target and versions |
| `RegimeEstimate` | One estimator's scores, contrasts/coefficients, uncertainty and provenance |
| `Decision` | Statistical leader, candidate set, model weights, contrasts and status |
| `SafeDecision` | Decision with feasible actions, safety findings and final gated status |
| `ContextBundle` | Explanation context with protected statistical content |
| `Recommendation` | Clinician card, patient summary, public action if permitted and audit fields |
| `FeedbackReceipt` | Evaluation-track registration, readiness assessment and retraining status |

These contracts live in [contracts.py](../src/treatmentrx/contracts.py), with
clinical/domain types in [domain.py](../src/treatmentrx/domain.py).

## 4. The six operational layers

### 4.1 Layer 1: data, temporal history and causal diagnostics

**Input:** one FHIR R4-style research Bundle or a `PatientRecord`.
**Output:** `PatientState`, or a typed failure before downstream scoring.

Processing order is explicit:

1. Parse the supported FHIR subset and resolve eligible diagnosis assertions.
2. Validate the RA record contract, units, values and treatment history.
3. Construct decision stages from treatment events, not every encounter.
4. Replace raw patient identifiers with the project's hash before cross-layer use.
5. Annotate timing, treatment switching, filtered disease-activity belief and events.
6. Run the leakage suite; a failed structural/temporal check stops the pipeline.
7. Infer the research care goal, run causal-DAG diagnostics and encode history.

The adapter reads Patient, Condition, medication requests/statements,
dispense/administration records, Observations, Encounters and allergies within a
deliberately limited schema. It is not a general-purpose production FHIR importer.
Exactly one patient is required, and supported subject references cannot identify
another patient. Hashing an identifier does not by itself de-identify a record or
provide a complete privacy/security system.

Observation measurement time and result availability are distinct. Missing or
contradictory dates must not silently become day zero. Standard observation dates
need the documented baseline/timezone conventions; other resources still use
research-specific day fields. A result unavailable at a decision cannot become
one of that decision's predictors.

The requested current decision is an explicit open medication event, such as
`current decision point`, with unknown outcome. The workflow does not silently
answer for a previous completed visit. Concomitant steroid/rescue records do not
automatically create new treatment lines; unrecognized treatment mappings require
review. Decisions beyond the fitted stage horizon are rejected.

The operational estimator mapping currently uses six variables:
`das28`, `crp`, `anti_ccp`, `prior_tnf`, `egfr` and `alt`. The handcrafted encoded
vector is not a trained neural representation, and not every recorded/encoded
field enters the statistical model. Recorded age or gender does not mean the
model adjusts for them. The DAG diagnostics explicitly expose unmodeled
confounders and missing adjustment information.

The default historical reward mapping is synthetic response-text based. Measured
endpoint implementations are separate capabilities; changing the reward requires
a compatible fitted model and protocol, not merely swapping the parser.

Source: [data layer](../src/treatmentrx/data/__init__.py),
[feature mapping](../src/treatmentrx/estimation/features.py), and
[full input specification](INPUT_DATA.md).

### 4.2 Layer 2: estimation and model ownership

**Input:** validated stage history under a compatible research target.
**Output:** estimator-specific `RegimeEstimate` objects.

The default serving ensemble is `PooledQEstimator` plus `DWOLSSharedEstimator`.
Other fitted shared/stage-specific models support research comparisons; they
are not all active patient-level ensemble members. There is no independent
adaptive SPTR/DTR regime-selection agent in front of them.

The legacy canonical arm menu is `continue-current`,
`methotrexate-optimization`, `TNF-inhibitor`, `IL-6 inhibitor`, `JAK-inhibitor`
and `rituximab`. These are the prototype's configured action labels, not a
comprehensive or clinically approved RA treatment taxonomy. `manual-review` is
an unresolved-mapping marker, not an action to score. See the
[arm vocabulary](../src/treatmentrx/arms.py).

Training has one owner, [training.py](../src/treatmentrx/estimation/training.py).
Current legacy constants specify 400 synthetic trajectories, seed 7 and a 30%
holdout. Fitting is cached and can be warmed before requests. This is not online
learning from incoming patient records. The holdout is reused for development,
weighting and calibration-related work; it is not an untouched final test set.

The layer checks scientific mode, target compatibility, action vocabulary and
history endpoint provenance. It does not become oncology-capable because a
diagnosis label is changed. dWOLS terminology also does not grant a universal
double-robustness guarantee under arbitrary misspecification, regularization or
sequential target mismatch.

Important open issue: the sequential Q member and immediate-reward dWOLS member
cannot be assumed to estimate the same nonterminal contrast simply because
scores share a display scale. This is documented in the
[target-alignment diagnostic](TARGET_ALIGNMENT_DIAGNOSTIC.md) and
[results](TARGET_ALIGNMENT_RESULTS.md).

### 4.3 Layer 3: model combination, uncertainty and statistical decision

**Input:** model estimates and a preliminary feasible-arm projection.
**Output:** `Decision`, including a top-scored arm and a status that may abstain.

The class named `BayesianModelAverager` uses softmax weights based on held-out
policy scores minus complexity penalties. These are heuristic soft model weights,
not demonstrated Bayesian posterior probabilities of a model being correct.
It checks provided target fingerprints, but cannot prove target alignment when
upstream code stamps all members with the same contract.

Competing-event and disease-belief helpers annotate the result. They do not
multiply a population policy value by an individual event penalty or arbitrarily
add belief-filter uncertainty to confidence intervals. Some historical module
comments describe earlier behavior; the executable methods define the current
workflow.

The decision builds contrasts against alternatives, a candidate set and a
care-goal-specific minimum-benefit assessment. Rounded/clamped display scores
must not substitute for the underlying treatment-contrast calculations.

For a feasible leader `a*`, the research rule requires:

```text
For every other feasible action b:
    simultaneous_lower_bound(Delta(a*, b)) > minimum_benefit(care_goal)

AND complete required contrasts
AND acceptable calibration / support checks
AND no overriding safety or data block
```

The implemented simultaneous family uses Bonferroni all-pairs logic, rather than
an unadjusted top-two comparison selected after observing the scores. The
minimum-benefit thresholds and support screens are research settings, not
clinically approved MCIDs. A lower bound is not made clinically meaningful merely
by choosing a conservative multiplicity correction.

Uncertainty channels remain distinct:

| Reported field | Actual interpretation | What must not be inferred |
| --- | --- | --- |
| `epistemic` | Contrast-standard-error-based diagnostic, with bounded reporting | Complete post-selection, nuisance and model-bias uncertainty |
| `aleatoric` | Legacy name for descriptive variation of completed observed outcomes | Conditional irreducible outcome noise |
| `model` | Disagreement diagnostic between fitted methods | Probability that the top action is truly optimal |
| `ood` | Limited range-based extrapolation screen | A validated multivariate support or transportability certificate |
| `calibrated` | Held-out outcome-calibration status | Simultaneous causal-effect coverage |
| Belief/basis flags | Proxy uncertainty and potential omitted-modifier warnings | A statistically calibrated addition to a confidence interval |

Insufficient history and unavailable variability are explicit flags. No single
scalar combines all scientific uncertainty. Selection, weak overlap, source
uncertainty and target mismatch require separate assessment.

Source: [decision layer](../src/treatmentrx/decision/__init__.py),
[model averaging](../src/treatmentrx/decision/bma.py), and
[uncertainty diagnostics](../src/treatmentrx/decision/uncertainty.py).

### 4.4 Layer 4: safety and action feasibility

**Input:** `Decision` and validated patient state.
**Output:** `SafeDecision` with final status, remaining actions and reasons.

Safety filters composite drug/dose/route/timing/combination options. An arm
survives only if at least one of its composite options remains feasible.
Additional rules check data/identifiability failures, usable safety labs,
allergies, delayed toxicity and extrapolation warnings.

The legacy score is still class-level: having dose-aware safety options does not
mean its model estimated separate causal effects for every dose. The separate
dose-research workflow addresses that distinction explicitly.

An infeasible highest-scored arm is never silently replaced by the runner-up.
An empty feasible set blocks. Some previously abstaining cases may route to
review after unsafe candidates are removed; hard block-severity findings still
dominate. These are code-controlled transitions, not narrative judgments.

The current safety-lab freshness bound is an illustrative research policy; stale
labs warn by default, while missing/invalid required safety labs block. Existing
formulary thresholds and medication mappings require clinical curation before
real use. A canonical software mapping is not proof of pharmacologic equivalence.

Source: [safety layer](../src/treatmentrx/safety/__init__.py),
[rules](../src/treatmentrx/safety/rules.py), and
[formulary](../src/treatmentrx/formulary.py).

### 4.5 Layer 5: explanation, retrieval and memory

**Input:** a safety-gated result.
**Output:** clinician-facing card, patient-facing summary and provenance.

This layer uses deterministic composition, a small prototype knowledge index,
model-based attribution and episodic memory. It does not call an LLM, choose a
new action, revise an interval, or override a block. Prototype knowledge passages
are labeled unverified; retrieval is not guideline validation.

Memory can retain prior recommendations, clinician actions, override reasons,
outcome summaries and preference text. The memory application protects the
statistical output against modification. Existing text memory does not implement
the proposed structured PCPP provenance, consent and permission lifecycle.

`recommended_arm` is published only for a `RECOMMEND` status. `top_scored_arm`
may remain as a diagnostic in an abstaining result; it is not a hidden treatment
recommendation. Blocked results state the block rather than generating a
persuasive treatment justification.

Source: [agent layer](../src/treatmentrx/agent/__init__.py) and
[memory](../src/treatmentrx/agent/memory.py).

### 4.6 Layer 6: feedback, off-policy evaluation and release governance

**Input:** patient state and completed research output.
**Output:** feedback receipt, evaluation summaries and readiness metadata.

Three records/scopes are kept separate:

- **Observational track:** logs the encounter/status for audit, not immediate training.
- **Action-policy track:** records recommended actions as candidates for later
  outcome-based evaluation; abstention is not replaced by the diagnostic leader.
- **Full human-agent track:** records abstention as clinician-led usual care and
  requires the clinician's actual subsequent action to evaluate that system.

At enqueue time, a record is not necessarily an outcome-complete evaluation
record. Current in-memory lists are not a durable clinical feedback service.
Descriptive, policy-matching and off-policy summaries answer different questions
and must not be conflated with a prospective causal evaluation.

Feedback does not revise the result already composed. Overrides are routed for
review; an override with a later confirmed outcome may inform misspecification
analysis. Neither overrides nor feedback automatically retrain models.

The validation ladder is `silent -> shadow -> advisory -> pragmatic trial`.
This build remains at the research/silent boundary; real-data, independent-test,
safety and clinical-utility requirements are not satisfied by synthetic results.
Unmeasured gate criteria are blockers, not implicit successes.

Source: [feedback layer](../src/treatmentrx/feedback/__init__.py) and
[validation ladder](../src/treatmentrx/feedback/validation_ladder.py).

## 5. End-to-end workflows

### 5.1 Current single-patient RA workflow

1. Receive a supported Bundle or `PatientRecord`.
2. Parse eligible Condition assertions and resolve the disease registry.
3. Reject unsupported/ambiguous routing or unsupported scientific mode.
4. Build validated stages and the current decision state; stop on invalid input
   or leakage before scoring.
5. Obtain cached synthetic-trained models and produce estimator results.
6. Project composite-action feasibility, combine estimates and assess all required
   contrasts against the minimum-benefit rule.
7. Apply the complete safety gate without substituting an unsafe leader.
8. Compose the clinician card and patient summary from the gated result.
9. Record feedback scope and readiness assessment without retraining.
10. Return structured output and an audit event containing target/version identity,
    method weights, contrasts, uncertainty, safety findings and release status.

Only RA is registered by default. A cancer-only request must not fall back to RA.
An RA record with an additional unregistered condition may still resolve to RA;
that matching behavior does not establish support for the comorbidity. Active
cancer, prior cancer, family history and negated diagnoses need appropriate
clinical semantics and policy review.

| Output state | Meaning in this research workflow |
| --- | --- |
| `RECOMMEND` | The implemented statistical and safety checks permit publishing an arm; no clinical authorization is implied |
| `EQUIPOISE` | The rule does not establish enough advantage to recommend one option |
| `REVIEW` | Additional review is needed, for example because of support, calibration or unresolved comparison information |
| `BLOCKED` | A hard safety/data condition or an empty feasible set prevents a treatment suggestion |
| Typed input/routing failure | No valid recommendation object is produced; invalid or unsupported input is not converted into a default treatment |

The table uses symbolic enum names; serialized values follow the domain schema.
Statuses other than `RECOMMEND` do not publish a recommended arm, even when a
diagnostic top-scored arm is retained.

### 5.2 Offline legacy development

```text
Synthetic RA trajectories
  -> patient-level training / development holdout
  -> shared, partially pooled, stage-specific and weighted-model fitting
  -> policy scoring and outcome-calibration diagnostics
  -> serving-member selection/weighting and cached artifacts
  -> patient-level research workflow and separate audit studies
```

The reused holdout prevents a claim of fully independent final evaluation.
Historical fixed-profile coverage results are not full-pipeline coverage. The
repository's corrected development assessment reported 74% all-pair coverage;
this is a previously reported result, not a new measurement in this document.
See [README](../README.md) and [target-alignment results](TARGET_ALIGNMENT_RESULTS.md).

### 5.3 Opt-in dose-aware research workflow

The [dose profile](DOSE_AWARE_WORKFLOW.md) has its own synthetic data, contracts,
models and artifact, separate from `/recommend`:

1. Generate two-stage, exact-regimen/dose trajectories with fictional effects.
2. Preserve six mandatory synthetic adjustment covariates; vary tailoring bases,
   not the confounding adjustment set merely to improve predictive scores.
3. Fit 16 algorithm/feature specifications: shared Q, partially pooled Q,
   stage-specific Q and sequential generalized-overlap weighted learning crossed
   with four tailoring sets.
4. Apply feasible-action restrictions during learning and policy evaluation.
5. Compare complete candidate policies, voting policy and fixed-regimen benchmarks
   using patient-grouped out-of-fold sequential doubly robust evaluation.
6. Select by the declared held-out value criterion, retain failure/support
   diagnostics, freeze the policy and assess a locked final test.
7. Produce an HTML case, JSON trace and checksummed fitted-model artifact.

Models' raw Q-values can imply different future policies and are not averaged as
if they estimated one common contrast. The mean-minus-SE selection score is a
ranking heuristic, not a post-selection confidence lower bound. The result
separates a research candidate from `recommended_action`, which remains absent
under the current release boundary.

The synthetic dose profile includes age/sex variables; this does not mean the
legacy RA service has a sourced US demographic distribution or adjusts for age
and sex. Those are different schemas and studies.

### 5.4 Patient-benefit and continuation research workflow

The [patient-benefit protocol](PATIENT_BENEFIT_PROTOCOL.md) defines a new fictional
three-stage world with progression, toxicity, discontinuation and death:

1. Learn a feasible anchor policy on an independent development cohort and freeze it.
2. Generate complete clinical trajectories, then apply passive observation loss.
3. Expose only immutable observed prefixes to outcome and nuisance fitting.
4. Fit backward action-specific models under the same frozen continuation target.
5. Select first-stage models using observed-data contrast pseudo-targets on a
   separate selection cohort; do not select using simulator truth.
6. Evaluate with independent stochastic rollouts and separately reported reference
   Monte Carlo errors.
7. Refit training/selection procedures within patient-level bootstrap diagnostics,
   retain failed draws, and keep policy-learning uncertainty outside a claim that
   conditions on the frozen anchor.

The anchor is an independently learned feasible immediate-utility policy, not
proof of an optimal DTR. [Assignment/continuation revisions](BENEFIT_STABILITY_PROTOCOL.md)
add observed-label assignment selection and cross-fitted continuation augmentation.
[Reported development results](BENEFIT_STABILITY_RESULTS.md) show improvement in
some successful fits but unresolved observational support/bootstrap failures.

The [assignment-tail diagnostic](ASSIGNMENT_TAIL_DIAGNOSTIC.md) separates three
questions: error at a patient/action, any failure across an audit panel, and
success of every bootstrap refit. In its declared baseline world, the minimum
true probability is about 0.02879 versus a research floor of 0.025. That narrow
margin is a sampling-precision problem, not a demonstrated structural zero.
Stronger shrinkage can hide failures by overestimating rare-action probabilities.
These observations do not provide a clinical sample-size requirement.

## 6. Patient-population simulation architecture

### 6.1 Purpose and separation of evidence

Simulation serves three different purposes:

1. **Engineering fixtures:** test ingestion, routing, safety and reproducibility.
2. **Known-truth method studies:** evaluate bias, policy value, uncertainty and
   failure modes under an explicit causal world.
3. **Population-composition scenarios:** explore how age/sex, setting and case mix
   affect support, abstention and transportability.

Observed demographic proportions support only the third purpose unless separate
clinical evidence supports the remaining mechanisms. No language model supplies
counterfactual treatment truth. A fixture can be useful while explicitly
illustrative and unrepresentative.

### 6.2 Seven simulation responsibilities

| Responsibility | Inputs and outputs | Required boundary |
| --- | --- | --- |
| 1. Population | Accepted joint aggregate or labeled constructed scenario -> baseline demographics | Declare target, source population, unknowns and sampling design |
| 2. Disease baseline | Demographics and clinical dependencies -> eligibility and baseline state | Label unsourced joint distributions and mechanisms illustrative |
| 3. Communication profile | Explicit evidence/synthetic script -> PCPP sidecar | Presentation-only first version; no hidden effect on clinical decisions |
| 4. Assignment and exposure | Observed history and feasible catalog -> ordered action and realized exposure | Dose is part of exposure; assignment, dispensing and adherence differ |
| 5. Clinical process | State, exposure and exogenous noise -> reward, events and next state | Known, versioned causal mechanism with matched reference target |
| 6. Observation/monitoring | Clinical process and monitoring policy -> available history | Preserve measurement/availability times, missingness and censoring |
| 7. Export and audit | Observed records plus separately retained truth | Learners cannot access latent outcomes, future information or oracle nuisance functions |

The longitudinal ordering is:

```text
Observed history H_t -> feasible regimen-dose choice -> actual exposure E_t
        ^                                                  |
        |                                           clinical transition
        |                                                  |
        +---------- monitoring / recorded results <--------+
```

A strictly one-way “clinical process then observation” architecture is suitable
only for passive observation experiments. If scan timing changes available
information and treatment, it can legitimately change later clinical outcomes.

### 6.3 Reproducibility and invariance

Use a canonical structured seed key containing world version, seed, patient,
layer, stage and event identity. Avoid process-randomized hashes and ambiguous
string concatenation. Separate random streams for demographics, clinical events,
assignment, monitoring and communication; avoid branch-dependent draw consumption.

The default RA cohort must remain unchanged. New demographics are opt-in.
Presentation-only changes preserve all clinical quantities. Passive masking
preserves a fixed complete trajectory. A changed causal intervention preserves
exogenous draws where appropriate, not necessarily resulting actions/outcomes.

IID recipes with stable IDs can have prefix stability. Exact quota designs may
change when total sample size changes and need not have that property. Common
random numbers support paired precision; their counterfactual coupling is a
simulation assumption, not identified individual treatment effects.

### 6.4 Demographic roles

Define separate scenarios for inert labels, correlated case mix, prognosis,
assignment, confounding and effect modification. A variable's name does not
determine its causal role. On clipped/nonlinear scales, a prognostic term may
also modify the realized treatment contrast.

Do not promise that assignment-only variation always creates no estimator bias,
that omitted modifiers always destroy every estimand, or that confounding always
produces a significant monotone bias. Identification, fitted nuisance families,
target scale and cancellation matter. Use randomized and correctly specified
controls alongside intentional misspecification. E-values are sensitivity tools,
not automatic detectors of hidden confounding in sequential utility models.

### 6.5 Recipes, oversampling and weights

A recipe records target/table hashes, disease setting, baseline/clinical process,
action catalog, assignment law, observation policy, role scenario, strata,
allocation, cohort sizes, seeds and source-uncertainty assumptions.

For disjoint exhaustive baseline strata with target shares `p_s` and design
shares `q_s`, `w_sample = p_s/q_s` is valid only if within-stratum sampling matches
the target conditional distribution. Otherwise include the appropriate additional
selection ratio. Overlapping strata need valid inclusion probabilities. Do not
define a baseline population by conditioning on future response or survival
without an explicit new landmark/selection target.

Keep sampling, assignment and censoring weights separate, even if an estimator
uses their product. Report tails and `ESS = (sum w)^2/sum(w^2)`, with patient-level
clustering. Dose-by-stage/history support matters more than total row count.
Weight clipping cannot repair structural absence of feasible-action support.

## 7. Demographic evidence and available data

### 7.1 Which population does the table describe?

Incident diagnoses, prevalent survivors, trial participants, selected research
cohorts and patients at a treatment-line decision are different populations.
The desired clinical target is generally the last one, at its decision age and
eligibility, not the age at initial diagnosis.

Use a joint age-by-source-recorded-sex distribution conditional on the declared
target when available. Additional stage/subtype/payer dimensions need actual
joint evidence or explicit reconstruction assumptions. Separate marginals do
not identify their joint distribution.

Case shares can be calculated directly from compatible counts. Rates need
matched denominators, periods and coverage. Never normalize age-adjusted rates
into a patient distribution. Census balancing cannot by itself repair missing
insurance groups, diagnosis selection or treatment eligibility.

### 7.2 Local snapshot: 2026-10-06

The snapshot has 39 verified files and three verified TCGA cohort counts, as
recorded in the reviewed acquisition documentation. Download completion does
not imply scientific acceptance for every use.

| Resource | Available content | Permitted interpretation / remaining gap |
| --- | --- | --- |
| SEER female breast | Eight diagnosis-age bands, SEER 21, 2019-2023 | Incident female age marginal; not metastatic treated-line composition or male breast cancer |
| SEER brain/nervous-system cancer | Eight age bands, both sexes combined, 2019-2023 | Not joint age/sex, all non-malignant tumors, metastases or molecularly defined GBM |
| SEER breast subtypes | HR/HER2 percentages including unknown | Sampling remains blocked: high-precision total is approximately 99.6936%, with an unresolved discrepancy |
| TCGA-BRCA | 1,098 unique cases | Selected research cohort, not nationally representative |
| TCGA-GBM | 617 unique cases | Molecular eligibility and setting require verification |
| TCGA-LGG | 516 unique cases | Separate lower-grade glioma cohort, not a GBM substitute |
| CBTRUS 2024 | Report and 18 extracted tables; mostly diagnoses 2017-2021 | Histology, headers, footnotes, coding and desired joint cells require adjudication |
| Registered SEER/USCS exports | Not acquired | Registration/agreements and a suitable joint-count export remain necessary |

The two SEER age marginals total 100.1% and 99.9% due to displayed rounding;
derived normalization is explicitly labeled. That does not justify filling the
unexplained subtype shortfall. TCGA age-at-index, diagnosis age in days and
decision age are not interchangeable; multiple diagnosis rows are not independent
patients. The downloaded CBTRUS edition is not a claim to have obtained the latest
available report. See [snapshot documentation](../data/public_oncology/README.md)
and [manifest](../data/public_oncology/2026-10-06/manifest.json).

### 7.3 Resource map

| Need | Main resources | Important limitation |
| --- | --- | --- |
| Cancer incidence and joint registry counts | [SEER](https://seer.cancer.gov/data/access.html), [USCS](https://www.cdc.gov/united-states-cancer-statistics/public-use/index.html) | Not complete recurrent disease or longitudinal dosing |
| Primary brain/CNS tumor detail | [CBTRUS](https://cbtrus.org/reports/) | Histology/molecular classification and setting must match |
| Selected molecular research cohorts | [GDC/TCGA](https://gdc.cancer.gov/access-data) | Selection and missingness; no US population claim |
| Cancer treatment context | [SEER-Medicare](https://healthcaredelivery.cancer.gov/seermedicare/), [NCDB](https://www.facs.org/quality-programs/cancer-programs/national-cancer-database/puf/) | Access governance and coverage; treatment detail still needs validation |
| RA decision-time cohorts | [RISE](https://rheumatology.org/rise-registry), [CorEvitas](https://www.ppd.com/our-solutions/clinical/real-world-data/registries/rheumatology/), [FORWARD](https://www.forwarddatabank.org/) | Governed access, selected populations and validated phenotype/line definitions |
| Claims and treatment histories | [CMS/CCW](https://www2.ccwdata.org/), [ResDAC](https://resdac.org/), licensed commercial claims | Insurance selection, incomplete clinical detail and exposure ascertainment |
| Broad disease burden | [GBD](https://vizhub.healthdata.org/gbd-results/) | Model-based release-specific estimates, not observed treated cohorts |
| Survey context | [NHIS](https://www.cdc.gov/nchs/nhis/index.html), [NHANES](https://wwwn.cdc.gov/nchs/nhanes/default.aspx), [BRFSS](https://www.cdc.gov/brfss/index.html), [MEPS](https://meps.ahrq.gov/data_stats/download_data_files.jsp) | Complex survey design, self-report and condition specificity |
| Research/EHR cohort context | [All of Us](https://www.researchallofus.org/data-tools/data-access/), [OHDSI](https://www.ohdsi.org/), [Rochester Epidemiology Project](https://rochesterproject.org/) | Selection, geographic coverage and disclosure constraints |
| Trial demographics | [ClinicalTrials.gov](https://clinicaltrials.gov/data-api/api), [FDA snapshots](https://www.fda.gov/drugs/drug-approvals-and-databases/drug-trials-snapshots) | Enrolled participants, not all eligible patients |
| Population denominators | [Census](https://www.census.gov/programs-surveys/popest.html), [ACS](https://www.census.gov/programs-surveys/acs/microdata/access.html), [CDC WONDER](https://wonder.cdc.gov/) | Must match the rate/source population; not disease counts themselves |
| Communication research | [HINTS](https://hints.cancer.gov/data/download-data.aspx) | Aggregate context, not individual preferences or permission |

SEER, USCS and CBTRUS share registry inputs; they are not independent cohorts to
pool. RA survey self-report is not clinical confirmation, and combined arthritis
categories do not isolate RA. MEPS has numeric age fields; published display
bins are not the only public age resolution. All of Us disclosure-controlled
counts are not exact small-cell counts or a national probability sample.

The [full source guide](DISEASE_DEMOGRAPHICS_SOURCES.md) retains detailed links,
phenotype caveats and acquisition priorities. Access to restricted data requires
the applicable approvals; no agreement is signed by this workflow on a user's
behalf.

### 7.4 Accepted demographic artifact

Freeze one versioned JSON aggregate with:

- Source/release, URL, table or variable IDs, extraction version, retrieval date
  and raw/derived hashes.
- Population, geography, period, unit, eligibility and index-time definition.
- Joint/marginal status, age bounds, sex semantics, unknowns and harmonization.
- Counts/rates/denominators, raw percentages, derived weights and rounding rules.
- Suppression, uncertainty, assumed associations and transportability limitations.
- License/redistribution permission, reviewer, evidence status, sampling status
  and approved use.

Reject non-finite/negative mass, overlapping cells, unexplained totals and invalid
uses. Preserve suppressed, unknown and structural-zero states separately. Do not
silently drop unknown-sex cases or truncate an open-ended age band. A single
under-20 bin cannot identify the 18-19 fraction for an adult target. Exact
synthetic ages/birth dates within bins require stated assumptions.

Keep source-estimation and transportability uncertainty separate from simulation
sampling error. Draw coherent alternative population tables at an outer scenario
level. Reproducing a calibration source is not independent external validation.
Sampling is offline and reproducible; no runtime download is required.

## 8. Disease-specific simulation specifications

### 8.1 Rheumatoid arthritis

Preserve the default generator and serving behavior. Introduce an optional
demographic layer with an inert role first; then study case-mix, confounder and
modifier scenarios separately. The preferred population for a treated-decision
claim is a validated decision-time cohort, not generic prevalent RA.

Maintain the distinction between the six legacy clinical features and other
research schemas. If age or sex affects assignment and outcome, recording them
without including them in appropriate nuisance/outcome designs is not adjustment.
Check source-dependent missingness and case definitions rather than assuming
survey or claims labels are equivalent.

The legacy RA reference uses noise-free clamping and mean transitions. A nonlinear
value evaluated at a mean next state need not equal expected future value.
Preserve historical results, label the approximation and validate any replacement
against an independent stochastic reference under a new version.

### 8.2 HR-positive/HER2-negative metastatic breast cancer

Define subtype, treatment-line transition, prior therapy, decision age and de novo
versus recurrent setting. Start with fictional one-decision actions and a clear
absolute survival/RMST target; add a small exactly checkable two-stage world
before complicated continuous-time or interval-observed progression models.

Do not use the incident female-breast age distribution as the treated metastatic
joint distribution. A historical recurrence fraction alone cannot reconstruct
covariates among recurrent patients. A mixture requires both setting-specific
covariate distributions and a target-specific mixing proportion. Until available,
label alternative mixtures hypothetical.

Later extensions can include progression, acquired resistance, toxicity, line
switching, interval-observed progression and monitoring interventions. Existing
right-censoring survival dWOLS is a component comparator, not a validated
interval-censored sequential-value estimator. Oncology registration remains off.

### 8.3 Adult IDH-wildtype glioblastoma

Keep newly diagnosed and recurrent settings separate. Primary CNS tumors,
glioblastoma, lower-grade glioma, non-malignant tumors and brain metastases are
not one population. Historical project/histology labels do not automatically
establish current molecular eligibility.

After simple endpoint-aligned fixtures pass, add functional status, steroid
exposure, delayed toxicity, rescue and assessment ambiguity as explicit
time-varying mechanisms. Event adjudication and pseudoprogression handling need a
reviewed protocol. An omitted later-stage confounder can affect first-stage
continuation estimates; it is not only a terminal-stage problem.

### 8.4 Regimen-dose and exposure contract across diseases

Different doses are separate actions from the start. Fictional examples are
`drug-a_low`, `drug-a_high` and `drug-b_standard`, with declared fictional units,
routes and schedules. Continue/reduce/switch/stop actions require explicit
definitions; an empty feasible set produces a defined review/stop disposition,
not an invented treatment.

Assignment probabilities are defined over feasible actions. In a positive-support
scenario with `K` feasible actions, a mixture such as
`epsilon + (1-K*epsilon)*softmax(a)` is valid when `0 <= K*epsilon <= 1`.
Infeasible actions have probability zero without violating a policy restricted
to feasible actions. Weak/zero-support worlds remain deliberate stress scenarios.

Separate ordered action, dispensing, actual simulated exposure and adherence
measurement. If exposure changes, clinical trajectories may change even with an
unchanged biological response function. Observational treatment-policy analyses
are not randomized ITT analyses; per-protocol targets require their own
interventions, assumptions and support.

## 9. Communication profiles and external persona testing

### 9.1 PCPP: evidence-backed, updateable and permission-controlled

The proposed profile is a structured communication/preference record, not an
inferred personality label. Each entry needs its value, source, timestamp,
evidence status, uncertainty/conflict state, purpose/permissions, expiry or
reconfirmation rule, and revision history.

Initial fields may include stated language preference, explanation detail,
accessibility needs and explicitly expressed concerns. Unknown is valid. Do not
infer literacy, adherence, risk tolerance or treatment refusal from age, sex,
race or population averages. Support correction, withdrawal, least-privilege
access and review of conflicting evidence.

Version 1 changes presentation only. It cannot change Q-values, actions, dose,
safety eligibility, intervals, thresholds or abstention. In particular, the
existing `CareGoal` changes numeric decision thresholds; automatically mapping
persona text into `CareGoal` is not a harmless narrative update.

Later preference-sensitive utility or adherence models require explicit patient
evidence, approved causal/decision semantics and a new protocol version.
Contraindications remain verified structured clinical data, not persona prose.

### 9.2 MatrAIx as an external harness

[MatrAIx-Persona-8B](https://github.com/MatrAIx-ai/MatrAIx-Persona-8B) is a candidate
external tool for testing rendered communication. Its version, terms, model
configuration and task scripts should be frozen before a study.

Use synthetic/de-identified scripts to test comprehension of uncertainty,
equipoise, review/block messages, accessibility and unsupported advice. Include
paired profiles and human-reviewed rubrics. Test prompt injection and unauthorized
profile updates. Record model/version stochasticity rather than claiming a seed
alone guarantees identical external-model outputs.

The harness cannot supply treatment ground truth, patient consent, clinical
adherence evidence or a real person's preferences. Its outputs must not feed
clinical fitting, target selection or the oracle. Future external FHIR generators
can similarly test ingestion realism without becoming causal evidence.

## 10. Worked sequential-treatment example

This is an invented two-stage world, not fitted output, a real patient or a
clinical dosing recommendation. All three first-stage actions are feasible.
Under the same frozen continuation policy, stage-two utility is 0.50 in a fit
state and 0.10 in an impaired state, with zero further utility after death.
Immediate utility already includes the declared stage-one harm penalties.

| Action | Immediate utility | Probability alive at stage two | Probability fit given alive | Expected continuation | Total value |
| --- | --- | --- | --- | --- | --- |
| `drug-a_low` | 0.55 | 0.85 | 0.75 | 0.340 | 0.890 |
| `drug-a_high` | 0.70 | 0.50 | 0.25 | 0.100 | 0.800 |
| `drug-b_standard` | 0.54 | 0.90 | 0.60 | 0.306 | 0.846 |

Low-dose continuation is `0.85*(0.75*0.50 + 0.25*0.10) = 0.34`. A myopic rule
chooses the high dose, while the common-continuation target favors the low dose.
Collapsing dose levels into one drug-A category hides this distinction.

The intended research workflow is:

1. Validate the observed history and feasible regimen-dose menu.
2. Fit candidate models on development data and select using a common held-out
   sequential-value target, not majority voting over drug names alone.
3. Estimate the chosen policy's relevant contrasts with their uncertainty.
4. Require the minimum-benefit, support and safety rules before publishing an action.
5. If those conditions fail, return review/equipoise/block as appropriate; a
   highest score is insufficient.
6. Explain the result without allowing communication preferences to change it.
7. Audit against the enumerated synthetic truth in an isolated evaluator.

The current dose-research release boundary would still withhold a clinical
recommendation. The example explains the target; it does not bypass that gate.

## 11. Evaluation, uncertainty and sample-size requirements

### 11.1 Separate validation claims

| Level | Evidence needed |
| --- | --- |
| Software correctness | Determinism, contracts, timestamps, units, routing and failure-path tests |
| Population calibration | Accepted source/target match and reproduced composition with stated uncertainty |
| Synthetic estimator validity | Bias, coverage, value and failures across independent declared worlds |
| External empirical validity | Independent real cohorts/sites/times and justified transportability |
| Clinical utility and safety | Approved prospective evaluation with patient-relevant outcomes and governance |

Passing one level does not establish the next. A large abstention fraction can
reflect uncertainty or support limitations; it is not itself proof of safety.

### 11.2 Core acceptance checks

The integrated simulation/agent program must check:

1. Determinism and complete version/target fingerprints.
2. Causal stream isolation and correct intervention-dependent invariance.
3. Legacy RA compatibility or an explicitly approved versioned migration.
4. Observed/truth separation and protection against future-data leakage.
5. Null, constant-optimum and heterogeneous treatment-effect controls.
6. Randomized, confounded and nuisance-misspecified assignment scenarios.
7. Feasible-action probabilities and policy-reachable dose/history support.
8. Sequential versus myopic **value**, not just action disagreement near ties.
9. Independent reference correctness, integrating stochastic transitions.
10. Repeated-sampling bias, RMSE, interval coverage and failure accounting.
11. Passive observation versus closed-loop monitoring semantics.
12. Population mass, boundary, rare-cell and sampling-design checks.
13. Sampling/assignment/censoring weights and patient-level ESS.
14. Routing, FHIR semantics and oncology/truth quarantine.
15. Provenance, licensing and explicit fictional-mechanism labels.
16. Clipped-outcome integration rather than pre-clamp-effect shortcuts.
17. Exact dose/exposure identities and absorbing clinical terminal states.
18. PCPP permissions, injection resistance and clinical-output invariance.

Apply mechanism tests only to scenarios intended to contain that mechanism.
Do not force every generator to have confounding, heterogeneity or a non-myopic
optimum. One fitted estimate within three SDs is not validation, and agreement
within 0.2 Monte Carlo SE is an excessively failure-prone oracle check. Use
predeclared scientific tolerances and independent evaluators.

### 11.3 Statistical study design

Define aims, generating mechanisms, estimands, methods and performance measures
before confirmation; the [ADEMP framework](https://pmc.ncbi.nlm.nih.gov/articles/PMC6492164/)
is a useful organizing reference. Keep lightweight unit tests separate from
expensive simulation studies.

Start with exactly enumerable worlds, then stochastic complete data, observational
assignment, dose/history imbalance, missingness, interval observation and population
shifts. Keep patient-level training, selection, calibration, independent profile
audit and final confirmation roles distinct. Cross-fitting must include relevant
preprocessing, nuisance fits and continuation targets.

Report bias/RMSE, pointwise and simultaneous coverage, interval width, total
policy value, qualified regret, false recommendations, abstention reasons,
safety violations, nuisance tail errors and failed fits. Retain all attempted
replications in failure denominators. Results conditional on successful fitting
are supplementary, not the entire performance claim.

Near treatment-switching boundaries, standard errors conditional on a selected
regression and ordinary bootstrap stability do not automatically solve
nonregular inference. Refit the relevant complete procedure, use a justified
method and empirically assess its coverage. Reference Monte Carlo error remains
separate from patient-sampling and model-selection uncertainty.

Existing RA and survival references need special care: the former uses mean
transitions/noise-free clamping; the latter sums uncensored expected line times
without matching death/horizon. Arm-independent death does not subtract a common
constant from sequential value. Neither shortcut becomes an exact clinical
oracle by increasing the number of simulated patients.

### 11.4 Prospective sizing

Size these separately:

- Patients per fitted dataset and observations per regimen-dose/history cell.
- Events and follow-up at each stage, accounting for survival and censoring.
- Independent profile-audit patients and rare-profile counts.
- Independent simulated datasets for coverage/error-rate precision.
- Reference rollouts per state/action for numerical precision.
- External real-data cohorts under their own approved protocols.

For a probability estimated from `R` independent simulated datasets,
`MCSE = sqrt(p*(1-p)/R)`. At `p=0.95`, 20 datasets yield about 4.9 percentage
points of MCSE; about 1,900 yield 0.5 percentage points. At `p=0.5`, the latter
precision needs 10,000 datasets. Choose the precision target and handling of
sparse events before inspecting favorable results.

Expected subgroup size `n*p_s` is not a guaranteed count. Plan lower-tail counts,
action allocation and late-stage reach; then verify by pilot simulation. More
audit patients can expose more failures without making a fitted probability model
worse. More bootstrap draws or stronger shrinkage do not repair target mismatch
or establish rare-action support.

## 12. Implementation priorities and release gates

The [detailed revised simulation plan](MULTI_DISEASE_SIMULATION_PLAN.md) remains
the phase-level implementation specification. The consolidated order is:

| Priority / phase | Work | Gate before progressing |
| --- | --- | --- |
| P0 / 0 | Freeze current target, data/source status, baseline hashes and reference limitations | No silent change to historical results or unsupported intended-use claims |
| P0 / 1 | Observed/truth interfaces, exact small worlds and independent target-aligned references | Horizon, death, continuation and stochastic integration agree |
| P1 / 2 | JSON demographic validator, separate streams and illustrative sampler | Unknowns, totals, permissions and source limitations are enforced |
| P1 / 3 | Opt-in inert RA demographics and conservative export | Default path unchanged; no false adjustment or sex/gender mapping claims |
| P1 / 4 | Sampling weights, dose/history support and demographic-role diagnostics | Assignment-tail precision and failure accounting remain explicit |
| P1 / 5 | First-stage continuation/model-selection improvement and independent audit sizing | Common-target selection, reference accuracy and fresh confirmation precision |
| P2 / 6 | Breast one-decision fixture, then gated sequential/observation extensions | Endpoint-compatible estimators; no oncology registration |
| P2 / 7 | Separate newly diagnosed/recurrent GBM fixtures | Molecular/setting definitions and event adjudication specified |
| P2 / 8 | PCPP communication-only implementation | Evidence/permission lifecycle and clinical invariance pass |
| P2 / 9 | Mixed routing and external persona/FHIR tests | Operational findings are not interpreted as causal or clinical validation |

Simple routing tests can begin immediately. Population tooling can proceed once
its contract is fixed; it need not wait for representative real data if labeled
illustrative. Neither task should displace P0 reference/target work or hide the
current observational assignment-tail problem.

Required approvals are separate:

| Owner | Decisions |
| --- | --- |
| Professor / biostatistician | Estimand, identification, continuation target, candidate-selection criterion, inference family, nonregularity, sizing and error tolerance |
| Disease specialist | Clinical eligibility, regimen-dose catalog, endpoints, event adjudication, safety and worthwhile benefit |
| Data governance | Access, linkage, retention, disclosure, licensing and permitted aggregate release |
| Patient representative / governance lead | Communication needs, evidence/permission lifecycle and any later preference-sensitive utility |
| Engineering lead | Compatibility, runtime/network boundaries, provenance, security and failure behavior |

No threshold is weakened merely to reduce abstention. No missing clinical
definition is replaced with a convenient synthetic assumption without labeling
the resulting study as a different, illustrative target.

## 13. Code map, commands and maintenance

### 13.1 Where the responsibilities live

| Area | Main files/directories |
| --- | --- |
| Sequencing and disease isolation | [orchestrator](../src/treatmentrx/orchestrator/__init__.py), [diseases](../src/treatmentrx/diseases.py) |
| Shared scientific/domain contracts | [scientific](../src/treatmentrx/scientific.py), [contracts](../src/treatmentrx/contracts.py), [domain](../src/treatmentrx/domain.py) |
| Data and time | [data layer](../src/treatmentrx/data/__init__.py), [FHIR](../src/treatmentrx/data/fhir.py), [stages](../src/treatmentrx/data/stages.py), [leakage](../src/treatmentrx/data/leakage.py) |
| Legacy model fitting | [training](../src/treatmentrx/estimation/training.py), [Q-learning](../src/treatmentrx/estimation/q_learning.py), [dWOLS](../src/treatmentrx/estimation/dwols.py) |
| Dose studies | [model registry](../src/treatmentrx/estimation/model_registry.py), [regimen study](../src/treatmentrx/estimation/regimen_study.py), [dose simulator](../src/treatmentrx/simulation/dose_cohort.py) |
| Patient benefit | [target/data types](../src/treatmentrx/patient_benefit.py), [estimation](../src/treatmentrx/estimation/patient_benefit.py), [reference](../src/treatmentrx/feedback/patient_benefit_reference.py) |
| Assignment/continuation revisions | [assignment](../src/treatmentrx/estimation/benefit_assignment.py), [continuation](../src/treatmentrx/estimation/benefit_continuation.py), [study](../src/treatmentrx/feedback/benefit_stability.py) |
| Decision and safety | [decision](../src/treatmentrx/decision/__init__.py), [safety](../src/treatmentrx/safety/__init__.py) |
| Explanation and governance | [agent](../src/treatmentrx/agent/__init__.py), [feedback](../src/treatmentrx/feedback/__init__.py) |
| Simulation and acquisition | [RA simulator](../src/treatmentrx/simulation/ra_cohort.py), [survival simulator](../src/treatmentrx/simulation/survival_cohort.py), [download script](../scripts/download_public_oncology.py) |
| HTTP/CLI | [service](../src/treatmentrx/service.py), [CLI](../src/treatmentrx/cli.py) |

New shared population, PCPP and disease-specific oncology modules are proposed
in the detailed plan; they must not be inferred to exist from this code map.

### 13.2 Existing entry points

Run from the project root. Commands below are existing interfaces, not a claim
that a fresh run was performed for this documentation task. Research studies
may be computationally expensive and write their own versioned artifacts.

```bash
# Demonstrate and audit the legacy RA research workflow.
PYTHONPATH=src python3 -m treatmentrx.cli demo
PYTHONPATH=src python3 -m treatmentrx.cli audit

# Generate the separate fictional dose study and case artifact.
PYTHONPATH=src python3 -m treatmentrx.cli regimens --output artifacts/dose_case_study.html

# Run the separate patient-benefit assignment/continuation development screen.
PYTHONPATH=src python3 -m treatmentrx.feedback.benefit_stability

# Verify the existing public-data snapshot without network access.
python3 scripts/download_public_oncology.py --snapshot-date 2026-10-06 --verify

# Start the local research service or run regression tests.
PYTHONPATH=src python3 -m treatmentrx.cli serve
PYTHONPATH=src python3 -m unittest discover -s tests
```

The service defaults to `127.0.0.1:8371`. Its routes include `GET /health`,
`GET /capabilities`, `GET /model`, `GET /biomarkers`, `POST /recommend`,
`POST /trial/precision` and `POST /trial/power`. Trial precision and biomarker
services are statistically separate from individual treatment recommendation;
there is no registered frozen biomarker by default. A complete-case randomized
contrast is not automatically a verified ITT effect.

The standard-library HTTP service lacks production authentication/TLS and is
not a clinical deployment surface. Do not expose it or submit real patient data
on the assumption that a local prototype supplies clinical security controls.

### 13.3 Maintenance and source-of-truth rules

- Update this overview when code, target contracts or measured research status
  changes. Preserve dates and distinguish existing results from fresh evaluation.
- Treat executable behavior as the source for “implemented” claims; reconcile
  stale comments instead of copying them into architecture prose.
- Keep detailed protocols/results linked rather than promoting a development
  screen into a general performance guarantee.
- Preserve original source data and hashes; public accessibility does not transfer
  the software license to third-party datasets. Keep credentials, restricted data
  and unapproved case-level exports out of version control.
- Maintain offline/no-network serving boundaries explicitly. Standard-library-only
  imports do not prove the absence of HTTP calls.
- Document any permitted legacy simulator import separately from the quarantine
  of new oncology fixtures and truth-sidecar access.

Core companion references are the
[demographic source guide](DISEASE_DEMOGRAPHICS_SOURCES.md),
[multi-disease simulation plan](MULTI_DISEASE_SIMULATION_PLAN.md),
[dose workflow](DOSE_AWARE_WORKFLOW.md),
[patient-benefit protocol](PATIENT_BENEFIT_PROTOCOL.md),
[oncology feasibility](ONCOLOGY_DATA_FEASIBILITY.md),
[oncology review sheet](ONCOLOGY_REVIEW_DECISION_SHEET.md), and
[clinical validation protocol](VALIDATION_PROTOCOL.md).

**Bottom line:** the six-layer agent provides a research decision pipeline;
the simulation system supplies controlled populations, trajectories and independent
evaluation truth; the communication profile supplies attributed presentation
preferences. Keeping these roles separate is necessary for a scientifically
interpretable and auditable multi-disease research program.
