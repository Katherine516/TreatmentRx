# Arm-level transport diagnostic: size and power results

Status: completed under `TRANSPORT_DIAGNOSTIC_PROTOCOL_20261010.md` (frozen
`667ae13`, Python 3.11.15, 3 minutes). All 120 workers and 1,200 datasets
completed with no failures. Six of seven predictions are met; D5 fails.
No gate is adopted. Synthetic research evidence only.

## Answer

The source-uncertainty-corrected arm score test **holds its size exactly**
(4.0% at alpha 0.05, uniform p-values) in every world where the calibration
models the shift. It **detects a 1.0 log-odds arm shift 99.5% of the time**.
But it catches a 0.5 shift only 43% of the time and a 0.25 shift 9%. Whether
the shifts it misses are harmless is answered by the companion coverage study
(`ARM_CALIBRATION_RESULTS_20261011.md`).

## Rejection rates (alpha = 0.05, 200 datasets per world, binomial MCSE)

| World (target always baseline) | Primary: slope-cal arm test (5 df) | Arm x stage (10 df) | Intercept-cal arm test |
| --- | ---: | ---: | ---: |
| No shift | **4.0%** ± 1.4 | 5.0% | 4.5% |
| Constant +0.8 | **4.0%** ± 1.4 | 4.5% | 5.5% |
| Response slope | **4.0%** ± 1.4 | 3.5% | 6.5% |
| Burden arms +0.25 | **9.0%** ± 2.0 | 8.5% | 10.0% |
| Burden arms +0.5 | **43.0%** ± 3.5 | 40.5% | 44.0% |
| Burden arms +1.0 | **99.5%** ± 0.5 | 96.0% | 99.5% |

Under the three null worlds the p-value deciles are close to uniform (first
decile 0.10-0.13, median 0.44-0.49). The by-stage version gains nothing for a
shift that is constant across stages and loses power at 1.0, as expected from
doubling the degrees of freedom. Against the intercept-only calibration, the
test rejects the slope world slightly more (6.5%): a little of the
uncalibrated slope misfit leaks into arm residuals.

## Arm-aware calibration recovers the shift (penalty 2)

| World | Mean IL-6 / rituximab correction (truth) | Other arms (truth 0) | Per-dataset SD |
| --- | --- | --- | ---: |
| Burden +1.0 | 0.865 / 0.857 (1.0) | -0.07 to -0.08 | 0.22-0.26 |
| Burden +0.5 | 0.428 / 0.402 (0.5) | -0.03 to -0.06 | 0.22-0.27 |
| Burden +0.25 | 0.222 / 0.203 (0.25) | -0.03 to +0.01 | 0.23-0.26 |
| No shift / constant / slope | within +/- 0.03 (0) | within +/- 0.03 | 0.23-0.28 |

Corrections are shrunk about 14% toward zero (ridge plus the reference arm
absorbing part of the shift), and each dataset's estimate is noisy (SD about
0.25). That noise is why the test cannot see shifts much below 0.5 at a target
of 800.

## Prespecified predictions

| Prediction | Observed | Result |
| --- | --- | --- |
| D1: no-shift rejection <= 7.5% | 4.0% | Met |
| D2: constant-shift rejection <= 7.5% | 4.0% | Met |
| D3: slope-shift rejection <= 7.5% | 4.0% | Met |
| D4: power >= 95% at 1.0 | 99.5% | Met |
| D5: power >= 50% at 0.5 | 43.0% (MCSE 3.5) | **Fails** |
| D6: power < 50% at 0.25 | 9.0% | Met |
| D7: burden-arm corrections within 0.15 of truth at 1.0 | -0.135, -0.143 | Met (narrowly) |

## The source-uncertainty correction

**Protocol deviation, disclosed.** The protocol promised the known-offset
version of the primary test, but the frozen worker stored only the corrected
version. `scripts/recompute_known_offset_size.py` refitted the 600
size-world datasets from their recorded seeds, using the frozen commit's
worktree. Estimator code is unchanged since `667ae13`, so the corrected p-values
reproduce the stored ones exactly (the same 4.0% in each world). No new data
were generated, and no primary result changes.

| Null world | Corrected rejection | Known-offset rejection | Median statistic inflation |
| --- | ---: | ---: | ---: |
| No shift | 4.0% | **13.0%** | 1.25x |
| Constant +0.8 | 4.0% | 9.0% | 1.17x |
| Response slope | 4.0% | 10.5% | 1.30x |

Treating the estimated source as known inflates the statistic by 1.17-1.30x,
which matches the predicted 1 + N_target/N_source = 1.25, and more than doubles
the false-alarm rate. The correction is what makes the gate's size correct. Its
output is in `artifacts/transport_diagnostic_20261010_frozen/known_offset_recomputation.json`.

## Implications

- **As a detector, the gate is well calibrated but weak against moderate
  shifts.** At a target of 800, an arm-confined shift has to approach 1.0 log
  odds before it is reliably caught. The detectable size scales roughly with
  1/sqrt(target size), so this is a sizing statement about the target cohort,
  not a property of the test.
- **Power alone does not decide whether gating is safe.** That depends on how
  much a 0.25-0.5 shift damages contrast coverage. The prespecified coverage
  study answers it; this study only maps detection.
- **The correction for source estimation error is necessary.** See the section
  below. Without it, a no-shift source would be rejected far more often than 5%,
  discarding usable auxiliary data.

## Provenance

- Frozen at `667ae13` (protocol written and committed before the run). Store
  manifest: source SHA-256 prefix `c68371aab6ec105e`, protocol `23a42362a69e15b7`,
  Python 3.11.15. Raw store: `artifacts/transport_diagnostic_20261010/`. Summary
  copy: `docs/results/transport_diagnostic_v1_20261010.json`, SHA-256
  `6cabe4455329effae47fa19343521d8a9e949f6de946d8007e600a700f2a6b49`.
- Seed blocks 204770091 + 20000k (k = 0..5) are now consumed.
