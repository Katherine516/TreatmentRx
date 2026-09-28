# Inference revision v2: results and recommended next steps

## Decision

**Keep the recorded modifier, but do not promote the richest model as a universal
replacement.** The modifier substantially reduced the omitted-variable failure.
The expanded basis also increased bootstrap-fit failures and abstention in
data-poor settings. Nominal simultaneous coverage has not been established.
Clinical authorization remains disabled.

[Full HTML report](../artifacts/uncertainty_revision_v2.html) ·
[Machine-readable results](../artifacts/uncertainty_revision_v2.json) ·
[Recorded protocol](../artifacts/uncertainty_revision_v2.protocol.json) ·
[Design and assumptions](UNCERTAINTY_REVISION_V2.md)

Protocol hash: `94212af9e2e2b6c9362eaabc846d064fc40436c9027535d99c50971bcdb827e9`.

## Completed work

- Added three fixed conditional-outcome inference bases: linear (7 terms),
  nonlinear (11), and nonlinear plus recorded modifier (13).
- Evaluated all three on 140 fresh paired datasets: seven scenarios × 20
  repetitions, with 600 patients each and 99 bootstrap resamples when fitting
  was available. Policy selection, inference and final evaluation remain
  patient-disjoint. Paired variants share identical frozen policies.
- Ran 180 additional support-grid cohorts: three sample sizes × three
  high-dose prescribing frequencies × 20 repetitions. These use a separate
  seed schedule and do not tune the inference study.
- All **819 unit/regression tests passed**. Report checks confirmed source
  hashes, paired policy fingerprints, patient-disjoint partitions, all grid
  cells, HTML table structure and disabled clinical release. Tests verify code
  behavior, not clinical or statistical validity.

These are 140 paired evaluation datasets and 180 paired-grid cohorts, **not**
420 independent inference datasets or 320 independent observations for a pooled
confidence interval. Comparisons use the fresh linear reference, not the old
run's different seeds.

## Inference results

Each cell gives the number of datasets out of 20 with **all 14 simultaneous
contrasts covered**, shown as maximum-statistic / Bonferroni-normal bands.
Unavailable bands count as failures in this prespecified operational metric.

| Scenario | Linear reference | Nonlinear | Nonlinear + modifier | Revised bands available |
|---|---:|---:|---:|---:|
| Baseline | 20 / 20 | 20 / 20 | 20 / 20 | 20/20 |
| Near ties | 19 / 18 | 20 / 20 | 20 / 20 | 20/20 |
| Rare high dose | 0 / 0 | 0 / 0 | 0 / 0 | 0/20 |
| Nonlinear effects | 20 / 19 | 20 / 19 | 19 / 19 | 19/20 |
| Delayed harm | 19 / 19 | 15 / 15 | 10 / 10 | 10/20 |
| Population shift | 20 / 20 | 18 / 18 | 14 / 14 | 14/20 |
| Omitted modifier | 0 / 0 | 3 / 0 | 16 / 14 | 19/20 |

### What improved

In the omitted-modifier scenario, the richest model achieved **80% / 70% family
coverage**, versus **0% / 0%** for the paired linear reference. The 95% Monte
Carlo intervals are 58.4%–91.9% and 48.1%–85.5%, respectively: this is material
improvement, not attainment of the 95% target.

Mean candidate regret in that scenario fell from **0.0359 to 0.0020 synthetic
utility units**. This measures the estimated leading action against the best
current feasible action under the same frozen continuation, including candidates
that are not authorized. It is not clinical benefit or the value of a deployed
human–agent policy.

The revised model issued 22 / 27 research recommendations over 120 probe
decisions and made no false recommendations in these 20 datasets. Its abstention
rate was 81.7% / 77.5%, versus 90.8% / 91.7% for the linear reference. The linear
reference had one dataset with a false recommendation for each band method.
Zero observed false-recommendation datasets still has a 95% Monte Carlo upper
bound of **16.1%**; it is not proof of a low true error rate.

### What did not improve

1. **Nonlinearity alone did not show a coverage gain in this fresh sample.**
   The linear and nonlinear bases covered 20/20 and 19/20 datasets with the two
   band methods. The richest basis lost one dataset through bootstrap support
   failure. It would be misleading to compare the previous run's 80% nonlinear
   coverage with this run's 95% and attribute the difference to the new model.
2. **Richer fits require more independent dose-level observations.** Under
   delayed harm, the richest model had available bands in only 10/20 datasets;
   under population shift, 14/20. Every available family covered in those two
   scenarios. Their operational coverage failures were unavailable bootstrap
   fits, not observed misses by the available bands. This conditional observation
   does not justify dropping the unavailable datasets from the primary metric.
3. **Earlier-stage approximation and small-sample inference remain unresolved.**
   In the omitted-modifier setting, even after excluding the single unavailable
   fit, some available families missed. Misses occurred at earlier-stage probes
   and at a terminal probe. Exact noiseless terminal recovery therefore does not
   prove finite-sample simultaneous inference is valid.
4. **Abstention increased in ordinary settings.** For maximum-statistic bands,
   baseline abstention rose from 85.8% to 95.0%, delayed-harm abstention from
   72.5% to 95.8%, and population-shift abstention from 77.5% to 96.7%.

The richer model issued no false research recommendations in any scenario in
this diagnostic run, but often abstained. Availability, coverage and decision
usefulness must be assessed separately. Neither method passes the preliminary
assessment, and the current repetition/resample counts are below its required
200/499 even before considering these failures.

## Dose-specific data requirements

The grid below concerns the **baseline assignment/transition setting**. It is
not a universal sample-size calculation, and does not quantify the extra cohort
size required under delayed toxicity or population shift.

Point-fit availability is not bootstrap-band availability. The count target is
65 independent patients per action/stage in the inference partition: an explicit
5 × 13-coefficient planning heuristic, not a clinical power calculation.

| High-dose assignment multiplier | Total cohort | Point fits available | All six action/stage counts ≥65 |
|---|---:|---:|---:|
| 0.02, very rare | 600 | 0/20 | 0/20 |
| 0.02, very rare | 2,000 | 0/20 | 0/20 |
| 0.02, very rare | 6,000 | 11/20 | 0/20 |
| 0.1, moderately rare | 600 | 0/20 | 0/20 |
| 0.1, moderately rare | 2,000 | 20/20 | 0/20 |
| 0.1, moderately rare | 6,000 | 20/20 | 16/20 |
| 1.0, ordinary | 600 | 20/20 | 0/20 |
| 1.0, ordinary | 2,000 | 20/20 | 20/20 |
| 1.0, ordinary | 6,000 | 20/20 | 20/20 |

Using frequencies estimated in the largest grid cells and the prespecified
binomial count proxy gives the following **total-cohort planning estimates**.
Only 30% of each total cohort is used for inference.

| Prescribing setting | Mean high-dose inference counts at N=6,000, stages 0 / 1 | Count-only total-cohort proxy |
|---|---:|---:|
| Ordinary | 546.2 / 436.2 | 1,144 (roughly 1,200) |
| Moderately rare | 91.3 / 74.7 | 6,867 (roughly 7,000) |
| Very rare | 18.9 / 14.8 | 34,894 (roughly 35,000) |

These are plug-in extrapolations, not tested sufficient sample sizes. They do
not propagate uncertainty in estimated prescribing frequencies or guarantee
precision, overlap, coverage or clinical power. Even 20/20 observed successes
has a Wilson lower bound of only 83.9%.

### Counts and overlap are different requirements

At N=6,000, in the very-rare setting, the high-activity profile had a mean of only
4.6 local high-dose observations and effective count 3.9. Its true simulation
propensity was 2.27%; no repetition passed high-dose support. Increasing N might
improve counts but cannot move that underlying probability above the unchanged
5% threshold.

In the moderately rare setting, the high-activity profile passed all-comparator
support in 20/20 datasets, but the low-activity profile passed in only 1/20. The
latter's true high-dose probability was 3.57%, despite adequate local counts in
many datasets. This illustrates that a noisy fitted propensity screen can
occasionally pass a truly below-threshold profile; it is not a calibrated
certificate of overlap.

In the ordinary setting at N=6,000, all three stage-0 profiles passed their
feasible-action support screens in 20/20 datasets. The low-renal profile excludes
the high dose under the declared safety rule; it is not made decisive by removing
a merely data-poor comparator.

## Recommended next moves, in order

1. **Make complexity conditional on evidence, while retaining essential
   modifiers.** Prespecify a v3 comparison that adds a lean linear-plus-modifier
   basis (8 terms) alongside the 13-term model. Keep mandatory adjustment and
   scientifically required modifiers; select optional curvature/interactions
   using development-only nested validation. Consider fixed regularization
   candidates, but evaluate their bias and full refitted uncertainty rather than
   treating shrinkage as a coverage guarantee. Do not select a serving winner
   from this v2 evaluation table.
2. **Run the coverage/availability sample-size study where v2 failed.** Cross
   N=600/2,000/6,000 with delayed harm, population shift and omitted modification
   using fresh seeds. Record action/stage counts, rank/conditioning diagnostics,
   bootstrap failures, interval width, actual coverage, false recommendations,
   and abstention. The present baseline count grid cannot replace this study.
3. **Validate the overlap screen itself.** Measure how often fitted propensity
   incorrectly clears a true below-threshold profile in simulation. Evaluate a
   prespecified uncertainty-aware overlap gate using training-only calibration;
   do not change the threshold after seeing the final results. Unsupported
   feasible comparators must continue to force review.
4. **Lock and assess a candidate procedure at larger Monte Carlo scale.** After
   a separately labeled development study, freeze the specification, support
   rule and target population, then evaluate at least 200 datasets/scenario and
   499 resamples. Increasing these counts alone will not repair model bias or
   sparse support. If the target population is narrowed, declare it before the
   next validation; do not delete difficult actions after inference.
5. **Translate requirements into a real-data acquisition contract.** Request
   decision-time medication/dose, exposure timing, all mandatory covariates,
   named available modifiers, and follow-up outcomes, with per-dose/stage and
   relevant subgroup representation. Seek appropriate observational coverage
   or an independently approved research design; do not alter patients' dosing
   merely to satisfy an algorithm's overlap screen. Then add censoring, death,
   rescue/switching and external-site validation before considering clinical use.

The next highest-value coding task is therefore **a lean modifier-preserving
inference specification with development-only complexity selection, followed by
the targeted sample-size/coverage study**. More algorithms or more bootstrap
draws alone are not the current priority.
