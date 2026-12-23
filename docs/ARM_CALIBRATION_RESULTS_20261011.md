# Arm-aware calibration and a transport gate: results

Status: completed under `ARM_CALIBRATION_PROTOCOL_20261010.md` (frozen
`6dc08a7` before the companion diagnostic results were read; Python 3.11.15;
57 minutes). All 230 workers completed with no failures. Every candidate had a
point fit and an interval in all 200 datasets (B=40 each). Four of six
predictions are met; A3 and A5 fail. Nothing is promoted. Synthetic research
evidence only.

## Answer

1. **Arm-aware calibration is a robust repair within the tested shift family.**
   It holds 94.5-96.5% family coverage in every world, including the 1.0
   arm shift where the slope-only calibration covers 36%. Its value RMSE is
   12-20% below target-only everywhere, with intervals about 15% narrower.
2. **It costs precision when no arm shift exists.** Its RMSE is 12-15% above the
   slope-only calibration in the no-shift and slope worlds.
3. **A re-gated estimator is safe but gives back most of the gain.** Re-running
   the gate in every bootstrap draw makes the intervals reflect the gate's own
   instability. Coverage is 95-99% everywhere, but intervals are nearly as wide as
   target-only's. **A decide-once gate would not be safe**: where it passed at the
   0.5 shift, the slope-calibrated model's own intervals covered only 81.7%.

## Stage-1 retained-benefit results (40 datasets per world, B=40, t(39))

| World | Candidate | Value RMSE | Family coverage | Median half-width |
| --- | --- | ---: | ---: | ---: |
| No shift | target_only | 0.0188 | 95.1% ± 1.2 | 0.0545 |
| | aux_cal_slope | **0.0138** | 96.1% ± 1.3 | **0.0403** |
| | aux_cal_arm | 0.0158 | 95.3% ± 1.4 | 0.0466 |
| | gated | 0.0141 | 98.7% ± 0.9 | 0.0502 |
| Slope shift | target_only | 0.0193 | 95.9% ± 1.2 | 0.0552 |
| | aux_cal_slope | **0.0145** | 95.9% ± 1.1 | **0.0426** |
| | aux_cal_arm | 0.0163 | 95.7% ± 1.4 | 0.0486 |
| | gated | 0.0145 | 99.1% ± 0.4 | 0.0529 |
| Burden +0.25 | target_only | 0.0183 | 98.1% ± 0.8 | 0.0545 |
| | aux_cal_slope | 0.0155 | 92.1% ± 2.7 | 0.0403 |
| | aux_cal_arm | **0.0152** | 96.4% ± 1.3 | 0.0464 |
| | gated | 0.0159 | 98.0% ± 1.0 | 0.0535 |
| Burden +0.5 | target_only | 0.0190 | 97.1% ± 0.9 | 0.0550 |
| | aux_cal_slope | 0.0185 | **81.9% ± 2.9** | 0.0402 |
| | aux_cal_arm | **0.0153** | 96.5% ± 1.2 | 0.0465 |
| | gated | 0.0192 | 96.0% ± 1.5 | 0.0545 |
| Burden +1.0 | target_only | 0.0189 | 96.3% ± 1.0 | 0.0546 |
| | aux_cal_slope | 0.0300 | **36.1% ± 2.6** | 0.0397 |
| | aux_cal_arm | **0.0166** | 94.5% ± 1.7 | 0.0462 |
| | gated | 0.0193 | 95.2% ± 1.9 | 0.0549 |

### The gate

| World | Point-data pass rate | Mean share of bootstrap draws passing | aux_cal_slope coverage when the gate passed |
| --- | ---: | ---: | ---: |
| No shift | 95% | 66% | 96.0% (38 datasets) |
| Slope shift | 100% | 67% | 95.9% (40) |
| Burden +0.25 | 90% | 52% | 91.9% (36) |
| Burden +0.5 | 50% | 33% | **81.7%** (20) |
| Burden +1.0 | 2.5% | 2% | 13.3% (1) |

Even with no shift, only about two thirds of bootstrap draws pass. The gated
estimator switches between two models across draws, so its bootstrap SD absorbs
that switching. This is why its coverage is conservative (98.7-99.1% where
the gate rarely fails on the point data) and its intervals stay near
target-only width.

### Arm corrections

Mean estimated IL-6 / rituximab corrections are 0.79/0.85 at 1.0, 0.39/0.42 at
0.5 and 0.20/0.24 at 0.25, against truths of 1.0, 0.5 and 0.25. Other arms
stay within +/-0.14 of 0. The penalty-2 ridge, with the reference arm absorbing part of the shift, shrinks the estimates by roughly 5-20%. That
residual bias is small enough that coverage holds.

## Prespecified predictions

| Prediction | Observed | Result |
| --- | --- | --- |
| A1: aux_cal_arm coverage >= 92% in every world | 94.5-96.5% | Met |
| A2: aux_cal_arm RMSE <= target_only in every world | 0.80-0.88x | Met |
| A3: aux_cal_arm RMSE <= 1.10x aux_cal_slope in no-shift and slope worlds | 1.152x, 1.123x | **Fails** |
| A4: gated coverage >= 92% at 1.0 | 95.2% | Met |
| A5: gated coverage < 92% in the 0.25 or 0.5 world | 98.0%, 96.0% | **Fails** |
| A6: target_only coverage >= 94% in every world | 95.1-98.1% | Met |

**Applying the decision rules.** A1 and A2 hold, so arm-aware calibration is the
candidate repair to carry forward, subject to real-data review of plausible arm
groupings and never as a serving change by itself. A5 fails, and the rule reads:
"the gate's misses are harmless at these sizes, but only for these worlds." The
mechanism needs stating with it. The misses are harmless only because the gate
is re-run inside the bootstrap. The decide-once version's 81.7% conditional
coverage at 0.5 shows that a gate applied once and then trusted would not be.

## Implications

- **Prefer repair to gating.** Arm-aware calibration keeps nominal coverage across
  every shift tested while staying more precise than target-only. A correctly
  re-gated estimator is valid but no more precise than target-only in the worlds
  where it matters, and a decide-once gate is unsafe.
- **What the repair does not cover.** It models stage intercepts, stage response
  slopes and arm main effects. A source/target difference in arm x response,
  covariate effects or follow-up mechanisms outside this family remains
  untested. These results do not license treating any calibrated auxiliary
  source as transportable.
- **The cost of robustness is measured.** About 12-15% RMSE relative to the best
  calibration when no arm shift exists, against an arm-shift failure of 36%
  coverage when it does.
- Target-only remains the conservative default. The arm-aware calibration is the
  research candidate for any study that uses auxiliary retention data.

## Provenance

- Frozen at `6dc08a7`. Store manifest: source SHA-256 prefix `06c7fccc662a0a33`,
  protocol `b70289a414377893`, Python 3.11.15. Raw store:
  `artifacts/arm_calibration_20261010/`. Summary copy:
  `docs/results/arm_calibration_v1_20261010.json`, SHA-256
  `46084416714d15682e3c6e04a7c90641c3d283192488cbe9ec6569242e5a24ed`.
- Seed blocks 204890091 + 20000k (k = 0..4) are now consumed.
