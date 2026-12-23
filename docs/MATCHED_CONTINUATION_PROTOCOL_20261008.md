# Matched continuation and bounded-outcome development protocol

Protocol v1, 2026-10-08. Written before inspecting the study seed block. This
document chooses a focused methods question: **can full patient resampling and
a model for terminal endpoint masses improve treatment-contrast inference
conditional on an independently learned, frozen continuation policy?**

The setting is the existing three-stage synthetic RA world. Complete follow-up
and benefit ending at dropout are separate targets reported with equal status.
Their clinical interpretation remains an open decision. The serving workflow
and its clinical gates do not change.

## Target and independence

- Policy training: 400 trajectories at `base_seed + 10*r`.
- Estimation: another 400 at `base_seed + 10*r + 1`.
- Assessment: 10 independent complete trajectories at `base_seed + 10*r + 2`;
  assess stages 1 and 2 separately, using the same states for every candidate.
- Development: 20 independent dataset triples, base seed **202910081**.
- Freeze the policy's coefficients, basis, stage horizon, action menu and
  deterministic tie rule. Record its fingerprint. Estimation/bootstrap data
  never change that policy. Neither reference truth nor assessment outcomes
  select a candidate or change a tuning parameter.

The contrast target is the difference in cumulative expected response under the
fixed future policy, divided by the number of remaining visits. Covariates are
the current six-feature state; future decisions use the generator's Markov
state. This is a conditional-policy study. It does not cover the variability of
learning the external policy or selecting an ensemble. Stochastic-optimal values
are diagnostic comparators, not interchangeable conditional-policy targets.

## Reference and decomposition

Final-stage expected clamped-normal outcomes are exact under the known world.
Earlier fixed-policy values use full Monte Carlo paths with the terminal reward
integrated analytically. Stage 0 also supports this path evaluator without an
inner noisy maximum. Optimal and fixed policies share exogenous draw streams.

For every pair, store:

`estimate - optimal = (estimate - fixed_policy_reference) + (fixed_policy_reference - optimal)`.

The first term measures conditional estimation discrepancy; the second is a
policy contrast gap. A contrast gap is signed and is not policy regret. Report
its paired Monte Carlo SE. Values on the fixed-policy path are tested against an
independently enumerable two-stage example before the study.

Use **1,600 reference draws** per state and a prespecified numerical budget of
**0.002** on the per-visit contrast scale. A reference is precision-qualified
when `3.5 * reference_MC_SE <= 0.002`. Report ordinary point-reference coverage,
coverage requiring containment of the reference uncertainty band, and the share
meeting the budget. Do not widen the fitted interval using reference error or
treat a Monte Carlo point estimate as exact truth. The reference band multiplier
is a diagnostic precision rule, not an exact simultaneous reference guarantee.

## Prespecified candidates

| Candidate | Continuation | Terminal regression | Earlier-stage design |
| --- | --- | --- | --- |
| Fixed Q-Pooled | Frozen external policy | Existing pooled linear blocks | Existing design; ridge 1 |
| Fixed linear backward regression | Same policy | Terminal-only weighted linear regression | Rich fixed design |
| Fixed bounded backward regression | Same policy | Two-sided censored-normal EM | Same rich design |

Q-Pooled is evaluated on complete follow-up, its declared observation target.
The other two candidates are fitted separately for both dropout targets. At the
final stage the targets coincide. The richer earlier design adds disease-activity
and CRP squares, covariate products and action-specific nonlinear terms; it is
fixed before data inspection and is shared between the two terminal comparisons.

The bounded model estimates latent regression coefficients and a noise SD from
observed endpoints/interior outcomes. It integrates the distribution to obtain
the observed response mean. It does not read true coefficients, generator noise
or counterfactual outcomes. EM non-convergence, inadequate interior observations
and fewer than five usable observations per action/stage are recorded failures.
Five is an engineering support floor, not a clinical data-requirement threshold.
The censored-normal distribution can be wrong even when the outcome is bounded.

## Uncertainty, failures and artifacts

Use **80 ordinary whole-patient bootstrap resamples** per estimation dataset,
paired across candidates. Refit censoring, terminal and all earlier regressions
each time. Hold the independently learned policy fixed. There is no adaptive
model selection or model weighting in this experiment. Use normal intervals
based on the bootstrap SD and the existing 15-pair Bonferroni critical value;
80 draws are a development precision choice, not proof of calibrated tails.

Every requested draw and worker remains in the accounting. Any failed bootstrap
draw makes that candidate's interval unavailable for that fit; successful draws
are still stored for diagnosis. A worker/candidate/patient failure contributes
no coverage success and no recommendation. Report requested, attempted,
completed, failed and unattempted counts, plus bias/RMSE conditional on completed
point fits. Never report zero-width uncertainty from zero or one successful draw.

`--output-dir` is required. It stores raw contrast draws, pair results, policy
identity, fit metadata, failures and a source/runtime/protocol manifest before
summary. Resume reads saved failures as well as successes. A changed protocol
or source requires a new directory. Development and confirmation outputs cannot
share a directory or seed block.

## Predictions recorded before running

1. Matching the fitted continuation will reduce some discrepancy against the
   optimal reference, but its mean absolute stage-1 policy contrast gap will be
   below 0.01; policy learning alone will not explain all legacy stage-1 misses.
2. The bounded terminal model will reduce high-clamp terminal contrast RMSE by
   at least 20% versus the matched terminal linear model. Refute this if the
   paired difference does not favor it; measure complete follow-up first and
   check that terminal results agree across dropout targets.
3. A better terminal model need not repair stage-1 coverage because the earlier
   continuation regression can still be misspecified. No serving promotion is
   based on terminal success alone.
4. Bootstrap support/non-convergence failures, if present, will reduce operational
   coverage or recommendation availability; they will not disappear from the
   denominator. This is also tested with injected failures.

Report coverage and its Monte Carlo SE using the independent dataset triple as
the unit. Report clamp-stratum RMSE, recommendation frequency, below-margin
recommendations against the matched reference, and abstention/unavailability.
No clinician fallback value is imputed.

## Frozen question and gated confirmation plan

Primary paper track: conditional action-contrast inference under an externally
learned continuation. Model selection and evaluation of the complete human-agent
system are later research questions. The software supports both dropout targets
so the clinical interpretation need not be guessed.

Reserve confirmation base seed **203010081**; it is not inspected during
development. The initial planning figure is **1,825 independent dataset
triples**, with at least 500 full patient bootstrap refits per candidate per
dataset. At coverage 0.95, a bounded per-dataset coverage fraction has variance
at most 0.95 * 0.05, giving an approximate ordinary 95% Monte Carlo half-width
of 0.01 at 1,825 datasets. This is a planning approximation, not a guarantee
for stage-specific/subgroup or simultaneous endpoints. Revise and freeze the
sample-size calculation using an independently specified precision/power goal
before executing confirmation; record compute requirements prospectively.

### Confirmation planning addendum

This planning detail does not change the committed v1 development predictions,
candidates, seed block or analysis. Confirmation has not started.

The proposed technical confirmation endpoint is the fit-level mean of the
stage-specific operational family-coverage fraction. Protect the four primary
bounded-model endpoints (two stages by two dropout targets) with simultaneous
one-sided confidence bounds. A **0.93 lower coverage tolerance** is a proposed
methodological margin below nominal 0.95; it is not a clinical safety threshold.
Before confirmation, lock the confidence-bound construction and size it for at
least 80% probability of clearing 0.93 when actual family coverage is 0.95.
Also require complete failure accounting, qualified reference precision,
prespecified support floors and a bootstrap Monte Carlo precision audit. Report
recommendation errors and abstention as secondary endpoints; their clinical
acceptance limits and the outcome MCID remain pending domain decisions.

**Confirmation is not launched if development still shows material bias or
unexplained undercoverage.** The initial question, candidates and reserved seeds
are frozen. The proposed technical margin is explicit, while final sample size,
confidence-bound construction and clinical acceptance criteria await the next
protocol revision. Oncology and demographic confounding experiments remain
downstream of that gate.

## Method references

Two-sided outcome censoring and latent-normal regression are described in the
[Stata Tobit documentation](https://www.stata.com/manuals/rtobit.pdf). This
implementation uses observed-data EM and predicts the mean after censoring.
Outcome censoring at 0/1 is distinct from loss to follow-up.

The [adaptive m-out-of-n Q-learning study](https://pmc.ncbi.nlm.nih.gov/articles/PMC3864701/)
addresses nonregular inference caused by estimating optimal future treatment.
Here an independently fixed policy removes that estimated maximum from the
bootstrap target; empirical calibration is still required for the regressions,
support restrictions and interval procedure used here.
