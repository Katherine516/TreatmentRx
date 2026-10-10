# Auxiliary retention transport beyond a constant offset: prospective protocol

Written before any outcome of this study was generated. This implements the
transport priority carried from `STAGE_RETENTION_RESULTS_20261009.md`: test
target calibration where the source differs by more than an intercept, with a
negative control the calibration should fail. Research only: nothing is
promoted, serving is unchanged, and confirmation, clinical decisions and the
email are untouched.

## Question

v6 found that recalibrating an auxiliary (N=3,200) retention model's stage
intercepts on the target repairs a source whose dropout differs by a constant
log-odds shift. That is the one change an intercept absorbs by construction.
Does calibration still help when the source and target differ in ways an
intercept cannot absorb? And does the failure show up where it should?

## Worlds (source-only; the target follows the baseline mechanism in all three)

| World | Source dropout change | Expected repair |
| --- | --- | --- |
| `auxiliary_followup` (control) | +0.8 log odds, constant | stage intercepts |
| `auxiliary_response_slope` | -2.0 x (response - 0.5) | intercept + per-stage response slope |
| `auxiliary_burden_shift` (negative control) | +1.0 on IL-6 inhibitor and rituximab only | none at stage level; only target-only data |

## Candidates (retained benefit, stage 1)

| Short name | Model |
| --- | --- |
| `target_only` | v6 `integrated_retained_full`: pooled logistic on the N=800 target |
| `aux_raw` | v6 `integrated_retained_aux_stage`: stage-intercept model on the source, uncalibrated |
| `aux_cal_intercept` | v6 `integrated_retained_aux_calibrated`: + target stage-intercept recalibration |
| `aux_cal_slope` | new: + target stage intercepts **and** per-stage response slopes (penalty 0.1) |

The first three are built by v6's own `stage_retention_study.batch`. The new one
reuses that batch's fitted source and shared backbone, so only its calibration
differs. Every bootstrap draw refits the source, the target and both
calibrations, with target and source patients resampled independently.

## Design

- Target, frozen policy, 30-patient panel and retained-benefit references are
  exactly those of `STAGE_INFERENCE_PROTOCOL_20261009.md`, recomputed with its
  seeds: the target world is the baseline in all three worlds. The protocol
  records the step-1 design identity and refuses to run if it differs.
- 40 datasets per world (target N=800, source N=3,200), in blocks 204710091,
  204730091 and 204750091, checked against every protected block.
- **Interval rule: B=40 with a t(39) critical value.** Justified for development
  screens by `STAGE_INFERENCE_RESULTS_20261010.md` (paired B=40-t minus B=200-t
  differences within 1.2 MCSE in all three cells). B=40 normal is reported too.
- Retention probability probes: fitted minus true **target** P(return) at
  responses 0.3/0.5/0.7/0.9 for every arm, on the panel's stage-0 and stage-1
  states. These are a correlated design grid, not patient observations.
- Reported per world and candidate: stage-1 value RMSE and signed error against
  the matched reference; family coverage (t and normal) with dataset MCSE;
  median t half-width; probe RMSE and signed error by stage; and paired RMSE
  ratios with delete-dataset jackknife SE. Failed fits and unavailable intervals
  stay in the denominator.
- Execution speedups that do not change any number: Python 3.11 (bit-identical
  to 3.9 on a benchmark refit; the full suite passes under 3.11), and
  `integrated_continuation.shared_raw_q`, one integration pass for candidates
  that share a backbone (bit-identity asserted in tests).

## Predictions frozen before the run

1. **T1 (control):** in `auxiliary_followup`, `aux_cal_intercept` / `aux_raw`
   stage-1 probe RMSE ratio <= 0.5.
2. **T2 (slope repair):** in `auxiliary_response_slope`, `aux_cal_slope` /
   `aux_cal_intercept` stage-1 probe RMSE ratio <= 0.67, **and** `aux_cal_slope`
   value RMSE below `aux_cal_intercept`'s.
3. **T3 (negative control):** in `auxiliary_burden_shift`, both calibrated
   candidates have stage-1 probe RMSE >= 1.5x `target_only`'s.
4. **T4 (precision payoff):** in `auxiliary_response_slope`, `aux_cal_slope`
   median t half-width <= 0.9x `target_only`'s.
5. **T5 (anchor inference):** `target_only` t family coverage >= 94% in every
   world. Its data and target are the same baseline in all three, so it
   replicates step 1's retained result with B=40.
6. **T6 (unrepaired transport is visible in coverage):** in
   `auxiliary_burden_shift`, `target_only` coverage exceeds
   `aux_cal_intercept`'s by >= 5 points.

## Decision rules fixed in advance

- T1 fails: v6's calibration result did not replicate; investigate before any
  slope claim.
- T2 holds and T3 holds: target calibration is useful only for the *form* of
  shift it models. Any real use needs a transport diagnostic that can detect an
  arm-specific difference, for example a comparison of source vs target per-arm
  return rates. Next would be to prespecify that diagnostic.
- T3 fails (calibration also repairs the burden shift): the negative control is
  too weak at this size; report it, and do not read T2 as evidence of
  slope-specific repair.
- T5 fails: B=40 + t(39) did not hold up for this candidate; return to B=200
  before interpreting coverage.
- T6 is informative either way: a burden shift that is visible in probes but
  not in coverage means coverage screens alone cannot detect transport failure.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.transport_calibration --output-dir <new-dir> --jobs 10`,
launched detached from a worktree at the frozen commit. `StudyStore` binds the
records to protocol, package source and Python version.
