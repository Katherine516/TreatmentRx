# Continuation-targeted redesign: development results

The implementation and its statistical target are described in
[the design document](SEQUENTIAL_VALUE_REDESIGN.md). The paired diagnostic
completed all **18 independent datasets**: three scenarios × two sample sizes
× three replicates, with 19 requested patient bootstrap draws for each available
initial fit, separately for the reference and revised procedures.

[HTML report](../artifacts/sequential_value_development.html) ·
[Complete JSON](../artifacts/sequential_value_development.json) ·
[Recorded protocol](../artifacts/sequential_value_development.protocol.json)

Protocol hash:
`ecdbaa1ba437fcca0c9c22d4a0d57ee5f3866413091851f019018258af7101a9`.
The protocol and scientific source hashes were saved before data generation.
These are method-development data, not a new locked assessment.

All **842 unit/regression tests passed** (495.7 seconds), including 14 new
tests of the continuation correction, patient separation, sequential selection,
failure handling, bootstrap refitting and protocol recording. Artifact checks
confirmed all 18 paired datasets, shared policies and partitions, disjoint
patient groups, complete resample accounting, matching source hashes and all
12 HTML result rows. Dataset seed schedules were checked against the existing
uncertainty protocol manifests and did not overlap.

## What changed

The model-selection criterion now evaluates conditional **two-visit treatment
value**, using common held-out, corrected continuation targets. It no longer
selects the first-stage model by immediate-reward prediction. The flexible
candidate uses 30 history, modifier, curvature and spline terms. Patient
partitions separate policy learning, model selection, inference and final
evaluation; inner folds separate nuisance training from pseudo-outcome rows.

The reference and revision use the same frozen policy, inference patients and
final-test patients in each replicate. The reference retains immediate-reward
model selection on the full development half; the revision uses its independent
selection quarter. The common policy was learned on the policy quarter. This
compares complete procedures, including their data-allocation costs, rather
than attributing every difference to the regression basis alone.

## Results at N=2,400

Each count has denominator **three independent datasets**. RMSE is the mean
across datasets of the root mean squared error of the prespecified first-stage
dose contrasts, expressed in utility per remaining visit. All initial point
fits were available in these cells. It does not measure accuracy over every
possible patient history.

| Scenario | First-stage contrast RMSE, reference → revision | Revised selection supported | Bands available, reference → revision | Family coverage, reference → revision | Any false research recommendation, reference → revision |
|---|---:|---:|---:|---:|---:|
| Baseline | 0.00724 → 0.00903 | 3/3 | 3/3 → 3/3 | 3/3 → 3/3 | 0/3 → 0/3 |
| Delayed harm | 0.00869 → 0.01130 | 2/3 | 3/3 → 1/3 | 3/3 → 1/3 | 0/3 → 0/3 |
| Recorded modifier | 0.03883 → 0.03594 | 3/3 | 3/3 → 2/3 | 1/3 → 1/3 | 1/3 → 0/3 |

The table uses maximum-statistic bands; the full JSON also reports
Bonferroni-normal bands. Unavailable bands count as operational coverage
failures. Zero false recommendations is not evidence of calibration, especially
when a procedure withholds recommendations.

The revised selector chose the spline candidate in **one of three modifier
datasets**, while the old selector chose the lean basis in all three. In that
dataset its sequential validation loss improved from 0.00602 to 0.00538.
The lean candidate won the other supported comparisons. In one additional
delayed-harm dataset both selection candidates failed their support checks;
the returned lean identifier is a fail-closed fallback, not a successful choice.

There is a small descriptive improvement in modifier contrast error, but no
consistent accuracy gain: baseline and delayed-harm errors increased. Terminal
contrast error also increased, consistent with a larger nuisance basis and
additional sampling variability; this is a diagnostic interpretation, not an
isolated causal attribution of the difference.

In delayed harm, two datasets lost bands because estimated continuation
propensities in bootstrap nuisance fits fell below 0.05. The third had bands
but failed development selection support, so the revised procedure issued no
research recommendations in that cell. One modifier dataset also lost its
bands to a resample failure. These failures were retained rather than discarded
or repaired by clipping probabilities.

## Results at N=600

None of the **nine revised datasets** had supported model selection, and none
had available simultaneous bands. Inner folds often contained fewer than the
14 distinct patients required for a dose-specific 13-term terminal regression.
Some also failed estimated continuation or first-action overlap checks.

The revised initial point fits were available in 3/3 baseline, 2/3 delayed-harm
and 1/3 modifier datasets. The HTML/JSON point errors use available point fits
and explicitly report their counts; these incomplete-cell averages should not
be read as fair all-dataset accuracy comparisons. The reference had point fits
and bands in all nine datasets. The revised procedure remained review-only
throughout these N=600 cells.

## Implications and next work

The redesign fixes the **target mismatch** and makes continuation correction,
model selection, patient separation and failures auditable. This development
experiment does **not** establish that it is a better or calibrated estimator.
Three datasets per cell and 19 resamples are far too few for that conclusion.
The N=600 procedure is currently impractical under its independent splitting
and nuisance-fit requirements. Clinical authorization stays disabled.

The next development priority is **variance and data efficiency**:

1. Compare a smaller modifier-interaction candidate between the 8- and 30-term
   models, and a prespecified shrinkage/pooling strategy for terminal nuisance
   regressions. Preserve dose-specific effects and all mandatory histories.
2. Measure conditional residuals and contrast error near the declared probe
   profiles. A population-averaged validation loss can still select a model
   with local first-stage bias; better global prediction alone is insufficient.
3. Audit which estimated-overlap failures reflect sparse data, assignment-model
   misspecification or the conservative all-rows rule. Do not lower the floor
   merely to improve availability or drop failed patients from the target.
4. Freeze any revision after development and use fresh independent seeds for a
   larger assessment. The previous v3 locked data and this diagnostic must not
   be reused as independent confirmation. Real cohort validation remains future
   work because only synthetic trajectories are available.
