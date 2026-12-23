# Smaller interactions and stable terminal nuisance fits

This is the next development revision after
[the first sequential-value redesign](SEQUENTIAL_VALUE_REDESIGN.md). It targets
two observed problems: a large jump from 8 to 30 first-stage terms and unstable
13-term terminal regressions fitted separately within every dose and inner fold.
The [completed development results](SEQUENTIAL_STABILITY_RESULTS.md) show small
terminal-error reductions but no increase in usable inference, and a remaining
conditional-coverage failure with the intermediate model.

The version-1 procedure remains available as `selected_sequential`. The new
procedure is `selected_stable`; `selected_stable_pair` is its nuisance-only
ablation. All concern the existing complete, two-visit fictional-dose cohort.

## First-stage candidates

| Candidate | Terms | Representation |
|---|---:|---|
| `stable_linear` | 8 | Intercept, six mandatory histories, measured modifier |
| `stable_interaction` | 14 | The core eight plus each history × modifier |
| `stable_spline` | 30 | The previous spline, curvature and modifier basis |

The 14-term candidate can represent modifier-dependent changes in activity,
renal function, age, sex, prior response and toxicity without paying for every
spline term. Each dose retains a separate first-stage model. Preprocessing uses
first-stage training measurements only. Core coefficients have a numerical
ridge of 1e-8; optional terms retain the fixed 0.1 penalty from version 1.

All candidates use common cross-fitted sequential targets. Their score remains
action-balanced held-out squared error for two-visit utility per visit. Among
valid candidates, select the least complex whose paired excess loss is within
one estimated standard error of the minimum-loss candidate. For two candidates
this reproduces the previous rule. The one-SE threshold is a complexity
heuristic, not a confidence interval accounting for shared fold training data.
Failed candidates cannot win. If every candidate fails, the lean identifier is
reported as an unsupported fallback and cannot authorize a recommendation.

## Terminal partial pooling

For dose a, the terminal reward model is

`m1(H1,a) = x(H1)' beta + x(H1)' delta_a`, with `delta_reference = 0`.

The 13-term history/modifier basis is retained. Thus there are 39 coefficients:
13 for the reference dose and 13 deviations for each other dose. Every dose
can still have its own intercept, modifier effect, history slopes and curvature.
The fit minimizes observed terminal squared error plus these fixed penalties:

| Component | Penalty |
|---|---:|
| Common mandatory histories, intercept and modifier | 1e-8 |
| Common optional curvature/interactions | 1.0 |
| Dose deviations: intercept and modifier | 1e-8 |
| Dose deviations: other mandatory histories | 0.5 |
| Dose deviations: optional curvature/interactions | 2.0 |

This is reference-centered ridge pooling, not Bayesian posterior inference.
It borrows information by shrinking some dose slopes toward the reference;
dose labels and dose-specific predictions remain explicit throughout fitting.
Protecting dose intercepts and main modifier effects avoids directly shrinking
those two contrasts. Other contrasts can still be biased by shrinkage, and
indirect correlation among coefficients can affect all predictions.

Numerical eligibility requires at least nine **distinct** patients per terminal
dose, more than 39 distinct terminal patients overall, and within-dose modifier
variation. These are algorithmic support conventions, not a power calculation.
Ridge makes a fit possible with fewer per-dose observations than an independent
13-term regression; it does not establish reliable conditional inference there.
First-stage fits retain the requirement that each dose have more distinct
patients than first-stage terms. Bootstrap duplicates never increase those counts.

The nested selection split leaves approximately N/9 patients in an inner
terminal training fold: a quarter for selection, then two-thirds in each of
two training splits. At N=600 this is only about 67 patients across all doses,
before dose imbalance and safety exclusions. Partial pooling reduces one
numerical requirement but cannot supply absent dose observations or overlap.

Terminal assignment and first-stage selection assignment models retain all
mandatory histories and the modifier, with a prespecified ridge of 0.25 instead
of 0.001. This changes the fitted probabilities, not the overlap threshold.
Raw predicted probabilities must still clear 0.05; there is no probability
clipping, relaxation of the local Wilson screen, or removal of weak comparators.
The ablation evaluates outcome pooling and assignment regularization together;
it cannot attribute their joint effect to one component alone.

The policy and selected specification stay frozen outside inference. Every
patient bootstrap rebuilds preprocessing, cross-fitted nuisances, assignment
models and both value stages. A failed resample still makes bands unavailable.
Shrinkage and successful bootstrap execution do not guarantee calibrated bands.

## Paired development evaluation

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_sequential_stability.py'
PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_stability
```

The new protocol prespecifies N=600 and 2,400 in baseline, nonlinear,
delayed-harm and recorded-modifier scenarios: three independent datasets per
cell and 19 bootstrap draws per available initial fit. Its new seed schedules
are disjoint from the recorded preceding uncertainty/continuation protocols.
The protocol and scientific source hashes are recorded before simulation.

Each dataset compares three procedures using identical frozen policies and
patient partitions:

1. Previous sequential selection: 8/30 terms, independent terminal regressions.
2. Stabilized nuisance fits: 8/30 terms, pooling and assignment regularization.
3. Stabilized library: 8/14/30 terms, the same stabilized nuisance procedure.

The development half remains split equally into policy learning and model
selection; inference uses 30% and final policy evaluation 20%. No inference,
final-test or simulator-truth outcome selects a model or penalty.

The report distinguishes model-selection support, band availability, and usable
inference (both policy/model support and available bands). Paired point-error
comparisons use only datasets with available initial fits for **all three**
procedures and show that denominator. These complete-case errors cannot replace
the all-dataset coverage and failure metrics. Every failed dataset remains in
operational coverage; unavailable fits and zero recommendations are not evidence
of calibration. Three datasets and 19 bootstrap draws remain a small development
diagnostic, not a locked assessment or evidence supporting clinical release.
