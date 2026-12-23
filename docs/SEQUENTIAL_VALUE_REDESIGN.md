# Continuation-targeted first-stage inference

This revision addresses a specific v3 defect: immediate-reward model selection
did not assess approximation of the first-stage value under the future policy.
It is an opt-in change to the dose research workflow. The clinical serving
gate remains disabled. Previous v3 results describe the previous estimator.
The [completed development results](SEQUENTIAL_VALUE_RESULTS.md) show that the
target mismatch is corrected, but consistent accuracy improvement and adequate
small-sample availability have not been established.

## Target and estimator

Using zero-based stage indices, the target is

`Q0^pi(h,a) = E[R0 + R1 under future policy pi | H0=h, A0=a]`.

The policy is learned on 25% of the cohort, then frozen. A separate 25% selects
the first-stage regression specification; 30% estimates contrasts and their
experimental bands; the remaining 20% evaluates the frozen policy. Inference
excludes every patient used for either development step. The policy is not
refitted after model selection, so selection and inference concern the same pi.

Terminal reward regressions use the existing 13-term nonlinear/modifier basis,
separately by dose. Assignment models include the six mandatory histories and
the measured modifier. All nuisance fits use observed data; simulator rewards,
transitions and stored true propensity fields are inaccessible to estimation.

For each patient, use terminal nuisance models fitted on other patients to form

`Z0 = R0 + m1(H1, pi(H1)) + I[A1=pi(H1)] / e1(pi(H1)|H1) * (R1-m1(H1,A1))`.

The terminal policy value supplies continuation; the weighted observed residual
corrects it. Conditional identification requires consistency, sequential
exchangeability, positivity and either a correct terminal reward or assignment
model. This correction does **not** make a misspecified first-stage conditional
regression correct, and does not establish confidence-band coverage.

The construction follows the sequential doubly robust evaluation principle in
[Jiang and Li (2016)](https://proceedings.mlr.press/v48/jiang16.html). Our use of
its one-step continuation correction as a regression target and model-selection
loss is an implementation choice; that reference does not validate this
implementation's conditional bootstrap bands.

## Candidate models and selection

Both candidates regress Z0 separately by first-stage dose:

| Candidate | First-stage terms | Terminal terms |
|---|---:|---:|
| `sequential_linear` | 8: intercept, mandatory history, measured modifier | 13 |
| `sequential_spline` | 30: the 8 core terms, history–modifier interactions, activity/renal curvature and interactions, piecewise-linear terms | 13 |

Spline knots are the first-stage training sample's one-third and two-thirds
quantiles of activity, renal function and toxicity. Each hinge also interacts
with the modifier. There are additional activity×renal and sex×renal terms.
Normalization and knots use only first-stage training measurements. Optional
terms receive a fixed ridge penalty of 0.1; core terms use 1e-8. No penalty or
knot is tuned on inference or final-test data. Later measurements enter training
targets, but cannot enter a patient's first-stage prediction.

On the independent selection partition, three outer patient folds compare
first-stage predictions with common held-out Z0 targets. Each candidate's
training targets themselves use three inner nuisance folds. All candidates
see the same targets and propensity weights. The score is

`mean{ (1 / [number_of_feasible_actions * e0(A0|H0)]) * ((Z0-Q0(H0,A0))/2)^2 }`.

This targets squared error for conditional sequential value, averaging uniformly
over feasible first-stage actions in the development population. Division by
two expresses utility per visit. It is not an immediate-reward prediction score,
nor a direct guarantee of accurate contrasts at every rare clinical profile.
Correct action balancing also requires an adequate first-stage propensity fit.

The flexible model wins when its paired loss improvement exceeds one estimated
standard error. This is a complexity heuristic, not a hypothesis test or a
confidence interval: folds share training observations. Candidate failures and
losses are reported. A failed candidate cannot win; if both fail, the reference
identifier is returned with `selection_support_passed=False` and decisions
remain review-only. No held-out patients or failed folds are dropped from scores.

## Support and uncertainty

Raw estimated continuation propensity must be at least 0.05 for every target
row. Selection additionally requires that every feasible first-stage comparator
clear 0.05 on held-out rows. These are conservative operational rules: one failed
row makes that fold unavailable. Probabilities are never clipped to make a fit
pass. Propensity nonconvergence is reported as failure.

Every dose regression requires more distinct patients than terms: at least 14
per dose for terminal nuisance training, 9 per dose for the lean first-stage fit,
and 31 for the expanded fit. These are only numerical support thresholds, not
statistical power or clinical sample-size requirements. Nested nuisance folds
and rare doses can require substantially larger cohorts. Reports retain counts,
raw minimum propensity, residual weights and effective sizes, and fold patient
IDs. Range/local support and the existing Wilson overlap screen still apply to
probe decisions.

The patient bootstrap reruns normalization, knots, all nuisance fits, grouped
cross-fitting and both value stages. Copies of the same patient remain in one
fold. The development policy and selected specification stay fixed. Any failed
resample makes bands unavailable under the existing conservative protocol.
Bootstrapping the procedure does not remove approximation bias, nor does this
revision claim calibrated intervals or solve unmeasured confounding, censoring,
history sufficiency, or generalization beyond the fictional dose cohort.

## Reproduction

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_sequential_continuation.py'
PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_revision
```

The development diagnostic prespecifies 3 independent datasets in each of six
cells: N=600/2400 × baseline/delayed-harm/recorded-modifier scenarios. Each
available fit requests 19 patient bootstrap draws. It compares the previous
immediate-reward-selected FQE and the revision on identical frozen policies
and inference patients. The old selector retains its full development half,
while the new selector uses an independent quarter; this is a comparison of
complete procedures, not an isolated basis ablation. The manifest and scientific
source hashes are written before data generation. Existing artifacts cannot be
overwritten. Seed schedules are new relative to v1–v3; these diagnostics are
development evidence and must not later be labeled a locked assessment.

For a separately planned evaluation the generic runner now accepts
`--inference-spec selected_sequential --overlap-rule wilson_local`.
Set a new seed, output path and sample/replicate/bootstrap sizes explicitly.
The old defaults remain available to reproduce historical methods.

The next assessment must examine conditional bias and coverage by dose and stage,
selection/fit availability, overlap failures and false recommendations. Global
selection loss can miss local bias. Resolve those development findings before
freezing a method for a new 200-dataset/499-bootstrap locked study.
