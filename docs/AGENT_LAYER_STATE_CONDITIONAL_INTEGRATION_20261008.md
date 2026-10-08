# TreatmentRx: conditional continuation improvement and current layer state

Later same-day checkpoint: see [continuation stability results](CONTINUATION_STABILITY_RESULTS_20261008.md)
for the opt-in likelihood repair, fresh paired ALT comparison, support planning
and stage-0 stress checks. The measurements below remain the original study's
historical record; its failed attempts were not overwritten.

Review date: 2026-10-08. This report distinguishes the operational RA prototype,
opt-in statistical research, implemented simulation infrastructure and proposed
clinical extensions. Project documentation is English. The professor email
remains unsent.

## Current architecture and what this iteration changes

The operational flow remains:

`FHIR/record -> Data -> Estimation -> Statistical decision -> Safety -> Explanation -> Feedback`.

A preliminary feasible-action projection enters the statistical comparison;
the complete safety gate runs before explanation. Typed contracts connect the
layers. The orchestrator sequences work, the disease registry owns routing and
the HTTP service handles transport. Only the RA workflow is registered.

This iteration adds an observed-data conditional continuation estimator in
`estimation/integrated_continuation.py`. It separates the immediate reward from
future value, learns how the patient's state changes after treatment and response,
and averages the frozen continuation policy's value across possible next states.
The same sampled response informs both the state transition and return
probability. This represents policy switches and bounded outcomes directly in
the conditional expectation.

Current raw ALT enters the transition design. The older backward regression's
ALT-excess term is zero for all values below 40, even though different current
ALT levels can imply different future toxicity penalties. The new fit learns
transition coefficients from observed patients; it does not substitute known
generator coefficients or counterfactual outcomes. Every stage has a separately
estimated bounded outcome distribution.

The algorithm is a parametric plug-in g-computation candidate. Its explicit
assumptions include the six-feature Markov state, the bounds of this synthetic
profile, latent-normal reward/transition distributions, conditionally independent
continuous transition errors and the specified binary transition model. A better
fit in this world does not establish robustness to other dynamics. There is no
adaptive nuisance selection or cross-fitting claim. All fitted components are
refitted in each patient bootstrap; the independently learned policy is held fixed.

The reference, target, numerical settings and predictions are recorded in
[the prospective protocol](CONDITIONAL_INTEGRATION_PROTOCOL_20261008.md).
The three-stage indexing is **0 = initial decision, 1 = penultimate decision,
2 = terminal decision**. The empirical screen evaluates stages 1 and 2. Stage 0
has recursive implementation and software tests, but no coverage claim from this
screen.

## Evaluation evidence

The paired fresh-seed study completed 20 dataset triples and 6,400 requested
candidate bootstrap refits. Stage-1 contrast RMSE fell **63.7%** for complete
follow-up and **66.2%** for retained benefit. Inference remains unresolved:
operational family coverage was **85.5%** and **82.5%**, respectively. The
complete-follow-up figure reaches 95.0% only conditional on intervals being
available. Failed draws cannot be removed from the operational denominator.

Implementation commit: `67daf78`. Because Claude concurrently revised
the original regression/runner for an ALT-history experiment, the integration
study uses a fixed source snapshot of `eedbf93` plus the new candidate, its
independent runner and tests. The four comparator/candidate methods have the
same policies, estimation patients, assessment histories and bootstrap samples.
The two experiments have different development seeds and must not be treated as
a paired comparison with each other.

### Paired results of the conditional integration study

Each method has 200 assessments at stage 1 and 200 at stage 2. The 20 independent
dataset triples are the units for Monte Carlo uncertainty. Every triple uses
separate policy-training and estimation cohorts of 400, plus 10 independent
assessment trajectories. The external policy is held fixed in its 80 patient
bootstrap resamples. All 20 workers and all point fits completed.

| Candidate / target | Stage-1 RMSE | Operational family coverage, stage 1 | Interval availability, stage 1 | Median interval half-width when available |
| --- | ---: | ---: | ---: | ---: |
| Bounded backward / complete follow-up | 0.03487 | 78.5% | 190/200 | 0.0764 |
| Conditional integration / complete follow-up | **0.01268** | **85.5%** | 180/200 | **0.0376** |
| Bounded backward / retained benefit | 0.07614 | 91.0% | 190/200 | 0.2055 |
| Conditional integration / retained benefit | **0.02570** | **82.5%** | 180/200 | **0.0712** |

The complete-follow-up RMSE reduction is 63.7%; an exploratory paired
delete-one-dataset jackknife gives an approximate 95% interval of 57.1–70.2%.
For retained benefit, the reduction is 66.2% (62.1–70.4%). These uncertainty
summaries are post hoc, not confirmatory tests. The complete-follow-up paired
coverage gain is seven percentage points with Monte Carlo SE 6.45 percentage
points; the prespecified prediction of a ten-point gain was not met. Retained
operational coverage declined by 8.5 points. Increased precision is not evidence
of calibrated intervals.

Conditional on interval availability, integrated complete-follow-up coverage is
171/180 = 95.0%, and retained coverage is 165/180 = 91.7%. These conditional
figures describe a selected set of completed fits. The operational figures
remain 171/200 and 165/200, respectively.

Terminal point contrasts and common successful bootstrap contrasts agree
exactly across candidate/comparator pairs. Terminal RMSE is 0.02332 throughout.
Operational terminal coverage differs (91.0% backward, 86.0% integrated) because
the protocol withholds all stage intervals for a candidate/dataset after any
bootstrap failure. That five-point difference is availability accounting, not a
change in the terminal regression. The all-stage failure rule was not weakened
after inspecting the results.

### What the failure records found

Each backward candidate completed 1,598/1,600 draws; each integrated candidate
completed 1,596/1,600. Across four candidates, **6,388 of 6,400 requested fits
completed and 12 failed**. None disappeared from accounting.

- In dataset 202920101, bootstrap replicates 4 and 30 omitted the stage-1
  `TNF-inhibitor` / `prior_tnf=1` successor cell. Seven original patients occupied
  it. The integrated candidate refused to invent its transition probability;
  both dropout targets lost interval availability for that dataset.
- In dataset 202920171, replicates 8 and 10 failed the shared bounded terminal
  EM convergence criterion. Both backward and integrated candidates, under both
  targets, failed those same draws. A separate post hoc reproduction localized
  the issue to the stage-2 reward fit (312 and 287 rows, respectively, with
  26 columns); increasing its
  iteration limit from 300 to 1,500 did not produce convergence. Simply allowing
  more iterations is therefore not a demonstrated repair. Those diagnostic
  reruns did not replace any study failure or enter the coverage results.

This changes the next priority. The candidate substantially improves the
conditional mean, while inference availability now exposes specific support
and shared fitting problems. The next protocol should diagnose terminal EM
identification/numerical convergence and specify how action-history transition
cells are supported. Any pooling, structural-history restriction or altered
bootstrap failure policy needs a stated assumption and fresh evaluation.

### Numerical precision, recommendations and the ALT mechanism

All matched references met the 0.002 diagnostic precision budget with 3,200
draws. The maximum half-width was 0.001389 for complete follow-up and 0.001571
for retained benefit. Terminal references are exact in this synthetic world.

Comparing the candidate's 64 integration nodes with 256 nodes changed at least
one contrast by more than 0.001 in one of 400 complete-follow-up assessments
(maximum 0.001069) and none of 400 retained assessments (maximum 0.000972).
The complete-follow-up miss is preserved; this resolution check is not an
absolute quadrature-error bound. A future protocol can increase the fixed
resolution prospectively.

The exploratory correlation between current ALT and oriented stage-1 error in
hepatotoxic-versus-other pairs changed from **+0.215** for bounded backward
regression to **-0.055** for integration. This is consistent with the candidate
capturing the delayed ALT mechanism. The comparison uses 1,600 correlated pairs;
it is a descriptive mechanism check, not 1,600 independent replications.

Integrated complete follow-up recommended on 69/400 assessments, versus 43/400
for its comparator; retained benefit recommended on 43/400 versus 32/400.
No below-margin recommendations were observed against the matched references.
Abstention/unavailability remained 82.75% and 89.25% for the integrated targets.
These small selected counts do not establish a zero error rate or the value of
clinician fallback. No candidate was registered for serving or clinical release.

### Reproducibility and verification

The [tracked summary](results/conditional_integration_20261008.json) is byte-
identical to the study summary; SHA-256:
`5ec83d2f1b983320e582f7b88d71555dd5eb39afb88ae62ba99e3f8bc7fadfad`.
The [saved-worker analysis](results/conditional_integration_analysis_20261008.json)
is reproduced by `scripts/analyse_conditional_integration.py` without fitting a
model. Source manifest SHA-256:
`9d75911a5fa4ff425077fba37ba92a6501fd7426cd258090a78dbcb3159e54f2`.
Protocol fingerprint:
`228da4b7eba55a517752173cdcfab84e7b422c018a58105dd2e989099b4a1cf2`.

Raw study records:
`artifacts/conditional_integration_20261008.EADhYm/study/`.
Fixed source snapshot:
`/Users/dongli/Documents/TreatmentRx-archives/integration-source-20261008.zMSv8W/`.
An initial launch refused a nonempty output directory before dispatching any
worker. Its log is retained; the study subsequently used an empty child directory.
This launch error is not an omitted statistical replicate.

The complete source snapshot and raw artifacts are also archived outside Git:
`/Users/dongli/Documents/TreatmentRx-archives/conditional-integration-20261008-67daf78.tar.gz`.
Archive SHA-256:
`e202be07a928f15b41652a542011b8dd1bc130d7b062d8c210e7552522eb665b`.
The archive payloads were compared with their original files. The original source
snapshot, study records and earlier archives are retained.

All **1,174 tests** in the fixed source snapshot passed in 819.852 seconds.
On the current checkout, **50 continuation tests**, **eight ALT-history tests**,
**three serving/cohort pin tests** and **23 documentation tests** passed. The
current checkout has 1,182 discovered tests because it also contains Claude's
eight ALT tests. The full-suite result refers to the fixed snapshot; these
targeted current-checkout checks verify coexistence with the concurrent changes.
The test log's mocked failed worker exercises failure handling and is not a
failed scientific worker. Clinical release and confirmation remain disabled.

The existing six-layer audit was also rerun on the current checkout. Its
source-qualified output is retained under
`artifacts/conditional_integration_20261008.EADhYm/layer_audit.txt`.
The audit's legacy mean-path reference and synthetic behavior-policy concordance
are explicitly not stochastic-reference calibration or clinical performance.

## Layer 1 — data, history and disease routing

**Implemented.** The restricted FHIR adapter and RA data contract validate patient
identity, observation values/units, available decision-time history and treatment
events. An open current decision has an unknown outcome. Treatment events define
stages; concomitant treatments do not automatically create a new line. Duplicate
records and impossible date ordering are refused. Temporal leakage assertions
stop invalid downstream scoring. Diagnosis verification status and exact-label
allowlists control routing. Unsupported standalone diseases are refused.

The operational statistical state is six variables: DAS28, CRP, anti-CCP,
prior-TNF history, eGFR and ALT. Recording age, gender or a history text does not
mean the outcome model adjusts for those fields. Handcrafted history encoding
and causal-DAG checks expose assumptions; they do not prove exchangeability or
recover unmeasured confounders.

**Current evidence.** The audit ingested 40/40 synthetic records and exactly
reconstructed their stage counts and visit intervals. Its corruption check
refused two malformed records and accepted three legitimate controls. The
feature-identification check refused four unreadable records and accepted two
readable ones. These are small, explicit software fixtures.

**Remaining limitations.** FHIR support is a documented subset, not a general
clinical integration. Endpoint mapping is still the synthetic default. Real
dispense/exposure differences and variable adherence are not exercised by the
ordinary fixture: assigned and realized treatments did not differ and adherence
had one value. Observation timing conventions and treatment-line overlap require
extract-specific adjudication. Hashing an ID is not a complete privacy system.

The comorbidity gap is concrete: an RA plus breast-cancer problem list currently
routes to RA with the same recommendation and safety flags as RA alone. The
registry's ability to reject breast cancer alone does not solve this problem.
The required review is a structured policy for active malignancy, prior malignancy
and overlapping autoimmune disease; exact text matching cannot settle it.

**Next work.** Validate a de-identified longitudinal extract against the existing
training contract; define its time zero and endpoint; approve comorbidity routing
and decision-time availability rules. These are prerequisites to real-data use.

## Layer 2 — treatment-effect and continuation estimation

**Implemented in serving.** A cached training owner fits the synthetic RA models.
The usual training cohort has 400 trajectories with a 30% holdout. Q-Pooled is
sequential; dWOLS-Shared estimates immediate reward. Other shared/stage-specific
fits are research comparators. Models own scientific target declarations and
action vocabularies. The default menu is six treatment classes/actions, not
separately estimated medication-dose effects.

**Implemented in research.** The dose-aware registry crosses four algorithm
families with alternative feature sets and evaluates complete candidate policies.
Frozen-policy bounded backward regression, learned transition integration,
assignment diagnostics and independently qualified references are opt-in modules.
The new candidate fits observed immediate rewards and transitions, preserves
policy identity, rejects unsupported fits and checks independent patient counts.
Repeated bootstrap copies cannot manufacture independent support.

**Current state.** This is the main statistical development layer. The preceding
20-fit screen found bounded complete-follow-up stage-1 family coverage of 81.5%
despite terminal improvement. This iteration directly tests the conditional
expectation of future benefit. Its results below do not change the served model.
Claude's separate raw-ALT regression ablation is preserved as a distinct study.

That [completed ALT ablation](ALT_HISTORY_TEST_20261008.md), on its own seed
block 203110081, improved bounded complete-follow-up stage-1 coverage from
83.0% to 89.0% and RMSE from 0.03229 to 0.02935. Its oriented ALT/error
correlation changed from +0.252 to -0.030. The linear comparator gained seven
coverage points. This supports one mechanism without establishing that all
continuation error is explained. Its comparisons are paired within that study;
the integration experiment below has a different seed block.

**Remaining limitations.** The new integration model relies on specified dynamics;
it is not doubly robust. The minimum independent action count is a refusal floor,
not local positivity certification. The current scientific question conditions
on a frozen policy; it does not include variability from relearning or choosing
that policy. The legacy holdout has multiple development uses. Neither this
screen nor a larger model library supplies a locked final performance claim.

**Next work.** Use paired common-target comparisons to choose which structural
improvements deserve a new development protocol. Test altered transitions,
correlated/heteroskedastic errors, weak support and larger sample sizes. Only then
freeze a candidate for confirmation. If flexible nuisance learning or residual
augmentation is introduced, add patient-level cross-fitting and refit it in
uncertainty evaluation.

## Layer 3 — combination, uncertainty and statistical decision

**Implemented.** `PolicyScoreEnsemble` uses heuristic policy-score weights.
`BayesianModelAverager` is a compatibility alias, not a posterior model-probability
claim. Estimator-owned target checks exclude immediate dWOLS at nonterminal
stages; the two serving members can combine at the final stage. Display scores
do not replace underlying unrounded treatment contrasts.

The recommendation rule requires complete simultaneous contrasts, a singleton
candidate set and the minimum lower bound versus every feasible alternative
above the care-goal benefit threshold. The six-arm family covers all 15 unordered
pairs. Outcome calibration, support and safety checks also affect the result.
The margin is a research setting, not an approved disease-specific MCID.

**Current evidence.** The audit's statistical decision screen returned 10
recommendations and 110 equipoise statuses among 120 synthetic cases. Its
reference is explicitly labeled legacy mean-path; its apparent agreement or
regret cannot validate current causal interval coverage. The new conditional
study reports its own recommendation and abstention counts separately.

**Remaining limitations.** Bonferroni correction does not remove model bias.
Held-out outcome calibration is not simultaneous treatment-effect calibration.
The legacy epistemic/aleatoric/model/OOD fields are diagnostics with distinct
meanings; they are not a comprehensive scalar uncertainty measure. Soft model
weights and the reused holdout do not incorporate all selection uncertainty.
Uncertainty conditional on an external policy differs from inference for the
whole learning process.

**Next work.** Require stable stage-specific empirical calibration and adequate
numerical precision before registering a new candidate. Predefine a technical
coverage tolerance, false-recommendation endpoint and MCID with the relevant
reviewers. Measure how uncertainty affects recommendation frequency and complete
system value, rather than maximizing recommendation rate in development.

## Layer 4 — safety and feasible actions

**Implemented.** Composite medication/dose/route/timing options are filtered using
lab, allergy and other configured rules. An arm survives only when at least one
option remains. The complete safety pass runs before explanation. An infeasible
top-scored arm is not silently replaced by a runner-up. Empty menus and block
findings produce explicit blocked/review paths. Safety-lab observation dates and
freshness rules are represented.

**Current evidence.** The labeled audit has 20 cases, 12 expected removals, no
missed/spurious removals and correctly named removal reasons. It reports zero
safety-contract violations. Only one case removes the statistical leader; that
small denominator limits what the zero count establishes. Separate injected-defect
tests exercise forbidden promotion behavior.

**Remaining limitations.** The formulary and thresholds are illustrative and need
clinical curation. Dose-aware feasibility is not evidence of dose-specific causal
benefit in the served class-level model. Comorbidity rules remain incomplete.
Synthetic rule compliance does not measure adverse-event incidence. The new
integration study uses its frozen six-arm research policy and does not establish
the value of a clinically feasible deployment policy.

**Next work.** Review the formulary, timing and comorbidity specifications; build
broader independently labeled safety cases, including multiple simultaneous
contraindications and each possible leader being excluded. For a deployment
estimand, freeze the safety-constrained continuation policy and evaluate that
same policy end to end.

## Layer 5 — explanation, evidence and patient communication

**Implemented.** Deterministic composition produces clinician/patient outputs
from the safety-gated result. Statistical attribution names its source. Only a
RECOMMEND status publishes a recommended arm; a diagnostic leader is not a
hidden recommendation. Memory changes narrative and retrieval only, protected by
deep comparison of statistical fields. Retrieval uses a small keyword index
whose passages are explicitly marked unverified prototype context. No LLM is
making treatment decisions in this layer.

**Current evidence.** In 30 audit cases, attribution matched the source model to
a worst displayed residual of 0.00011. Memory changed narrative while preserving
recommendations and scores. A 31-card identifier-leak fixture, including one
nonempty episodic-memory example, found zero leaks. This is not a general privacy
or adversarial security assessment.

**Remaining limitations.** The proposed evidence-backed Patient Communication
and Preference Profile is not an implemented permission/consent/version lifecycle.
Current episodic preference text is much simpler. MatrAIx integration remains a
proposal for external communication testing. Population age/sex composition
does not establish individual preferences, adherence or treatment response.

**Next work.** Implement a presentation-only profile with attributed evidence,
timestamps, revision/conflict/expiry rules and authorization controls; test that
changing it cannot move treatment scores, intervals, dose or safety status.
Independently curate evidence citations and evaluate explanations with clinicians
and patients. This work can proceed without representing personas as clinical
effect models.

## Layer 6 — evaluation, feedback and release governance

**Implemented.** Observational audit, recommended-action evaluation and full
human-agent tracks are separate. Abstention records clinician-led usual care and
requires the realized clinician action for future full-system evaluation.
Overrides route through review; they never automatically retrain the model.
The validation ladder distinguishes unmeasured from failing criteria and keeps
the system in SILENT mode. Retraining remains disabled.

The research stack now has exact finite-world tests, integrated stochastic
references, frozen-policy identifiers, separate dropout targets, paired seed
roles, persistent worker/draw records and source-checked resumption. Reference
Monte Carlo error is distinguished from statistical interval error. Failed fits
remain in requested denominators; inadequate bootstrap draws cannot imply zero
uncertainty.

**Current evidence.** The audit recorded 60 observational rows, four recommended-
action rows and 60 full-system rows, without converting 56 abstentions into
top-score actions. The SILENT gate remained closed: sequential OPE effective
sample was about 15 versus the configured 30, with only three holdout trajectories
following the regime through the end; no independent final test or live data was
available. The outcome-model-augmented OPE estimate cannot resolve that support
limitation by itself.

**Remaining limitations.** Agreement with synthetic behavior is not agreement
with clinicians. There are no realized clinician fallback actions, prospective
safety outcomes or patient-benefit endpoints. Higher validation rungs describe
measurements that live studies still must supply. The conditional-policy research
screen is narrower than full pipeline selection, safety and fallback evaluation.

**Next work.** Preserve complete records and finish a prespecified statistical
confirmation only after development is stable. Create the real-data feasibility
and outcome-follow-up protocol before a prospective silent study. Define how
clinician actions, overrides, costs, adverse events and patient benefit will be
measured; do not infer them from abstention alone.

## Cross-cutting population simulation and oncology state

Implemented foundations include separately keyed random streams, serving/cohort
pins, import quarantine, diagnosis-routing regression cases, versioned demographic
table validation and an illustrative joint age/sex sampler with an audit. Public
oncology snapshots and manifests exist. The packaged demographic table is
invented for software testing; registry counts and selected molecular cohorts
are not automatically representative of patients at a treatment decision.

Breast-cancer and glioblastoma feasibility contracts exist, but they are not
registered treatment workflows. There is no validated oncology transition model,
regimen-dose effect model, competing-death/progression reference or disease-specific
safety pipeline. Demographic calibration alone cannot supply those quantities.

The oncology sequence remains: choose one narrow decision setting and endpoint;
secure longitudinal exposure/dose/outcome data and review time zero/censoring;
approve the feasible action and safety definitions; implement independently
verifiable outcome/transition/event models; then evaluate common-target policies
and uncertainty on a locked protocol. RA statistical progress does not establish
transportability to either cancer population.

## Practical priority after this iteration

1. **Stabilize the shared terminal fit and quantify history-cell support.**
   Investigate the two reproducible EM failures, including separation, numerical
   conditioning and objective-based convergence. Define identifiable transition
   cells and assess whether more independent histories, justified stage pooling or
   a different binary model can support them. Do not count duplicates as patients
   or silently impute an unsupported cell.
2. **Calibrate the complete inference procedure under a new protocol.** Retain
   both dropout targets, repeat all nuisance fits, audit numerical integration
   and bootstrap precision, and preserve operational denominators. Include
   misspecified transitions, rare histories and stage 0; the present improvement
   concerns the conditional mean in one synthetic world.
3. **Run a paired comparison with the simpler ALT-history candidate.** The two
   completed studies use different seeds. Compare their accuracy, coverage,
   failure rate, runtime and abstention on common independent data before model
   selection. Do not choose a winner by cross-study point estimates alone.
4. **Resolve scientific and clinical definitions before confirmation or clinical
   scope expansion.** Choose endpoint/dropout meaning, MCID, permissible errors,
   fallback evaluation and comorbidity rules. Finalize a real-data feasibility
   protocol and confirmation SAP after the inference procedure is stable.

Presentation-only communication work and population infrastructure can progress
with their own evidence boundaries. The reserved confirmation seed remains
uninspected, and oncology treatment claims remain unsupported.
