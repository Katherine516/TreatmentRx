# Stage-1 coverage across learned policies: prospective protocol

Written before any outcome of this study was generated. This implements
recommendation 3 of `TRANSPORT_CALIBRATION_RESULTS_20261010.md`, closing the
caveat in `STAGE_INFERENCE_RESULTS_20261010.md`: stage-1 inference was qualified
for **one** frozen policy. Research only; nothing is promoted.

## Question

The stage-1 continuation value integrates the frozen policy's choices at
random successor states. A policy whose switching boundaries cut through
likely successors makes that value non-smooth in the fitted parameters, where
the bootstrap can misbehave. Does stage-1 family coverage hold across
independently learned policies, or did step 1 happen to draw a benign one?
Earlier screens re-learned the policy per dataset and reported lower stage-1
coverage. This study isolates the policy as the only thing that varies.

## Design

- Ten Q-pooled greedy policies, each learned on an independent baseline
  cohort (N=800, seeds 204990091 + k). Their identities are recorded in the
  protocol and checked in every worker.
- Step 1's 30-patient stage-1 panel (seed 204510092), reused on purpose so that
  only the policy changes.
- Per policy: matched references for complete follow-up and retained benefit
  (16,000 paired draws, 3.5 x MC SE <= 0.002 checked), and 20 independent
  estimation datasets (N=800, seeds 204990091 + 101 + 1000k + 10i). Each dataset
  gets B=40 bootstrap refits and a t(39) critical value; v6's
  `integrated_complete` and `integrated_retained_full` are built through v6's
  batch, with 32 antithetic integration pairs and the bit-identical shared pass.
- Per policy, descriptively: the number of distinct stage-2 arms on the panel's
  stage-2 states, the median best-vs-second Q gap there, the share of gaps
  below 0.02, and agreement with step 1's policy.
- Reported: per-policy family coverage (dataset MCSE), pooled coverage, and a
  method-of-moments between-policy SD (variance of policy means minus mean
  squared within-policy MCSE, floored at zero). Failures stay in denominators.

## Predictions frozen before the run (each target)

1. **V1:** pooled family coverage >= 94%.
2. **V2:** every policy's family coverage >= 88% (per-policy MCSE is about 2-3 points).
3. **V3:** between-policy SD of coverage <= 2 points.

## Decision rules fixed in advance

- All hold: step 1's qualification extends across learned policies in this
  world. The earlier screens' lower stage-1 figures are then attributed to B=40
  normal intervals, few datasets and N=400, not to policy dependence.
- V2 or V3 fails: coverage depends on the policy. Report which policy
  descriptors (Q gaps near zero, arm diversity) go with low coverage,
  descriptively, and require per-policy validation before any stage-1 claim.
  Do not drop or reweight policies after the fact.
- V1 fails with V2/V3 holding: a common shortfall; return to the oracle design
  of step 1 for these policies before attributing it.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_variation --output-dir <new-dir> --jobs 10`,
detached, from a worktree at the frozen commit, after the arm-calibration study
finishes.
