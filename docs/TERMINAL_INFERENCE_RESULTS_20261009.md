# Terminal-stage interval diagnosis: results

Status: completed under `TERMINAL_INFERENCE_PROTOCOL_20261009.md`. 440 of 440
workers completed. 400 bootstrap datasets x B=400 = 160,000 refits, with **one**
failed draw. 2,000 independent point fits, none failed. No interval rule is
selected or promoted, serving is unchanged, and this is synthetic research
evidence only.

## Answer

**At N=800 the terminal undercoverage is bootstrap Monte Carlo noise and
nothing else.** The estimator is effectively unbiased and normal. The B=400
bootstrap SE matches the true sampling SD, and B=400 or a t(B-1) critical value
restores nominal family coverage. The v5/v6 rule (B=40, z) loses 2.9 points on
the same draws.

**At N=400 there is a second, data-level cause that more draws cannot fix.**
The bootstrap SE is right on average but varies across datasets enough to act
like a small-df studentization. Even B=400 covers only 92.1%, and the t(B-1)
correction reaches 93.1%. The historical ~91% at N=400/B=80 is reproduced
(91.6% here).

## Family coverage (15 pairs, 60 profiles, 200 datasets per size)

Unavailable intervals and failed datasets count as non-covering. MCSE is at
dataset level.

| Interval rule | N=800 | N=400 |
| --- | ---: | ---: |
| `oracle_sd_normal` (diagnostic ceiling) | 95.9% ± 0.6 | 94.7% ± 0.7 |
| `bootstrap_400_normal` | 95.3% ± 0.6 | 92.1% ± 1.0 |
| `bootstrap_80_normal` (v1-v4 rule) | 94.2% ± 0.7 | 91.6% ± 0.9 |
| `bootstrap_40_normal` (v5/v6 rule) | 92.5% ± 0.8 | 90.1% ± 1.0 |
| `bootstrap_80_t` | 95.5% ± 0.6 | 92.9% ± 0.9 |
| `bootstrap_40_t` | 95.5% ± 0.6 | 93.1% ± 0.8 |
| `sandwich_normal` (weights fixed) | 93.7% ± 0.7 | 87.5% ± 1.1 |

Paired differences on the same datasets (points, ± dataset MCSE):

| Comparison | N=800 | N=400 |
| --- | ---: | ---: |
| B=400 minus B=40 | +2.86 ± 0.47 | +1.93 ± 0.69 |
| B=400 minus B=80 | +1.12 ± 0.28 | +0.51 ± 0.61 |
| B=400 minus oracle | -0.55 ± 0.45 | -2.58 ± 0.78 |
| B=40 t minus B=400 | +0.12 ± 0.38 | +1.07 ± 0.64 |
| sandwich minus B=400 | -1.62 ± 0.28 | -4.57 ± 0.71 |

SE ratios (mean SE over datasets / oracle SD; median and 10th-90th percentile
over the 900 profile-pairs):

| SE | N=800 | N=400 |
| --- | --- | --- |
| Bootstrap B=400 | 0.993 (0.964-1.022) | 1.011 (0.982-1.052) |
| Sandwich | 0.962 (0.930-0.990) | 0.923 (0.879-0.979) |

## Estimator properties (oracle fits, 1,000 per size)

| | N=800 | N=400 |
| --- | ---: | ---: |
| Max abs standardized bias (MCSE 0.032) | 0.099 | 0.121 |
| Profile-pairs with abs standardized bias > 0.1 | 0.0% | 0.3% |
| Standardized-error share beyond z = 2.935 (nominal 0.33%) | 0.35% | 0.49% |
| Excess kurtosis | 0.05 | 0.21 |
| Contrast RMSE (bootstrap datasets) | 0.0166 | 0.0248 |
| Minimum independent arm support at stage 2 | 45 | 19 |

Bias is negligible at both sizes. Tails are normal at N=800 and modestly heavy
at N=400. These moments are in-sample (the SD and errors share fits), as
disclosed in the protocol.

By the profile's largest true clamp probability, N=800 shows no clamp effect.
At N=400 the 16 profiles with >= 1% clamp probability cover about 90% (B=400)
versus 92.7% for the other 44. Those are few profiles and descriptive only.

## Prespecified predictions

| Prediction | N=800 | N=400 |
| --- | --- | --- |
| P1 oracle coverage >= 94% | Met (95.9%) | Met (94.7%) |
| P2 B=400 SE ratio in [0.95, 1.05] **and** coverage within 2 pts of oracle | Met (0.993; -0.55) | **Fails** (ratio 1.011 met; coverage -2.58) |
| P3 B=400 exceeds B=40 by >= 1 pt | Met (+2.86) | Met (+1.93) |
| P4 B=40 t within 1 pt of B=400 | Met (+0.12) | **Fails** (+1.07) |
| P5 sandwich ratio in [0.90, 1.05] **and** coverage within 2 pts of oracle | **Fails** (0.962 met; -2.17) | **Fails** (0.923 met; -7.15) |

No prediction was redefined after the results. The P4 miss at N=400 is a
near-boundary overshoot: t(39) widens intervals beyond the B noise it targets,
partly compensating the data-level SE variability below. That does not make it
a correction for that variability. The theory section predicted B noise would
be partial; at N=800 it turns out to be the whole gap. Applied with the
prespecified decision rules:

- **N=800:** P1 and P2 hold and B=40 undercovers, so the historical terminal gap
  at this size is Monte Carlo noise. Candidate remedy for a later prespecified
  whole-horizon study: t(B-1) critical values or B >= 400. Neither is adopted here.
- **N=400:** P2 fails while P1 holds, so the bootstrap SE is the problem, and the
  sandwich is worse rather than better. Report a sample-size limitation, not a fix.

## Post-hoc exploratory diagnosis (not prespecified)

`artifacts/terminal_inference_20261009_frozen/posthoc_se_variability.txt` reads
the stored records only. Across datasets, the B=400 SE for a fixed contrast has
a coefficient of variation of **0.126 at N=800 and 0.180 at N=400** (medians).
At B=400 that is far above Monte Carlo noise (~0.035), so it is data-level
variability of the SE estimate itself. Its correlation with the absolute error
is weakly positive (median +0.05 / +0.07). The failure is therefore not "small
SEs coincide with large errors". Per-pair misses concentrate in datasets whose
SE falls below its median: 0.67% vs 0.22% at N=800, 1.18% vs 0.27% at N=400.
Overall per-pair miss with the B=400 SE is 0.44% (N=800) and 0.72% (N=400)
against 0.33% nominal. A studentized statistic whose denominator has CV c
behaves roughly like t with 1/(2c^2) degrees of freedom: about 31 at N=800 and
15 at N=400. The Bonferroni slack absorbs the first and not the second. This
is a hypothesis consistent with the data, not a tested mechanism.

The sandwich holds the observation weights fixed while the bootstrap refits
them. Its consistent shortfall (SE ratio 0.96 / 0.92), on an outcome model
that is correctly specified without weights, fits the reading that estimating
the weights adds variance here. That reading is also untested.

## Consequences for earlier results

- B=40 alone costs about 2-3 family-coverage points at the terminal stage.
  The same B=40 rule produced every v5/v6 coverage figure at **every** stage.
  Part of the v5/v6 stage-1 shortfall is therefore Monte Carlo noise, not
  estimator error. The larger stage-1 gaps (e.g. 66.7%, 70.8%, 8.3% in stress
  worlds) cannot be explained by this. Earlier figures stand as measured under
  their rule; none is rescored here.
- Cohort size matters independently of B. N=400 studies (matched_continuation,
  conditional_integration, alt_history) inherit a terminal ceiling near 92-93%
  even with exact B.
- The conditional_integration 91% vs 86% split on identical point estimates is
  consistent with B=80 noise at N=400 over only 20 datasets. This study did not
  compare two independent B=80 streams, so that is not a direct test.

## Recommended next steps

1. **Prespecify the interval rule for the next whole-horizon study with B noise
   removed from the question.** Use t(B-1) critical values *and* B >= 200 at
   N=800, and score stage-1 coverage against that. Remaining undercoverage is
   then attributable to continuation/retention, not to the bootstrap. This is
   a design choice for that study, not a serving change.
2. **Treat N=400 per-cohort terminal inference as under-supported.** Its data-level
   SE variability ties to thin arm support at the final stage (minimum 19
   independent patients; one draw hit TNF-inhibitor support 4). A sizing
   statement should be per-arm stage-2 support, not total N.
3. **Do not pursue the fixed-weight sandwich as a cheaper interval.** It
   undercovers more than the bootstrap at both sizes. A weight-aware (stacked
   estimating-equation) sandwich is the only variant worth a future comparison.
4. Retention event-support sizing, non-intercept transport stress and stage-0
   inference remain the open priorities from `STAGE_RETENTION_RESULTS_20261009.md`.

## Provenance

- Protocol and code written and checksummed before any outcome was generated:
  `artifacts/terminal_inference_20261009_frozen/` (`source.tar.gz`, SHA-256
  `342883b0...87dd`; protocol `de298efb...84ff`, `terminal_inference.py`
  `a9cfa096...f092`). Base commit 9877e28; the study source was uncommitted at
  run time, so the store manifest's package-source SHA-256 `18eb8b69...038de`
  (protocol `a0818090...30c3`) is the binding record.
- Raw store: `artifacts/terminal_inference_20261009/` (440 worker records,
  manifest, summary). Summary copy: `docs/results/terminal_inference_v1_20261009.json`,
  SHA-256 `15fa5db3dafcd5978220201c6c706b3eb6d4816c0073a5c4460242f6cfef0d7c`.
- Seeds: blocks 204310091 (N=800) and 204410091 (N=400), 20,000 each, now consumed.
- The behavior-preserving `reward_regression` extraction passes all 100 tests of
  the ten estimator/study modules that touch it. Seven new tests cover terminal
  identity with `IntegratedContinuationModel`, score and delta-gradient checks,
  seed protection, determinism and failure denominators.
