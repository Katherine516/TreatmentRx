# Assignment and Continuation Revision Results

Both revisions are implemented and the fresh-seed paired development screen
has completed. Cross-fitted continuation augmentation reduced first-stage
error in the evaluated successful fits. Assignment specification selection
improved independent probability scores and point-fit availability, but
**observational assignment stability remains unresolved**. No observational
confidence interval or clinical recommendation is authorized by this work.

All 1,033 regression tests passed. Passing software tests is not evidence that
the statistical procedure has calibrated treatment-effect uncertainty.

## Study scope and evidence

The [frozen protocol](BENEFIT_STABILITY_PROTOCOL.md) compares the previous
baseline, assignment specification selection alone, and assignment selection
plus augmented continuation. Each method uses the same clinical world, frozen
continuation policy, target, patients, bootstrap samples, and reference values.
The baseline was rerun on new data rather than compared with an unrelated
historical simulation result.

There are four independent training/selection datasets: two per assignment
mechanism. Each is evaluated at two observation-loss levels and with three
methods, giving 24 planned method fits. There are nine bootstrap draws per
method/dataset/loss setting and 4,096 reference rollouts per action/profile/stage.
Repeated scenarios, profiles, stages, pairs, and methods are not independent
outer replications. This is an execution and error-diagnosis screen, not a
powered coverage study.

| Evidence | Local artifact |
| --- | --- |
| Prespecified settings, seeds, and source hashes | [Study protocol](../artifacts/benefit_stability_development_20261003.protocol.json) |
| Candidate selection, independent audits, fits, failures, references, and uncertainty diagnostics | [Complete report](../artifacts/benefit_stability_development_20261003.json) |
| Incremental method results | [Progress records](../artifacts/benefit_stability_development_20261003.progress.jsonl) |
| New targeted tests | [Targeted test log](../artifacts/benefit_stability_targeted_20261003.log) |
| Full regression suite | [Regression log](../artifacts/benefit_stability_regression_20261003.log) |

The study report has SHA256
`eab27199a783783eb09f6c544eca36a7266f40363497638f62b6f806e769df7e`.
The protocol file has SHA256
`b5a6dc53a73b4cb79f388dd79e039b69ef27269ff41fdceb6d2b97dfc742dc08`.
Every recorded package source hash matched the code after execution. No
estimator, threshold, or selected assignment specification was changed after
inspecting the screen's results.

## Assignment models improved average prediction but not stability

Three-fold observed-action log loss on 1,200 independent development patients
per mechanism selected the lean 11-term specification in both scenarios.
Randomized data selected ridge 16; observational data selected ridge 0.5.
All six candidates completed their development folds. The raw support floor
and simulator probabilities were not selection criteria.

The following independent audits each used 600 reserved patients. Lower log
loss and Brier scores are better; these small observed differences do not
establish statistical significance or local calibration.

| Assignment | Model | Log loss | Brier score | Minimum raw probability | Patients below support floor |
| --- | --- | --- | --- | --- | --- |
| Randomized | Baseline | 1.8149 | 0.84109 | 0.0775 | 0 of 600 |
| Randomized | Selected | 1.8024 | 0.83691 | 0.1150 | 0 of 600 |
| Observational | Baseline | 1.6593 | 0.78794 | 0.0233 | 3 of 600 |
| Observational | Selected | 1.6574 | 0.78785 | 0.0279 | 0 of 600 |

The observational audit looks more favorable, but that is not a guarantee for
later coefficient refits. The audit coefficients were estimated on development
data; inference and bootstrap coefficients were refitted on their own samples.
The subsequent failures show why a passing audit sample cannot certify every
new patient's assignment probability.

## Fitting and bootstrap failures

The table pools the two loss settings within each mechanism. Loss settings
are paired, so these counts must not be interpreted as independent trials.
Bootstrap denominators include attempts after failed original point fits.

| Assignment | Method | Point fits completed | Bootstrap draws completed | Original fits with complete bootstrap |
| --- | --- | --- | --- | --- |
| Randomized | Baseline | 4 of 4 | 36 of 36 | 4 of 4 |
| Randomized | Stable assignment | 4 of 4 | 36 of 36 | 4 of 4 |
| Randomized | Augmented continuation | 4 of 4 | 36 of 36 | 4 of 4 |
| Observational | Baseline | 0 of 4 | 4 of 36 | 0 of 4 |
| Observational | Stable assignment | 2 of 4 | 6 of 36 | 0 of 4 |
| Observational | Augmented continuation | 2 of 4 | 6 of 36 | 0 of 4 |

For the first observational dataset, both revised methods still failed the
original point-fit support screen for one of 240 selection patients. Three
of nine bootstrap draws passed per loss setting. For the second dataset, the
revised original point fits passed, but none of the nine bootstrap draws passed
per loss setting. Thus there is no completed observational bootstrap and no
observational interval diagnostic.

The additional bootstrap failures were retained rather than discarded, and
the 0.025 raw support floor was unchanged. The method name `stable_assignment`
denotes the intended revision, **not a measured claim of achieved stability**.
Average probability prediction improved; reliable tail support did not follow.

## First stage continuation results

First-stage RMSE is measured against the same stochastic reference, in total
remaining patient-utility units. The stable-assignment and augmented methods
have the same successful datasets within each row, so their comparisons below
are paired. The baseline has no successful observational point fit and is
therefore not assigned an error estimate in those rows.

| Assignment | Loss parameter | Successful datasets for revised methods | Baseline RMSE | Stable assignment RMSE | Augmented continuation RMSE |
| --- | --- | --- | --- | --- | --- |
| Randomized | 0 | 2 | 0.1210 | 0.1210 | 0.1067 |
| Randomized | 0.25 | 2 | 0.2299 | 0.2299 | 0.1213 |
| Observational | 0 | 1 | Unavailable | 0.1394 | 0.1221 |
| Observational | 0.25 | 1 | Unavailable | 0.2210 | 0.1395 |

Relative to assignment stabilization alone, first-stage RMSE declined by
approximately 47% in randomized data with loss and 37% in the one successful
observational dataset with loss. These are development-screen observations,
not population effect estimates or validated improvement guarantees. The
revised procedure changes cross-fitting, continuation augmentation, and the
selection pseudo-target together; the screen does not isolate their separate
causal contributions.

For randomized data with loss, middle-stage RMSE also declined from 0.1136
to 0.0806. Selected-model terminal RMSE increased slightly from 0.0697 to
0.0756. Within each fixed linear or nonlinear specification the terminal
regression is unchanged; the difference arises because first-stage model
selection can choose different specifications. Better first-stage performance
must not be described as improvement at every stage.

Raw contrast-selection losses across the old and augmented pseudo-targets are
not directly comparable measures of effect accuracy: their nuisance-induced
noise differs. The report instead records reference RMSE, paired selection-risk
differences, and their patient-level standard errors separately. The simulation
reference was not used to choose the model.

## Narrower intervals do not establish valid coverage

In randomized data with loss, the mean first-stage half-width fell from 0.5090
with assignment stabilization alone to 0.2512 with augmented continuation.
This is compatible with reduced inverse-observation-weighting variability,
but it does not establish correct interval centering or nominal coverage.

| Randomized scenario | Baseline family containment | Stable assignment family containment | Augmented continuation family containment |
| --- | --- | --- | --- |
| No loss | 11 of 18 | 12 of 18 | 14 of 18 |
| Loss parameter 0.25 | 14 of 18 | 17 of 18 | 15 of 18 |

A family contains all 15 unordered comparisons for one fixed profile and
stage. These families are dependent within fitted datasets. With only two
outer datasets and nine bootstrap draws, these counts are descriptive and
cannot estimate a coverage probability precisely. In particular, augmented
continuation lowered point error and narrowed intervals with loss, but did
not increase family containment relative to assignment stabilization alone.
Monte Carlo reference uncertainty is reported separately in the full artifact.

There are no observational containment results. A null result means an
unavailable interval, not zero uncertainty, zero benefit, or a safe treatment
choice. Clinical authorization remains disabled in every method.

## Verification and preservation

All 29 new targeted tests passed. They check observed-label-only assignment
fitting, development/audit separation, structural probability zeros, component
augmentation identities, original-patient fold grouping, preserved baseline
results, unchanged terminal fits within specifications, reserved partition
checks, failed bootstrap accounting, and protocol overwrite protection.

The complete suite passed **1,033 tests in 527.139 seconds**. Compared with
the preimplementation snapshot, no existing file was removed and no existing
source implementation was changed. Existing-file edits are limited to README.md
and CLAUDE.md; new modules, tests, and English documentation were added.
The professor email remains unchanged, with SHA256
`ce886acf308ccec4bb40140aeaa81af0990c036c38ea8fc10381010b5b3f0deb`.

## Next priorities

1. **Resolve assignment tail precision before interpreting observational
   intervals.** Prespecify a nuisance-only sample-size and regularization
   sensitivity study with fresh data. Keep the raw floor and report local
   probability variability, calibration, and failure rates. Compare larger
   training samples, for example 1,000, 2,000, and 4,000 synthetic patients,
   without calling these clinical sample-size recommendations. Proper-score
   improvements alone are not enough. Do not select a threshold or shrinkage
   strength merely to obtain passing bootstrap draws.
2. **Retain augmented continuation as a candidate, not a validated replacement.**
   Its first-stage point-error signal is favorable. Add cross-fitting-only and
   augmentation controls to isolate the source of improvement, check clinical
   state and treatment-switching boundaries, and assess whether stage-specific
   selection avoids deterioration at other stages.
3. **Size an independent inference study after these choices are frozen.**
   Increase independent datasets and bootstrap replications, include broader
   histories and misspecification, and prespecify joint criteria for failure
   rate, bias, width, and family coverage. This run's seeds and outcomes are
   consumed development evidence and cannot become a confirmatory test set.

No real-patient data, approved clinical utility weights, dose catalog, or
oncology-specific longitudinal endpoint has been supplied by this revision.
Clinical and oncology expansion still require their own scientific, data, and
safety approvals.
