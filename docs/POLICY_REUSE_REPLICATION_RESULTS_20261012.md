# Single-cohort replication with an empty-cell fallback: results

Status: completed under `POLICY_REUSE_REPLICATION_PROTOCOL_20261012.md` (frozen
`9d3c753`, Python 3.11.15, 1 h 26 min detached). All 300 workers completed, with
no worker failures, no failed bootstrap draws and no recorded draw errors. All
five predictions are met. Synthetic, conditional research evidence: serving is
unchanged, and confirmation block 203010081, the clinical decisions and the
email are untouched.

## Answer

1. **Reusing one cohort of 800 is qualified at stage 1 in this world.**
   `same_data` covers 96.3% for both targets. Paired with `independent` on the
   same estimation data, it differs by +0.4 ± 0.5 points (complete) and
   +0.6 ± 0.7 (retained). The 2-point tolerance is 3.5-5 MCSE below these
   estimates. v1's -2.8 ± 1.3 in the same cell does not replicate on fresh seeds,
   consistent with chance across v1's eight cells.
2. **The fallback makes splitting usable at 800, but splitting is dominated.**
   Every split dataset now has intervals, covering 95.2% / 96.6%. They are 46-47%
   wider than `same_data`'s, contrast RMSE is 46-48% higher, and splitting
   recommends 4.5x less often (65 vs 291 of 2,400 profile assessments).
3. **The fallback was exact everywhere it was used.** A read-only replay finds
   that the only cell ever empty was (TNF-inhibitor, prior TNF = 1). By the input
   contract, prior TNF records any completed TNF-inhibitor stage and so can never
   return to 0. The pooled prior=1 rate is therefore exactly 1.0, the true value.

## Coverage, accuracy and width (stage 1, B=40, t(39), 100 datasets per design)

Family coverage ± dataset MCSE (12 profiles x 15 pairs):

| Design | Complete | Retained | Contrast RMSE, complete / retained | Median half-width, complete / retained |
| --- | ---: | ---: | --- | --- |
| independent | 95.8 ± 0.9 | 95.7 ± 0.8 | 0.0096 / 0.0191 | 0.0282 / 0.0549 |
| same_data | 96.3 ± 0.7 | 96.3 ± 0.7 | 0.0096 / 0.0191 | 0.0281 / 0.0545 |
| split | 95.2 ± 0.9 | 96.6 ± 0.7 | 0.0140 / 0.0282 | 0.0411 / 0.0802 |

Paired differences (points): `same_data` minus `independent` is +0.4 ± 0.5 /
+0.6 ± 0.7; `split` minus `same_data` is -1.1 ± 1.1 / +0.3 ± 1.1; `split` minus
`independent` is -0.7 ± 1.2 / +0.9 ± 1.0 (complete / retained).

| Design | Recommendations, complete / retained (of 1,200 each) | Below-margin |
| --- | --- | ---: |
| independent | 197 / 68 | 0 |
| same_data | 210 / 81 | 0 |
| split | 59 / 6 | 0 |

Mean signed error is within 1.5 MCSE of zero in every cell (largest: split
retained, +0.0009 ± 0.0006). Every reference met its precision budget. The
`same_data` and `independent` policies agree on 88% of the panel's stage-2
decisions, as in v1 (87%). The minimum per-arm stage-2 support is 42 (median 65)
in the full cohort and 18 (median 31) in split estimation halves.

With the normal critical value instead of t(39), coverage would be 92.4-95.0%,
so the t correction still matters at B=40.

## Prespecified predictions

| Prediction | Observed | Result |
| --- | --- | --- |
| Q1: `independent` >= 94% | 95.8% / 95.7% | Met |
| Q2: `same_data` >= 94% and paired difference >= -2.0 points | 96.3% / 96.3%; +0.4 / +0.6 | Met |
| Q3: `split` intervals available in >= 98% of datasets | 100% | Met |
| Q4: `split` >= 93%, unavailable counted as failures | 95.2% / 96.6% | Met |
| Q5: `split` median half-width >= 1.30x `same_data` | 1.46x / 1.47x | Met |

**Applying the decision rules.**
- **Q1 and Q2 hold.** Single-cohort reuse is qualified at stage 1 for N=800 in
  this world and is the recommended research deployment design, because it
  keeps full-cohort precision. Stage-0 reuse remains to be checked under the
  same design. v1's same-data stage-0 cells covered 95.3% / 96.9% on 30
  datasets, but R6 failed there.
- **Q3 and Q4 hold.** The fallback rescues splitting at 800. Q5 measures what
  splitting costs, and that cost buys no coverage `same_data` lacks. Splitting
  is therefore not adopted.

## Post-hoc exploratory analysis (not prespecified)

Read-only: it replays each recorded bootstrap seed to rebuild the resample's
(arm, prior-TNF) cell counts, with no fitting and no outcomes. Scripts and
output: `artifacts/policy_reuse_v2_20261012_frozen/{replay_cells.py,replay_stage1.py,posthoc.txt}`.

- The replay reproduces the recorded `draws_with_fallback_eligible_cells` for
  all 100 split and 100 same-data datasets (0 mismatches). Full-cohort designs
  never had an empty cell.
- In split, 8 datasets (18 of 4,000 draws) had an empty cell, always
  (TNF-inhibitor, prior=1): 10 times in the stage-0 transition and 9 times in the
  stage-1 transition, including one draw with both.
- **Without the fallback, Q3 would have failed.** Six datasets had a draw whose
  stage-1 cell was empty. The panel's three prior-TNF stage-1 profiles query that
  cell, and before `9d3c753` such a query raised and removed the dataset's
  intervals. Availability would have been about 94%. This is inferred from the
  replay and the previous code, not run.

## Implications

- **For one cohort of about 800, learn the policy and estimate on the same
  data.** This is now qualified at stage 1 in the baseline world. Splitting
  is valid, but its intervals are about 1.5x wider (roughly half the
  precision) for no coverage gain.
- **The prior-TNF transition need not be estimated at all.** By the contract it
  is deterministic: the next value is 1 if the current value is 1 or the arm is
  a TNF inhibitor, and 0 otherwise. In every full cell the per-cell estimate
  already equals exactly 1.0 or 0.0. The fallback is exact for prior=1 cells but
  would give a wrong rate for an empty prior=0 cell, which did not occur here.
  Encoding the rule would be bit-identical in every full cell and exact in every
  empty one.
- **What this does not establish:** stage-0 reuse; other worlds or sizes;
  policy learners that tune or select using the same data (this learner has no
  selection step); value of the learning *procedure* rather than of the learned
  policy (the bootstrap holds the policy fixed, matching the conditional
  target); anything about real patients.

## Provenance

- Frozen at `9d3c753` before any outcome. Store manifest: source SHA-256 prefix
  `460eed323d9f9711`, protocol `14b5dd3ba65f58b2`, Python 3.11.15. Raw store:
  `artifacts/policy_reuse_v2_20261012/`. Summary copy:
  `docs/results/policy_reuse_v2_20261012.json`, SHA-256
  `a7f260a89a37e83381bdc35e07f9e72f333ba8679bdefce902f1cf37d126b0a2`.
- Seed block 205070091 is now consumed.
