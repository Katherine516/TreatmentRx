# Stack-11: validation-score error versus full-cohort refitting

Date: 2026-10-23. Written before diagnostic outcomes. Development diagnosis only;
not confirmation, no new selection rule, no clinical or breast-cancer claim.

## Fixed design

- Four worlds: shared, delayed, complementary, stage_specialists. They cover
  the reviewed weak-gain, harmful, strong-gain and small-gain patterns; their
  selection is explicitly informed by the completed study.
- Two fresh datasets per world; N=1000. Eight datasets cannot establish
  superiority, equivalence, coverage or a stable ranking of mechanisms.
- Unchanged eleven learners, 854-vector Stack-11 bank, two repeats of five
  patient folds. Original fitting, FQE and selection arithmetic are reused.
- SHA-256 namespace `terminal-stack-diagnostic-v1/development/{world}/{r}/{role}`,
  separate train, fit, folds, weights, assessment and profiles streams. Tests
  use a separate fixture namespace. No completed seed is rerun or replaced.
- Retain fold fits and observed score/path arrays only through an opt-in trace,
  populated after selection. Simulator truth enters only after fitting ends.
- Evaluate the selected stack and selected single, with weights/index frozen,
  on 8000 common independent assessment particles. For each method compare
  the full-cohort policy with the equally weighted mixture of ten fold policies
  (equal-sized folds). This mixture randomly chooses one whole fold policy;
  it is not an action-voting ensemble and is not a deployment proposal.

## Primary diagnostic decomposition

For either method let S be its selected CV score, F the average value of the
retained fold policies, and R the full-cohort refitted value. Report:

`S - R = (S - F) - (R - F)`.

Apply the same identity to Stack-minus-selected-single contrasts. S-F is
matched-policy validation-score error after selection; R-F is the refit shift,
including changed training size and fit seed, not pure numerical instability.
Absolute S-F also includes assessment Monte Carlo error. Common particles allow
paired uncertainty for F, R, their differences, and relative-gain changes.
Positive refit change is improvement; smaller absolute change is not necessarily
better. Do not call a positive S-R entirely selection optimism.

Store repeat-level and patient-level selected scores, full score-bank arrays,
path indicators, fold membership, weight specifications, assessment outcomes
and fit provenance. A hash alone is insufficient for future diagnosis.

## Additional measurements and checks

- On 512 fresh randomized common histories, report fold-to-full action flips by
  stage and separately within/outside |optimal-continuation contrast| <= 0.05.
  This truth-defined boundary is diagnostic only, not a rule available to fitting.
- Report observed complete-path matches and ESS per fold for selected policies;
  never interpret repeated-fold rows as new independent patients.
- Report paired assessment MCSE for the gain decomposition. Budget: <=0.002
  for fold gain, full gain and refit change in gain; an exceeded budget is a
  warning and forbids a precise mechanism conclusion. Do not enlarge the run
  opportunistically or discard flagged datasets.
- Assert exact algebraic reconstruction, finite values, disjoint training and
  held-out IDs, matching trace scores, and direct/vectorized policy evaluation.
- Check oracle assessment against its exact value at six MCSE; also report the
  original three-MCSE flag. Neither statistical warning replaces deterministic
  reference checks. The six-MCSE threshold is prospective for this diagnostic,
  not a retrospective repair to the completed Stack-11 study.
- No-failure shortcut: failed datasets stay in all planned counts. Missing,
  failed or integrity-invalid records make this diagnostic inconclusive.

## Predictions (descriptive, not hypothesis tests)

P1: absolute relative-gain score error exceeds absolute relative-gain refit
shift in at least three of four world means.
P2: full-cohort refitting improves mean Stack-11 value in at least three worlds.
P3: within-boundary action flips exceed outside-boundary flips when pooled over
the planned diagnostic histories and folds. Report denominators and no-evidence
cases. These are observed-history checks, not policy-occupancy measurements.

## Integrity and interpretation

Before launch, archive the full package source, protocol, environment and hashes
in a new output root; refuse overwrite. Snapshot all pre-existing artifact files
and verify their hashes after the run. Outputs never overwrite a completed
evaluation. This small run is executed from its archived source snapshot using
Python 3.9 and the pinned research extra, one BLAS thread per worker.

No candidate, threshold, scientific target or serving behavior is changed from
these outcomes. If score error dominates, a later study can test a smaller bank
or better FQE; if harmful refit shifts dominate, test fitting stability. Do not
infer a general winner from two datasets per world.
