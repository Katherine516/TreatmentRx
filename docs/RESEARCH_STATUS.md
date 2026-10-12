# Research status: notes by study

Moved verbatim from the "Current readiness boundary" section of `CLAUDE.md` on
2026-10-08, so that `CLAUDE.md` stays short enough to load in every session.
Each paragraph describes one opt-in research study, how to run it and what it
does not establish. The short current summary is in `CLAUDE.md`; the defect
record is in `docs/INVARIANTS.md`.

Figures here describe each study as it was last run. Check the recorded protocol,
code snapshot and saved output before quoting a number; do not rerun completed
experiments merely to recover their results.

## Whole-horizon checkpoint, 2026-10-12

### Single-cohort replication with an empty-cell fallback

`POLICY_REUSE_REPLICATION_RESULTS_20261012.md` (frozen `9d3c753`): N = 800,
stage 1 only, 100 datasets per design, B=40 t(39), with an empty (arm,
prior-TNF) transition cell now taking the same-prior pooled rate. All five
predictions are met and no draw failed. `same_data` covers 96.3% / 96.3%
against `independent` 95.8% / 95.7%; the paired difference is +0.4 ± 0.5 /
+0.6 ± 0.7 points, so v1's R2 shortfall does not replicate. Single-cohort reuse
is qualified at stage 1 in the baseline world. `split` now always has
intervals (95.2% / 96.6%), but they are 1.46-1.47x wider, contrast RMSE is
46-48% higher and it recommends 65 times against 291. A read-only replay shows
the only empty cell was (TNF-inhibitor, prior=1), where the pooled rate is
exactly the true 1.0. Without the fallback, about 6% of split datasets would
have lost their intervals. Untested: stage-0 reuse, other worlds, learners with
a selection step.

### Single-cohort policy-learning designs

`POLICY_REUSE_RESULTS_20261012.md` (frozen `78b3259`): one cohort of N = 800 or
1,600, with the policy learned on the same data, on a random half, or on an
independent cohort; 30 datasets per cell, B=40 t(39), stages 0 and 1. R1, R3,
R4 and R5 are met; R2 and R6 fail. Splitting at 800 yields no intervals in
5 of 30 datasets: a resample omits a rare arm/prior-TNF transition cell
(reproduced from recorded seeds). Where intervals exist they cover 95-98%.
At 1,600 splitting covers but costs 41-46% width and half the
recommendations. Same-data reuse covers 93.3-96.9%, -0.8 points versus
independent on average and -2.8 ± 1.3 in one cell. Post hoc, there is no
per-contrast bias difference. R6 (512 vs 4,096 paths) misses its 0.0005 bound by
0.00002, so stage-0 comparisons are not read as confirmatory.

### Stage-0 interval diagnosis

`STAGE_ZERO_INFERENCE_RESULTS_20261011.md` (frozen `5f4d14f`, Python 3.11):
step 1's frozen policy and panel, stage 0 by the 256-path joint rule in the
point fit and every bootstrap draw, 80 datasets x B=40, 400 oracle fits and
32,000-draw references. All 10 predictions are met. B=40 t(39) family coverage
is 97.0% (complete) and 96.8% (retained) against oracle 97.0% / 95.3%. SE
ratios are 1.00-1.01, bias is at most 0.16 SD, and the stage-1 control is
95.9% / 96.8%. The integration audit passes at 0.00079 against a 0.001 budget,
a 20% margin. With the earlier studies, all three decisions are qualified for
frozen policies at N=800 in the baseline world. Afterwards `CompiledJointPaths`
and a tighter frozen-policy loop made stage-0 evaluation about 2x faster, with
a frozen dataset's stored point estimate reproduced exactly. Untested:
uncertainty from learning the policy itself.

## Transport and policy checkpoint, 2026-10-11

### Arm-level transport diagnostic

`TRANSPORT_DIAGNOSTIC_RESULTS_20261010.md` (frozen `667ae13`): an efficient
score test of per-arm target corrections against the calibrated source, with
the source's estimation error carried (D Sigma D'). Over 6 worlds x 200
datasets, size is 4.0% in the no-shift, constant and slope worlds, and power is
9.0% / 43.0% / 99.5% at 0.25 / 0.5 / 1.0 log-odds arm shifts. D5 (>= 50% at
0.5) fails. Treating the source as known would have given 9-13% false alarms;
that was recomputed deterministically from the same seeds after the worker
omitted it, a disclosed deviation.

### Arm-aware calibration and gating

`ARM_CALIBRATION_RESULTS_20261011.md` (frozen `6dc08a7`, before the diagnostic
results were read): over 5 worlds x 40 datasets with B=40 t(39), arm-aware
calibration covers 94.5-96.5% everywhere, including the 1.0 arm shift where
slope-only calibration covers 36%. It cuts RMSE 12-20% versus target-only but
costs 12-15% versus slope-only when no arm shift exists (A3 fails). A gated
estimator re-run in every bootstrap draw covers 95-99% (A5 fails: misses do not
show as undercoverage), but its intervals are nearly target-only width.
Decide-once gating would cover 81.7% where the gate passed at a 0.5 shift.

### Policy variation

`POLICY_VARIATION_RESULTS_20261011.md` (frozen `654a3ed`): ten learned policies
x 20 datasets, step 1's panel. Pooled stage-1 coverage is 95.95% (complete) and
95.98% (retained); policy minimums are 95.3% / 93.8%, and the between-policy SD
is 0. All predictions are met. Policies agree with step 1's on only 70-97% of
stage-2 states, so the robustness is not a matter of near-identical policies.

## Inference checkpoint, 2026-10-10

### Stage-1 interval diagnosis

`STAGE_INFERENCE_RESULTS_20261010.md` (protocol `STAGE_INFERENCE_PROTOCOL_20261009.md`,
frozen `f8488c4`): one frozen Q policy, fixed 30-patient panel, 100 datasets x
B=200, 500 oracle fits, 32,000-draw references. All 12 predictions met. Stage-1
B=200 t(199) family coverage is 94.5% (complete) and 96.8% (retained) against
oracle-SD 95.9% / 95.0%. The terminal control covers 95.4%. Bias is at most 0.14
SD, and SE ratios are 0.98-1.01. B=40 + t(39) is within 0.6 points of B=200 + t
in all three cells, so development screens may use it. The earlier screens'
lower stage-1 figures are not explained by B noise alone. Per-dataset policy
learning, few datasets and N=400 remain candidates; between-policy variation
is untested. The run was interrupted twice by session teardown and resumed from
a frozen worktree; interrupted workers had written nothing.

### Terminal sizing in per-arm support

`SUPPORT_SIZING_RESULTS_20261010.md` (frozen `178c350`): five entry sizes x 150
datasets, B=200 t(199). S1 met (>= 94% from N=800, 93.7% at N=400); S2 and S3
narrowly failed. Coverage rises gently with minimum stage-2 arm support (93.1%
below 30, about 94% from 30 to 89, 96.4% at 90+), with no sharp threshold. The
rule-based statement of 45 is fragile. Pair-level misses stay about 1.7x nominal
until support reaches 90. Protocols should check `arm_support_by_stage`, not
assume support from entry N.

### Auxiliary retention transport beyond a constant offset

`TRANSPORT_CALIBRATION_RESULTS_20261010.md` (protocol
`TRANSPORT_CALIBRATION_PROTOCOL_20261010.md`, frozen `75c4a7f`, Python 3.11):
three source-only shift worlds x 40 datasets, B=40 t(39), with no failures.
Intercept calibration repairs the constant shift (probe 0.28x raw, value 0.63x,
coverage 74.9% to 95.7%). The new response-slope calibration partly repairs a
slope shift (value 0.89x intercept-only, coverage 88.7% to 94.3%; probe 0.76x
vs the predicted 0.67x). In the burden-arm negative control, calibrated
auxiliary contrast coverage collapses to 31-34% (target-only 97.0%), yet pooled
probe RMSE is lower than target-only's: T3 fails because the metric is blind to
arm-specific error, not because calibration repaired it. T1, T4, T5 and T6 are
met; T2 and T3 fail. Next: a prespecified arm-level transport diagnostic and
its power, then arm-aware calibration; learned-policy variation is still
untested.

### Speed

Measured: 2.45 s per stage-1 refit on Python 3.9 vs 1.51 s on 3.11 with
bit-identical output. B=40 + t replaces B=200 for screens (5x). The new
`shared_raw_q` evaluates candidates on one backbone in a single bit-identical
pass (2.5x on predictions with four candidates). 13 jobs oversubscribe this
8-core laptop. Long studies must run detached.

## Continuation checkpoint, 2026-10-09

### Terminal-stage interval diagnosis

`TERMINAL_INFERENCE_RESULTS_20261009.md` (protocol `TERMINAL_INFERENCE_PROTOCOL_20261009.md`)
isolates the correctly specified terminal regression: 400 datasets x B=400,
2,000 independent oracle fits, exact references, one failed draw in 160,000.
At N=800 the estimator is unbiased and normal (oracle-SD coverage 95.9%), and
the B=400 bootstrap SE matches the true spread (ratio 0.993, coverage 95.3%).
The v5/v6 rule (B=40, z) covers 92.5%, and t(39) restores 95.5%: **terminal
undercoverage at N=800 is bootstrap Monte Carlo noise.** At N=400 the SE is
right on average but varies across datasets (post-hoc CV 0.18), so B=400
covers 92.1% and t(39) 93.1%. That is a support/sample-size limit, not a B
problem. The fixed-weight sandwich undercovers at both sizes (93.7% / 87.5%).
Predictions: P1 and P3 met at both sizes; P2 and P4 met at N=800 only; P5
failed at both. B=40 noise also deflates every v5/v6 non-terminal coverage
figure by roughly 2-3 points; the larger stage-1 gaps remain unexplained.
Next whole-horizon study: prespecify t(B-1) with B >= 200 so that bootstrap
noise is removed before attributing stage-1 error. Nothing promoted.

### Stage-aware retention and target calibration

`STAGE_RETENTION_RESULTS_20261009.md` records the completed v6 follow-up:
24 fresh dataset sets, 192 point fits and 7,680 candidate bootstrap evaluations,
all completed. Explicit stage models, target-stage logit-offset calibration,
joint nested patient resampling and a separate stage-weight ablation are now
available in research modules. Source and target calibration are refitted on
every bootstrap draw. No hard grouping, clinical target choice or promotion.

In changed auxiliary follow-up, target N=800 calibration reduces stage-1 value
RMSE 32.4% and probe RMSE 73.6%; observed family coverage improves from 66.7%
to 95.8%. In stage shift, the main stage-intercept model instead worsens value
RMSE 9.3%; its 100% observed coverage accompanies wider intervals. The predicted
>=10% width penalty for calibration N=200 also fails (observed +0.47%), although
probability accuracy deteriorates. Both failed predictions are preserved.

The seven common-backbone candidates have identical terminal bootstrap values,
but terminal family coverage is only 83.3%, 91.7%, and 87.5% across worlds.
Next: terminal interval-tail/bootstrap stability diagnosis; event-aware retention
sizing and non-intercept transport stress; then stage-0 whole-horizon inference.
The inference gate remains unresolved. Scientific/clinical decisions and the
confirmation block remain pending; no email was sent.

The source/protocol was frozen at `32b6e13`. Post-run review corrected a
misleading `equally_spaced` window identifier: actual synthetic visit intervals
vary, and the targets remain stage-based. Original manifests are preserved,
the protocol has an erratum, and 96 unit-fixture action values agree exactly
across the metadata correction. No new numerical procedure was substituted into
the completed experiment. The earlier sections below are historical checkpoints.
All 1,243 tests pass on both the frozen implementation and the metadata-corrected
code; all six serving audit sections remain unchanged.

## Continuation checkpoint, 2026-10-08

### Retention robustness and stage-zero numerics

The next diagnostic priorities are complete; see
`docs/RETENTION_ROBUSTNESS_RESULTS_20261008.md`. Forty fresh datasets across five
worlds complete all 11,200 candidate bootstrap evaluations. Hard grouping fails
when its restriction is violated: stage-1 family coverage is 8.3% versus 95.8%
for full logistic. Stage-pooled full logistic covers 70.8% in a stage-shift world;
large auxiliary data with incompatible follow-up cover 79.2% despite lower RMSE
and narrower intervals. Two original predictions fail in magnitude and are
retained as failures. No model is promoted. Next: explicit stage conditioning,
then target-population auxiliary recalibration, with grouping kept out of
promotion and clinical decisions still pending.

`docs/STAGE_ZERO_NUMERICAL_RESULTS_20261008.md` records a joint-path numerical
candidate: all eight fresh and 12 selected historical refinement checks meet
the budget; the historical fitted contrasts reproduce exactly. This does not
establish statistical calibration, and finer support cells still contain only
three patients. Full regression exercised 1,224 tests; its lone stale-doc-count
failure was corrected and the 23 documentation tests rerun successfully.
All six serving audit sections remain unchanged; confirmation and email remain
on hold. The earlier results below are historical checkpoints, not current gates.

### Retention precision after reviewing Claude's diagnosis

`docs/RETENTION_PRECISION_REVIEW_RESULTS_20261008.md` records the latest review
and fresh 20-dataset comparison (protocol commit `9f72bad`). The review corrects
an insufficient-data logistic fallback and qualifies variance-only and
cross-study interpretations. All 11,200 candidate bootstrap evaluations finish;
shared backbones are refitted in each of 1,600 patient-bootstrap samples.
Synthetic grouping reduces stage-1 value RMSE 34.9% versus full logistic;
increasing independent retention data from 800 to 3,200 reduces it 28.3% and
narrows intervals 26.7%. Shrinkage helps modestly but misses its predicted 10%
gain. Grouped/large-cohort stage-1 coverage is 95%/93%; common terminal coverage
is 92%. The 1,213-test suite passes, but no serving or clinical gate advances.
Next are grouping/transport robustness and reviewed dropout/data definitions,
followed by local support and stage-0 precision. The email remains unsent.

### Stable likelihood and same-data ALT comparison

`docs/CONTINUATION_STABILITY_RESULTS_20261008.md` is the latest continuation
checkpoint. The opt-in solver resolves two historical EM failures without
changing their saved study outcomes. Each failed subgroup represented only one
independent patient; penalty sensitivity remains a substantive warning.
The fresh N=800 screen completes all 2,880 requested baseline bootstrap fits
and reduces stage-1 RMSE by 51.6% / 59.1% against bounded ALT-history regression.
Complete/retained operational family coverage is 95.0% / 81.7%; only twelve
independent triples were assessed. All 288 stress refits complete, but coarse
stage-0 numerical qualification fails. None of this authorizes promotion.
The full 1,194-test suite passes. Next: retained-benefit inference, local support,
then adequately resolved stage-0 evaluation. `CONFIRMATION_READINESS_20261008.md`
records what remains pending before confirmation or real-data acquisition.

### Conditional integration follow-up

`docs/AGENT_LAYER_STATE_CONDITIONAL_INTEGRATION_20261008.md` contains the new
conditional integration results and a current six-layer evaluation. The fresh
20-dataset-triple study (seed 202920081) reduced stage-1 contrast RMSE by 63.7%
for complete follow-up and 66.2% for retained benefit. Operational family coverage
was 85.5% and 82.5%; the complete target's 95% among available intervals must not
replace its operational denominator. Of 6,400 requested bootstrap fits, 6,388
completed. Sparse action-history cells and a shared terminal EM convergence issue
explain the recorded failures. All references met the numerical budget; one
complete-follow-up profile missed the separate quadrature-resolution budget.
The fixed source snapshot passed 1,174 tests, with additional current-checkout
compatibility checks for Claude's independently completed ALT-history changes.
No serving candidate or clinical gate changed. Confirmation remains unstarted.

### Latest matched-policy development screen

The next priorities are implemented and evaluated in
`docs/MATCHED_CONTINUATION_PROTOCOL_20261008.md` and
`docs/MATCHED_CONTINUATION_RESULTS_20261008.md`. A permanent fixed-policy
reference, durable worker/draw accounting and an observed-data bounded terminal
model now support a conditional-policy methods track. The independent 20-fit
screen completed all 8,000 candidate bootstrap refits. Terminal high-clamp RMSE
fell 38.4% versus the matched linear comparator, but bounded complete-follow-up
stage-1 family coverage remained 81.5%. The retained target's 95.0% coverage at
stage 1 accompanies much wider intervals and larger errors; it is not a reason
to choose that target. No candidate was promoted, no confirmation seeds were
inspected and no email was sent. All 1,162 regression tests passed; serving and
cohort pins remain unchanged. The next technical priority is the conditional
expectation of future value at stage 1, not oncology expansion.

### Earlier checkpoint (preserved)

The four logical checkpoint commits, external artifact archive, permanent
qualified reference and seven-variant coverage diagnosis were already complete
when work resumed. The diagnosis results had remained in scratch storage while
the results document still said pending. They are now preserved unchanged in
`docs/results/coverage_diagnosis_20261008.json` and interpreted in
`docs/COVERAGE_DIAGNOSIS.md`; no statistical experiment was repeated to fill the
report. The raw baseline rows reproduce its summary exactly.

The fresh diagnosis does not support promoting bootstrap, changing pooling or
declaring censoring weights the main stage-1 cause. Terminal bootstrap coverage
improved, but stage-1 complete-follow-up coverage barely changed (49.72% to
50.28%). High-clamp final-stage pairs had lower coverage. Most importantly, the
optimal-continuation reference and fitted-policy declaration still need a
matched-target decomposition before interval failure can be isolated. These
findings are development evidence, not confirmation or clinical validation.

Unblocked simulation scaffolding now includes fixed serving/cohort hashes,
an import quarantine, diagnosis-routing/comorbidity tests, a versioned JSON
table validator, independently keyed random streams and an illustrative joint
age/sex sampler with a sampling audit. Empty or statistically unassessable audits
do not pass; duplicate patient IDs and incompatible age units are refused.
The table is invented and explicitly software-testing-only. No demographic
confounding study, calibrated oncology population or oncology treatment fixture
was introduced. The existing comorbidity-routing behavior is recorded as an
open decision, not approved by its regression tests.

`CLAUDE.md` now holds rules, commands and the derived invariant index. The
historical record is retained in `INVARIANTS.md` (including new invariant 87),
and the older per-study notes below remain historical. The two email drafts are
consolidated in `PROFESSOR_DECISION_EMAIL_20261008.md`; sending is on hold at the
user's request. Endpoint, dropout, paper scope and acceptance thresholds remain
unresolved. A locked confirmation study must not be presented as completed.

Verification for this checkpoint:

- Full regression: **1,143 tests passed in 510.059 seconds** on Python 3.9;
  the default cohort and serving projection pins did not change.
- Population tests: 26 passed; documentation checks: 23 passed. These are
  components of the full suite, not additional independent validation studies.
- A 2,000-draw illustrative sampler smoke check (seed 202610081, version
  `illustrative-population-smoke-v1`) assessed all 14 cells: maximum absolute
  standardised residual 2.6245 versus diagnostic threshold 3.3840. This checks
  sampling from the invented table, not its population validity. JSON resource
  loading also passed from a ZIP-packaged source tree; a wheel build was not
  tested.
- All 39 public-oncology snapshot files and the three TCGA cohort counts passed
  offline verification. No data were redownloaded or relabeled as representative.
- The original `artifacts-20261008-9d7ddf7.tar.gz` checksum passed. Recovered
  scratch results, inherited-worktree backup, provenance and verification logs
  are retained in `artifacts/claude_continuation_20261008.6rgIdA/` (ignored by
  Git), with a supplemental archive in the sibling `TreatmentRx-archives/`
  directory named `continuation-20261008.tar.gz` and a SHA-256 sidecar.

## Notes by study

Estimator-owned score targets now exclude immediate dWOLS from intermediate
sequential RA scores and inference. Matching upstream metadata is insufficient.
`PolicyScoreEnsemble` is the canonical heuristic-weighting name; the old BMA
class and serialized keys are compatibility aliases, not Bayesian claims.
See `docs/EXACT_TARGET_VALIDATION_PROTOCOL.md` for the separate finite two-stage
reference laboratory and locked independent benchmark. Its exact reference,
compatible tabular/IPW baselines and fixed-fallback evaluation do not validate
the old RA/survival references or the three-stage benefit pipeline. Preserve
failed fits and bootstrap attempts, and distinguish conditional from operational
coverage. `docs/REAL_DATA_FEASIBILITY_PROTOCOL.md` is pending human review.
Clinical release remains disabled. Historical metrics below predate the
stage-specific exclusions and must not be relabeled as current validation.

The newer opt-in priority screens are documented in
`docs/PRIORITY_BRIDGE_PROTOCOL_20261007.md` and run through
`python3 -m treatmentrx.feedback.priority_study` with `PYTHONPATH=src`.
Actual Q now accepts an explicit frozen continuation callable plus identity;
the default greedy serving behavior is unchanged. The real-model finite bridge
rejects observation loss, separates dWOLS terminal-only estimates, and zeros
living prognostic/blip terms in the absorbing death state. Paired one-SE selection
and 44-term boundary-aware augmentation are research options, not validated
improvements. Preserve baseline candidates and failed attempts. The planned
large confirmation and human real-data reviews remain distinct release gates.

Assignment stabilization and augmented continuation are opt-in via
`PYTHONPATH=src python3 -m treatmentrx.feedback.benefit_stability`.
See `docs/BENEFIT_STABILITY_PROTOCOL.md`. Separate assignment-development
patients select the basis/ridge by observed-action log loss; a reserved audit
does not retune them. A two-fold original-patient split learns a bridge for
missing next-state value, then adds an observation-weighted residual. Bootstrap
duplicates retain their original fold identity. Policy and assignment
specification remain frozen, so uncertainty is conditional on both. Preserve
the baseline, raw support floor, failed attempts, and the distinction between
this augmentation identity and a global double-robustness or coverage claim.
The small default uses nine bootstrap draws as an execution screen only.
The completed screen is in `docs/BENEFIT_STABILITY_RESULTS.md`: selected
assignment specifications improved audit scores, but neither revised method
had a complete observational bootstrap. Augmentation reduced first-stage
error in the successful paired fits; it did not establish calibrated family
coverage. Do not treat the method label `stable_assignment` as a success flag.

The opt-in patient-benefit study runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.patient_benefit_study`.
See `docs/PATIENT_BENEFIT_PROTOCOL.md`. It defines a new fictional world with
three decision stages, not 90 calendar days. Observation loss does not terminate
clinical utility. Progression, serious toxicity, discontinuation, and absorbing
death are separate clinical events. Both outcome models estimate total remaining
utility under one independently learned, frozen, feasible myopic continuation
policy; it is not an optimal-policy value claim. Independent observed-data
contrast selection and conditional patient bootstrap never read simulator truth.
Stochastic references belong to feedback and carry separate Monte Carlo errors.
Failed fits/resamples remain in denominators; small development screens do not
establish coverage. Legacy RA serving and dose/oncology clinical gates are unchanged.
See `docs/PATIENT_BENEFIT_RESULTS.md` for the completed fresh-seed screen:
6/8 point fits completed, but only the four randomized fits had complete
bootstraps. Observational intervals were withheld. First-stage error remains;
post hoc oracle assignment checks are feedback diagnostics, not selection data.

Stage-specific target diagnostics run with
`PYTHONPATH=src python3 -m treatmentrx.feedback.target_alignment`.
See `docs/TARGET_ALIGNMENT_DIAGNOSTIC.md`. This is a feedback-only ablation,
not a replacement serving estimator. Legacy mean-transition oracle references
are not exact stochastic optimal values; retention and complete-followup
targets differ. Never select a target because it produces better coverage.
Preserve the distinction between the RA service and dose research StudyBundle.

October review remediation: missing values and observation dates no longer become
zero; explicit unconfirmed diagnosis assertions cannot route. The exact-label
research adapter retains condition verification metadata and supports standard
observation timestamps only with explicit baseline and availability. See
`docs/INPUT_DATA.md` for compatibility changes. Holdout summaries no longer use
ITT/PP/as-treated labels. The legacy aleatoric field describes completed-trajectory
SD, not conditional irreducible noise. Subgroup precision sensitivity reuses the
serving decision rule; coverage Monte Carlo SE clusters by independent fit.

`PYTHONPATH=src python3 -m treatmentrx.feedback.pipeline_validation` refits the
complete serving workflow in isolated subprocesses and checks all 15 unordered
pairs on independent simulated assessment patients. It is diagnostic, not a
release gate. `simulated_bundles` now withholds the last observed treatment when
constructing a decision request; full-history `trajectory_to_bundle` is unchanged
for ingestion audits. Histories beyond the fitted horizon are rejected rather
than clamped, so earlier serving figures based on post-terminal requests are
historical, not current measurements.

`PYTHONPATH=src python3 -m treatmentrx.feedback.oncology_readiness --profile breast_hr_positive_her2_negative_metastatic`
prints the draft data contract, or assesses an explicitly supplied JSON cohort
with `--input`. See `docs/ONCOLOGY_DATA_FEASIBILITY.md` and
`docs/ONCOLOGY_ESTIMAND_SAP_DRAFT.md`. Drafts never register oncology workflows;
the RA estimators reject mismatched target fingerprints even with identical arms.

Dose-contrast selection is opt-in with `selected_contrast` and
`PYTHONPATH=src python3 -m treatmentrx.feedback.contrast_revision`.
See `docs/CONTRAST_SELECTION.md`. Common training-only AIPW dose targets replace
value loss only in this mode; preserve the comparator objective and support
rules. Oracle error decomposition belongs exclusively to feedback after all
selection/auditing, never to estimator fitting or model selection. Its signed
components can cancel; their RMS values must not be added or treated as causal
attributions. Final-test histories used for diagnosis are consumed development
data, not a reusable confirmatory set.

Prospective audit sizing and boundary-aware continuation are opt-in research:
`PYTHONPATH=src python3 -m treatmentrx.feedback.profile_audit_sizing`, then
`PYTHONPATH=src python3 -m treatmentrx.feedback.switching_revision`.
See `docs/AUDIT_SIZING_AND_BOUNDARIES.md`. Oracle quantities belong only to
explicit sizing controls, never fitted-agent training. The new first-stage
candidate learns transitions and propagates the frozen continuation policy
through joint residual nodes. Its invariant-history assumptions are fictional-
profile restrictions. Preserve external audit separation, failed fits/resamples,
the raw support floor, and disabled clinical gates.

The assignment/profile diagnostic runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.assignment_profiles`.
See `docs/ASSIGNMENT_PROFILE_CHECKS.md`. Assignment ridge/temperature are selected
only on development assignment labels, then frozen through nuisance refits and
patient bootstraps. Independent profile-audit patients provide an approximate
neighborhood equivalence screen, not proof of pointwise calibration. Unsupported
or imprecise checks force first-stage review; no clinical gate changes.

The stabilization ablation runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_stability`.
See `docs/SEQUENTIAL_STABILITY.md`. It compares the previous continuation
procedure with fixed partial-pooling/assignment regularization and a smaller
14-term modifier-interaction candidate. Data partitions, raw overlap thresholds
and clinical gates are retained; shrinkage adds possible bias and requires
independent evaluation before any calibration claim.

The continuation redesign runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_revision`.
See `docs/SEQUENTIAL_VALUE_REDESIGN.md`. It separates policy learning from
sequential model selection, constructs cross-fitted corrected continuation
targets, and selects first-stage models on action-balanced sequential-value
loss. This is a new development diagnostic, not a replacement for the locked
v3 results or evidence of calibrated conditional inference.

The prespecified v3 run uses
`PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_v3`.
See `docs/UNCERTAINTY_V3.md` for development-only inference complexity
selection, the sample-size stress study, a simulated overlap-screen audit, and
the independent 200-dataset/499-bootstrap assessment. It is a synthetic study;
the dose-serving clinical gate remains disabled.

The v2 diagnostic comparison runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_revision`.
See `docs/UNCERTAINTY_REVISION_V2.md`. It adds fixed nonlinear/modifier FQE
bases, paired fresh-seed evaluation and a dose-frequency/sample-size support
grid. Count-based cohort proxies are not clinical sample-size calculations.
No evaluation outcome can open the clinical gate.

The uncertainty milestone is now executable with
`PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_validation`.
See `docs/UNCERTAINTY_VALIDATION.md`. It uses honest development/inference/test
splits, frozen common-continuation FQE, seven exact-truth stress scenarios and
two provisional simultaneous-band methods. Research recommendations from this
experiment are distinct from clinical authorization. Neither a favorable smoke
run nor any report flag may enable clinical recommendations. Keep the finite
probe family, conditional selected-policy target and model-dependence explicit.

The opt-in `regimens` command implements the professor-driven dose/model-library
revision. See `docs/DOSE_AWARE_WORKFLOW.md` for architecture, statistical targets
and outstanding gates. It fits 16 uniquely identified algorithm/feature
variants on a separate fictional-dose cohort, selects complete policies with
patient-grouped validation, and exports an HTML case and frozen JSON models.
It does not replace the class-level RA service. Its research candidate is
separate from `recommended_action`, which remains null until valid simultaneous
post-selection effect inference and independent clinical validation exist.
Never interpret bootstrap selection frequencies or observed-outcome RMSE as
calibrated treatment-effect uncertainty. Never feed clinical FHIR data directly
to the fictional-dose profile or use its safety constants as prescribing rules.

`RECOMMEND` now requires a singleton simultaneous-confidence candidate set
**and** a smallest simultaneous lower bound clearing the care-goal threshold.
Of those two the second is what moved the rate: measured over 120 patients the
singleton rule alone would recommend 34, and the lower-bound bar takes it to
14. Their combination sets an effective point-gap bar of **~0.071** (the 0.02
threshold plus a 0.051 simultaneous half-width) against a population whose mean
true top-two gap is 0.044, which is why three heavily overlapping strata —
TNF-naive at 66% of the cohort, anti-CCP negative, and the top
disease-activity tertile, union 207 of 240 patients — read **exactly 100%**
abstention.

**The bar decomposes, and the obvious culprit is its smallest term.** At the
mean contrast SE of 0.01726 it is `0.0200` (the care-goal threshold) plus
`0.0338` (an ordinary pointwise 95% half-width) plus `0.0168` (what Bonferroni
adds on top). Ordinary sampling uncertainty at this cohort size dominates, not
the multiplicity correction — and dropping the all-pairs family entirely, which
invariant 32 argues against anyway, moves recommendations from 14/120 only to
21/120 even with the singleton requirement also waived. The lever is sample
size or the threshold, not the family. That is a decision rather than a defect,
written up in `docs/OPEN_CLINICAL_DECISIONS.md` §1 and as a sendable draft in
`docs/PROFESSOR_EMAIL.md`.

Missing ALT or eGFR blocks feasible actions; a *stale* or undated one warns
(invariant 81) — `StageRecord.feature_days` carries the measurement date, which
Layer 1 used to discard, and `SAFETY_LAB_MAX_AGE_DAYS` is an illustrative
placeholder that fires on 0 of 40 cohort patients because the simulator writes
every lab fresh. Measured EULAR scoring raises on
missing pre/post DAS28 unless an explicit, traceable fallback is supplied.
The current synthetic serving estimators reject measured or fallback-derived
history endpoints rather than silently treating them as the training scale.
The corrected-horizon synthetic audit gives 12 recommendations and 108 equipoise
decisions among 120 scored patients under the simultaneous-lower-bound minimum-benefit rule.
The SILENT gate also requires an untouched final test;
this build has none, no live data, and sequential IPW effective sample size
below its threshold. Historical figures in the change log below describe the
rules as they existed when each experiment was run; the current executable
measurements are `cli audit`, `cli power`, `cli subgroups`, and `cli transfer`.
The draft study protocol is in `docs/VALIDATION_PROTOCOL.md`.
