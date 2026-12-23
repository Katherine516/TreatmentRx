# Recovered stage-zero same-cohort results and independent artifact audit

## What was recovered

The completed local store `artifacts/policy_reuse_v3_20261012/` was present even
though no tracked results document reported it. The implementation follow-up
read all 200 worker records; it did not refit a model or generate new outcomes.
The manifest's protocol and source fingerprints were checked for consistency.
Every expected worker key was present exactly once. Recomputed cell summaries,
paired contrasts, and original predictions match the saved summary exactly.

The additive fail-closed audit is saved in
`docs/results/policy_reuse_v3_audit_20261012.json`, including hashes of the
original manifest and summary. Original artifacts are not overwritten.

## Results

N=800, 100 datasets per design, 12 fixed profiles at each stage, 15 contrasts
per profile, B=40 with t(39), continuation policy held fixed in each bootstrap.

| Design | Target | Stage 0 family coverage | Stage 1 family coverage |
| --- | --- | --- | --- |
| Independent policy | Complete follow-up | 96.25% | 95.42% |
| Same-data policy | Complete follow-up | 96.00% | 94.25% |
| Independent policy | Retained benefit | 96.00% | 95.83% |
| Same-data policy | Retained benefit | 96.50% | 95.25% |

The paired stage-zero changes are -0.25 percentage points (MCSE 0.60) for
complete follow-up and +0.50 (MCSE 0.57) for retained benefit. Stage-one changes
are -1.17 (MCSE 0.86) and -0.58 (MCSE 0.78), respectively. All five original
predictions hold, but the complete-follow-up stage-one estimate is only 0.25
points above its 94% screen threshold; this is not a precise lower-bound claim.

There are no failed workers and intervals are available in every cell. All
reference budgets pass. All ten scheduled audits contain both methods; maximum
512-versus-4,096-path changes are 0.0006980 complete and 0.0005765 retained,
below the 0.001 budget. The corrected numerical qualification therefore passes
as a **development screen**, not as a clinical or confirmatory release.

## Independence limitation

Block 205090091 was also reachable from the historical two-dataset v3 smoke
test. Its first two cohorts must not be described as untouched prospective
evidence. The original results are preserved, not relabelled or selectively
replaced. The audit JSON additionally reports a post-hoc sensitivity excluding
indices 0 and 1. That sensitivity is not a new independent confirmation.

These results concern the fixed assessment panel and dataset-specific frozen
continuation policy. They do not establish conditional coverage for every
possible learned policy, bootstrap uncertainty for policy learning itself,
unrestricted population histories, safety-filtered future policies, or the
value of clinician fallback. The original 203010081 confirmation block remains
untouched. A fresh assessment-history screen is the next development step;
the clinical target still requires review before confirmation.
