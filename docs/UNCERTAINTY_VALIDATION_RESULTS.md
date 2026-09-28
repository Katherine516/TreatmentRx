# Uncertainty study: measured results and next decision

## Conclusion

The uncertainty-validation milestone is implemented and the diagnostic study
completed. **The present inference model is not validated for release.** Honest
patient splitting and simultaneous intervals do not protect against omitted
treatment-effect modifiers. The next development priority is a prespecified
inference-model specification study, not enabling recommendations or simply
increasing the bootstrap count.

Results: [HTML report](../artifacts/uncertainty_validation_complete.html),
[full JSON](../artifacts/uncertainty_validation_complete.json),
[recorded protocol](../artifacts/uncertainty_validation_complete.protocol.json).
See [design and assumptions](UNCERTAINTY_VALIDATION.md) for the target and methods.

## What ran

- Seven scenarios, 20 independent datasets within each scenario, 600 fictional
  patients per dataset, and 99 whole-patient bootstrap draws where the initial
  inference fit was available.
- Patient-disjoint development/inference/final-test splits: 300/180/120.
- Six prespecified patient-stage probes and 14 feasible pairwise dose contrasts.
- All contrasts use the same independently selected, frozen continuation policy.
- Two experimental simultaneous interval procedures: bootstrap maximum-statistic
  (`Max`) and bootstrap-SE Bonferroni-normal (`Bonferroni`).
- Protocol hash: `81b6ee462c6fef925e499ba5098fd1d7a4994561c1b956e250a30e68e866f932`.

Scenarios have paired seed schedules. They are not pooled into a fictitious
140-observation independent binomial analysis. No model, margin, probe or
threshold was changed to improve these results.

## Measured performance

Coverage is the fraction of datasets covering **every contrast in the family**.
False recommendation is the fraction with **any** issued research recommendation
whose true minimum benefit fails the strict 0.02 margin. Abstention is the
descriptive fraction of the 120 correlated probe decisions per scenario.
Each pair below is **Max / Bonferroni**.

| Scenario | Family coverage | Datasets with false recommendation | Abstention | Interval availability |
|---|---:|---:|---:|---:|
| Baseline | 19/20 / 18/20 | 0/20 / 0/20 | 80.0% / 79.2% | 20/20 for both |
| Near ties | 19/20 / 17/20 | 0/20 / 0/20 | 100% / 100% | 20/20 for both |
| Rare high dose | 0/20 / 0/20 | 0/20 / 0/20 | 100% / 100% | 0/20 for both |
| Nonlinear | 16/20 / 17/20 | 0/20 / 0/20 | 75.8% / 76.7% | 20/20 for both |
| Delayed harm | 19/20 / 18/20 | 0/20 / 0/20 | 64.2% / 65.8% | 20/20 for both |
| Population shift | 19/20 / 19/20 | 0/20 / 0/20 | 76.7% / 75.8% | 20/20 for both |
| Omitted modifier | 0/20 / 0/20 | 1/20 / 4/20 | 90.8% / 88.3% | 20/20 for both |

Important interpretation:

1. **Baseline is encouraging, not certified.** For 19/20 coverage, the Wilson
   95% Monte Carlo interval is 76.4%–99.1%. Zero false-recommendation datasets
   out of 20 still has an upper Monte Carlo bound of 16.1%.
2. **Missing a modifier is a substantive failure.** Both methods produced bands
   in every dataset, yet neither covered the entire family in any dataset.
   Family false-recommendation rates were 5% (MC interval 0.9%–23.6%) and 20%
   (8.1%–41.6%). There were 11 and 14 research recommendations respectively;
   their descriptive conditional error fractions were 1/11 and 4/14. These
   correlated-probe fractions do not receive independent-binomial intervals.
3. **Sparse-dose failure is different from biased intervals.** Every rare-dose
   dataset failed the independent-patient-per-action/stage fit requirement.
   All cases were reviewed; the declared unavailable-as-failure coverage metric
   is zero. This does not measure coverage conditional on available intervals.
4. **Nonlinearity remains a warning.** Coverage was 80% and 85%, with MC intervals
   58.4%–91.9% and 64.0%–94.8%. Twenty repetitions do not justify selecting one
   method as superior.
5. **Transport evidence is limited.** The shift experiment refits inference
   models using shifted-population patients. It is not evidence that a model
   trained only at the original site transports without local data.
6. **No method passes the prespecified preliminary assessment.** The run is
   below its required 200 datasets/scenario and 499 resamples, in addition to
   the substantive stress-test failures. Clinical release remains false.

## Bugs fixed during execution

- Sequential importance weighting no longer divides by a tiny propensity for an
  observed action that does not match the target policy: its ratio is exactly
  zero. A matching action with effectively zero probability still fails.
- Candidate policies with failed held-out evaluations cannot win selection on
  partial data. Their errors remain visible in the ranking.
- Replication-level numerical/support failures are retained in denominators and
  produce review decisions, rather than terminating the entire experiment or
  being silently excluded.

The interrupted serial run and the failed initial parallel run remain recorded
as incomplete artifacts. They are not additional successful replications.

Verification: all **803 unit/regression tests passed**. Report checks confirmed
all seven scenarios and 140 datasets, disjoint 300/180/120 patient partitions,
matching recorded source hashes, 14 result rows in the HTML table, and disabled
clinical release. Software tests verify implementation behavior, not statistical
coverage or clinical safety.

## Next implementation sequence

1. **Freeze a new specification protocol.** Keep this run as development
   evidence. Define a v2 comparison before generating fresh evaluation datasets;
   retain the same decision margin and finite probe family for comparability,
   and add any new probes in a separately declared family.
2. **Improve the inference model, not just the policy library.** Compare the
   present linear FQE against prespecified nonlinear bases (curvature and
   interactions) and models including available, pre-decision effect modifiers.
   Adding these variables only to treatment-selection models will not repair
   misspecified contrast intervals. Select/tune inference specifications on
   development data or an additional inner split, never using the final
   coverage evaluation. Simulator truth stays outside all fitting code.
3. **Separate observed and unobserved modifier problems.** Here the omitted
   modifier is recorded, so a better specification can use it. If an analogous
   modifier is absent from real data, adding a column filled with assumptions
   does not identify the individual effect; require measurement, a narrower
   estimand, or explicit sensitivity analysis and continued review.
4. **Quantify required dose support.** Run a prespecified sample-size × dosing-
   frequency grid. Report each action/stage count, local effective sample size,
   fit availability and abstention. Retain all clinically feasible comparators;
   do not solve poor overlap by deleting a difficult dose or clipping weights
   and declaring the problem solved. This becomes a data-acquisition target.
5. **Evaluate the selected v2 procedure with fresh seeds.** Start with a
   diagnostic run, then use at least 200 datasets/scenario and 499 resamples for
   the declared preliminary assessment. Report both procedures, including
   failures, interval width, regret, conditional errors and subgroup diagnostics.
   More repetitions improve measurement precision, not model correctness.
6. **Only then expand scope.** Add censoring, death, rescue/switching and
   intercurrent-event estimands to the dose study. Plan an independent
   dose-resolved cohort and external-site evaluation. Simulation success alone
   cannot open a clinical gate.

## Consequences for the agent layers

| Layer | What this milestone establishes | Next requirement |
|---|---|---|
| Simulation | Seven reproducible scenarios and exact fixed-policy truth | Fresh-seed specification and dose-support studies |
| Data | Patient-disjoint splits and inference leakage checks | Real dose-resolved longitudinal data; modifier completeness and timing |
| Estimation | Common continuation-policy target and refitted trajectory bootstrap | Better conditional outcome specification and bias assessment |
| Decision | Strict benefit rule against every feasible alternative; fail-closed support | Demonstrated simultaneous coverage and useful non-abstention |
| Safety | Clinical authorization remains disabled | Independently governed real-drug/dose constraints and clinical validation |
| Explanation | Reports distinguish research candidates, missing support and unavailable inference | Expose validated evidence and abstention reasons without overstating certainty |
| Feedback | Recorded protocol, source hashes, failures and Monte Carlo intervals | Independent reproducibility review and new locked validation protocol |

This study evaluates the new dose uncertainty module. It does not establish
clinical validity for the separate class-level RA serving pathway, safety
knowledge base, explanation retrieval, or disease transport beyond the stated
synthetic scenarios.
