# Why the served RA intervals undercover: one cause at a time

Protocol committed 2026-10-08, before the first run. Results are added below it
in a later commit, so the order of the two is in the history.

## Question

On fresh fits, every arm-pair interval holds the integrated complete-follow-up
reference for about 46% of stage-1 patients and 86% of final-stage patients,
against a nominal 95% for the 15-pair family (`OPEN_CLINICAL_DECISIONS.md` §5).
The initial hypothesis was that reference integration would not explain the
remaining gap. That does not settle continuation-policy compatibility: the
integrated reference maximises over true future values, whereas the estimator
declares a fitted greedy continuation. The results below separate these caveats
from the numerical integration check. What explains the remaining gap?

## Method

`python -m treatmentrx.feedback.coverage_diagnosis` refits the whole six-layer
workflow in isolated subprocesses and changes exactly one thing per variant.
All variants share training and assessment seeds. Assessment patients and their
references are paired. Removing training dropout also changes training records
and subsequent random-number consumption, so it is not a perfectly matched
training-history intervention. Coverage is reported against all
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

Recovered on 2026-10-08 from Claude's completed scratch output; **the study was
not rerun**. The protocol was committed at `c2d8dbe`. The unchanged aggregate is
[coverage_diagnosis_20261008.json](results/coverage_diagnosis_20261008.json).
Its SHA-256 is
`85f87293d357fab0cf267d1cec68ebb0073b67aaf96b297a4e02da66149ca68b`.

All seven variants completed 20 fits and 800 assessments each, with no recorded
fit failures. These are **20 paired training-data seeds**, not 140 independent
datasets. Each variant has 177 stage-1 and 623 final-stage assessments. The
patient counts are not independent training replications.

### Coverage and recommendations

Each coverage entry is the percentage of patients whose entire 15-pair family
contains the stated reference. Stage columns pool patients within stage; they
are descriptive rates, not independent-binomial precision estimates.

| Variant | Stage 1: complete follow-up | Stage 1: retained benefit | Final stage: exact, both targets | Recommendations / 800 | Below-margin recommendations, legacy reference |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline, ridge 1 | 49.72% | 29.38% | 90.05% | 117 | 12 |
| Existing Q bootstrap | 50.28% | 33.90% | 95.18% | 94 | 6 |
| Generator censoring probabilities | 49.72% | 28.25% | 89.57% | 113 | 12 |
| No-dropout training | 45.20% | 16.95% | 90.05% | 155 | 13 |
| Pooling ridge 0.1 | 49.72% | 36.16% | 88.12% | 105 | 12 |
| Pooling ridge 10 | 39.55% | 16.95% | 83.95% | 147 | 14 |
| Pooling ridge 100 | 39.55% | 12.43% | 36.60% | 205 | 21 |

The final column uses the historical mean-path reference and the existing
minimum-benefit definition. It is not a verified integrated-reference error
rate. Baseline recommendation frequency is 14.625%; 12/117 recommendations
(10.26%) fail that legacy margin, or 12/800 (1.5%) of all assessments. Abstention
is 683/800 (85.375%); this does not establish the value of clinician fallback.

Overall complete-follow-up family coverage is 81.125% (fit-level Monte Carlo SE
2.63 percentage points) for baseline and 85.25% (SE 1.79 points) for bootstrap.
Those SEs describe each overall rate, not the paired treatment difference or the
stage-specific rates. Twenty fits are a diagnostic screen, not confirmation.

### Prespecified predictions versus observations

- **P1: mixed; not a stage-1 repair.** Median paired reported-SE ratios are
  1.1106 at stage 1 and 1.1301 at the final stage. These are **SE ratios**, not
  measured percentile-interval width ratios, so the literal width prediction
  remains untested. Stage-1 coverage rises by only 0.56 points. Final coverage
  rises by 5.13 points, exceeding the predicted under-5-point change. At stage 1,
  the actual bootstrap single-pair coverage is 91.79%, whereas normal intervals
  constructed from its SE would yield 94.20%; tail construction matters too.
- **P2: partial support.** Complete-follow-up stage-1 coverage is weakly
  monotone, but ridge 0.1 does not improve on ridge 1. The mean signed
  standardised error moves from 0.1714 to 0.1868, 0.2732 and 0.3440 across
  ridges 0.1, 1, 10 and 100. Signed errors can cancel across pairs; this is not
  a full assessment of bias. Large pooling penalties are clearly unhelpful here.
- **P3: refuted in this screen.** Generator probabilities give no stage-1
  improvement. No-dropout training is 4.52 points below baseline, meeting the
  prespecified within-5-point refutation criterion. This does not establish
  that censoring is harmless in other worlds.
- **P4: supported as an association.** Final-stage single-pair coverage is
  99.69% among 7,682 pairs with under-1% clamp probability, 99.29% among 706
  pairs in the middle bin, and 91.12% among 957 pairs with over-10% probability.
  High-clamp standardised error has mean -0.7896 and SD 1.4890. These are
  correlated pairs, not 9,345 independent observations or all-pair family rates.
- **P0: supported in this screen.** No variant reaches 95% stage-1 family
  coverage. Do not promote bootstrap or a new ridge to serving on these results.

### What remains unmeasured

1. **Matched continuation target.** The integrated reference uses unrestricted
   optimal continuation; the Q score declaration is fitted greedy continuation.
   Stage-1 discrepancies can include policy-learning error as well as interval
   error. A frozen-policy reference is needed before calling the entire gap
   conditional-policy undercoverage. Exact final-stage arithmetic does not
   resolve that mismatch. Stage-0 nested Monte Carlo also has inner-max bias;
   its reported outer SE does not cover that bias. Stage 1 uses 400 Monte Carlo
   draws; reference precision needs a separate error budget and must not be
   mistaken for estimator uncertainty when coverage is judged.
2. **Full-procedure uncertainty.** The existing bootstrap refits Q, not the
   entire selection/calibration/ensemble procedure. Failed bootstrap refits
   can be skipped by the implementation, and completed draw counts were not
   saved here. `bootstrap_replicates=1000` is a request, not proof of 1,000
   successful draws per fit. Those missing counts cannot be reconstructed from
   this summary and are a requirement for the next protocol.
3. **Failure denominators.** The diagnostic summary conditions on returned rows.
   All variants returned the requested 800 here; baseline raw rows independently
   reproduce its summary exactly and report zero patient failures. Future runs
   must retain all raw variant rows, failed-fit/patient records, and requested
   denominators, including empty or failed replications.
4. **Censoring intervention.** Generator probabilities still pass through the
   existing probability floor, stabilisation and weight ceiling. This is an
   oracle-probability sensitivity analysis, not ideal untruncated IPCW.
5. **Target choice and clinical relevance.** Both dropout targets remain visible.
   Neither is selected by these numbers. No clinical release, demographic
   confounding study, or oncology treatment-effect claim is justified.

### Ordered follow-up

1. Obtain the professor's dropout/estimand, paper-question and error-tolerance
   decisions using [the merged draft](PROFESSOR_DECISION_EMAIL_20261008.md).
2. Prespecify a paired decomposition: evaluate the same fitted continuation
   policy with independent integration, alongside optimal continuation; measure
   their difference, model error and integration error separately. Retain both
   dropout targets until resolved. Validate on the exact two-stage world first.
3. Test a bounded-outcome-aware terminal model against the exact terminal
   reference, then propagate the frozen policy backward. Record predictions
   before new seeds. Do not simply clip linear predictions or widen intervals
   until coverage appears satisfactory.
4. Only then design a full-procedure uncertainty study with retained raw rows,
   bootstrap completion counts, all failures in denominators, support strata,
   and independent calibration/confirmation. Continue to defer the demographic
   confounding study and oncology treatment fixtures.
