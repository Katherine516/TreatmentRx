# Stage-score diagnosis and outer-training-size experiment

Protocol date: 2026-10-20. Development only; no serving changes or confirmation.
This implements the priorities in `TERMINAL_CROSSFIT_ROLES_RESULTS_20261019.md`.
All seven completed artifact roots are inventoried and hashed before edits.

## 1. Diagnose before tuning

Keep endpoint B24, four decisions, known randomization, N=1,000, the seven
individual learners, selected-single anchor, shuffled and persistent three-fit
backward policies, both legacy and spline scorers, two repeated outer splits,
32 random proposals, and the existing one-empirical-SE/consensus rules.
No threshold, learner, or internal role allocation is tuned.

Add an optional spline-score trace without changing the arithmetic of its
default return. Verify its exact equality to the uninstrumented score. Expand
the sequential DR score into the baseline predicted value plus four
path-weighted residual terms. Save patient-level terms, actions and path support.
Report the covariance between terms; do not add their variances as though
independent. Partition each residual contribution by current-stage action
agreement/disagreement against selected-single, retaining the original patient
denominator. These partitions are descriptive, not causal subgroup effects.

For the first outer fold of each design, evaluate nuisance predictions against
each exact fitted policy's own continuation. Terminal conditional values are
exact for every held-out history. Earlier conditional values use stochastic
rollouts for eight prespecified evenly spaced held-out rows, both current
actions, every candidate and every stage, with two independent batches of 512
draws. Integrate the final zero-mean innovation analytically. The same exogenous
draw indices pair candidates/actions; no optimal-policy Q is substituted.
Save batch means, Monte Carlo standard errors, conditional errors and a
linear-propagation check of the sampled-profile DR control's integration error.
These eight profiles do not estimate whole-cohort score-error variance.
The true-Q control retains path-weighted observation/transition noise; the
fitted-minus-control component isolates augmentation error only on these rows,
subject to the reported integration error. Neither is a proof of irreducible
variance across all possible estimators.

Validate the conditional integrator against an independently enumerated
state-dependent policy, constant policies and exact terminal values before
running the development comparison. Use separate fixture seeds. A two-MCSE
conditional half-width above 0.05 is reported as an unresolved precision warning,
not silently ignored, clipped, or repaired by choosing a favorable seed.

Predictions recorded before the screen:

- Late-stage terms and sparse complete-path matches will contribute appreciably
  to score variability; their covariance may change that conclusion.
- True-Q controls should remove some augmentation error, but cannot remove
  randomized path-weight noise. A small profile sample may be inconclusive.
- Five outer folds may reduce the contrast refit gap by training on 800 instead
  of 666/667 patients; improvement is not guaranteed.
- Persistent roles may reduce unsigned refit changes without improving policy
  value. They remain an ablation.

## 2. Controlled three-versus-five-fold comparison

Use new SHA-256 seed namespace `terminal-stage-fold-v1`, separate fixture and
development roles. Pair the same cohort, algorithm seed, repeat shuffles,
scoring recipe and evaluation particles for K=3 and K=5. Keep two repeats.
The same full-cohort fit is deterministically reproduced and its complete
audit must match before reusing its reference values. Retain every exact outer
policy; never refit an approximation to it for evaluation.

The first focused development screen has two independent cohorts in each of
`shared` and `stage_specialists` (four scheduled cohorts). These worlds provide
a baseline and the previously missed-gain setting. This is not an eight-world
overall claim or a confirmation pilot. Restricting the screen is a prospective
compute choice, not selection after observing its outcomes.

Use 16,384 common rollout particles for full and fold policies, selected-single
and all seven individual baselines. Retain signed and absolute R-F contrasts,
signed full-minus-fold policy changes, actual training/action and internal-role
counts, patient-level repeated scores and failed fits. Compare fold mixtures
weighted by held-out patient counts, not equal weights when fold sizes differ.
Require the exact-oracle mean within six MCSE, no policy exceeding its oracle
by six paired MCSE, and paired two-MCSE contrast widths at most 0.03. These are
numerical checks, not efficacy confidence intervals. Failed attempts remain
in the scheduled denominator and are not retried with different seeds.

## 3. Profile, verify caching, then prepare confirmation requirements

Before the larger screen, profile a separate N=600, one-repeat fixture with
both K values and reduced proposal/reference/integration counts. Save cProfile
function statistics, phase timings and cache-hit counters. An identity-scoped
reference cache can reuse predictions only for the same tree and exact policy
object; test exact output equality, copy isolation and refit isolation. The
selected-single model is also one of the seven individuals, giving a genuine
repeated reference computation. This does not accelerate all distinct policies.
Do not change fitted-policy prediction arithmetic for a speculative speedup.

Freeze source, environment and this protocol after tests and before the screen.
Full regression and raw-audit reconstruction must pass. Resumable outputs are
write-once; complete inventories and prior-root preservation are verified.

Paper-level planning remains blocked until the primary mean terminal-value
improvement objective and acceptable magnitude/frequency of loss are reviewed,
then an independent nondegenerate pilot supports sizing. The prior zero-switch
pilot cannot supply that variance. No penalty tuning, automatic confirmation,
clinical promotion, email sending, or oncology expansion is authorized here.
