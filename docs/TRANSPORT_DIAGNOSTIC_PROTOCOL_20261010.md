# Arm-level transport diagnostic: size and power, prospective protocol

Written before any outcome of this study was generated. This implements
recommendation 1 of `TRANSPORT_CALIBRATION_RESULTS_20261010.md`. Research only:
no gate is adopted, nothing is promoted, serving is unchanged.

## Question

A source differing on two arms ruined contrast coverage (31-34%) while pooled
probability error looked fine. Can a prespecified test on the **target's own
follow-up** detect arm-level disagreement between the calibrated source and the
target, while passing when the source differs only in a form the calibration
models? And how large must an arm shift be before it is detected?

## The diagnostic

`stage_retention.arm_transport_test`: an efficient score test of adding one
correction per non-reference arm (5 df, pooled over the two risk stages) to the
target calibration model. The arm score is adjusted for the calibration terms
fitted on the same target rows. The primary null model is the slope calibration
(stage intercepts plus stage response slopes), which nests the intercept-only
form. Level alpha = 0.05.

**Design decision made before the run, from a unit fixture outside every study
block.** As first written, the test treated the source logit as a known offset.
On a no-shift fixture (target N=1,600) it gave p = 0.003. Theory says the
ignored source-estimation error inflates the statistic by about
1 + N_target/N_source, which is several-fold size inflation at alpha = 0.05. The
test now adds D Sigma D' to the score variance, where D is the efficient score's
derivative in the source coefficients and Sigma is the source's model-based
covariance (`PrecisionRetentionModel.covariance()`). On the same fixture the
statistic fell by a factor of 1.52, as predicted. The known-offset statistic is
still computed and reported, so the effect of the correction is measured here,
not assumed.

Secondary tests, reported but not gating:
- the same test by arm and stage (10 df);
- the arm test against the intercept-only calibration;
- the known-offset version of the primary test.

## Design

| World | Source change (target always baseline) | Expected gate result |
| --- | --- | --- |
| `baseline` | none | pass (size) |
| `auxiliary_followup` | +0.8 log odds, constant | pass (absorbed by calibration) |
| `auxiliary_response_slope` | -2.0 x (response - 0.5) | pass (absorbed by the slope terms) |
| `auxiliary_burden_small` | +0.25 on IL-6 inhibitor and rituximab | power |
| `auxiliary_burden_moderate` | +0.5 on those arms | power |
| `auxiliary_burden_shift` | +1.0 on those arms | power |

- 200 independent datasets per world: target N=800, source N=3,200 (v6's
  stage-intercept source model). Blocks 204770091 + 20000k, k = 0..5, checked
  against every protected block.
- Point fits only. Each dataset also fits an arm-aware calibration
  (`terms="arm"`, arm penalty 2) and records its corrections against the known
  truth (+shift on the two burden arms, 0 elsewhere).
- Failed datasets are listed and never counted as passes.
- Binomial MCSE for rejection rates: about 1.5 points at 5% and 3.5 points at 50%.

## Predictions frozen before the run (primary test, alpha = 0.05)

1. **D1 (size):** `baseline` rejection rate <= 7.5%.
2. **D2:** `auxiliary_followup` rejection rate <= 7.5%.
3. **D3:** `auxiliary_response_slope` rejection rate <= 7.5%.
4. **D4:** power >= 95% at a 1.0 log-odds arm shift.
5. **D5:** power >= 50% at 0.5.
6. **D6:** power < 50% at 0.25.
7. **D7:** at the 1.0 shift, the arm-aware calibration's mean corrections for
   both burden arms are within 0.15 of the truth.

## Decision rules fixed in advance

- D1-D3 fail: the gate's false alarms would discard usable auxiliary data; do
  not adopt it as specified. If the known-offset version also fails by more,
  report how much the correction helped.
- D4 fails: the gate cannot be relied on even for the shift that destroyed
  coverage; target-only remains the only option.
- D5 and D6 map the detection boundary. Whether a shift that **passes** the gate
  still harms coverage is tested in step 2
  (`ARM_CALIBRATION_PROTOCOL_20261010.md`). A gate is only useful if shifts it
  misses are also ones that do little harm.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.transport_diagnostic --output-dir <new-dir> --jobs 10`,
detached, from a worktree at the frozen commit.
