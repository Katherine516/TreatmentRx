# One cohort, three policy-learning designs: results

Status: completed under `POLICY_REUSE_PROTOCOL_20261012.md` (frozen `78b3259`,
Python 3.11.15, 2 h 11 min detached). All 180 workers completed with no worker
failures. Four of six predictions are met; R2 and R6 fail. No design is
adopted. Synthetic, conditional research evidence.

Update: the 100-dataset stage-1 replication
(`POLICY_REUSE_REPLICATION_RESULTS_20261012.md`) does not reproduce R2's
shortfall (+0.4 ± 0.5 points) and qualifies same-data reuse at stage 1. With an
empty-cell fallback, splitting at 800 keeps its intervals.

## Answer

1. **Splitting one cohort of 800 is not viable.** Estimating on 400 patients,
   5 of 30 datasets (17%) produce **no intervals at all**: a bootstrap resample
   omits a rare (arm, prior-TNF) transition cell that integration then needs.
   Under the prespecified rule this drops operational coverage to 79-81%. Where
   intervals exist they cover 95-98%, and the split design recommends 3.4x less
   often than full-cohort designs.
2. **At 1,600, splitting is valid but expensive.** It holds 95.0-96.9%
   coverage, but its intervals are 41-46% wider and it makes half the
   recommendations of the same-data design.
3. **Reusing the cohort shows no detectable bias, but its coverage is about
   1 point lower on average, and one cell misses the prespecified tolerance.**
   `same_data` covers 93.3-96.9%. Paired with `independent` on identical
   estimation data, it is lower by 2.8 ± 1.3 points in one N=800 cell (R2
   fails) and by -0.8 points on average across all eight cells. A post-hoc
   per-contrast bias check finds no difference from `independent`.

## Coverage, width and recommendations (B=40, t(39), 30 datasets per cell)

Family coverage ± dataset MCSE (12 profiles x 15 pairs per stage):

| N | Design | Complete s0 | Complete s1 | Retained s0 | Retained s1 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 800 | independent | 96.7 ± 1.4 | 96.1 ± 1.2 | 97.2 ± 1.3 | 95.8 ± 1.7 |
| 800 | same_data | 95.3 ± 1.8 | **93.3 ± 1.9** | 96.9 ± 1.4 | 96.9 ± 1.2 |
| 800 | split | **79.2 ± 6.7** | **81.4 ± 6.8** | **79.4 ± 6.7** | **80.0 ± 6.7** |
| 1600 | independent | 97.5 ± 1.1 | 95.0 ± 2.0 | 96.9 ± 1.1 | 96.7 ± 1.1 |
| 1600 | same_data | 96.1 ± 1.5 | 95.3 ± 2.0 | 95.0 ± 1.7 | 96.4 ± 1.4 |
| 1600 | split | 95.0 ± 1.9 | 95.8 ± 1.5 | 95.6 ± 1.8 | 96.9 ± 1.0 |

Paired `same_data` minus `independent` (points): at N=800, -1.4 ± 2.1,
**-2.8 ± 1.3**, -0.3 ± 0.9 and +1.1 ± 1.0; at N=1,600, -1.4 ± 0.6, +0.3 ± 1.3,
-1.9 ± 1.4 and -0.3 ± 1.0 (cells in the table's column order).

| N | Design | Median half-width, complete s1 / retained s1 | Recommendations (of 1,440 profile-cells) | Below-margin |
| ---: | --- | --- | ---: | ---: |
| 800 | independent | 0.0280 / 0.0542 | 183 | 0 |
| 800 | same_data | 0.0276 / 0.0549 | 179 | 0 |
| 800 | split | 0.0402 / 0.0791 | 52 | 0 |
| 1600 | independent | 0.0198 / 0.0387 | 323 | 0 |
| 1600 | same_data | 0.0197 / 0.0386 | 328 | 0 |
| 1600 | split | 0.0284 / 0.0561 | 166 | 0 |

Signed error is within ±0.0015 of zero in every cell. References met their
precision budget everywhere. The `same_data` and `independent` policies agree
on 87% (N=800) and 95% (N=1,600) of the panel's stage-2 decisions.

## Prespecified predictions

| Prediction | Observed | Result |
| --- | --- | --- |
| R1: `independent` >= 94% in every cell | 95.0-97.5% | Met |
| R2: N=800 `same_data` within 2 points of `independent` in every cell | -2.8 in complete stage 1 | **Fails** (one cell, by 0.8) |
| R3: N=1,600 `split` >= 93% in every cell | 95.0-96.9% | Met |
| R4: `split` half-width >= 1.30x `same_data` in every cell | 1.41-1.46x | Met |
| R5: `split` recommends less than `same_data` at each size | 52 vs 179; 166 vs 328 | Met |
| R6: 512-path audit change <= 0.0005 | 0.00052 (complete), 0.00042 (retained) | **Fails** (by 0.00002; within the 0.001 budget) |

**Applying the decision rules.**
- **R6 failed,** so stage-0 comparisons are not read as confirmatory. The
  conclusions above rest on the stage-1 cells. 512 paths improved the worst
  audited change only about 1.5x over the 256-path figure from
  `STAGE_ZERO_INFERENCE_RESULTS_20261011.md` (different policies), not the
  hoped-for 2x.
- **R2 failed.** The written rule says that reuse biases the conditional target
  and splitting is required. The first half is not supported: post-hoc, the
  per-contrast standardized bias is indistinguishable between `same_data` and
  `independent` (mean |bias|/SD 0.149 vs 0.152 in the failing cell, the
  pure-noise level; see below). The second half is not workable at N=800,
  where splitting loses 17% of datasets' intervals entirely. The prespecified
  consequence therefore cannot be acted on as written. This study does
  **not** qualify `same_data` either: one cell is at 93.3%, the average deficit
  is about 1 point, and the evidence is 30 datasets per cell.

## Post-hoc exploratory analyses (not prespecified)

Read-only, from stored records:
`artifacts/policy_reuse_20261012_frozen/posthoc.txt`.

- **Split at N=800, among datasets whose intervals exist (25 of 30):** coverage
  is 95.0%, 97.7%, 95.3% and 96.0%. The collapse is entirely availability.
- **Why draws fail:** a deterministic re-run of dataset 1's split bootstrap from
  its recorded seeds, using the frozen code, reproduces the failure at draw 15:
  "Unobserved action/prior-TNF transition cell". Estimation halves of 400 have
  a minimum stage-2 arm support as low as 23. A resample can omit a rare
  arm/prior-TNF cell entirely, and integration then needs that cell's
  prior-TNF probability. The worker did not store failure messages; this was
  recovered by recomputation and generated no new data.
- **Per-contrast bias, `same_data` vs `independent`:** mean |mean error / SD|
  over 30 datasets is 0.13-0.18 for both designs in every cell, matching what
  noise alone gives (about 0.15). Shares above 0.4 are 0-6% for both. No
  winner's-curse bias is visible at this resolution. That does not rule out a
  small one.

## Implications

- **For a single cohort around N=800, the full-cohort (`same_data`) design is the
  only practical one,** but it is not yet qualified: about 1 point lower
  coverage on average, one cell below tolerance, no visible bias.
- **Splitting needs about twice the data,** and even then it halves the
  recommendations.
- **The split failure exposes an estimator fragility, not a statistical one.**
  The binary prior-TNF transition is estimated per (arm, prior) cell with no
  pooling, so an empty cell in a resample is fatal. Any small or unevenly
  treated cohort will hit this, split or not.

## Recommended next steps

1. **Resolve R2 directly.** Rerun `same_data` vs `independent` at N=800 for stage 1
   only, with about 100 datasets: cheap, and enough to tell a 1-point deficit
   from noise. That is the deciding evidence for single-cohort deployment.
2. **Remove the empty-cell fragility.** Give the binary prior-TNF transition a
   shrunken (e.g. arm-pooled or Beta-prior) estimate so that a resample with an
   empty cell still yields a probability, and qualify the change bit-for-bit
   where cells are full.
3. Then revisit splitting or cross-fitting only if (1) shows a reuse deficit.

## Provenance

- Frozen at `78b3259` before any outcome. Store manifest: source SHA-256 prefix
  `0b99d8241a6243a0`, protocol `2905e1f2ab0d5cce`, Python 3.11.15. Raw store:
  `artifacts/policy_reuse_20261012/`. Summary copy:
  `docs/results/policy_reuse_v1_20261012.json`, SHA-256
  `2357b31a3f6682985c02a8c919ded2ba80bff9f739fd4d8116e349fd1e133330`.
- Seed blocks 205030091 and 205050091 are now consumed.
