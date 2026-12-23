# Terminal-stage interval diagnosis: prospective protocol

Written before any outcome of this study was generated. This implements priority 1
of `STAGE_RETENTION_RESULTS_20261009.md`. It does not amend that study, rerun its
consumed seeds or change serving. Research only; confirmation block 203010081,
clinical decisions and the unsent professor email are untouched.

## Why the terminal stage, and why now

At the last decision (zero-based stage 2) the integrated model's contrast is a
single weighted bounded-normal regression: no continuation, policy, transition
or retention multiplier enters it. On this generator that regression is
**correctly specified**. The latent mean is linear in `treatment_free_basis`
(including the ALT hinge) plus each arm's `blip_basis` block, the default
curvature and omitted modifier are zero, and the outcome is a normal clamped
to [0, 1]. The reference (`qualified_reference.terminal_value`) is exact.

Even so, this simplest stage has never reached nominal family coverage reliably.
Coverage means all 15 Bonferroni pairwise intervals hold the reference for a
patient-stage profile:

| Study | N | B | Profiles | Terminal family coverage |
| --- | ---: | ---: | ---: | ---: |
| matched_continuation (bounded) | 400 | 80 | 200 | 91.0% |
| conditional_integration (bounded / integrated) | 400 | 80 | 200 | 91.0% / 86.0% |
| alt_history_v2 (bounded) | 400 | 80 | 200 | 93.5% |
| retention_diagnosis_v3 | 800 | 80 | 100 | 98.0% |
| retention_precision_v4 | 800 | 80 | 100 | 92.0% |
| continuation_stability (baseline) | 800 | 40 | 60 | 96.7% |
| retention_robustness_v5 (five worlds) | 800 | 40 | 120 | 95.0% pooled |
| stage_retention_v6 (three worlds) | 800 | 40 | 72 | 87.5% pooled |

The two conditional_integration rows have **identical point estimates** and
differ only in their bootstrap streams, yet differ by 5 points. Bootstrap Monte
Carlo noise is therefore a demonstrated contributor, not a hypothesis. These
studies used few datasets, different profile draws and some different dropout
worlds. Their pooled rates (about 91% at N=400/B=80, 95.0% at N=800/B=80,
93.3% at N=800/B=40) cannot by themselves separate noise, bias, interval tails
and SE calibration. Every non-terminal interval inherits whichever of these is
wrong, so whole-horizon inference should not be expanded until this is known.

## Estimator under test

`integrated_continuation.reward_regression` at the terminal stage, now shared
by `IntegratedContinuationModel` and this study (a behavior-preserving
extraction; all existing estimator tests pass and a new test asserts identical
terminal contrasts). Damped-Newton bounded likelihood, stabilized clipped
`CensoringModel` observation weights refitted on every resample, simple patient
bootstrap, normal intervals `point +/- c * SE`, Bonferroni alpha 0.05/15. This is
the shared-backbone terminal rule of the v4-v6 screens. (v6's stratified
calibration resampling is not used: it serves only the calibration candidates.)

## Design

World: `retention_worlds` baseline, default transitions. One fixed assessment
panel of 60 uncensored patients' stage-2 states (seed 204330081) is shared by
every dataset and both sizes, so each profile-pair has a well-defined sampling
distribution. This replaces per-dataset random profiles; the panel is a draw
from the same stage-2 assessment distribution as before.

| Size | Seed block | Bootstrap datasets (B=400 each) | Independent point-only fits |
| ---: | ---: | ---: | ---: |
| 800 | 204310091 | 200 (seeds block+10i, cohort +1) | 1,000 (block+5000+10k+1) |
| 400 | 204410091 | 200 | 1,000 |

The blocks do not overlap any consumed or reserved block (checked in code).

Interval rules compared on the same datasets (paired):

| Rule | SE | Critical value | Isolates |
| --- | --- | --- | --- |
| `bootstrap_40_normal` | SD of draws 1-40 | z = 2.935 | v5/v6 rule |
| `bootstrap_80_normal` | SD of draws 1-80 | z | v1-v4 rule |
| `bootstrap_400_normal` | SD of all 400 | z | near-B=infinity bootstrap |
| `bootstrap_40_t`, `bootstrap_80_t` | same draws | t(B-1): 3.127, 3.027 | finite-B correction from theory |
| `sandwich_normal` | robust sandwich + delta method, weights fixed | z | no Monte Carlo noise; weight estimation ignored |
| `oracle_sd_normal` | SD over the 1,000 independent fits | z | diagnostic ceiling: bias and tails only |

B=40 and 80 are nested prefixes of the same 400 draws. The t(B-1) value is not
tuned: if a bootstrap variance is a scaled chi-square with B-1 degrees of
freedom, the studentized error is t(B-1). The oracle rule is unusable in practice
and is here only to separate estimator error from SE estimation.

Also reported: standardized bias (oracle mean minus truth, in oracle-SD units,
MCSE 1/sqrt(1000)); standardized-error quantiles, excess kurtosis and tail
share beyond z among the oracle fits (in-sample, disclosed); median and 10/90th
percentile SE ratios to the oracle SD; per-profile coverage; and coverage by the
profile's largest true clamp probability. Dataset-level MCSE and paired
dataset-level differences are reported for every coverage rate. Any failed
draw in a prefix makes that prefix's interval unavailable. Failed fits and
datasets stay in the denominator as non-covering. No raw draws are stored (400
x 900 per dataset); per-prefix SDs and the bootstrap mean are stored, and every
draw is regenerable from its recorded seed.

## Theory used for the predictions

With an exact SE, the per-pair two-sided miss at z = 2.935 is 0.333%. If the
bootstrap variance is chi-square scaled with B-1 df, the miss becomes 0.556%
(B=40), 0.436% (B=80) and 0.353% (B=400). Under the union bound, B noise alone
can cost at most about 3.3 (B=40) or 1.5 (B=80) family-coverage points, less
with correlated pairs. That is smaller than the worst historical gaps, so it
predicts B noise is a partial, not complete, explanation.

## Predictions frozen before the run (each scored at both sizes)

1. **P1 (estimator):** `oracle_sd_normal` family coverage >= 94.0%: the estimator
   is close enough to unbiased and normal at the terminal stage.
2. **P2 (bootstrap calibration):** median ratio of mean B=400 bootstrap SE to
   oracle SD lies in [0.95, 1.05], and B=400 coverage is within 2.0 points of
   oracle coverage.
3. **P3 (Monte Carlo noise):** B=400 coverage exceeds B=40 coverage by >= 1.0 point.
4. **P4 (finite-B correction):** `bootstrap_40_t` coverage is within 1.0 point of B=400.
5. **P5 (sandwich):** median sandwich SE ratio lies in [0.90, 1.05], and its
   coverage is within 2.0 points of oracle coverage.

## Decision rules fixed in advance

- P1 fails at a size: bias or tails are material there, and no SE change can
  fix it. Next: profile-level bias diagnosis (clamp regions, sparse arm-covariate
  support) and bias-aware or support-restricted intervals. Do not adjust z.
- P1 and P2 hold but B=40 undercovers: the historical gap is mainly Monte Carlo
  noise. Candidate remedy for a later prespecified whole-horizon study: t(B-1)
  critical values, or B large enough that its penalty is negligible. Neither
  is adopted here.
- P2 fails while P1 holds: the bootstrap SE itself is miscalibrated. Compare
  with the sandwich to see whether weight refitting or resampling is at fault.
- N dependence: if N=400 fails where N=800 passes, report a sample-size
  requirement, not a fix.

A favorable result qualifies only the terminal stage of this synthetic world.
It does not qualify stage 1, stage 0, retained benefit, real data or serving.

## Execution

`PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_inference --output-dir <new-dir> --jobs 12`

`StudyStore` binds the store to this protocol and the package-source SHA-256. A
failed worker is retained, never retried into success. Resume only with matching
source and protocol. The raw store goes under `artifacts/` (not tracked); the
summary is copied to `docs/results/`.
