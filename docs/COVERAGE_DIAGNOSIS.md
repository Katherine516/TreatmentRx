# Why the served RA intervals undercover: one cause at a time

Protocol committed 2026-10-08, before the first run. Results are added below it
in a later commit, so the order of the two is in the history.

## Question

On fresh fits, every arm-pair interval holds the integrated complete-follow-up
reference for about 46% of stage-1 patients and 86% of final-stage patients,
against a nominal 95% for the 15-pair family (`OPEN_CLINICAL_DECISIONS.md` §5).
The reference is no longer the suspect: integrating the noise barely changed
it, and the dropout target explains only part of stage 1. What is wrong with
the intervals?

## Method

`python -m treatmentrx.feedback.coverage_diagnosis` refits the whole six-layer
workflow in isolated subprocesses and changes exactly one thing per variant.
All variants share training and assessment seeds, so every comparison is paired
(same fits, same patients, same references). Coverage is reported against all
three references from `pipeline_validation`; the headline remains the legacy
reference until decision §5 is made.

| variant | the one change | cause it tests |
| --- | --- | --- |
| `baseline` | none | |
| `bootstrap` | the existing m-out-of-n bootstrap attached to Q-Pooled (1,000 replicates) | the sandwich treats pseudo-outcomes as fixed |
| `pooling_ridge_0.1`, `_10`, `_100` | Q-Pooled's pooling ridge (deployed: 1.0) | partial pooling pulls stage-1 parameters toward the shared blip |
| `true_censoring` | censoring probabilities from the generator instead of the fitted linear model | the censoring model misweights response-driven dropout |
| `no_dropout_training` | training cohort generated without dropout | dropout handling in general (a ceiling for P3) |

The final-stage clamp question (P4) is analysed within `baseline`, by binning
pairs on the probability that either arm's outcome is clamped at 0 or 1.

Settings: 20 fits per variant, training cohort 400, 40 assessment patients per
fit, 400 reference draws, base seed 202810081 (a fresh block no earlier report
inspected).

## Predictions

Copied from the module docstring, where they were written first.

- **P1, bootstrap.** Stage-1 intervals widen by a median factor of 1.1 to 1.5;
  stage-1 all-pairs coverage against complete follow-up rises from about 46%
  but not above 80%, because part of the miss is bias. Final-stage all-pairs
  coverage moves by under 5 points (the bootstrap replaces Q-Pooled's interval
  there too, averaged with dWOLS's sandwich). Refuted if the width ratio is
  below 1.05 or stage-1 coverage reaches 90%.
- **P2, pooling ridge.** Less pooling moves stage-1 standardised bias toward
  zero and raises coverage; more pooling does the opposite. Under 15 points
  between ridge 0.1 and 1.0. Refuted if coverage is not monotone in the ridge.
- **P3, censoring.** True censoring probabilities raise stage-1 coverage by at
  least 10 points; no-dropout training raises it at least as much. Refuted if
  no-dropout training stays within 5 points of baseline.
- **P4, clamp.** Final-stage single-pair coverage is at least 99% where both
  arms' clamp probability is under 1%, and below 95% where either exceeds 10%.
  Refuted if the high-clamp bin is not lower.
- **P0.** No single variant brings stage-1 all-pairs coverage to 95%.

## Results

Pending: added in the commit after the run.
