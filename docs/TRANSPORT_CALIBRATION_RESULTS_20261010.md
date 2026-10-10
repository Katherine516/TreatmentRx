# Auxiliary retention transport beyond a constant offset: results

Status: completed under `TRANSPORT_CALIBRATION_PROTOCOL_20261010.md` (frozen
`75c4a7f`, Python 3.11.15). 150 of 150 workers completed: 30 reference and 120
datasets. There were no failures, and every interval was available (4
candidates x 120 datasets x B=40). Four of six predictions are met; T2 and T3
fail. Wall-clock time was 40 minutes. Synthetic research evidence; nothing is
promoted.

## Answer

1. **A constant source shift is repaired by intercept calibration.** This
   replicates v6 with 40 datasets.
2. **A response-slope shift is only partly repaired by the new slope term.**
   Bias falls and coverage recovers, but probability error does not fall as far
   as predicted.
3. **An arm-specific source shift is invisible to pooled probability accuracy
   but destroys contrast inference.** Calibrated auxiliary models cover the
   arm-pair family only 31-34% of the time, against 97% for the target-only
   model, while their pooled probe RMSE is *lower* than target-only's. This is
   the main finding. Pooled calibration metrics cannot certify transport for a
   method whose output is a between-arm contrast.

## Stage-1 retained-benefit results (40 datasets per world, B=40, t(39))

### Control: constant shift (`auxiliary_followup`)

| Candidate | Value RMSE | Family coverage | Median half-width | Stage-1 probe RMSE |
| --- | ---: | ---: | ---: | ---: |
| target_only | 0.0192 | 95.3% ± 1.9 | 0.0542 | 0.080 |
| aux_raw | 0.0195 | 74.9% ± 2.7 | 0.0447 | 0.131 |
| aux_cal_intercept | **0.0124** | 95.7% ± 1.3 | **0.0372** | **0.037** |
| aux_cal_slope | 0.0127 | 96.2% ± 1.3 | 0.0386 | 0.044 |

Intercept calibration versus raw: probe RMSE ratio 0.279 (jackknife SE 0.016)
and value RMSE ratio 0.634 (0.017). Versus target-only, value RMSE is 0.644x
with 31% narrower intervals. The unneeded slope term costs a little: probe
1.20x, value 1.03x.

### Slope shift (`auxiliary_response_slope`)

| Candidate | Value RMSE | Signed value error | Family coverage | Median half-width | Stage-1 probe RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| target_only | 0.0194 | +0.0010 | 94.7% ± 1.5 | 0.0546 | 0.082 |
| aux_raw | 0.0157 | +0.0032 | 87.7% ± 2.2 | 0.0396 | 0.066 |
| aux_cal_intercept | 0.0162 | +0.0032 | 88.7% ± 2.1 | 0.0405 | 0.070 |
| aux_cal_slope | **0.0143** | +0.0016 | **94.3% ± 1.4** | 0.0412 | **0.053** |

The slope term reduces value RMSE 11.3% versus intercept-only (ratio 0.887 ±
0.018), halves the signed bias and restores coverage from 88.7% to 94.3%.
Stage-1 probe RMSE falls only to 0.762x (± 0.053), short of the predicted 0.67x.
Its stage-1 signed probe error is +0.001, against -0.015 for intercept-only, so
the remaining error is mostly variance, including stage 0's few losses.
Intercept-only calibration does not help here (value 1.03x raw).

### Negative control: burden arms only (`auxiliary_burden_shift`)

| Candidate | Value RMSE | Family coverage | Median half-width | Stage-1 probe RMSE |
| --- | ---: | ---: | ---: | ---: |
| target_only | **0.0186** | **97.0% ± 0.9** | 0.0552 | 0.087 |
| aux_raw | 0.0347 | 31.8% ± 2.5 | 0.0421 | 0.096 |
| aux_cal_intercept | 0.0301 | 30.9% ± 2.8 | 0.0386 | **0.075** |
| aux_cal_slope | 0.0299 | 34.3% ± 3.1 | 0.0400 | 0.078 |

Value RMSE is 1.6x target-only and intervals are narrower, so coverage
collapses. Yet both calibrated candidates have **lower** pooled probe RMSE than
target-only (0.862x and 0.895x). The probes average over six arms. The source
error sits in two of them, and intercept calibration spreads that error across
all six. A between-arm contrast is exactly the quantity that error biases: the
burdensome arms' retention is wrong *relative to* the others.

## Prespecified predictions

| Prediction | Observed | Result |
| --- | --- | --- |
| T1: control, cal_intercept/raw stage-1 probe RMSE <= 0.5 | 0.279 | Met |
| T2: slope world, cal_slope/cal_intercept probe <= 0.67 **and** lower value RMSE | 0.762; value 0.887x | **Fails** (probe part) |
| T3: burden world, both calibrated probe RMSE >= 1.5x target_only | 0.862x, 0.895x | **Fails** |
| T4: slope world, cal_slope half-width <= 0.9x target_only | 0.755x | Met |
| T5: target_only coverage >= 94% in every world | 95.3 / 94.7 / 97.0% | Met |
| T6: burden world, target_only minus cal_intercept coverage >= 5 points | +66.1 points | Met |

**Applying the decision rules as written.** The T3 rule anticipated that a
failure would mean calibration *repaired* the burden shift, i.e. the negative
control was too weak. That is not what happened. The negative control was
strong (T6 by 66 points); the prespecified metric, pooled probe RMSE, was blind
to it. As the rule requires, T2 is not read as evidence of slope-specific
repair beyond the measured partial gains. T5 confirms B=40 + t(39) for the
target-only candidate across three independent replications of the baseline
target (40 datasets each).

## Implications

- **Transport checks must be arm-level, because the method outputs between-arm
  contrasts.** Any future use of auxiliary retention data needs a prespecified
  diagnostic comparing target and calibrated-source return behavior *within
  each arm* (and within arm x response bands), with power to detect a 1-log-odds
  arm difference at the target's size. Pooled calibration or probe RMSE is not
  such a diagnostic.
- **Auxiliary data are valuable only when the shift is of a form the
  calibration models.** In the two repairable worlds, calibrated auxiliary
  retention beats target-only by 26-36% in value RMSE with about 25-31%
  narrower intervals. In the arm-shift world it is unusable. Without a
  diagnostic that can tell these apart, the target-only model (94.7-97.0% in
  all worlds) is the only defensible default.
- **Precision of the slope term.** With few stage-0 losses (36-53 per 800 target
  patients in v6), a per-stage slope is noisy. Pooling the slope across stages
  is the obvious variance reduction to test.

## Recommended next steps

1. **Prespecify an arm-level transport diagnostic and test its power** on these
   three worlds plus a no-shift world. For example: per-arm observed versus
   calibrated-predicted target return counts, with a family-wise test. Success
   means it flags the burden world, passes the constant and slope worlds after
   their respective calibrations, and holds its size in the no-shift world.
2. **Then consider arm-aware calibration** (shrunken per-arm intercept
   corrections on the target) as a candidate repair, judged on contrast coverage,
   not probe RMSE.
3. **Learned-policy variation remains untested** (from
   `STAGE_INFERENCE_RESULTS_20261010.md`) and is now cheap to run with B=40 +
   t(39), Python 3.11 and the shared integration pass.

## Provenance

- Frozen at `75c4a7f`. Store manifest: source SHA-256 prefix `c866887932f2d8b5`,
  protocol `d01d2131be9bda99`, Python 3.11.15. Run detached from a worktree at
  that commit (`artifacts/transport_calibration_20261010_frozen/chain.log`).
- Raw store: `artifacts/transport_calibration_20261010/`. Summary copy:
  `docs/results/transport_calibration_v1_20261010.json`, SHA-256
  `a1fd0f78276886eb38d88cb2a46cabd82eeaaad46083ebd57acc993c2ca577c1`.
- Seed blocks 204710091, 204730091 and 204750091 are now consumed. The
  references reuse the stage-1 design's seeds by construction (no new data).
