# Single-cohort replication with an empty-cell fallback: prospective protocol

Written before any outcome of this study was generated. It implements the two
next steps of `POLICY_REUSE_RESULTS_20261012.md`. Research only: no design is
adopted, serving is unchanged, and confirmation block 203010081, clinical
decisions and the email are untouched.

## Questions

1. **Is reusing one cohort of 800 qualified at stage 1?** v1 found `same_data`
   about 1 point below `independent` on average, one cell 2.8 ± 1.3 points
   below, and no visible bias. 30 datasets cannot tell a 1-point deficit from
   noise; 100 can (paired MCSE about 0.7 points).
2. **Does an empty-cell fallback make splitting 800 usable?** v1 lost every
   interval in 5 of 30 split datasets because a resample omitted a rare (arm,
   prior-TNF) transition cell.

## The fallback (code change, made before this run)

`ConditionalTransition` estimates P(prior TNF next | arm, prior TNF) per cell.
A cell with **no** observed mass now takes the weighted rate pooled across
arms with the same prior status, estimated from the same cohort. Cells with
any mass are untouched, so every fit that never hit an empty cell is
bit-identical to before:

- a stored v1 split record is reproduced exactly;
- unit tests assert that full cells are unchanged;
- v1 dataset 1's failing draw 15 now evaluates, its empty cell being
  (TNF-inhibitor, prior=1) at stage 0.

Cells that would use the fallback are listed on the fit (`binary_fallback_cells`),
and the worker counts the bootstrap draws in which any such cell existed. The
pooled rate is the right borrowing target when prior status dominates the next
status, as it does in this generator (prior exposure is history). A real cohort
would need that checked.

## Design

v2 of `feedback/policy_reuse.py` (`protocol_v2`): total N=800, designs
`independent`, `same_data` and `split` as in v1, 100 datasets per design (seed
block 205070091; v1's blocks are protected). Stage 1 only, which avoids v1's R6
integration issue at stage 0. Same 12-patient panel, per-design matched
references (8,000 draws), B=40 with t(39), and the same recommendation rule.
Failed draws, and now their error messages, are recorded. Unavailable intervals
count as non-covering. `same_data` and `independent` share estimation data, so
their difference is paired.

## Predictions frozen before the run (stage 1, both candidates)

1. **Q1:** `independent` coverage >= 94%.
2. **Q2:** `same_data` coverage >= 94% **and** paired `same_data` minus
   `independent` >= -2.0 points.
3. **Q3:** `split` intervals are available in >= 98% of datasets.
4. **Q4:** `split` coverage >= 93%, counting unavailable intervals as failures.
5. **Q5:** `split` median half-width >= 1.30x `same_data`'s.

## Decision rules fixed in advance

- **Q1 and Q2 hold:** single-cohort reuse is qualified at stage 1 for N=800 in
  this world. It becomes the recommended deployment design, because it keeps
  full-cohort precision. Stage-0 reuse would remain to be checked under the
  same design.
- **Q2 fails with Q1 holding:** report the paired deficit and its MCSE as the
  measured cost of reuse. A deficit beyond 2 points means reuse needs a
  correction (cross-fitting or a policy-learning-aware bootstrap) before
  deployment.
- **Q3 and Q4 hold:** the fallback rescues splitting at 800, but Q5 measures what
  it costs. **Q3 fails:** other empty-cell failure modes remain. Read the
  recorded draw errors and do not adopt splitting.
- **Q1 fails:** this replication disagrees with every earlier
  independent-design result; resolve that first.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_reuse --version policy-reuse-v2 --output-dir <new-dir> --jobs 8`,
detached, from a worktree at the frozen commit. 300 workers, about 1.5 hours
on an unloaded machine.
