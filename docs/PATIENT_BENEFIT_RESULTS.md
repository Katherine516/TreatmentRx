# Synthetic Patient Benefit Development Results

The new patient-benefit profile is implemented and its development screen has
completed. Target identity, clinical events, observation loss, frozen
continuation, and observed-data model selection are now separated in this
opt-in workflow. **Reliable treatment-effect inference has not been established.**
Observation-model and assignment-model stability, first-stage error, and
simultaneous interval behavior remain the next priorities.

This is a new fictional world, not an improved clinical efficacy estimate or a
direct replication of the legacy RA benchmark. The existing RA service and
dose/oncology clinical gates were not changed. No real cohort was obtained.
All reports retain `clinical_release: false` and `recommended_action: null`.

## Evaluation design and evidence

The [protocol](PATIENT_BENEFIT_PROTOCOL.md) was fixed before generating the
screen's data. It used one independently learned, frozen, feasible myopic
continuation policy, developed on 1,000 separate patients. Four independent
training/selection datasets each contained 1,000 training and 240 selection
patients: two datasets per assignment mechanism. Each dataset was evaluated
under both observation-loss mechanisms, giving **eight planned fits, not
eight independent datasets**.

There were 19 bootstrap draws per successful point fit and 4,096 stochastic
reference rollouts per action/profile/stage. Three fixed profiles at three
stages generated 135 unordered action-contrast assessments per completed fit.
Those repeated contrasts are not independent sample-size units.

| Evidence | Local artifact |
| --- | --- |
| Run specification and all source hashes | [Frozen protocol](../artifacts/patient_benefit_development_20261003.protocol.json) |
| Full results, policy, references, fit failures, and bootstrap failures | [Development report](../artifacts/patient_benefit_development_20261003.json) |
| Incremental per-fit evidence | [Progress records](../artifacts/patient_benefit_development_20261003.progress.jsonl) |
| Separately labeled post hoc assignment diagnosis | [Exploratory assignment checks](../artifacts/patient_benefit_assignment_exploratory_20261003.json) |

All recorded package source hashes matched the code after the study finished.
The report SHA256 is
`726c004ceb68d7e75315f38cb69523e226d7704593c6b7e05131b8686d7b84b6`.
The protocol file SHA256 is
`de09d694488974a86e6ed94dce2bd3f3c16dd2ba32dddaf0432b68d49093b320`.
Its internal protocol identity is
`c11db8944a898959fece9d7d1db5dd4119b61c18dec6cbfebaa317dee08fede9`.
The internal identity hashes the protocol content before adding its identity
field; it is not intended to equal the file checksum.

## Successful execution and retained failures

| Assignment | Loss parameter | Point fits completed | Bootstrap draws completed among attempted draws | Fits with a complete bootstrap | Available contrast intervals |
| --- | --- | --- | --- | --- | --- |
| Randomized | 0 | 2 of 2 | 38 of 38 | 2 of 2 | 270 |
| Randomized | 0.25 | 2 of 2 | 38 of 38 | 2 of 2 | 270 |
| Observational | 0 | 1 of 2 | 4 of 19 | 0 of 2 | 0 |
| Observational | 0.25 | 1 of 2 | 4 of 19 | 0 of 2 | 0 |

Six of eight point fits completed. Of 114 attempted bootstrap fits, 84 completed
and 30 failed. Bootstrap was not attempted after the two failed point fits.
Only the four randomized fits qualified for an interval diagnostic; the two
successful observational point fits did not. The study did not use the four
successful draws out of 19 to manufacture an observational interval.

Both failed observational point fits used the same paired dataset: five of
240 selection patients had a feasible action with estimated raw assignment
probability below 0.025. The 30 bootstrap failures also involved the assignment
support screen. They were not removed from the requested-draw denominators,
and no threshold was loosened after inspection.

## Target and observation separation

Changing only the observation-loss parameter left every primary action-value
reference **exactly unchanged**, using the same clinical random-number streams
and frozen continuation policy. Supplementary utility accrued while observed
remains separately labeled; it is not the primary patient-benefit endpoint.

The simulated paired contrast Monte Carlo standard errors ranged from
0.000036 to 0.002699. These describe numerical reference error, not fitted-model
uncertainty. Reference rollouts are stochastic and do not claim an exact
optimal-policy value.

In the successful fits with loss, the estimated minimum observation
probabilities ranged from 0.550 to 0.564, and none invoked the 0.05 observation
floor. Current death and toxicity outcomes remained in the observed outcome
regressions. Death is absorbing; loss hides later outcomes without setting
their clinical value to zero.

## First stage remains the main estimation problem

The following errors compare selected-model contrasts with the stochastic
patient-benefit reference mean, in **total remaining utility units**.

| Assignment | Loss parameter | Completed fits | First-stage RMSE | Middle-stage RMSE | Terminal-stage RMSE |
| --- | --- | --- | --- | --- | --- |
| Randomized | 0 | 2 | 0.0985 | 0.0511 | 0.0375 |
| Randomized | 0.25 | 2 | 0.2298 | 0.0745 | 0.0334 |
| Observational | 0 | 1 | 0.0816 | 0.0652 | 0.0208 |
| Observational | 0.25 | 1 | 0.2138 | 0.1484 | 0.0361 |

Observational errors are conditional on the one successful dataset in each
paired scenario and are not representative performance estimates. With only
one or two fitted datasets per cell, bias and sampling-spread decompositions
are especially unstable. These values cannot be compared directly with legacy
per-stage-scaled or retention-weighted numbers.

In randomized data, the nonlinear candidate had smaller first-stage reference
RMSE than the linear candidate in both loss scenarios: 0.0843 versus 0.1138
without loss, and 0.2087 versus 0.2298 with loss. Selection nevertheless chose
linear once and nonlinear once without loss, and linear twice with loss.
That is not permission to pick the nonlinear model using the reference. It
motivates an independent study of contrast-risk estimation and selection
stability. Candidate rankings differed at other stages and in observational
data; a blanket nonlinear replacement is not supported by this screen.

## Interval diagnostics are not a validation pass

| Randomized scenario | Individual intervals containing the reference mean | Profile and stage families containing every reference mean |
| --- | --- | --- |
| No loss | 255 of 270, or 94.4% | 10 of 18, or 55.6% |
| Loss parameter 0.25 | 268 of 270, or 99.3% | 17 of 18, or 94.4% |

A family comprises all 15 unordered comparisons at one profile and stage.
Families share fitted datasets and are dependent. These percentages are
descriptive containment results, not estimates of clinical coverage with
meaningful precision from two independent datasets.

For no loss, the separate numerical reference band was contained for 252
contrasts, disjoint for 13, and boundary-ambiguous for five. With loss, the
corresponding counts were 268, two, and zero. These numerical bands also rely
on a finite-simulation approximation; they do not convert the reference into
exact truth.

The apparently higher containment with loss is not evidence that missing
follow-up improves inference. First-stage RMSE increased, while average
first-stage interval half-width increased from 0.1695 to 0.5399. The study
therefore reports accuracy, width, failure rates, and containment separately.
There are **no observational interval-containment results** because the
bootstrap completeness requirement was not met.

## Exploratory diagnosis of assignment support failures

After inspecting the failures, a separate feedback check compared estimated
assignment probabilities with the simulator's known probabilities. This was
**not prespecified**, does not apply to real patients, and did not change
fitting, model selection, thresholds, or the completed run.

| Observational dataset | Check | Minimum estimated probability | Minimum true probability | Patients failing estimated floor | Patients failing true floor |
| --- | --- | --- | --- | --- | --- |
| First | Original fit | 0.0264 | 0.0323 | 0 of 240 | 0 of 240 |
| First | Bootstrap draw zero | 0.0178 | 0.0323 | 20 of 240 | 0 of 240 |
| Second | Original fit | 0.0137 | 0.0319 | 5 of 240 | 0 of 240 |
| Second | Bootstrap draw zero | 0.0094 | 0.0342 | 19 of 240 | 0 of 240 |

These checks show that finite-sample assignment estimation can create the
screen's support failures even when the checked synthetic states have true
probabilities above the threshold. They do not prove population-wide overlap,
validate the estimated probabilities, or justify ignoring the screen. Real
cohorts do not provide oracle probabilities; independent calibration and
sensitivity analysis remain necessary.

## Verification and preservation

The 43 new targeted tests passed, covering target mismatch rejection, horizon
identity, event histories, latent-data rejection, observation invariance,
partition separation, failure accounting, and protocol overwrite protection.
The 21 documentation tests also passed. The complete regression suite then
passed **all 1,004 tests in 666.150 seconds**, including the new tests and the
existing serving, dose, safety, and oncology checks. Evidence is recorded in
[the regression log](../artifacts/patient_benefit_regression_20261003.log).

The preimplementation snapshot remains available as documented in the protocol.
Comparing its project file contents with the current tree found no removed
files. Apart from new files, this implementation changes only README.md,
CLAUDE.md, and the oncology reviewer decision sheet. Existing source edits by
the user or Claude are preserved. The professor email remains byte-for-byte
unchanged, with SHA256
`ce886acf308ccec4bb40140aeaa81af0990c036c38ea8fc10381010b5b3f0deb`.

## Next priorities

1. **Stabilize and independently audit assignment estimation.** Compare a
   prespecified small set of feature specifications and regularization levels
   using development-only assignment log loss and calibration. Freeze the
   choice before a new assessment, carry it through bootstrap nuisance refits,
   and keep raw support checks and failed attempts. Do not substitute oracle
   probabilities or lower the threshold to obtain a favorable result.
2. **Reduce first-stage continuation error and evaluate selection stability.**
   Diagnose outcome-model specification, observation weighting, treatment
   discontinuation boundaries, and noisy sequential pseudo-targets separately.
   Consider a cross-fitted augmented continuation estimator in a new protocol;
   do not describe it as doubly robust without the needed assumptions and
   derivation. Keep the current estimator as a frozen comparator.
3. **Run a prospectively sized independent evaluation after development choices
   are fixed.** Increase outer datasets, bootstrap draws, and history coverage;
   prespecify acceptable fit-failure rates, interval width, family coverage,
   bias, and Monte Carlo precision. This screen's seeds are now consumed
   development data, not a reusable confirmatory set.
4. **Obtain scientific and clinical approvals before clinical or oncology
   expansion.** Review endpoint weights, death handling, calendar horizon,
   comparator policy, actions and doses, and error tolerance. Then establish
   longitudinal cohort feasibility. This implementation does not authorize
   breast-cancer or brain-tumor recommendations.
