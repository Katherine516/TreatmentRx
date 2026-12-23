# Stage-aware retention and target-population calibration

Status: implementation and fresh development evaluation completed. All 24
dataset sets, 192 point fits and 7,680 candidate bootstrap evaluations complete
without failures. Target calibration improves transport in the specified shift;
the main-cohort stage model misses its accuracy prediction. No model is promoted.
This is research software, not clinical validation.

## What changed

The preceding robustness screen identified two distinct limitations: pooled
stage effects and changed auxiliary follow-up. This revision implements the
corresponding comparisons without selecting a winner or changing serving.
See `STAGE_RETENTION_PROTOCOL_20261009.md` for the frozen design and predictions.

1. **Explicit stage-aware retention.** `PrecisionRetentionModel` supports the
   original pooled model, stage intercepts, and an additional stage-by-response
   deviation. Nonterminal stage is required at prediction; omitted, terminal,
   misordered and incompatible-horizon inputs are rejected. Stage intercepts
   use a 0.0001 penalty; the optional response deviation uses a fixed 0.1 penalty.
   No hard-grouped candidate enters this study.
2. **Target-population probability recalibration.** The auxiliary model's
   unfloored latent logit becomes an offset; target follow-up records estimate
   one intercept correction per risk stage. The study compares 800 and 200
   target patients. This is not calibration from demographic margins and is
   not a procedure for validating confidence-interval coverage.
3. **Joint uncertainty propagation.** Each bootstrap refits the auxiliary
   source and its target calibration, main retention, rewards and transitions.
   The nested 200 target patients are jointly resampled with the remaining 600
   main patients, preserving overlap rather than counting them as independent.
   The source cohort is independently resampled. The externally learned
   continuation policy remains frozen within each dataset's inference.
4. **Separate observation-weight ablation.** One candidate uses the fitted
   stage-aware probabilities for cumulative observation weights and refits its
   own outcome/transition backbone. The other seven retain the existing weights
   and share a within-draw backbone. This separates multiplier changes from
   observation-weight changes; it is not a simultaneous serving rewrite.
5. **Consistent stage dispatch.** Both conditional integration and the research
   joint-path numerical evaluator pass the actual risk stage. Legacy retention
   objects remain supported by their explicit older interface; internal
   `TypeError`s are not swallowed to guess which interface was intended.
6. **Failure and provenance controls.** Stage-specific event/support checks,
   declared horizon/window matching, protected seed ranges and retained failed
   attempts remain explicit. A matching window identifier is a declaration,
   not proof that measurement or follow-up capture transports in real data.

Primary implementation: `estimation/retention_precision.py`,
`estimation/stage_retention.py`, `feedback/stage_retention_study.py` and v6 of
`feedback/integrated_continuation_study.py`, all under `src/treatmentrx/`.
The runner and read-only analysis are `scripts/run_stage_retention.py` and
`scripts/analyse_stage_retention.py`.

## Evaluation design

Twenty-four independent dataset sets: eight each for baseline, stage shift,
and auxiliary-only changed follow-up. Each uses independent policy/main cohorts
of 800, an auxiliary cohort of 3,200, three assessment trajectories and B=40
patient bootstraps. Eight candidates are assessed at stages 1 and 2, conditional
on the same independently learned policy. Probability probes additionally
cover risk stages 0 and 1. The two scientific targets remain separate.

The 24 assessment profiles per world are clustered in eight datasets; 360
contrasts are not 360 independent replications. Empirical coverage MCSE can
equal zero in an all-success small screen; that does not establish certainty
about population coverage. B=40 is also too small to certify bootstrap stability.

## Results

Values below are stage-1 contrasts normalized by the two remaining stages.
Coverage means all 15 unordered action pairs cover the matched-policy reference
for a patient-stage profile, with unavailable fits counted as failures. Width
means the median available pairwise half-width, not the width of an aggregate
policy-value estimate. The complete anchor estimates a different target.

### Baseline

| Candidate | Contrast RMSE | Family coverage | Median half-width |
| --- | ---: | ---: | ---: |
| Complete anchor | 0.009070 | 87.5% | 0.026999 |
| Full pooled | 0.015711 | 100.0% | 0.053503 |
| Stage intercept | 0.015798 | 100.0% | 0.053371 |
| Stage response | 0.016269 | 100.0% | 0.053818 |
| Stage weights | 0.015821 | 100.0% | 0.053405 |
| Auxiliary stage | 0.012802 | 95.8% | 0.039227 |
| Calibrated auxiliary, target 800 | 0.012714 | 95.8% | 0.039011 |
| Calibrated auxiliary, target 200 | 0.013200 | 95.8% | 0.040783 |

Extra stage terms do not improve baseline value accuracy. The extra response
term increases RMSE relative to the stage-intercept model, consistent with the
prespecified complexity prediction. Auxiliary data improve precision in this
compatible-source world; this is not sufficient evidence for transport.

### Stage-shift world

| Candidate | Contrast RMSE | Family coverage | Median half-width |
| --- | ---: | ---: | ---: |
| Complete anchor | 0.010139 | 95.8% | 0.026002 |
| Full pooled | 0.023955 | 91.7% | 0.062433 |
| Stage intercept | 0.026174 | 100.0% | 0.073797 |
| Stage response | 0.026762 | 100.0% | 0.074725 |
| Stage weights | 0.026229 | 100.0% | 0.074145 |
| Auxiliary stage | 0.017554 | 91.7% | 0.046261 |
| Calibrated auxiliary, target 800 | 0.017764 | 91.7% | 0.046942 |
| Calibrated auxiliary, target 200 | 0.017125 | 91.7% | 0.047197 |

**The primary stage-intercept accuracy prediction fails.** Value RMSE rises
approximately 9.3%, while the median half-width rises 18.2%. Coverage increases
alongside wider intervals; that must not be reported as a precision gain.
Stage-1 probe RMSE falls from 0.090352 to 0.081407 (9.9%), below the predicted
15% reduction. At stage 0, probe RMSE falls from 0.131600 to 0.069135, but that
is probability accuracy, not evidence of stage-0 treatment-value inference.

The separate stage-weight change alters stage-1 RMSE only about 0.2% relative
to the stage-intercept multiplier. This world does not show a substantial
observation-weight gain. The larger compatible auxiliary cohort reduces value
RMSE to 0.017554, but observed coverage is only 91.7%; it is not qualified.

Observed risk-event support helps frame the precision issue without proving
its cause. The main stage-0 fits see only 36–53 losses among 800 people; stage 1
has 155–177 losses among 747–764 people. The auxiliary fits have 144–188 stage-0
losses among 3,200 and 612–690 stage-1 losses. Total entry N obscures this
imbalance. Future sizing should use stage/action/history event support and
treatment-value precision, not simply whether an extra coefficient is included.

### Auxiliary-follow-up world

| Candidate | Contrast RMSE | Family coverage | Median half-width |
| --- | ---: | ---: | ---: |
| Complete anchor | 0.009490 | 91.7% | 0.026140 |
| Full pooled | 0.017380 | 91.7% | 0.051684 |
| Stage intercept | 0.017342 | 91.7% | 0.051524 |
| Stage response | 0.017723 | 91.7% | 0.051811 |
| Stage weights | 0.017279 | 91.7% | 0.051522 |
| Auxiliary stage | 0.021193 | 66.7% | 0.044293 |
| Calibrated auxiliary, target 800 | 0.014321 | 95.8% | 0.036245 |
| Calibrated auxiliary, target 200 | 0.014576 | 91.7% | 0.036414 |

Target N=800 calibration reduces value RMSE **32.4%** versus the uncalibrated
auxiliary model and stage-1 probe RMSE **73.6%** (0.128918 to 0.034045).
Probe signed error moves from -0.111077 to -0.001785. Median interval half-width
falls **18.2%**. The paired value-RMSE ratio is 0.676 with exploratory
delete-dataset jackknife SE 0.119; the coverage difference is +29.2 percentage
points with dataset-level MCSE 11.7 points. These are noisy development findings,
not a transportability or nominal-coverage acceptance result.

**The small-calibration width prediction fails.** Using 200 instead of 800
target patients raises the pooled median half-width only 0.47%, not the
predicted 10%. Probability-probe RMSE nevertheless increases 34.7% (0.034045
to 0.045842), value RMSE increases 1.8%, and coverage falls from 95.8% to 91.7%.
This does not establish that 200 target patients are adequate. Width alone
does not measure retention probability accuracy or validate clinical sizing.
The ratio of mean dataset-specific median widths is also reported in JSON;
it is a different summary from the ratio of pooled medians used for P3.

The source shift is a constant log-odds change, so an intercept correction is
structurally appropriate by construction. The result does not test correction
of source/target arm-by-response or covariate-effect changes.

### All prespecified predictions

| Prediction | Observed comparison | Result |
| --- | --- | --- |
| P1: stage model reduces stage-shift value/probe RMSE by >=10% / >=15% | Value +9.3%; probe -9.9% | Both parts fail |
| P2: target calibration reduces shifted-source value/probe RMSE by >=10% each | Value -32.4%; probe -73.6% | Both parts met |
| P3: target 200 gives >=10% wider intervals than target 800 | +0.47% | Fails |
| P4: stage weights change value RMSE by <10% versus stage multiplier only | +0.21% | Met |
| P5: baseline stage-response term does not reduce value RMSE by >=10% | RMSE +3.0% | Met |
| P6: shared-backbone terminal bootstrap contrasts match exactly | All 259,200 comparisons identical | Met |

No failed prediction was redefined after results were seen. No assessment-driven
candidate selection or penalty tuning was performed.

### Terminal stage remains an unresolved inference gate

| World | Shared-backbone terminal family coverage | Stage-weight ablation |
| --- | ---: | ---: |
| Baseline | 83.3% | 79.2% |
| Stage shift | 91.7% | 91.7% |
| Auxiliary follow-up | 87.5% | 95.8% |

The common terminal reference is exact and unaffected by retention multipliers.
The seven shared-backbone candidates have identical point estimates and all
common bootstrap contrasts. The separate weight ablation changes the backbone
and therefore is not subject to that identity rule; its mixed results do not
justify a weight replacement.

Across the three worlds, the shared-backbone terminal rate is descriptively
63/72 profiles (87.5%); this is a mixture of worlds, not a single-population
acceptance estimate. Dataset-level MCSE is approximately 3.36 percentage points.
The standardized contrast-error mean/SD are -0.046/1.020 across correlated pairs:
apparently ordinary central spread does not establish adequate interval tails
or family coverage. B=40 variability, bias and poorly supported histories remain
candidate explanations, not resolved diagnoses.

### Numerical checks, abstention and failures

All reference-precision and integration-refinement checks pass. The largest
refinement change is 0.000514, below the 0.001 contrast budget. These are point-fit
resolution diagnostics, not proofs of absolute integration error for every draw.
All 960 joint bootstrap resamples refit their estimated components; the legacy
and stage-weight backbones are separately refitted within each resample.

Stage-1 recommendations out of 24 profiles per world:

| Candidate | Baseline | Stage shift | Auxiliary follow-up |
| --- | ---: | ---: | ---: |
| Full pooled | 4 | 1 | 6 |
| Stage intercept | 4 | 0 | 6 |
| Auxiliary stage | 5 | 5 | 9 |
| Calibrated auxiliary, target 800 | 4 | 5 | 9 |
| Calibrated auxiliary, target 200 | 4 | 5 | 9 |

For target-800 calibration, abstention is 83.3%, 79.2%, and 62.5% respectively.
Every other profile here is an abstention, not an unavailable fit. There are no
observed below-margin recommendations in either assessed stage for any candidate.
All recommendations remain above the minimum benefit after accounting for the
reference band. These small counts do not establish safety or the value of the
complete system: clinician-led fallback was not observed or evaluated.

Minimum independent transition support is 12–15 across the world's reported
cells. Finer treatment histories may have less support; the new retention data
do not increase main-cohort outcome/transition support.

## Recommended next priorities

1. **Diagnose terminal family undercoverage before whole-horizon expansion.**
   Prespecify a terminal-only study with exact references, larger bootstrap
   counts and fresh independent datasets. Separate bootstrap Monte Carlo noise
   from estimator bias/interval-tail error; examine endpoint-heavy outcomes and
   action/history support, retaining failed fits. Compare error quantiles and
   simultaneous coverage, not only average standardized-error SD. Do not tune
   a critical value on this study's consumed assessments.
2. **Qualify retention precision and calibration transport.** Retain the
   stage-aware and target-calibrated candidates for research, not serving.
   Size on stage/action/history returns and losses and treatment-value precision.
   Compare target/source size allocations under a fresh protocol, with negative
   controls where source arm-by-response or covariate effects change. An
   intercept-only calibration should be allowed to fail that transport check.
   Use more independent datasets and bootstrap-stability checks before claiming
   95% coverage or that a small target cohort is sufficient.
3. **Then evaluate the whole horizon.** Expand joint-path numerical qualification
   near policy-switching boundaries and sparse histories, use the same qualified
   integration rule in every bootstrap, and explicitly evaluate stage-0 value
   inference. Stage-0 probability-probe improvements do not satisfy this step.
4. **Keep clinical and confirmation decisions separate.** Resolve dropout
   meaning, observation windows versus calendar-time targets, paper question,
   acceptable error/abstention and authorized feasibility data with reviewers.
   Freeze one reviewed procedure before using confirmation block 203010081.
   Do not send the professor email or obtain patient-level data without authority.

## Current agent-layer implications

| Layer | Current change and boundary |
| --- | --- |
| Data | Explicit risk-stage/window/horizon checks added for research fits; no real cohort or new clinical event definition |
| Estimation | Stage-aware retention, offset calibration and separate weight ablation implemented; conditional frozen-policy research only |
| Decision | Existing target-compatibility, simultaneous intervals and minimum-benefit rule unchanged; no new member promoted |
| Safety | Existing serving checks unchanged; zero synthetic false recommendations is not clinical safety evidence |
| Agent/orchestration | Serving workflow and human oversight unchanged; professor email remains on hold |
| Feedback | Fresh v6 paired evaluation, full-component bootstrap, numerical checks and failed-prediction accounting completed; uncertainty gate unresolved |

## Verification and provenance

- **1,243 tests passed**, no skips, across all 62 discovered test modules run
  in isolated parallel processes. Nineteen new tests exercise the new APIs,
  calibration likelihood, support/refusal rules, nested resampling, compatible
  targets, stage dispatch and failure denominators. Both full runs pass: the
  frozen implementation in 314.717 seconds and the final metadata-corrected
  code in 167.213 seconds. Neither run has skipped tests.
- The initial serial regression run was interrupted to run the modules in
  parallel; its original log is retained and is not represented as a completed
  passing run. Per-module logs and the exact discovered/executed test counts
  are retained in the same raw artifact directory.
- The original pooled-retention coefficients match the pre-revision
  implementation exactly on the N=800 regression fixture (seed 1119), in
  addition to the ordinary probability-regression tests.
- All six serving audit sections exactly match the preceding checkpoint.
  The cross-cutting section differs only in measured runtime; deterministic
  behavior remains unchanged. No candidate entered serving, no release gate
  advanced, no confirmation outcomes were accessed and no email was sent.
- Frozen source/protocol checkpoint: `32b6e13`.
- Package-source SHA-256:
  `c546800cba7925cf2cf3c1c440fb0e276a42c38e2caa5d2a91c903c06a188a03`.
- Raw stores and verification logs:
  `artifacts/stage_retention_20261009.3L2rf2/`.
- Final read-only analysis: `docs/results/stage_retention_v6_20261009.json`.
  SHA-256 `cc370945011b1139ea6c4eacd718c18275d2fc5dc62b3f1113e6104c2f2ec5ec`.
  Re-running the analysis on the saved worker records produces a byte-identical
  file without refitting any candidate or accessing new evaluation data.
- Source archive:
  `/Users/dongli/Documents/TreatmentRx-archives/stage-retention-source-32b6e13.tar.gz`.
  SHA-256 `22a1eef705d602c30c0f1b79f07af75945a93aa002b384e1dadc04be60110fc0`.
- Portable raw archive, all **163 source files verified byte-for-byte**:
  `/Users/dongli/Documents/TreatmentRx-archives/stage-retention-v6-20261009-32b6e13-portable.tar.gz`.
  SHA-256 `ec26deacf44e9bd5155c4102c1ddd2710db8186925c28a8ecc2c14c8a9ea9f1e`.
  The raw store contains a per-file checksum manifest. Portable packaging omits
  macOS-generated AppleDouble metadata; the initial platform archive is retained
  too. No original study records, interrupted logs or earlier files were deleted.
- All 23 documentation tests pass again after the report/index updates.

### Post-run metadata correction

The frozen observation-window identifier incorrectly said `equally_spaced`.
The RA generator actually varies visit intervals with disease activity and
noise. After the runs finished, the current identifier was corrected to
`synthetic_ra_next_decision_variable_intervals_v1`, and the batch propagates
that explicit protocol field. Fitting and reference targets remain per decision,
not fixed calendar-time outcomes. The original archived protocol/metadata are
preserved; the protocol has an explicit post-run erratum rather than silently
rewriting what was run. All **96 raw action values** across eight candidates
and stages 1/2 match exactly before/after the metadata correction on fixture
1120. This does not introduce a duration-aware model or a clinical time window.
The metadata-only correction is checkpoint `810475d`; the fitted study remains
at `32b6e13`. Resuming a consumed study with changed source/metadata is refused
by the existing fingerprint guard; use the frozen snapshot for reproduction.

## Boundaries that remain

This is conditional inference for a frozen policy, not inference about policy
learning or selection. Stage-0 statistical inference and sparse treatment-history
support are not resolved by better retention models. The new study assesses
intercept-compatible transport changes, not arbitrary source/target slope
differences or real-site clustering. No real cohort is available.

Clinical owners still need to define whether dropout means missing observation
or end of benefit, the return window, the paper question and acceptable error/
abstention criteria. Complete and retained benefit remain distinct research
targets. The confirmation block remains locked and the professor email unsent.
