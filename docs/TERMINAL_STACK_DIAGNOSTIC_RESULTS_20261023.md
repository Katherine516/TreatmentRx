# Stack-11 score error versus refit: implementation and diagnostic results

Date: 2026-10-23. Research-only development diagnosis, not confirmation.
[Prospective diagnostic protocol](TERMINAL_STACK_DIAGNOSTIC_PROTOCOL_20261023.md).
Artifact root: `artifacts/terminal-stack-diagnostic-v1/`.

## Bottom line

All eight fresh cohorts completed, with all numerical checks passing. Their
point estimates consistently locate more of the apparent ensemble gain in
**matched-policy validation-score error** than in full-cohort refitting. Refitting
improved the assessment estimate of Stack-11's own value in every cohort. This is evidence against
blaming the observed shortfalls entirely on harmful refitting.

**The diagnostic's formal status is inconclusive:** both complementary-world
cohorts exceed at least one prespecified paired Monte Carlo SE budget of 0.002.
The largest is 0.003406. All findings below are descriptive, with only two
cohorts per world; they are not a general mechanism confirmation. The failed
precision check is retained, not repaired by relaxing the threshold or adding
particles after outcomes were inspected.

## Implemented in priority order

1. **Study-status reporting:** the Stack-11 summarizer now separates the
   unchanged statistical hypotheses from planned-record completeness, numerical
   validity, failure tolerance and comparator integrity. An overall pass needs
   both statistical and integrity gates. Missing planned records, unresolved
   numerical checks or a changing learner library cannot produce an overall
   pass. The original 1% per-world fit-failure tolerance is preserved.
2. **Sharing semantics:** [the addendum](SHARING_TARGET_CLARIFICATION_20261023.md)
   distinguishes immediate treatment increments, continuation-value contrasts,
   and the fitted sharing constraint. The frozen simulator and all historical
   protocols are unchanged; no penalty convention is silently replaced.
3. **Matched-policy diagnostic:** optional retained traces expose fold fits,
   patient scores, path weights and selected indices after fitting/selection.
   Existing fitting and selection arithmetic remain unchanged. The new runner
   archives source/environment/protocol and refuses output-root overwrite.

The completed original Stack-11 study still has its original failed statistical
gate (4/8 hypotheses passed) and original two numerical flags. The new reporting
would label its overall integrity unresolved, not turn it into a passing study.
See [the original-study results addendum](TERMINAL_STACK_LEARNING_RESULTS_20261023.md).

## Design and target

N=1000, four decisions, the original eleven learners and 854 Stack weight
vectors, two repeats of five patient folds, four worlds and two fresh cohorts
per world. The same selected stack weights and single-learner index are held
fixed across fold-trained and full-cohort evaluations. Each dataset uses 8000
independent common assessment particles and 512 independent common-history
profiles. Truth never enters fitting or selection.

Let S be the selected CV score, F the value of the fold-policy mixture and R
the full-cohort policy value. The retained data verify exactly:

`S - R = (S - F) - (R - F)`.

The fold target is a mixture over whole fold policies, weighted by their held-out
sample shares; it does not vote their actions and is not a proposed deployment
rule. S-F measures post-selection score error for the policies actually scored.
R-F includes training-size and fit-seed changes; it is not purely algorithmic
instability. All subsequent rows concern Stack-minus-selected-single gains,
not Stack-minus-hindsight-best-learner gains.

## Results: relative value and error decomposition

Means over two independent cohorts in each world, synthetic B24 units:

| World | CV estimated gain S | Fold-policy gain F | Full-refit gain R | Score error S-F | Refit change R-F |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared | 0.054203 | -0.004898 | -0.003317 | 0.059101 | 0.001581 |
| Delayed | 0.010611 | -0.007055 | -0.005156 | 0.017666 | 0.001899 |
| Complementary | 0.128673 | 0.084633 | 0.077834 | 0.044041 | -0.006798 |
| Stage specialists | 0.063487 | 0.007617 | 0.007477 | 0.055870 | -0.000141 |

The shared and delayed CV gains were positive while the corresponding mean
fold-policy gains were negative. That discrepancy exists **before full refitting**.
Refitting makes their relative gains less negative; it does not cause the initial
overstatement. Complementary policies have a substantial positive descriptive
gain, but their CV score also overstates it.

Signed averages can conceal offsetting refit changes:

| World | Mean absolute cohort score error | Mean absolute cohort refit change in gain | Mean refit change in Stack's own value |
| --- | ---: | ---: | ---: |
| Shared | 0.059101 | 0.001581 | 0.001566 |
| Delayed | 0.017666 | 0.001899 | 0.001899 |
| Complementary | 0.044041 | 0.012955 | 0.012741 |
| Stage specialists | 0.055870 | 0.012831 | 0.011048 |

The stage-specialist mean relative refit change is nearly zero, but its average
absolute change is 0.012831. It would be wrong to call the refit perfectly stable.
Stack's own estimated value improves in all eight cohorts; a negative relative change can
occur because the single learner improves more. Smaller absolute changes alone
are not evidence of better treatment policies.

## Precision, support and switching boundaries

- **Numerics:** all direct/vectorized checks pass, and all eight oracle checks
  pass both the original three-MCSE threshold and the diagnostic's prospective
  six-MCSE threshold. Algebraic decompositions and saved arrays reconstruct.
- **Precision:** six of eight cohorts meet all three paired MCSE budgets.
  Complementary/0 has fold/full gain MCSE 0.003406/0.003369;
  complementary/1 has full/refit-change MCSE 0.002829/0.002471.
  These are evaluation integration errors, not uncertainty across learning
  cohorts or patient-level treatment-effect confidence intervals.
- **Path support:** complete-path IPW ESS ranges from 4 to 20 per held-out
  fold across the two selected methods, each fold containing 200 patients.
  This is a path-support diagnostic; the augmented score also uses nonmatching
  trajectories. Repeats are not new independent patients.
- **Action flips:** for Stack, fold-to-full choices differ on 1065/6200 (17.18%)
  near-boundary comparisons versus 2985/157640 (1.89%) outside. The boundary
  is the prespecified absolute optimal-continuation contrast <=0.05. These
  comparisons reuse 4096 unique profile patients across folds and stages;
  their denominators are not independent-patient sample sizes. They follow
  randomized observed histories, not learned-policy occupancy.

All three descriptive predictions held: score-error magnitude dominates in at
least three worlds (observed in four), Stack refitting improves in at least three
worlds (observed in four), and flips are more frequent near boundaries. This
does not override the failed precision gate or the small number of cohorts.

## What this diagnosis does not identify

It locates the discrepancy at scoring/selection more than at refitting in this
small screen. It does **not** separate fitted-Q evaluation misspecification,
sampling variance, and selection among many correlated weight vectors. Those
mechanisms need controlled comparisons. Nor does it establish calibrated
coverage, general superiority, breast-cancer efficacy or clinical safety.

## Recommended next steps

1. **Resolve evaluation precision prospectively.** The worst observed variance
   implies about 23,202 assessment particles for MCSE 0.002 under square-root
   scaling. Use 32,000 as a planning starting point for a new protocol, not a
   guaranteed precision level. Keep the present diagnostic frozen; do not rerun
   or replace its seeds. In future studies persist trusted local fitted policies
   if evaluation-only extensions are to be possible without refitting.
2. **Audit scores before changing policy learners.** Freeze the existing bank
   and fold fits in the next diagnostic, then compare selected and prespecified
   candidate scores on independent observed audit trajectories against matched
   policy values. Retain stage-resolved residual/covariance contributions and
   support. This can distinguish selection noise from systematic FQE error.
3. **Test one targeted scoring change.** If nuisance misspecification dominates,
   test one richer continuation-scoring model; if ranking variance dominates,
   test one prespecified smaller weight bank. Keep the eleven policy learners,
   sample size, partitions and comparator fixed. Do not automatically promote
   one-SE regularization, which was not uniformly safer in the completed study.
4. **Keep the primary sharing paper scientifically separate.** Decide whether
   to retain the current immediate-effect experiment or add a genuinely
   shared-Q benchmark before launching its frozen confirmation. Keep breast
   data feasibility work separate; no clinical gate is opened here.

## Reproducibility and preservation

- Archived diagnostic source identity:
  `a531f6ab7683af20559081fa6470c0b14294c2c463e723dc32ddb7b5bceda1d9`.
- Summary SHA-256:
  `78a9dc42313b9691423fbaa3c56ef7083a24e7fc41214545d267c25e1d6fb094`.
- Python 3.9.7; numpy 1.26.4, scipy 1.13.1, scikit-learn 1.6.1,
  joblib 1.5.3 and threadpoolctl 3.6.0; one BLAS thread per worker.
- All eight compressed raw-array hashes and score-array hashes verified;
  scores, fold/full values and decompositions reconstruct to 1e-12. The saved
  summary reconstructs exactly from its eight records.
- All **14,152 pre-existing artifact files** match their pre-run hashes;
  `preservation.json` lists zero changes. Old studies and their summaries remain
  untouched. Original scientific hypothesis decisions and predictions reproduce.
- **200 focused regression tests pass**, including diagnostic/status/target
  checks, original Stack/sharing/headroom tests, baseline pins, disease routing,
  service, orchestrator, safety and documentation.
- **Full regression: all 1,599 tests passed** in 1,988.107 seconds on Python
  3.9.7, with no skips. The final preservation check again matched all 14,152
  historical artifact hashes, with no added or removed files outside the new
  diagnostic directory. `git diff --check` also passed.

No learner recipe, decision threshold, serving output or clinical readiness gate
was promoted. No professor email was sent. No sharing confirmation was launched.
