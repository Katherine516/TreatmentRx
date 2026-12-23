# Single-cohort reuse at stage 0: prospective protocol

**2026-10-12 audit update:** the original 200-worker run is complete and is
reported in `POLICY_REUSE_STAGE_ZERO_RESULTS_20261012.md`. Its seed block was
also reachable from historical smoke tests, so it is development evidence, not
untouched confirmation. The recovered records pass all five predictions and
the newly mandatory numerical-completeness/precision audit. S5 is required
alongside S1-S4 for qualification. The original protocol below is retained for
provenance; do not rerun it merely to recover a missing results document.

Written before any outcome of this study was generated. It is step 2 of the
next steps in `POLICY_REUSE_REPLICATION_RESULTS_20261012.md`, which qualified
learning the policy and estimating on one cohort of 800 at stage 1 only.
Research only: no design is adopted, serving is unchanged, and confirmation
block 203010081, clinical decisions and the email are untouched.

## Question

Is reusing one cohort of 800 qualified at stage 0, the first decision, where
the contrast integrates over two future policy decisions instead of one? v1
covered 95.3% / 96.9% there on 30 datasets, but its integration audit (R6)
missed a 0.0005 bound by 0.00002, so stage 0 was not read as confirmatory.

## Change made before this run

`prior_tnf_after` replaces the estimated prior-TNF transition. By the input
contract, prior TNF exposure is cumulative: the next value is 1 if the current
value is 1 or the arm is a TNF inhibitor, else 0. Observed cells must agree
exactly, or the fit raises. In every cell with data the earlier per-cell
estimate was already exactly this 0 or 1, so fits are unchanged there:

- two stored v2 workers (split dataset 1, which used the empty-cell fallback
  at stage 1, and same-data dataset 0) are reproduced exactly under the new
  code;
- unit tests assert that the rule equals every observed full-cell rate and that
  a cohort whose exposure reverts to 0 is rejected.

## Design

v3 of `feedback/policy_reuse.py` (`protocol_v3`): N=800, designs `independent`
and `same_data` (`split` is dropped as dominated), 100 datasets each (seed block
205090091; earlier blocks are protected). Stages 0 and 1: stage 1 is a control
and a second replication under the rule. Same 12-patient panel, per-design
matched references (8,000 draws), B=40 with t(39), and the same recommendation
rule. Stage 0 uses the 512-path joint rule in the point fit and every draw. The
first 5 datasets per design are re-evaluated at 4,096 paths. Unavailable
intervals count as non-covering. `same_data` and `independent` share
estimation data, so their difference is paired (MCSE about 0.5 points at stage 1
in v2).

## Predictions frozen before the run (both targets)

1. **S1:** `independent` stage-0 coverage >= 94%.
2. **S2:** `same_data` stage-0 coverage >= 94% **and** paired `same_data` minus
   `independent` >= -2.0 points.
3. **S3:** the integration audit's largest contrast change (512 vs 4,096 paths)
   is <= 0.001, the integration budget every stage-0 study has used. v1's
   tighter 0.0005 bound is not reused: it was a margin target, not the budget.
4. **S4 (control):** `same_data` stage-1 coverage >= 94% and paired difference
   >= -2.0 points.
5. **S5:** intervals are available in >= 98% of datasets in every cell.

## Decision rules fixed in advance

- **S1, S2, S3 and S4 hold:** single-cohort reuse is qualified at every
  decision (stage 2 needs no policy) for N=800 in the baseline world. Step 3,
  the end-to-end pipeline study, then uses `same_data` at every stage.
- **S3 fails:** stage-0 comparisons are not confirmatory. Stage 0 is re-read
  only after a finer-path audit, and step 3 uses more paths at stage 0.
- **S2 fails with S1 holding:** report the paired deficit and MCSE as the cost
  of reuse at stage 0. A deficit beyond 2 points means stage 0 needs a
  correction (cross-fitting or a policy-aware bootstrap) or an independent
  policy cohort, and step 3 carries that as a known limitation.
- **S4 fails:** the v2 stage-1 result does not replicate under the rule. Resolve
  that before step 3.
- **S1 fails:** this disagrees with `STAGE_ZERO_INFERENCE_RESULTS_20261011.md`;
  resolve that first.
- **S5 fails:** read the recorded draw errors. With the rule no empty-cell
  failure remains, so any failure is a new mode.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_reuse --version policy-reuse-v3 --output-dir <new-dir> --jobs 8`,
detached, from a worktree at the frozen commit. 200 workers, about 2 hours on
an unloaded machine.
