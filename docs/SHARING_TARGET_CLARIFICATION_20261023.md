# What is shared in TreatmentRx?

Date: 2026-10-23. Interpretation addendum, not a retrospective protocol change.
Completed artifacts, frozen protocols, simulator arithmetic and learner recipes
remain unchanged.

## Three different objects

1. **Immediate effect:** the action contrast in the next biomarker increment.
   In `simulation/terminal_sharing.py`, kappa=0 and omitted=0 make this quantity
   common across stages at a fixed (x, y, state, previous action).
2. **Continuation-value contrast:** Q_t(h,1)-Q_t(h,0) for terminal B24 under a
   specified subsequent policy. Action-dependent transitions and different
   remaining horizons can make this vary with stage even when the immediate
   effect is shared. Different learners can also use different continuations.
3. **Fitted sharing constraint:** the shared learner imposes common coefficients
   on its Q-contrast basis; partially pooled learners penalize stage departures.
   This does not mean the generator's true Q-contrast obeys that constraint.

An executable example at x=y=state=-1, previous=0, kappa=omitted=0 has immediate
contrasts [-0.45, -0.45, -0.45, -0.45], but optimal-continuation Q-contrasts
[-0.399054, -0.403100, -0.415000, -0.450000]. The new diagnostic test checks
this against the existing exact recursion, without modifying the simulator.

Thus, describe the completed phase diagram as a study of **immediate-effect
heterogeneity and fitted Q-contrast pooling**, not a clean experiment where
the shared-Q model is exactly correct at kappa=0. It remains evidence about
policy performance under the declared generator. A truly shared-Q benchmark
is a separate follow-up requiring an analytically verified construction.

## Penalty and sample size

The existing estimator solves normal equations using unnormalized X'X plus a
fixed penalty. At larger N the same numerical lambda imposes less relative
regularization. The observed N-dependent crossover therefore reflects both
sampling and this penalty convention. Do not change the frozen study; a future
sensitivity can compare the original grid with a sample-size-normalized grid.
The lambda=0.1 comparator is least pooled, not exactly unpenalized.

## Ensemble and inference boundaries

Stack-11 combines learner contrasts as features of a treatment-choice rule and
evaluates the resulting complete policy on a common B24 target. That is distinct
from claiming their weighted sum is one identified causal contrast with a valid
patient-level confidence interval. Compatible units alone do not identify a
common continuation policy. Neither the legacy RA intervals nor the naive
selected CV-score intervals establish Stack-11 interval coverage.

"Individualized" means decisions tailored using patient covariates; stage-specific
learning does not fit one model per patient. "New patients" in the sharing
study means a specified baseline-composition shift, not online updating or all
possible changes in treatment response. Loss tails in synthetic benefit units
measure statistical reliability, not clinical toxicity or treatment safety.

The 4,540-dataset sharing confirmation remains frozen and unlaunched. This
addendum changes neither its hypotheses nor its launch authorization.
