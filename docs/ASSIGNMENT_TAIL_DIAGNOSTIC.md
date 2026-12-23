# Observational Assignment Tail Precision and Sample Size

This diagnostic evaluates the baseline assignment probabilities used to select
first-stage patient-benefit models. It does not change the agent, support floor,
model specification, bootstrap rule, or clinical gates. All results concern the
fictional six-action patient-benefit simulator, not real rheumatoid arthritis,
drug doses, breast cancer, or brain tumors.

The central problem is a small margin between the lowest true assignment
probability and the raw support floor, combined with limited information about
rare treatment choices. A better average probability score is not a certificate
of tail accuracy. Stronger shrinkage can make the support screen pass by
overestimating rare-treatment probabilities.

## What the gate measures

The relevant probability is `P(A0 = a | H0)`: treatment assignment at baseline.
It enters the inverse-assignment correction in the model-selection target in
`select_candidates`, not the missing-visit probability model. This diagnostic
does not evaluate longitudinal products of assignment probabilities or the
calibration of treatment-benefit confidence intervals.

The current selector fails if **any feasible action for any validation patient**
has a raw estimated probability below 0.025. The check includes actions that the
patient did not receive. No failed patient is silently removed. In the current
interval diagnostic, **any failed bootstrap replicate** makes the interval
unavailable. Thus three different quantities must remain separate:

1. Probability error at one patient and action.
2. The chance that an entire validation panel contains at least one failure.
3. The chance that every bootstrap replicate of the complete pipeline succeeds.

The 0.025 floor is the existing research support rule, not the mathematical
definition of positivity and not a clinical safety threshold. Strict positivity
requires nonzero assignment probability; a positive probability below 0.025
would violate this particular rule without being a structural zero.

The earlier 600-person descriptive assignment audit addressed neither the
second quantity over new fitted models nor the third quantity.

## The true baseline margin is narrow

In this simulator, assignment depends only on disease activity, anti-CCP, and
prior TNF exposure. All six actions are feasible at baseline. For a fixed pair
of binary features, each log probability is concave in disease activity; its
minimum on the allowed interval occurs at an endpoint. Enumerating disease
activity 3 and 8 and the four binary-feature combinations therefore establishes
the true minimum over baseline support, not merely a sampled minimum.

| Quantity | Value |
| --- | ---: |
| Minimum true probability | 0.0287911 |
| Raw support floor | 0.0250000 |
| Absolute margin | 0.0037911 |
| Downward relative error sufficient to cross the floor | 13.17% |
| True inverse probability at that boundary | 34.73 |
| Inverse probability at the floor | 40.00 |

The boundary is **continue-current at DAS28 8, anti-CCP positive, with prior TNF
exposure**. Laboratory values do not affect the true baseline assignment law.
This is not a structural zero-probability problem in the declared baseline
simulator. Nevertheless, finite-sample information is weak near the boundary.
Structural positivity and finite-sample problems should not be conflated;
diagnosis should be specific to the estimator and target. See
[Petersen and colleagues](https://pubmed.ncbi.nlm.nih.gov/21030422/).

Other actions also fail through estimation error. Replaying the previous
development datasets reproduces these examples:

| Earlier training seed | Model | Action | Estimated probability | True probability |
| --- | --- | --- | ---: | ---: |
| 841020 | Full, ridge 0.5 | Methotrexate optimization | 0.024579 | 0.040493 |
| 841020 | Full, ridge 0.5 | IL-6 inhibitor | 0.020353 | 0.046201 |
| 841020 | Lean, ridge 0.5 | Methotrexate optimization | 0.024748 | 0.039395 |
| 841030 | Full, ridge 0.5 | Continue current | 0.023042 | 0.032661 |

These are threshold crossings caused by estimation error relative to known
simulator truth. They are not permission to ignore the gate: that truth is not
available in a real observational cohort.

A numerical sensitivity check on seed 841020 tightened the coefficient
convergence tolerance from 1e-4 to 1e-7 in an isolated process, without changing
source files. Lean/full iterations increased from 50/51 to 107/108; maximum
probability changes on the 240-person panel were 0.000109/0.000107. Failure
counts remained 1/2, respectively. Those two cases are not primarily a solver
precision problem. This check does not certify every fitted model's optimizer.

## Fresh sample size experiment

The experiment freezes four training sizes (1,000, 2,000, 4,000, and 8,000),
20 independent training seeds, and three specifications before running new
fits. Training sizes are nested within each seed for paired comparisons.
An independent fixed 5,000-person audit panel is shared across all fits; its
first 240 patients reproduce the existing selector's panel size. These are
conditional-on-panel failure rates, not rates averaged over fresh audit panels.

The previously selected **lean, ridge 0.5** model remains selected. The full,
ridge 0.5 model is the baseline comparator; lean, ridge 4 is a sensitivity
analysis, not a newly selected model. Only observed states and treatment labels
enter fitting. Simulator probabilities are used after fitting to diagnose
error. No model or threshold is chosen using those probabilities or pass rates.

Tail cells are fixed patient-action pairs whose true probability is below
0.05. There are 1,056 such cells among 753 of the 5,000 audit patients. No audit
patient has a true feasible-action probability below 0.025. The full design
has seven active baseline columns and 35 nonreference-arm coefficients; the
lean design has four active columns and 20 coefficients. Their remaining
history columns are zero at baseline. The three excluded laboratory slopes
are unnecessary for this simulator, but cannot be presumed unnecessary
confounders in real data.

All 240 prespecified assignment fits completed and converged, in 24 to 66
iterations. Support failures below are not optimizer failures. RMSE and signed
bias are first calculated over the fixed tail cells within a fit, then averaged
over the 20 fits. A panel failure means at least one patient-action estimate
crossed below 0.025.

| Training N | Model and ridge | Mean tail RMSE | Mean signed tail bias | Failed fits on 240 patients | Failed fits on 5000 patients |
| --- | --- | ---: | ---: | ---: | ---: |
| 1,000 | Full 0.5 | 0.013335 | +0.004496 | 8/20 | 20/20 |
| 1,000 | Selected lean 0.5 | 0.011256 | +0.004415 | 3/20 | 3/20 |
| 1,000 | Sensitivity lean 4 | 0.021529 | +0.017580 | 0/20 | 1/20 |
| 2,000 | Full 0.5 | 0.008925 | +0.003241 | 5/20 | 10/20 |
| 2,000 | Selected lean 0.5 | 0.007430 | +0.003257 | 2/20 | 2/20 |
| 2,000 | Sensitivity lean 4 | 0.012925 | +0.010641 | 0/20 | 0/20 |
| 4,000 | Full 0.5 | 0.005636 | +0.001401 | 1/20 | 6/20 |
| 4,000 | Selected lean 0.5 | 0.004537 | +0.001415 | 0/20 | 1/20 |
| 4,000 | Sensitivity lean 4 | 0.007050 | +0.005347 | 0/20 | 0/20 |
| 8,000 | Full 0.5 | 0.004049 | +0.000244 | 2/20 | 5/20 |
| 8,000 | Selected lean 0.5 | 0.003216 | +0.000253 | 0/20 | 2/20 |
| 8,000 | Sensitivity lean 4 | 0.003945 | +0.002290 | 0/20 | 0/20 |

Increasing N substantially improves probability accuracy, but it does not
produce monotonically improving empirical failure counts in only 20 datasets.
At N = 8,000, the selected model's 2/20 large-panel failures have a two-sided
95% Wilson interval of approximately **2.8% to 30.1%**. That is insufficient
evidence for a low failure-risk claim. Increasing the audit panel finds more
problematic profiles; it does not make the already fitted probabilities worse.

The selected model's mean relative inverse-weight RMSE, defined using
`true_probability / estimated_probability - 1`, decreases from **21.73%** at
N = 1,000 to **7.32%** at N = 8,000. At N = 8,000 all its below-floor cells are
for continue-current. Earlier failures also involve methotrexate optimization
and JAK inhibitors; the full model additionally fails on other actions.

### The remaining error is mainly sampling variation

For each fixed tail patient-action cell, the experiment decomposes its
repeated-fit mean squared error into squared empirical bias and empirical
variance. The selected model's variance share is **81.4%, 76.3%, 85.0%, and
92.8%** at N = 1,000, 2,000, 4,000, and 8,000, respectively. Thus the remaining
error at the largest size is predominantly fit-to-fit variation in this pilot,
not a demonstrated need for a more flexible assignment model.

These are finite-replicate decompositions, not precise population bias
estimates: the empirical bias itself has Monte Carlo error. The decomposition
uses mean squared RMSE across fits, not the square of the mean RMSE in the
table. It was checked numerically for every condition.

At the worst boundary, whose true probability is 0.0287911, the selected model
has the following repeated-fit distribution:

| Training N | Mean estimate | Between-fit SD | Estimates below 0.025 |
| --- | ---: | ---: | ---: |
| 1,000 | 0.035776 | 0.010472 | 1/20 |
| 2,000 | 0.032599 | 0.005800 | 1/20 |
| 4,000 | 0.030157 | 0.002973 | 1/20 |
| 8,000 | 0.028886 | 0.002238 | 2/20 |

The single boundary and the 240/5,000-person panel are different evaluation
families, so their failure counts need not agree. Plugging these four SDs into
the same zero-bias, square-root-N approximation gives single-boundary sizing
estimates of about **20,644, 12,668, 6,655, and 7,543**. Their variability is a
warning against declaring a precise required N from a 20-seed pilot. The
separate deterministic information calculation below provides another
planning benchmark, not a way to select the most optimistic estimate.

### Stronger ridge can hide the precision problem

At N = 1,000, changing only ridge from 0.5 to 4 reduces large-panel failures
from 3/20 to 1/20, yet increases mean tail RMSE from 0.011256 to 0.021529 and
signed bias from +0.004415 to +0.017580. At the worst boundary, the mean
estimate rises from 0.035776 to **0.055399**, against a true value of 0.028791.
Only 24.6% of the ridge-4 tail MSE is its empirical variance component at that
size; the squared empirical bias component dominates.

At N = 8,000, ridge 4 still has higher tail RMSE and signed bias than ridge 0.5,
despite zero panel failures. Consequently it is not promoted to the selected
specification. Passing by pushing rare probabilities upward is not improved
data support or demonstrated calibration.

An average RMSE below 0.005 does not establish a pointwise 95% error bound of
0.005, uniform accuracy across patients, or correct treatment-benefit coverage.
The repeated-fit error summaries and the planning interval half-widths answer
different questions. Monte Carlo uncertainty is governed by 20 independent
training seeds per condition, not by the number of patient-action cells.

The reported training N is the assignment-refitting partition, not total
project enrollment. Policy development, assignment-specification development,
independent model selection, and external audit patients must retain their
separate roles. Stage-zero assignment is observed before the simulated
follow-up loss; adding later visits does not create additional independent
baseline patients for this calculation.

## Local treatment information is much smaller than total enrollment

Prespecify a neighborhood of the worst corner: DAS28 at least 7.5, anti-CCP
positive, and prior TNF exposure. Its prevalence is 2.1% under the synthetic
covariate distribution. The neighborhood-average probability of continuing
current treatment is 0.0346180.

| Total patients | Expected neighborhood patients | Expected patients continuing current treatment in that neighborhood |
| --- | ---: | ---: |
| 600 | 12.6 | 0.44 |
| 1,000 | 21 | 0.73 |
| 2,000 | 42 | 1.45 |
| 4,000 | 84 | 2.91 |
| 8,000 | 168 | 5.82 |

A representative audit of 600 patients has approximately a 64.6% chance of
including **zero** patients who both belong to this neighborhood and receive
continue-current. A zero count in that audit is unsurprising and does not
establish zero treatment probability. Conversely, a passing global score does
not establish local calibration. Regression can borrow information from other
patients, but that advantage depends on the correctness of its structure.

The fixed audit panel in this experiment actually contains 118 neighborhood
patients and only two continue-current observations. Its first 240 patients
contain five neighborhood patients and zero such observations. Even a
5,000-person independent panel therefore has very little direct local
treatment-frequency evidence.

## Training and audit sample sizes answer different questions

### Model dependent training precision

A deterministic planning supplement integrates the expected multinomial Fisher
information over the known synthetic baseline distribution and uses the delta
method. It assumes the lean logit form is correct, independent patients,
negligible bias, and an approximately normal probability estimator. It does
not account for finite-sample ridge bias, model misspecification, unknown
confounding, model selection, or the complete bootstrap pipeline.

At the worst boundary, the resulting variance is approximately `0.0605156 / N`.
The resulting planning benchmarks are:

| Planning goal | Approximate training N |
| --- | ---: |
| Pointwise 95% probability interval half-width 0.005 | 9,299 |
| At most 5% chance that this one point estimate crosses below 0.025 | 11,393 |
| Conservative 5% union-bound risk across all 48 baseline corner-action checks | 39,895 |

The second row uses `N = z(0.95)^2 * 0.0605156 / (0.0287911 - 0.025)^2`.
The third uses the one-sided Bonferroni quantile for 48 checks. It is a
conservative normal-approximation planning benchmark for the lean baseline
model, **not** a measured requirement or a guarantee of complete bootstrap
success. The expected-information calculation agrees within 0.0013% when the
disease-activity integration grid is doubled from 200 to 400 points.

The 0.005 precision margin and 5% error-risk targets are illustrative research
planning choices, not approved release thresholds or the clinical benefit
MCID. The next protocol must state which precision and availability goals it
actually intends to meet before treating a sample size as adequate.

### Independent local audit precision

Directly estimating the neighborhood's treatment frequency requires patients
in that neighborhood, not merely a large overall cohort. The following
planning approximations use `n_local = 1.96^2 * p * (1-p) / h^2`, with
`p = 0.0346180` and desired two-sided 95% half-width `h`.

| Target half-width | Neighborhood audit patients | Expected continue-current observations | Representative total enrollment equivalent |
| --- | ---: | ---: | ---: |
| 0.010 | 1,284 | 44 | 61,143 |
| 0.005 | 5,136 | 178 | 244,572 |
| 0.003 | 14,265 | 494 | 679,286 |

These are event-frequency precision approximations, not a powered equivalence
test, a simultaneous calibration guarantee, or a recommendation to recruit
hundreds of thousands of patients. Actual interval analysis should use a
suitable binomial method such as Wilson or exact bounds, particularly with
few events. See the [NIST confidence interval guidance](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).

Targeted independent sampling of the tail neighborhood is much more
efficient for a local audit than representative sampling. A neighborhood
average still does **not** certify the DAS28 8 corner: pointwise calibration
requires additional smoothness/model assumptions or finer prespecified
neighborhoods. Enriched sampling must also preserve the intended population
through appropriate design weights when reporting population-wide metrics.

## Bootstrap completion is a separate bottleneck

Suppose the conditional failure probability of one independent bootstrap draw
is `q`, given the original dataset and frozen specification. The probability
of all `B` draws passing is `(1-q)^B`. For a 95% chance of complete bootstrap
success, the required per-draw failure rates are:

| Bootstrap draws | Maximum q for 95% all-pass probability |
| --- | ---: |
| 9 | 0.5683% |
| 199 | 0.02577% |
| 499 | 0.01028% |

At a 1% conditional per-draw failure probability, all 499 draws pass only
about 0.664% of the time. The conditional calculation cannot substitute the
fresh-training failure rate measured in this experiment. It explains why
increasing bootstrap replication alone does not resolve the existing
availability problem. No failed draws should be discarded and renormalized.

Twenty independent datasets per cell are a pilot, not a low-risk certificate.
Even zero failures in 20 datasets leaves a 95% one-sided exact failure-rate
upper bound of 13.91%. To place that bound below 5% requires at least **59
independent zero-failure datasets**; below 1% requires **299**. These counts
apply to one frozen criterion and study condition. Simultaneous claims across
multiple conditions need their own multiplicity allowance. The zero-failure
calculation inverts `(1-q)^R = 0.05`, consistent with the
[NIST exact binomial method](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).

## Recommended next steps

1. **Keep the current gate and specification unchanged while separating
   diagnostics.** Report tail bias, RMSE, relative inverse-weight error,
   numerical convergence, local action counts, and panel-level failures
   separately. Do not call a shrinkage-induced rise in probabilities improved
   overlap. Do not remove scientific confounders based only on predictive score.
2. **Freeze a larger nuisance-only development study.** Use the completed
   results and idealized calculation to bracket new training sizes above the
   present range, initially 12,000, 16,000, and 32,000, with fresh seeds and a
   declared precision and failure-risk objective. These are proposed research
   grid points, not established sufficient sizes. Include new independent
   audit-panel draws if the claim is meant
   to generalize beyond this fixed panel. Jointly assess accuracy and support;
   never optimize support pass rate alone. Include prespecified mechanisms with
   true probabilities both just above and below the floor, plus assignment
   misspecification. The current simulator has no true below-floor baseline
   cases, so this experiment cannot estimate false acceptance of true
   below-floor support or justify extrapolation to real observational data.
3. **Plan independent local audits explicitly.** Oversample scientifically
   justified boundary neighborhoods and measure treatment-specific counts.
   Specify whether the goal is a neighborhood frequency, local calibration,
   or pointwise precision before choosing the sample size. Preserve the
   separate audit and model-development roles.
4. **Evaluate the entire bootstrap procedure after freezing choices.** Decide
   whether the all-replicates-success availability target is attainable under
   the intended population. Any proposed overlap restriction, alternative
   inference procedure, or gate redesign needs its own estimand and coverage
   study; it is not a threshold adjustment to make this experiment pass.
5. **Return to continuation models only after this nuisance bottleneck is
   characterized.** Retain augmented continuation as a candidate, then use
   paired stage-specific bias and coverage evaluation under frozen assignment
   choices. Passing assignment diagnostics alone does not validate the
   continuation model or enable clinical recommendations.

## Reproducibility and scope

The frozen protocol, script, per-fit progress, and numerical evidence are under
`artifacts/assignment_tail_diagnostic_20261003.*`. The deterministic information
supplement is `artifacts/assignment_tail_information_20261003.py` and its JSON
output. Artifacts are locally retained but ignored by Git; preserve or archive
them explicitly when transferring the project.

- [Completed numerical results](../artifacts/assignment_tail_diagnostic_20261003.json)
- [Frozen protocol and source manifest](../artifacts/assignment_tail_diagnostic_20261003.protocol.json)
- [Diagnostic script](../artifacts/assignment_tail_diagnostic_20261003.py)
- [Information sizing supplement](../artifacts/assignment_tail_information_20261003.json)
- [Read-only artifact validator](../artifacts/validate_assignment_tail_diagnostic_20261003.py)

The numerical result file has SHA256
`8489487b6a7e9c4e9c9160a9dd33da1a95e97755c588f62c76e0cfed023cae69`.
The protocol hash is
`02b388a49af502253442542132249304de1b68e19833ab688b0d60e550c28ab3`.

All 240 prescribed records, denominators, normalized probabilities, support
counts, and fixed-cell bias/variance identities passed the artifact validator.
Source hashes before and after the run are identical, and the script hash
matches its frozen protocol. Additional checks verified the endpoint minimum,
Wilson interval calculations, the multinomial probability gradients, and the
information integration grid. The professor email was not changed. No
existing source, tests, or documentation was replaced by this diagnostic;
this report and diagnostic artifacts are new files.

To verify the saved evidence from the project root:

```sh
PYTHONPATH=src python3 artifacts/validate_assignment_tail_diagnostic_20261003.py
```

The experiment script refuses to overwrite existing evidence. A further study
requires a new output stem, fresh seeds, and a frozen plan. This diagnosis did
not rerun the repository-wide regression suite because it changed no agent
source or tests.

The experiment does not rerun the complete outcome/continuation workflow and
does not estimate clinical efficacy, model-selection uncertainty, full-pipeline
coverage, or real-world sample size. All new seeds are consumed diagnostic
development evidence, not reusable confirmatory test data. No patient data
were accessed or acquired. Clinical release remains disabled.
