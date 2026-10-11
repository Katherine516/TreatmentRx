# Stage-0 interval diagnosis: prospective protocol

Written before any outcome of this study was generated. It qualifies, or fails
to qualify, the last unassessed decision in the three-stage horizon. Research
only: no interval rule or integration rule is promoted, serving is unchanged,
and confirmation block 203010081, clinical decisions and the email are
untouched.

## Question

Stages 1 and 2 are now qualified at N=800 for frozen policies
(`STAGE_INFERENCE_RESULTS_20261010.md`, `POLICY_VARIATION_RESULTS_20261011.md`).
Stage 0 is the first decision. Its contrast integrates two future steps: two
fitted transitions, two frozen-policy choices and, for retained benefit, two
estimated return probabilities. Is the stage-0 estimator close to unbiased with
normal tails? Is its bootstrap SE calibrated? Do B=40 + t(39) intervals cover?
And is the numerical integration precise enough when used inside every
bootstrap draw?

## Estimator and numerical rule

The v6 `integrated_complete` and `integrated_retained_full` candidates, built by
v6's batch code, conditional on step 1's frozen Q policy. Stage-0 action
values use the **joint-path rule** (`stage_zero_numerics`, 256 antithetic
ten-dimensional Halton paths). Two earlier findings motivate it:

- the default nested rule needed 64 nodes per step to pass the 0.001 budget at
  stage 0 (16 failed half the checks);
- 256 joint paths stayed within 0.00027 of 4,096 on eight earlier checks.

The same rule runs in the point fit, every bootstrap draw and every oracle fit.
New shared code, `shared_joint_path_values`, walks each path once for both
candidates and is bit-identical to evaluating each alone (tested). On a
throwaway fixture, 256 joint paths agreed with the nested 64-node rule to 1e-4
at 0.17 s per profile, versus 1.22 s for the nested rule.

Stage 1 is a control, evaluated with the nested rule exactly as in step 1.

## Design

- World `retention_worlds` baseline, N=800, seed block 205010091 (checked against
  every protected block). Step 1's frozen policy (seed 204510091) and
  30-patient panel (seed 204510092), assessed at stages 0 and 1.
- 80 bootstrap datasets (seeds block+101+10i), B=40, simple patient bootstrap.
  400 independent oracle point fits (seeds block+5001+10k).
- Matched references at 32,000 paired draws per profile and target. On a
  throwaway profile, 3.5 x MC SE <= 0.0005 at stage 0, against a 0.002 budget,
  which is checked again on the panel.
- Integration audit: on datasets 0-9, every stage-0 panel contrast with 256 vs
  4,096 joint paths; budget 0.001.
- Interval rules: `bootstrap_t` (B=40, t(39) = 3.127), `bootstrap_normal` (z =
  2.935) and `oracle_sd_normal` (diagnostic ceiling). Bonferroni over 15 pairs.
- Reported per candidate and stage: family coverage with dataset MCSE and paired
  differences, SE ratio to the oracle SD, standardized bias (MCSE 0.05 SD units),
  oracle tail share beyond z, contrast RMSE and reference precision. Failures
  stay in every denominator.

## Predictions frozen before the run

1. **Z1:** complete-follow-up stage-0 oracle-SD family coverage >= 94%.
2. **Z2:** retained-benefit stage-0 oracle-SD family coverage >= 94%.
3. **Z3:** for each candidate at stage 0, median B=40 SE / oracle SD lies in
   [0.93, 1.07]. This is wider than step 1's band because B=40 is noisier than
   B=200.
4. **Z4:** for each candidate at stage 0, `bootstrap_t` coverage >= 93% and
   within 2.5 points of the oracle rule.
5. **Z5:** the 256-path rule changes no audited stage-0 contrast by more than
   0.001 relative to 4,096 paths.
6. **Z6 (control):** stage-1 `bootstrap_t` coverage >= 94% for both candidates.

## Decision rules fixed in advance

- Z5 fails: numerical error is a confounder. Report coverage, but do not
  attribute any shortfall to statistics until the rule is refined in a new study.
- Z1/Z2 fail: the stage-0 estimator is biased or heavy-tailed. The likely
  sources are two-step transition misspecification (the fitted transitions are
  conditionally independent normal margins; the generator's are clamped) and
  compounded retention. Next is a per-profile bias diagnosis, not a wider
  critical value.
- Z1/Z2 hold but Z3/Z4 fail: the bootstrap SE is the problem at stage 0;
  compare against B=200 in a follow-up before any claim.
- All hold: whole-horizon inference is qualified for this frozen policy, world
  and size. That is a conditional, synthetic result. It is not policy-learning
  uncertainty, transport, real data, or a serving change.
- Z6 fails: the control did not replicate step 1; resolve that before reading stage 0.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.stage_zero_inference --output-dir <new-dir> --jobs 10`,
detached from the session, from a worktree at the frozen commit.
