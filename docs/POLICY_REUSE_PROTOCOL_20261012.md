# One cohort, three policy-learning designs: prospective protocol

Written before any outcome of this study was generated. This addresses the
largest remaining statistical caveat in `STAGE_ZERO_INFERENCE_RESULTS_20261011.md`:
every qualification so far learned the frozen continuation policy on a cohort
independent of the estimation cohort, but a deployment has one cohort.
Research only: no design is adopted, serving is unchanged, and confirmation
block 203010081, clinical decisions and the email are untouched.

## Question

With one cohort of total size N, should the continuation policy be learned:

- on the **same data** used to estimate the contrasts (full N for estimation,
  but the policy may chase noise in the same outcomes that the continuation
  values are fitted to: a winner's-curse coupling the policy-fixed bootstrap
  cannot see), or
- on a **random half**, estimating on the other half (valid by construction,
  but only N/2 for estimation)?

And how does each compare with the qualified **independent** design?

## Design

| Design | Policy learned on | Contrasts estimated on |
| --- | --- | --- |
| `independent` (reference) | separate cohort of N | the main cohort of N |
| `same_data` | the main cohort of N | the same main cohort of N |
| `split` | seeded random half of the main cohort | the other half (N/2) |

- **Sizes and seeds.** Total N is 800 and 1,600, with 30 datasets per size, in
  blocks 205030091 and 205050091 (checked against every protected block).
  Within a dataset all three designs use the same main cohort; `same_data` and
  `independent` share identical estimation data, so their paired difference
  isolates reuse.
- **Policy and estimators.** The policy is a Q-pooled greedy snapshot, learned
  once per design and dataset. The candidates are the v6 `integrated_complete`
  and `integrated_retained_full`, refitted in each of B=40 patient-bootstrap
  draws of the estimation cohort with the policy held fixed, as every qualified
  study did.
- **Profiles and integration.** Twelve patients of the step-1 panel (seed
  204510092) at stages 0 and 1. Stage 0 uses the compiled joint-path rule at
  **512** paths, doubling the qualified 256 to widen the integration margin,
  audited against 4,096 paths on datasets 0-2 of every design and size. Stage 1
  uses the nested rule.
- **References.** Each design and dataset has its own learned policy and so its
  own matched references (8,000 paired draws per profile and target;
  3.5 x MC SE <= 0.002 is checked).
- **Interval rule.** B=40 with t(39), 15-pair Bonferroni family.
- **Recommendations.** The leader is the argmax of the point estimates. It is
  recommended only if every leader-vs-other t lower bound exceeds 0.02. A
  recommendation is below margin if the reference's minimum gain is <= 0.02.
- **Reported per size, design, candidate and stage.** Family coverage (dataset
  MCSE), paired coverage differences, signed error (bias) with MCSE, RMSE,
  median half-width, recommendations and below-margin recommendations. Also the
  agreement of the `same_data` and `independent` policies on the panel's stage-2
  states. Failed workers count as non-covering.

## Predictions frozen before the run

1. **R1:** `independent` t family coverage >= 94% in every size, candidate and stage cell.
2. **R2:** at N=800, `same_data` coverage is within 2 points of `independent` in
   every candidate/stage cell. This predicts that reuse does no material harm:
   the policy is chosen from Q-learning estimates, not from the integrated
   model's, and a shared continuation error largely cancels in arm contrasts.
3. **R3:** at N=1,600, `split` coverage >= 93% in every cell.
4. **R4:** `split` median half-width >= 1.30x `same_data`'s in every cell (about
   sqrt(2) expected).
5. **R5:** `split` makes fewer recommendations than `same_data` at each size.
6. **R6:** the 512-path stage-0 rule changes no audited contrast by more than
   0.0005 relative to 4,096 paths.

## Decision rules fixed in advance

- **R2 holds** (no material reuse effect): a single-cohort deployment should
  learn the policy and estimate on the full cohort. Splitting only costs
  precision (R4, R5). Sizing then follows the full-cohort results.
- **R2 fails** because `same_data` undercovers: reuse biases the conditional
  target. Splitting (or a cross-fitted variant to be designed) is required, and
  the deployable size is the smallest N at which `split` meets R3-like
  coverage. Report the signed error to show the direction.
- **R1 fails at N=1,600** or anywhere: per-dataset learned policies behave
  differently from the earlier fixed-policy designs; resolve that before
  comparing designs.
- **R6 fails:** integration error confounds stage-0 comparisons; read the stage-1
  cells only.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_reuse --output-dir <new-dir> --jobs 8`,
detached, from a worktree at the frozen commit. 180 workers, about 2.5 hours on
this machine. Eight jobs, not more, while other user workloads share the CPU.
