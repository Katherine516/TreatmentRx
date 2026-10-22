# Validation-score error, refitting and selection stability

Date: 2026-10-18. Status: prospective research protocol, written before the new
study. This does not amend or reopen any completed independent evaluation.

## Target and scope

Keep the existing eight terminal-benefit worlds, known sequential randomization,
four decisions at months 0/6/12/18, continuous B24, no censoring/death, and N=1,000
training patients. Keep all seven complete candidate procedures and their
recipes from `estimation/terminal_mechanism.py`. All changes are opt-in research;
no serving, clinical safety or uncertainty-release rules change.

## Priority 1: identify which gap we are measuring

Retain every exact outer-fold fitted policy. For candidate j define:

- S_j: mean patient-level outer-fold sequential DR score.
- F_j: independent rollout value of those exact frozen fold policies, weighted
  by their validation-fold sizes (not an unweighted average if folds differ).
- R_j: independent rollout value of the full-N refitted procedure.
- Validation-score error: S_j - F_j.
- Refit shift: R_j - F_j.
- Total validation-to-deployment gap: S_j - R_j = (S_j - F_j) - (R_j - F_j).

Compute this identity both for absolute values and paired improvements over the
selected-single procedure. Use one independent common-random-number particle
tree for all rollouts and calculate Monte Carlo errors on paired patient
outcomes, retaining their covariance. F is the value of a mixture that draws a
fold policy at baseline, NOT the value of a stagewise majority policy. It is a
diagnostic target, not a new deployable ensemble.

Also score the identical frozen policies on an independent randomized N=1,000
audit cohort, using only their original training patients for nuisance fitting.
Partition this cohort in the same proportions as the original validation
folds. A_j - F_j is a fresh score-error check; S_j - A_j is an exploratory
optimism/noise contrast. Neither A nor rollout truth enters selection.

A second full-N fit on the same original cohort, with a different fit seed, is
included in the diagnostic phase. Its value difference measures algorithmic
randomness conditional on that cohort. The main R-F contrast still combines
training size, training composition, internal tuning and random seeds; it must
not be labeled a pure causal effect of increasing N or a pure variance estimate.

Prospective predictions:

1. Selected gains will have positive S-F error in near_ties and stage_varying;
   selection optimism will contribute to apparent validation gains.
2. Refit shifts will be nonzero, especially for backward procedures, but will
   not explain all of the selected score-to-value discrepancy.
3. Repeating partitions will change some choices. Requiring positive paired
   gains in both partitions should reduce harmful switches, at the possible
   cost of missed gains in stage_specialists. No superiority is assumed.

## Priority 2: stabilize selection without using evaluation outcomes

The matched control exactly reproduces the original three-outer-fold, one-SE
selector: same split recipe, procedure-fit seeds and full-N refit seed. Add one
fresh three-fold partition and fit every complete procedure again within it.
Average repeated scores WITHIN each patient first. The sample size remains N,
not 2N; repeated partitions are dependent and are not independent experiments.

Prespecified comparisons, sharing the same full-N fitted candidate bundle:

1. `original`: first partition, one empirical-SE penalty, anchor selected_single.
2. `repeated`: two partitions averaged per patient, same one-SE penalty.
3. `conservative`: same average, two empirical-SE penalty (secondary ablation).
4. `consensus` (primary experimental selector): one-SE on the average, but a
   candidate is eligible only if its unpenalized paired mean gain is positive
   in EACH partition. Anchor always eligible; numerical ties go to anchor.

Empirical SE penalties are selection heuristics, NOT calibrated confidence
intervals or guarantees against harmful treatment changes. Do not choose the
best penalty after viewing rollout results. All candidates remain complete
policies; no incompatible intermediate Q scores are averaged. Full-N choices
are made before simulator evaluation. Baseline is the full-N selected single.

## New data roles and execution order

Namespace `terminal-selection-v1`, SHA-256-derived seeds keyed by phase, world,
N, replicate and role (`train`, `fit`, `score_audit`, `evaluation`). Fixtures have
their own phase. No prior seed block is reused.

1. Validate code, compatibility, decomposition, leakage guards and preservation.
2. Diagnostic: two training datasets per world (16 total), one outer partition,
   independent audit N=1,000, 6,000 paired rollout patients, plus second full fit.
3. Only after all diagnostic datasets pass numerical/integrity checks, execute
   the frozen comparison on three NEW training datasets per world (24 total),
   two outer partitions, audit N=1,000, 6,000 paired rollout patients.

This is a bounded mechanism study and a small independent SCREEN, not a powered
confirmation or a clinical study. Two/three datasets per world cannot establish
bias, calibrated coverage, safety, equivalence or consistent superiority.
Report every world, every selector and failures in the scheduled denominator.
If predictions fail, report that; do not change the selector or seed schedule
within the screen. A revised procedure requires a new protocol and fresh data.

Keep inner folds=3, random vote draws=32, original fixed learner library and
internal penalties. Preserve patient IDs, fold memberships, all inner audits,
patient scores, seed roles, choices and pairing. Report across-training-dataset
MCSE separately from within-rollout MCSE. Store rollout error and absolute
reference discrepancy; oracle dominance and reference checks use six MCSE plus
floating-point tolerance. The algebraic decomposition must agree within 1e-10.
An imprecise rollout is reported, not silently treated as exact truth.

## Integrity and stopping

Use `artifacts/terminal_selection_20261018/`, never a completed study directory.
Freeze source, environment, this protocol and the complete schedule before
starting. Hash every file under the three prior independent stores and the
completed mechanism study root before and after; exclude transient bytecode.
Write worker records atomically, keep errors as failed attempts, never replace
an existing worker. Resume only missing records under an identical manifest.
Run locks prevent concurrent writers; never silently delete a stale lock.
Independent execution requires a verified diagnostic summary and matching
locked plan. A failed fit, invalid score, failed integrity check or failed
numerical reference check blocks later phases. Final summaries are independently
recomputed from records and checksums verified. No automatic promotion.

## Decision after the screen

If score error dominates, prioritize more efficient honest sequential scoring
and prespecified selection shrinkage. If refit shifts dominate, test a closer-
to-full-N outer training scheme or a separately validated frozen-policy
aggregate. If both matter, retain both diagnostics. Do not deploy an aggregate
using the average value of its components as its claimed value. Larger fresh
confirmation waits for a frozen paper claim and a justified loss/gain margin.
