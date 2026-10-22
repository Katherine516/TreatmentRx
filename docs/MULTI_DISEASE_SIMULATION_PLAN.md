# Multi-disease patient simulation: evaluated architecture and implementation plan

Scope update (2026-10-20): active application work is now breast-focused. This
multi-disease design is retained as background, not an instruction to expand
clinical scope. See [the staged breast protocol](BREAST_FOCUS_PROTOCOL_20261020.md).
Its new one-decision fixture is fictional engineering evidence, not a calibrated
breast-cancer simulator. Brain-tumor and persona-driven clinical work are deferred.

Reviewed and revised: 2026-10-07. Status: **implementation specification, not an
implemented or clinically validated multi-disease agent**. Existing synthetic
cohorts and public oncology acquisition are implemented; the shared population
layer, communication-profile contract and disease-specific oncology fixtures
below are proposed unless explicitly identified as existing.

Related documents: [demographic sources and acceptance rules](DISEASE_DEMOGRAPHICS_SOURCES.md),
[resource acquisition](RESOURCE_ACQUISITION.md),
[oncology feasibility](ONCOLOGY_DATA_FEASIBILITY.md),
[first oncology decision-study draft](ONCOLOGY_ESTIMAND_SAP_DRAFT.md),
[oncology review sheet](ONCOLOGY_REVIEW_DECISION_SHEET.md),
[input contract](INPUT_DATA.md), and
[current assignment-tail diagnostic](ASSIGNMENT_TAIL_DIAGNOSTIC.md).

## 0. Review verdict and priorities

The original draft has a useful core: explicit disease generators, reproducible
population inputs, preservation of the default RA path, and oncology quarantine.
It was **not ready for direct implementation** because several proposed tests
would certify the wrong target or reject valid simulations. The revisions below
retain that architecture while changing its statistical contract and sequencing.

| Priority | Original gap | Required revision |
| --- | --- | --- |
| P0 | A survival component model was treated as a sequential treatment-value estimator | Define the policy-value estimand first; qualify each estimator for its actual target |
| P0 | Existing reference values were treated as exact clinical/sequential oracles | Independently validate stochastic, horizon- and death-aligned reference values |
| P0 | Incident demographics and a historical recurrence fraction stood in for treatment-line composition | Separate source population, target population and constructed sensitivity scenarios |
| P0 | Observation changes were required never to change latent trajectories | Distinguish passive masking from monitoring that changes future treatment |
| P0 | Persona-driven adherence was claimed not to change treatment truth | Keep communication-only profiles separate from causal behavior/exposure processes |
| P0 | Recovery, confounding and heterogeneity tests had unconditional pass rules | Use scenario-specific controls, tolerances and Monte Carlo precision |
| P1 | Regimen, dose, feasibility and treatment-history support were incomplete | Define dose-specific actions before fitting; audit sequential support and reachability |
| P1 | Demographic-role predictions ignored nuisance misspecification and outcome scale | State identification assumptions and include oracle-nuisance versus fitted-nuisance controls |
| P1 | Oversampling, source uncertainty and test partitions were underspecified | Separate sampling/assignment/censoring weights and preserve independent confirmation |
| P1 | FHIR sex mapping, diagnosis routing and import quarantine were too broad | Preserve semantics and existing import behavior; test the actual serving boundary |
| P2 | Communication realism and external simulation preceded some scientific prerequisites | Add them after contracts and reference validation, without enabling clinical recommendations |

P0 denotes a blocker to interpreting a study, not permission to change existing
clinical behavior. Documentation revisions do not repair the code limitations
identified here. No new disease is registered and no clinical release is implied.

## 1. Current implementation: reuse, limitations and gaps

This inventory is based on source inspection on the review date. It is not a new
full-suite or end-to-end performance evaluation.

| Existing component | Reusable capability | Boundary or gap |
| --- | --- | --- |
| [RA generator](../src/treatmentrx/simulation/ra_cohort.py) | Bounded responses, treatment-dependent transitions, dropout and case/practice shifts | No age/sex population model. `expected_outcome` clamps a noise-free mean, whereas generated outcomes clamp a noisy draw; `oracle_action_value` uses mean transitions. Neither is automatically an exact stochastic reference |
| [Generic survival generator](../src/treatmentrx/simulation/survival_cohort.py) | Fictional arms, Weibull progression times, acquired resistance, competing death and censoring | Its reference sums uncensored expected line times without the generated death/horizon process. It is not an OS, PFS or restricted-mean policy-value oracle |
| [Survival dWOLS](../src/treatmentrx/estimation/survival_dwols.py) | Log-time/Weibull component fitting with Buckley-James right-censoring machinery | Not an interval-censoring likelihood or a validated backward sequential continuation-value estimator |
| [Patient-benefit simulation](../src/treatmentrx/simulation/patient_benefit.py) and [reference evaluator](../src/treatmentrx/feedback/patient_benefit_reference.py) | Three-stage utility, clinical events, passive observation masks and independent stochastic rollouts | Its [BenefitTarget](../src/treatmentrx/patient_benefit.py) fixes a particular continuation policy and stage horizon; it is not an oncology calendar-time target or a globally optimal DTR |
| [Dose fixture](../src/treatmentrx/simulation/dose_cohort.py) | Explicit fictional dose actions and delayed toxicity | Reuse action-contract ideas, not assumed oncology effects |
| [Finite uncertainty scenarios](../src/treatmentrx/simulation/uncertainty_scenarios.py) | Small known-truth stress worlds | Useful starting point for exact-reference tests; not population calibration |
| [Scientific contracts](../src/treatmentrx/scientific.py) | Estimand fingerprints and evaluation partitions | Extend through an explicit new protocol where required; do not relabel incompatible fitted objects |
| [FHIR exporter](../src/treatmentrx/simulation/fhir_export.py) | Synthetic RA bundles | Default demographic placeholders are not a clinical demographic model; birth date does not imply age adjustment |
| [Disease registry](../src/treatmentrx/diseases.py) and [oncology readiness](../src/treatmentrx/feedback/oncology_readiness.py) | RA is the only default registered disease; oncology profiles are drafts | Registration is not safety approval; ambiguous/multiple diagnoses require explicit routing tests |
| [Public oncology snapshot](../data/public_oncology/README.md) | Verified SEER, CBTRUS and selected TCGA data | Acquisition exists, but no approved US treated-population joint table or sequential regimen-dose cohort exists |

Two important qualifications:

- Applying a value function to a mean next state is not generally the same as
  integrating that value over next states. Clipping noisy responses adds another
  discrepancy. No universal upper/lower-bound direction follows here; the RA
  reference's Jensen-gap explanation must not be used as a proof.
- Arm-independent death does not subtract an arm-independent constant from
  sequential value. It changes survival time and whether future decisions are
  reached. A reference omitting death or a finite horizon answers a different
  question, even when its line-time formula is algebraically exact.

Preserve historical results with their original protocol labels. Record these
reference limitations explicitly; any corrected reference requires a versioned
study and fresh confirmation, not silent changes to published baselines.

## 2. Define the DTR estimand before the generator or learner

### 2.1 Minimum protocol contract

Every new study must fix the following before fitting:

| Element | Required specification |
| --- | --- |
| Population and time zero | Eligibility, disease/subtype/setting, line, geography, period, index date and covariate freeze |
| Information | Observed history available at each decision, measurement/result availability times and allowed tailoring variables |
| Actions | Regimen plus dose, unit, route, schedule, duration/window and feasible-action rule; reference strategy |
| Decision schedule | Fixed times or event-triggered landmarks; maximum stages and calendar horizon where relevant |
| Primary outcome | One scale, direction and summary, with immediate reward and continuation components defined |
| Intercurrent events | Explicit treatment of progression, toxicity, stopping, switching, rescue, death and loss to follow-up |
| Continuation | Frozen named policy, learned policy, or optimization over a specified policy class |
| Observation/adherence | Monitoring intervention, exposure interpretation, censoring/missingness assumptions |
| Contrast and population averaging | Conditional action contrast, subgroup contrast or population policy-value difference; target weights |
| Inference and decision | Contrast family, minimum worthwhile benefit on that scale, uncertainty rule, safety/support gates and abstention fallback |

Use fingerprints for the target, policy, action catalog, feasibility rules,
population table, generator, observation process and analysis protocol. Compatible
arm names do not make two targets compatible. In particular, do not average
first-stage contrasts computed under different continuation policies.

### 2.2 Sequential value and continuation

Let `H_t` contain only information available when choosing action `A_t`, and
`F_t(H_t)` be the observable feasible-action set. For additive rewards under a
fixed continuation policy `d`, the conceptual recursion is:

```text
Q_t^d(h, a) = E[R_t + V_(t+1)^d(H_(t+1)) | H_t=h, do(A_t=a)]
V_t^d(h)    = Q_t^d(h, d_t(h))
Delta_t^d(h; a, b) = Q_t^d(h, a) - Q_t^d(h, b)
V_target(d) = E_target[total reward under d]
```

Use an absorbing terminal state with zero further reward after death/horizon;
any terminal penalty belongs to the declared reward. Variable stage durations
must contribute only reward accrued within the remaining calendar horizon. Loss
to follow-up is missing observation, not biological death or automatic zero
future patient benefit.

For an unrestricted feasible finite-horizon optimization, replace the next-stage
value by `max_a Q_(t+1)^*(h,a)` and integrate over stochastic transitions. If the
candidate policy class is restricted/shared across stages, separate its best
attainable policy from an unrestricted optimum. Fixed-policy contrasts and
optimal-policy contrasts are different estimands.

A learner seeing observed history must be compared with an oracle using the
same information. An oracle seeing hidden disease state or unmeasured confounders
is a privileged benchmark, not an attainable comparator. State-based recursion
requires a sufficient state, or integration over hidden state conditional on
history; do not assume the exported feature vector is automatically Markov.

For identification from observational data, state consistency/well-defined
treatment versions, sequential exchangeability, feasible-action positivity,
appropriate censoring/observation assumptions and any transportability assumptions.
Synthetic truth is available even when these assumptions fail, but ordinary
observed-data estimators are not thereby identified. The distinction between
multi-stage survival learning and fitting an individual survival component is
illustrated by [Goldberg and Kosorok](https://pmc.ncbi.nlm.nih.gov/articles/PMC3385950/).

### 2.3 Oncology endpoints are not interchangeable

- OS concerns death from any cause; a natural absolute-value target is restricted
  mean survival through a fixed horizon, or survival probability at that horizon.
- PFS includes progression or death. If first progression ends the primary
  endpoint, post-progression treatment cannot improve that already-ended PFS.
  Later-line decisions need a different longitudinal target or new landmark.
- Time to progression with death as a competing event requires a specified
  estimand. Censoring deaths is not a generic substitute for competing-risk analysis.
- A cause-specific hazard ratio, log-time coefficient, absolute survival
  difference and RMST difference are different scales; none is a drop-in
  replacement for total sequential patient benefit.

These endpoint distinctions follow the
[FDA oncology endpoint guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-trial-endpoints-approval-cancer-drugs-and-biologics).
The clinical choice remains subject to oncology and statistical review.

The [current breast protocol](ONCOLOGY_ESTIMAND_SAP_DRAFT.md) starts with **one
clinical decision**, not a deployed multi-stage oncology regime. This plan adds
synthetic multi-stage research only after simpler target-aligned tests; it does
not silently expand that clinical protocol. RA response thresholds cannot be
reused for survival months or quality-adjusted utility.

### 2.4 Worked example: why continuation and dose must stay explicit

Consider one fictional eligible patient's observed history in a two-stage world.
All three actions below are feasible. Stage-two utility under the **same frozen
continuation policy** is 0.50 in a fit state and 0.10 in an impaired state. Death
before stage two has no subsequent reward. Immediate utility already includes
any stage-one toxicity/terminal penalty; these are invented utility units, not
clinical effect estimates or a proposed oncology threshold.

| First action | Expected immediate utility | Probability of reaching stage two alive | Probability of fit state given reaching stage two | Expected continuation | Total value |
| --- | --- | --- | --- | --- | --- |
| `drug-a_low` | 0.55 | 0.85 | 0.75 | 0.340 | 0.890 |
| `drug-a_high` | 0.70 | 0.50 | 0.25 | 0.100 | 0.800 |
| `drug-b_standard` | 0.54 | 0.90 | 0.60 | 0.306 | 0.846 |

For example, low-dose continuation is
`0.85 * (0.75 * 0.50 + 0.25 * 0.10) = 0.34`. A myopic learner chooses the high
dose; the fixed-continuation value favors the low dose. Collapsing both doses
into a single drug-A exposure hides that distinction. These expectations can
be checked by enumerating the finite transitions, independently of a fitted model.

Candidate learners must estimate this same target using observed training data;
their held-out value and support determine selection, not a majority vote over
drug names. Even a highest estimated value does not force a recommendation:
uncertainty, support, safety and the approved minimum-benefit rule still apply.
Changing the communication profile cannot alter these clinical quantities.

## 3. Architecture: explicit disease modules with shared contracts

Keep one readable generator per disease/setting, supported by small shared
utilities. Do not rewrite the default RA engine into a generic configuration
framework. The seven responsibilities remain useful, but longitudinal feedback
replaces the original strictly one-way diagram.

```text
Population + baseline + exogenous random streams
                  |
                  v
Observed history H_t ---> feasible actions ---> assigned regimen-dose A_t
       ^                                              |
       |                                      realized exposure E_t
       |                                              |
       +--- observation/monitoring <--- latent clinical transition + reward
                     |                                |
                     +------ next decision -----------+

Communication profile ---> presentation only (version 1)
Observed export ---> learner / decision pipeline
Truth sidecar   ---> isolated audit and reference evaluator
```

### 3.1 Layer-by-layer requirements

| Layer | Required behavior | Acceptance boundary |
| --- | --- | --- |
| 1. Population | Joint table or labeled constructed distribution; explicit target, source and sampling design | Source validation and target-match review precede a calibrated-population claim |
| 2. Disease baseline | Clinically named or abstract covariates; declared dependencies, missingness and eligibility | Real marginals do not identify correlations or causal effects; label unsourced parameters illustrative |
| 3. Communication/preferences | Evidence-backed, updateable, permission-controlled PCPP | Version 1 changes presentation only; no hidden route into treatment, dose, thresholds or adherence |
| 4. Assignment/exposure | Behavior policy over feasible regimen-dose actions, optional separate adherence mechanism | Preserve assignment versus actual exposure; audit history-specific support |
| 5. Clinical process | Stochastic state transitions, rewards and clinical events | Counterfactual/reference target matches the same horizon, scale and feasible policy class |
| 6. Observation | Visits, scans, assay availability, missingness and loss to follow-up | Distinguish passive masks from monitoring that changes later clinical actions |
| 7. Export/audit | Observed-only FHIR/stage records; separately protected truth | No future information, latent values or oracle nuisance functions available to routine fitting |

### 3.2 Observation is sometimes part of the intervention

**Passive observation experiment:** with the complete clinical trajectory and
action sequence fixed, alter only the observation mask. Latent-path identity is
appropriate; the existing patient-benefit split is reusable for this purpose.

**Closed-loop experiment:** earlier scans or lab availability change what the
policy knows, and therefore may change actions, exposure and outcomes. Require
identical underlying exogenous draws where feasible, not identical endogenous
trajectories. Declare whether monitoring is fixed, part of the intervention or a
site-specific process being transported.

For progression observed at scans, export the last negative and first positive
assessment interval and their availability dates. A scan-detection time is not
an exact biological progression time. Informative visit timing, pseudoprogression,
confirmatory assessments and missing scans require explicit mechanisms or a
stated exclusion from the first fixture. A right-censoring estimator is only a
misspecified comparator for interval-censored data until specifically extended.

### 3.3 Reproducibility without false invariance

Derive new random streams from a stable hash of a canonical structured tuple:
`(world_version, seed, patient_id, layer, stage, event_kind, substream_id)`.
Do not use process-randomized `hash()` or ambiguous delimiter concatenation.
Use event-indexed draws to prevent branching from consuming unrelated draws.

Keep demographic, clinical, assignment, observation and communication streams
separate. Toggling a presentation-only profile cannot change clinical output;
changing a causal parent is allowed to change its descendants. Common random
numbers improve paired comparisons but the chosen cross-world coupling is a
simulation assumption, not identified patient-level counterfactual evidence.

Prefix stability is required for IID recipes with stable patient IDs. Exact
quota allocation can change with total sample size, so universal prefix stability
is not a valid requirement. Pin legacy default hashes and record Python/runtime,
serialization and rounding versions; preserve the existing RA draw order.

## 4. Population recipes, sampling and demographic roles

### 4.1 Source acceptance and recipe fields

Use the artifact contract in the [source guide](DISEASE_DEMOGRAPHICS_SOURCES.md).
The local SEER age marginals are descriptive, TCGA is selected-cohort evidence,
and the subtype percentage discrepancy remains blocked. No existing source
justifies labeling a treated HR+/HER2-negative or recurrent IDH-wildtype GBM
fixture nationally representative.

A versioned `CohortRecipe` should include: disease/setting, target and action
fingerprints, table ID/hash, baseline model, role scenario, assignment model,
observation/monitoring model, clinical-process version, sample sizes, allocation,
strata, site shifts, seed plan, source-uncertainty scenario and intended use.
Unknown values, open-ended ages and excluded mass must appear in its audit.

Sample age and source-recorded sex jointly when supported. Within-band exact
ages and correlations with clinical variables need their own assumptions. Do
not infer individual preferences, adherence or biology from demographic labels.
Race/ethnicity, if included, requires a justified social/measurement pathway and
an audit purpose, not an assumed innate causal mechanism.

### 4.2 Oversampling and weights

For baseline strata that partition the target, let target shares be `p_s` and
actual design shares be `q_s > 0` wherever `p_s > 0`. If sampling within each
stratum follows the target conditional distribution, the sampling weight is
`w_sample = p_s / q_s`. Otherwise it also needs the within-stratum density or
inclusion-probability ratio. Overlapping strata require a valid inclusion design,
not this simple formula. Rounded proportional allocation need not yield weights
exactly equal to one.

Normalize weights appropriately for population and subgroup estimands. Within-
stratum analyses are unweighted only if within-stratum selection is ignorable
for that target. Realized future response or survival cannot define a baseline
oversampling stratum without changing selection and the estimand. A recurrent
landmark cohort can be a valid separate target if its entry criteria are explicit.

Keep sampling weights, inverse assignment weights and inverse censoring/observation
weights as separate fields. Their product may be needed for a particular estimator;
report component tails, product tails and `ESS = (sum w)^2 / sum(w^2)`. Visits are
clustered within patients; weighted row counts are not independent sample size.
Support by dose, stage, history, site and subgroup matters more than a single
cohort total. Clipping weights changes the analysis and may introduce bias; it
does not repair structural lack of support.

### 4.3 Demographic-role experiments: hypotheses, not guarantees

| Scenario | Declared mechanism | What must be evaluated |
| --- | --- | --- |
| Inert | Demographics attached independently of all clinical/assignment inputs | Exact matched-patient clinical invariance; source composition only |
| Case-mix correlated | Demographics correlate with observed clinical features but have no direct additional effect | Marginal subgroup value/abstention can differ through case mix; matching the full relevant history is a different comparison |
| Prognostic | Demographic variable affects outcome, not assignment conditional on the specified history | Bias/variance depend on randomization/exchangeability, nuisance specification and target scale; no blanket no-bias guarantee |
| Assignment-only | Variable affects assignment but has no causal outcome pathway | Check exchangeability and the marginalized propensity form; a mixture of logistic models need not belong to the fitted logistic family |
| Confounder | Variable affects assignment and outcome and is omitted from analysis | Identification fails under the intended observed-history assumptions; finite-sample bias direction/magnitude can cancel or vary |
| Effect modifier | Treatment contrast depends on the variable | Omission restricts personalization; it does not automatically invalidate every coarsened-history policy value or marginal effect |

On a clipped or nonlinear outcome scale, an ostensibly treatment-free prognostic
term may modify the realized treatment contrast. Define roles on the final
estimand scale and inspect boundary effects. Separate measured-but-unused from
truly unobserved variables. Add randomized, correctly specified, intentionally
misspecified, oracle-nuisance and observed-data-nuisance controls.

E-values or related sensitivity bounds are not detectors of unmeasured confounding
and need not increase monotonically with its simulated strength. Their original
risk-ratio interpretation is not automatically valid for continuous utility or
sequential value; an approximate conversion is a sensitivity display, not an
identification certificate. See the underlying
[unmeasured-confounding bounds](https://pmc.ncbi.nlm.nih.gov/articles/PMC4820664/).

## 5. Regimen-dose actions, adherence and communication profiles

### 5.1 Dose is part of treatment from the beginning

Use fictional actions such as `drug-a_low`, `drug-a_high` and `drug-b_standard`,
with explicitly fictional dose units, schedules and routes. Do not collapse dose
levels during fitting and choose dose after the treatment winner is selected.
Include continue, reduce, switch or stop only where the protocol defines them;
no clinical action occurs after death. Real oncology regimen catalogs require
clinical approval and constitute a separate release.

If a living patient's feasible-action set is empty, return the protocol's
explicit review/stop disposition; never manufacture an available action to make
the assignment probabilities sum to one. Keep this case distinct from death.

Define behavior probabilities on the feasible set `F_t(h)`. A positive-support
scenario may use `epsilon + (1 - K*epsilon)*softmax_score(a)` for its `K` feasible
actions, with `0 <= K*epsilon <= 1`; infeasible actions have probability zero.
That zero is not a positivity violation for a policy prohibited from taking the
action. Weak- and zero-support scenarios intentionally relax this construction.
Evaluate histories reached under the proposed policy, not just the observed
marginal action counts.

True assignment probabilities belong in the truth sidecar. In randomized
benchmarks, known protocol probabilities may be used explicitly. In observational
benchmarks, distinguish fitted `P(A_t | H_t)` from a privileged generator
`P(A_t | H_t, U_t)`; the latter does not remove hidden confounding from real data.
Report probability calibration and tail error by action and stage, including
rare doses, failed fits and propensity floor/clipping sensitivity.

### 5.2 Separate assignment, dispensing and exposure

Record ordered action, dispensing evidence, actual simulated exposure, adherence
measurement and their times separately. Dispensing is not proof of ingestion.
If adherence changes exposure, it may change toxicity, future covariates, feasible
actions and value; the biological response function can remain fixed while its
inputs and resulting trajectories change.

An observational assignment/treatment-policy estimand must not be called
randomized intention-to-treat. A per-protocol target requires a specified
sustained intervention, longitudinal confounding assumptions and support. A naive
as-treated analysis is a comparator, not a generally valid estimator. Varying
adherence need not create visibly different estimates in every scenario; include
null-effect and equal-exposure controls.

### 5.3 PCPP version 1: evidence, updates and permissions

A Patient Communication and Preference Profile should carry structured entries:
value, source (patient/caregiver/clinician/explicit synthetic script), timestamp,
evidence status, confidence or unresolved ambiguity, purpose/permissions,
expiry/reconfirmation, conflict status and revision history. Use minimum necessary
information; support correction, withdrawal and purpose-limited access.

Begin with communication language, preferred explanation detail, accessibility
needs and explicitly stated preferences. Unknown is a valid state. Do not infer
literacy, risk tolerance, adherence or treatment refusal from age, sex or race.
A synthetic distribution for these fields is illustrative unless independently
supported; a population association is not evidence about an individual.

**First implementation:** the profile can change rendering, not clinical scores,
action eligibility, safety checks, dose, confidence limits or abstention. The
current `CareGoal` is not narrative-only: its mapping in
[goal-conditioned estimation](../src/treatmentrx/estimation/goal_conditioned.py)
changes numerical thresholds. Automatically converting persona text to `CareGoal`
would change the decision rule and is prohibited in this version.

Later, explicit patient-approved preferences could enter a reviewed utility or
shared-decision protocol, and a separate behavioral process could alter exposure.
Both require a new target/version and causal audit. Clinical contraindications
remain structured verified clinical data, not persona prose.

[MatrAIx-Persona-8B](https://github.com/MatrAIx-ai/MatrAIx-Persona-8B) may be evaluated
as an **external communication-test tool** after its chosen version and terms are
reviewed. No assumption about its disease representativeness or clinical fidelity
is made here. Use synthetic/de-identified scripts, fixed questions and human-rated
rubrics for comprehension, uncertainty, abstention and unsupported advice. Keep
model outputs out of fitting, oracle construction and patient evidence. Treat
profile/model text as untrusted input; test prompt-injection resistance and
unauthorized profile changes. An LLM's simulated answer is not a real patient's
preference, adherence behavior or consent.

## 6. Disease-specific scope and sequencing

| Fixture | First useful version | Later extensions | Prohibited shortcut |
| --- | --- | --- | --- |
| RA | Opt-in demographics with inert roles; default path unchanged; separately validate reference limitations | Role/selection shifts, dose-history support and structured behavioral scenarios under new protocols | Recalibrate legacy generator or claim recorded age is adjusted without feature-model changes |
| HR+/HER2-negative metastatic breast | Fictional one-decision absolute survival/RMST fixture; then a small exactly checkable two-stage world | Distinct de novo/recurrent mixtures, progression/line transitions, toxicity and interval-observed progression | Reweight SEER with a single historical recurrence fraction; use existing survival dWOLS as a validated sequential oracle |
| Adult IDH-wildtype GBM | Separate newly diagnosed and recurrent fixtures; agreed molecular and event definitions; fictional actions | Time-varying functional status/steroid exposure, delayed toxicity, imaging ambiguity and rescue | Treat all brain tumors or TCGA-LGG as GBM, or assume omitting a later confounder cannot bias first-stage continuation |

Names such as MGMT, steroid dose or performance status do not confer clinical
validity on fictional coefficients. Prognostic versus predictive effects must
be distinguished and sourced separately before any real-world interpretation.
GBM event adjudication is a prerequisite for its clinical study, not a detail
resolved by simulation. The existing patient-benefit world already has treatment-
affected subsequent states; GBM is not the first possible time-varying setting.

Each disease module must publish its population, event clock, causal dependencies,
action feasibility, reward, observation process, counterfactual evaluator, allowed
policy information and deliberately unsupported features. Parameters remain
fictional for method testing; sourcing a demographic marginal does not calibrate
conditional transitions, treatment response or their joint distribution.

## 7. Model selection against sequential treatment value

Use a bounded, preregistered library of feature sets and models. Candidates can
include Q-shared variants, stage-specific Q models, dWOLS where its assumptions
apply, nonlinear prognosis terms, treatment interactions, regularization and
partial pooling. Candidate names do not establish endpoint compatibility. A
sequential g-computation or doubly robust evaluator is a proposed capability,
not something this document assumes already exists for oncology.

1. Partition by patient before feature engineering. Keep serial visits, images,
   tissue and related profiles together; add site/time holdouts for transportability.
2. Fit preprocessing, assignment/censoring models and continuation components
   within the allowed training folds. Stage-one pseudo-outcomes must use
   appropriately out-of-fold continuation estimates without future-data leakage.
3. Compare candidates on a common target, feasible policy class and declared
   continuation interpretation. Outcome-prediction error and hazard-coefficient
   recovery are secondary diagnostics, not the primary selection criterion.
4. Select with a prespecified held-out observed-data policy-value criterion and
   support/reliability gates, not the largest unqualified predicted benefit.
   Define tie-breaking, failed-fit handling and a conservative fallback. An
   ensemble must target compatible quantities and respect action feasibility.
5. Evaluate truth-based value/regret only in the isolated simulation audit. If
   oracle truth is used to design/select methods in development, label that use;
   it is not a deployable observed-data selection procedure.
6. Freeze models, policy, thresholds and contrast families before an independent
   profile-audit cohort and fresh confirmation seeds. Inspected confirmation
   results become development evidence for a subsequent revision.

For a fixed continuation-policy contrast, fingerprint that policy and hold it
fixed across candidate first-stage fits. For learning an entire DTR, evaluate
each complete learned policy's total value under a common target; do not call
its different continuation-specific contrasts estimates of the same function.

Near treatment-switching boundaries, maximization and selection create
nonregular uncertainty. Evaluate the complete selection-and-decision procedure,
not just conditional regression standard errors. Patient-level bootstrap
refitting is necessary for many procedures but is not automatically valid near
ties; choose a justified method or restrict the claim and demonstrate repeated-
sampling behavior. More bootstrap draws cannot fix target mismatch or weak support.

Keep the existing lower-bound-versus-minimum-benefit rule locked for its approved
research target. Any oncology threshold, multiplicity family, utility trade-off
or fallback needs review. Report uncertainty-driven abstention separately from
safety, support and missing-data abstention. Total policy value needs an explicit
clinician/fallback action after abstention; do not silently substitute the highest
model score or evaluate only selected recommendations as the whole system.

## 8. Routing, export and quarantine

### 8.1 Observed-data export

Export only recorded history available at each decision. Include action/dose
units, timestamps, lab collection and result availability, scan intervals,
endpoint/event type, unknown values and synthetic provenance. Tests must forbid
post-decision assays and future outcomes from entering tailoring features.

FHIR `Patient.gender` is administrative gender, not automatically sex assigned
at birth. Preserve `unknown` if only a differently defined variable exists;
use a reviewed supported extension or sidecar for source-specific semantics.
See the [FHIR R4 Patient definition](https://hl7.org/fhir/R4/patient.html).
Synthetic birth dates derived from age bands need a fixed index date and an
approximation flag; do not imply clinical date precision. Validate age as of each
decision and do not assume parsing a birth date adds it to a fitted model.

Truth sidecars contain complete latent trajectories, counterfactual values,
true nuisance functions and source parameters. They must not be importable or
passed into routine analysis/serving inputs. Splitting a file is not sufficient
if the same loader silently merges the truth back into observed records.

### 8.2 Routing matrix

Test resolver behavior separately from final clinical decisions:

| Input | Current boundary / required test |
| --- | --- |
| Supported RA diagnosis only | May route to RA; final recommendation still depends on safety, data, support and uncertainty |
| Breast or GBM diagnosis without registered RA | Must not be served as RA; unsupported result rather than guessed conversion |
| Unknown diagnosis | Fail closed with an auditable unsupported reason |
| Multiple registered disease matches in a test registry | Ambiguity is rejected by the resolver; service must not turn it into a recommendation |
| RA plus unregistered cancer or another autoimmune condition | Current matching can still resolve RA; this is not proof that the combination is clinically supported |
| Prior cancer, active cancer, family history or negated diagnosis | Distinguish status/context; a string match is not a complete disease/safety phenotype |

The handling of RA with active/prior malignancy and overlapping autoimmune
disease requires clinical/safety review in
[open clinical decisions](OPEN_CLINICAL_DECISIONS.md). This plan does not authorize
a new malignancy rule or infer a specific drug recommendation from routing alone.

A mixed workload tests routing and operational load. Disease prevalences overlap
through comorbidity and cannot be normalized into mutually exclusive queue
weights without defining categories. Report disease-specific scientific results;
do not pool RA response and oncology survival into one average effect metric.

### 8.3 Runtime and import boundary

The new population/oncology fixtures remain research-only and are not registered.
Test the transitive serving import/call path and an explicit allowlist for offline
analysis. Existing training already imports the legacy RA simulator; a blanket
“no estimator imports any simulator” rule would contradict the current code.
Document that legacy exception without opening access to new truth sidecars.

Maintain the project's Python 3.9/standard-library runtime constraint. Offline
acquisition and external research tools are separate entry points.
`dependencies = []` and an import sweep do **not** prove absence of HTTP or LLM calls; add explicit
runtime network prohibition/mocking tests for the relevant path. No model or data
download occurs on import or during served decisions.

## 9. Validation contract: deterministic checks and statistical studies

A generator does not need heterogeneity, confounding or a non-myopic optimal
policy in every scenario. Null effects, a constant best action and randomized
assignment are essential controls. Apply mechanism tests only to worlds designed
to contain that mechanism. Do not force legacy references to pass stricter truth
checks by redefining expected results.

| ID | Check | Acceptance rule |
| --- | --- | --- |
| C1 | Determinism and fingerprints | Same versioned inputs/runtime produce the same canonical output; meaningful changes alter the appropriate fingerprint |
| C2 | Causal stream isolation | Presentation-only changes leave clinical output fixed; intervention changes preserve exogenous streams, not necessarily outcomes |
| C3 | Legacy compatibility | Default RA cohort and defined serving projection match pre-change pins; changed hashes require an explicit reviewed migration |
| C4 | Target/observed/truth separation | Wrong policy, horizon, units or target fails compatibility; observed inputs cannot access latent or future fields |
| C5 | Scenario-specific heterogeneity | Null/constant-optimum controls pass; designed modifier scenarios show prespecified value contrasts, without arbitrary 80% action-share requirements |
| C6 | Assignment and confounding controls | Randomized and oracle-nuisance controls are calibrated; omitted-confounder studies report actual bias with uncertainty, not mandatory significance |
| C7 | Feasibility and support | Probabilities sum to one on feasible actions; report weak/zero support and target-policy reachability rather than demanding a floor in every stress world |
| C8 | Sequential mechanism | For designed delayed-effect worlds, compare greedy and sequential policy **value** with precision; near-tie action disagreement alone is insufficient |
| C9 | Reference correctness | Exact finite worlds pass enumeration to numerical tolerance; stochastic references agree with independent evaluators within a prespecified error budget and Monte Carlo precision |
| C10 | Estimator recovery | Across independent datasets report bias, RMSE, coverage, selection and failures against the correct target; one estimate within three SDs is not validation |
| C11 | Observation semantics | Passive-mask invariance tested separately from closed-loop monitoring; death, censoring and unavailable results retain distinct meanings |
| C12 | Population sampler | Exact mass/boundary validation plus design-appropriate multinomial or weighted audits with multiplicity/rare-cell handling |
| C13 | Sampling weights | Recover target functionals under the stated selection design; separately audit subgroup normalization, weight tails and patient-level ESS |
| C14 | Routing and export | All routing cases, timestamp/unit errors, no-future-data checks and oncology quarantine are tested |
| C15 | Honesty and permissions | Manifest labels source calibration, fictional mechanisms, permitted use and unresolved gaps; no restricted data or truth leakage |
| C16 | Bounded outcomes | Integrate noise before comparing realized means/contrasts; quantify clipping and contrast changes instead of treating pre-clamp blips as realized effects |
| C17 | Dose/exposure and clinical terminal states | Distinct regimen-dose actions remain distinct; no treatment after death; dispensing and actual exposure are not conflated |
| C18 | PCPP safety | Presentation-only invariance, provenance, expiry/conflict handling, authorization and injection resistance pass |

For C9, “agreement within 0.2 Monte Carlo SE” is not a reasonable stochastic
acceptance criterion: even an unbiased normal error falls outside it most of the
time. Define a scientifically meaningful tolerance `delta_ref`, size paired
rollouts to make their MC error small relative to it, and use a prespecified
interval/equivalence criterion. Account for reference Monte Carlo error when
judging an estimator; numerical integration accuracy is a separate error source.

For C12, IID and fixed-quota designs have different sampling variability.
Per-cell three-SE checks can fail collectively by chance, and rare or zero cells
need exact or suitably calibrated treatment. Source-estimation uncertainty is
separate from the sampler's conditional Monte Carlo variability.

## 10. Evaluation protocol and prospective sizing

Use explicit aims, data-generating mechanisms, estimands, methods and performance
measures, following the [ADEMP simulation-study framework](https://pmc.ncbi.nlm.nih.gov/articles/PMC6492164/).
Keep fast wiring tests separate from expensive statistical studies.

### 10.1 Study ladder and metrics

1. Exact small one-stage and two-stage worlds, including null effects, ties,
   constant-optimum and delayed-toxicity controls.
2. Stochastic complete-data worlds with matched target and independently checked
   reference values; randomized assignment first, observational assignment next.
3. Dose/history imbalance, switching-boundary cases, nuisance misspecification
   and omitted confounders, varying one mechanism at a time initially.
4. Right censoring and passive missingness; then interval observation and
   closed-loop monitoring under explicitly new targets or observation assumptions.
5. Population/selection shifts, multi-site settings and joint stress scenarios.
6. Independent confirmation with frozen code, population assumptions, policies,
   analysis, thresholds and fresh seeds; clinical validation remains separate.

Report target-scale bias/RMSE, interval width and pointwise/simultaneous coverage;
population and subgroup policy value; regret only against a qualified comparator;
false recommendations relative to the stated minimum-benefit rule; abstention by
reason; safety violations; dose/stage support; nuisance tail errors; fit failures;
and runtime. Include failure counts in attempted-dataset denominators. Report
conditional-on-success metrics separately, not as the sole headline.

Negative regret relative to an approximate reference need not be an algorithmic
error, but cannot establish better-than-optimal performance. Different history
information, horizons, fallback actions or policy classes invalidate that label.

### 10.2 Distinct sample-size questions

| Quantity to size | Main driver |
| --- | --- |
| Patients per fitted dataset | Regimen-dose frequencies, covariate complexity, sequential history support and nuisance tail precision |
| Follow-up/events per action and stage | Censoring, terminal events, late-stage reach and the selected survival/utility endpoint |
| Independent profile-audit cohort | Rare baseline profiles, subgroup contrast precision, multiplicity and the frozen policy's support |
| Number of independent simulated datasets | Precision of coverage, false-recommendation, bias and failure-rate estimates |
| Reference rollouts per state/policy | Monte Carlo error of the independent target-aligned reference |
| External real-data cohort | Separate feasibility, transportability and clinical protocol requirements |

For an estimated probability `p` from `R` independent datasets,
`MCSE = sqrt(p*(1-p)/R)`. Near 95% coverage, 20 replicates give an MCSE of about
4.9 percentage points; this is screening, not precise confirmation. A planning
MCSE of 0.5 percentage points requires approximately 1,900 replicates near
`p=0.95`, or 10,000 at the worst-case `p=0.5`. Choose precision for each primary
metric in advance; use binomial intervals for sparse errors and account for
paired dependence when comparing methods.

For a rare baseline profile with probability `p_s`, `n*p_s` is only an expected
count. Plan using lower-tail counts, eligible-action allocation, stage reach and
follow-up, then verify by pilot simulation. Do not assume the total cohort size
protects every dose-history cell. For simple IID profiles, `(1-p_s)^n` is the
probability of no sampled profile; adaptive histories require their own model.
No universal patient-number recommendation follows from the current demographic
downloads alone. Use the existing assignment-tail work as the initial feasibility
input rather than bypassing its unresolved precision questions.

Source-distribution uncertainty needs an outer scenario/parameter layer, distinct
from patient sampling and estimator replication. Robustness across assumed
population tables is not external validation. Reusing the calibration source as
the only population check is circular.

## 11. Implementation order with gates

The order below replaces the original phase schedule. Effort estimates are not
promises; milestones depend on scientific decisions and data access. Acquisition,
illustrative software work and clinical approval have different completion states.

**Implementation checkpoint, 2026-10-08.** Baseline cohort/serving pins, the
serving import quarantine and the minimal routing matrix are implemented in
`tests/test_baseline_pins.py` and `tests/test_multi_disease_routing.py`. The
`simulation/population/` package implements canonical streams, the JSON table
validator and an IID joint age/sex sampler with multiplicity-aware, rare-cell
reporting. Its only table is invented and restricted to software testing.
Validation rejects unsupported age units, malformed cells, Boolean masses and
missing target metadata; an empty/unassessable audit cannot pass. The shared seed
helper preserves the qualified reference's previous seed mapping.

This completes the unblocked **scaffolding subset**, not all phase exit gates:
no approved real-population recipe, source-uncertainty analysis, clinical
demographic-role study, PCPP sidecar or oncology treatment generator exists in
this package. Comorbid RA-plus-cancer routing is a recorded open decision, not
endorsed behavior. The completed RA diagnosis is reported in
`COVERAGE_DIAGNOSIS.md`; matched continuation targets and uncertainty remain
unresolved, so demographic-confounding experiments stay on hold. The proposed
layout below includes both implemented and future files.

| Phase / priority | Deliverable | Exit gate and dependency |
| --- | --- | --- |
| 0 / P0 | Freeze baseline hashes, current import graph and study artifacts; record target/reference limitations and target-population decisions | Existing results reproducible; no new calibrated or exact-oracle claims without evidence |
| 1 / P0 | Common observed/truth/target interfaces; tiny exactly enumerable one- and two-stage worlds; independent stochastic-reference comparison | C4/C9/C16 pass for declared worlds. Legacy reference gaps remain explicit until separately corrected |
| 2 / P1 | Versioned JSON table validator, separate streams and illustrative population sampler; audit existing source extracts | C1/C2/C12 pass; unknowns and source restrictions preserved; subtype sampling stays blocked |
| 3 / P1 | Opt-in RA demographics and conservative export, with inert role first | C3/C14 pass; default path unchanged; attached demographics do not falsely count as model adjustment |
| 4 / P1 | Sampling recipes, weighting, dose/history support and demographic-role study | C6/C7/C13/C17 plus prespecified repeated-sampling diagnostics; continue assignment-tail stabilization |
| 5 / P1 | Target-aligned continuation/model-selection study, including switching boundaries and independent audit sizing | Common-target selection, patient-level cross-fitting, reference accuracy and confirmation precision accepted |
| 6 / P2 | Breast fictional one-decision fixture, then exact-checkable two-stage and stochastic extensions | Endpoint-compatible comparator and reference pass first; interval observation is a later gated extension; no oncology registration |
| 7 / P2 | Separate GBM setting fixtures, event/adjudication specification and time-varying-confounding stress study | Newly diagnosed/recurrent and molecular definitions explicit; same target/reference gates as breast |
| 8 / P2 | PCPP communication-only sidecar, evidence lifecycle and paired rendering tests | C18 passes and clinical decisions are unchanged. Causal adherence is a separate later protocol |
| 9 / P2 | Mixed routing workload and optional external persona/FHIR harness | Disease-specific failure modes reported; no clinical truth inferred from realism |
| Every phase | Results/provenance and regression documentation | Record failures and limitations; update command/test documentation only when code actually changes |

Routing unit tests can start in Phase 0 with minimal synthetic bundles; they do
not need a complete disease generator. Population work can proceed in parallel
with the reference investigation once contracts are stable. Communication-only
work can also proceed independently after its permission boundary is frozen,
but must not delay P0/P1 statistical requirements.

Do not require the legacy RA and survival generators to pass every new test as a
precondition to exposing their defects. Classify a result as pass, fail or not
applicable with a reason. Refine tests using known positive and negative controls,
not by forcing favorable estimator rankings or guaranteed observed bias.

### Proposed file layout (not implemented by this document)

```text
src/treatmentrx/simulation/
  population/
    streams.py                 canonical patient/stage/event streams
    demographics.py            table contract, validator, sampler, audit
    recipe.py                  target/design strata, weights, manifest
    communication.py           PCPP synthetic sidecar; presentation-only v1
    mixer.py                   routing workloads, not prevalence pooling
    tables/*.json              one immutable aggregate per accepted version
  breast_mbc_cohort.py          fictional research fixture
  gbm_cohort.py                 distinct setting recipes, fictional actions
  oncology_fhir_export.py      observed-only research export
src/treatmentrx/feedback/
  simulation_audit.py           shared checks and independent references
  demographic_confounding.py   preregistered role and nuisance controls
tests/
  simulator_contract.py
  test_population.py
  test_cohort_recipe.py
  test_communication_profile.py
  test_breast_mbc_cohort.py
  test_gbm_cohort.py
  test_multi_disease_routing.py
```

Reuse existing contract/reference helpers only after verifying target compatibility.
Do not create placeholder files claiming accepted source tables, or import new
fixtures into serving merely to make the tests convenient.

## 12. Decisions requiring review and definition of done

| Owner | Decision before the corresponding study |
| --- | --- |
| Biostatistician / professor | Primary policy-value target; frozen versus optimized continuation; information/policy class; nuisance assumptions; selection criterion; inference family; nonregularity method; minimum precision and confirmation gates |
| Disease specialist | Exact clinical population and time zero; approved regimen-dose catalog; endpoint/event adjudication; safety/feasibility; worthwhile benefit and harm trade-offs |
| Data steward | Source eligibility, linkage, disclosure, licensing, retention and approved aggregate exports |
| Patient representative and governance lead | PCPP fields, evidence/consent/permission lifecycle, accessible presentation and whether any later preference-based utility is acceptable |
| Engineering lead | Compatibility pins, truth quarantine, deterministic serialization, runtime network boundary and fail-closed routing |

The fictional engineering examples need no approval of a real drug regimen, but
cannot be presented as clinical population validation. Do not choose clinical
thresholds or hidden source assumptions simply to avoid abstention.

A research milestone is complete only when its target is unambiguous, applicable
checks pass, source/fictional assumptions are labeled, failed fits remain visible,
legacy behavior is preserved or explicitly versioned, and fresh confirmation has
the planned precision. Each result must identify whether it demonstrates:

1. software correctness;
2. source-composition calibration;
3. estimator operating characteristics under a declared synthetic world;
4. external empirical validity; or
5. clinical utility and safety.

Success at an earlier level does not imply a later one. This revision delivers
an auditable implementation plan and source guide only. Real treatment-line
cohorts, oncology approvals, reference repairs, new generators and prospective
clinical evaluation remain future work.
