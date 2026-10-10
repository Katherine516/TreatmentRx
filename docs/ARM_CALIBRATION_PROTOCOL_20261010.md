# Arm-aware calibration and a transport gate: prospective protocol

Written before any outcome of this study was generated, and before the results
of the companion size/power study (`TRANSPORT_DIAGNOSTIC_PROTOCOL_20261010.md`)
were read. That study was running when this protocol was frozen. This
implements recommendation 2 of `TRANSPORT_CALIBRATION_RESULTS_20261010.md`.
Research only: no gate or calibration is adopted, and serving is unchanged.

## Question

When the auxiliary source differs from the target on particular arms, can
either response restore between-arm contrast inference?

1. **Repair:** calibrate per-arm corrections on the target (`aux_cal_arm`).
2. **Gate:** use the slope-calibrated source only when the arm diagnostic
   passes, otherwise the target-only model (`gated`).

And does a gate that misses small shifts let through shifts that still harm
coverage? Judged on stage-1 retained-benefit **contrast coverage**, not
pooled probability accuracy.

## Candidates

| Name | Definition |
| --- | --- |
| `target_only` | v6 pooled logistic on the N=800 target |
| `aux_cal_slope` | source (N=3,200, stage intercepts) + target stage intercepts and response slopes |
| `aux_cal_arm` | `aux_cal_slope` + one correction per non-reference arm, pooled over stages, ridge penalty 2 on the logit scale |
| `gated` | `aux_cal_slope` if `arm_transport_test` (5 df, source uncertainty carried) has p >= 0.05, else `target_only`; an uncomputable gate counts as a fail |

The gate is recomputed inside every bootstrap draw, so the intervals describe
the selection procedure, not a model chosen once. `aux_cal_arm`'s arm
corrections come from target data alone. It cannot borrow source precision for
arm differences, only for covariate and response shape.

## Design

- Worlds (target always baseline): `baseline`, `auxiliary_response_slope`,
  `auxiliary_burden_small` (0.25), `auxiliary_burden_moderate` (0.5) and
  `auxiliary_burden_shift` (1.0). 40 datasets each, in blocks 204890091 +
  20000k, k = 0..4.
- Target N=800 and source N=3,200, resampled independently in each draw. B=40,
  t(39) critical value, 15-pair Bonferroni family over the 30-patient stage-1
  panel.
- Policy, panel and 32,000-draw references are those of the stage-1 design, via
  `transport_calibration`. Integration uses 32 antithetic pairs and the
  bit-identical shared pass.
- Reported per world and candidate: value RMSE, signed error, family coverage
  (dataset MCSE) and median half-width. For the gate: the point-data pass rate,
  the mean share of bootstrap draws passing, and `aux_cal_slope` coverage among
  datasets where the gate passed vs failed. Also the arm-aware corrections'
  means against the truth. Failures stay in every denominator.

## Predictions frozen before the run

1. **A1:** `aux_cal_arm` family coverage >= 92% in every world.
2. **A2:** `aux_cal_arm` value RMSE <= `target_only`'s in every world.
3. **A3:** in `baseline` and `auxiliary_response_slope`, `aux_cal_arm` value RMSE
   <= 1.10x `aux_cal_slope`'s (unneeded arm corrections cost little).
4. **A4:** `gated` coverage >= 92% at the 1.0 burden shift.
5. **A5:** `gated` coverage < 92% in at least one of the 0.25 and 0.5 worlds.
   That is, a gate with limited power lets through shifts that still harm
   coverage.
6. **A6:** `target_only` coverage >= 94% in every world.

## Decision rules fixed in advance

- A1 and A2 hold: arm-aware calibration is the candidate repair to carry
  forward. It would still need real-data review of which arm groupings are
  plausible, and it is never a serving change by itself.
- A1 fails at the larger shifts: shrinkage (penalty 2) is too strong or the
  corrections too noisy; report it, and do not retune on these outcomes.
- A5 holds: gating alone is unsafe. A pass does not mean a shift is harmless,
  so repair (or target-only) is required regardless of the gate. A5 fails: the
  gate's misses are harmless at these sizes, but only for these worlds.
- A6 fails: the B=40 + t(39) rule or the anchor itself is in question; resolve
  that before interpreting the others.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.arm_calibration --output-dir <new-dir> --jobs 10`,
detached, from a worktree at the frozen commit.
