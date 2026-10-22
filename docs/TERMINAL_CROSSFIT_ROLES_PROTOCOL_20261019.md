# Repeated cross-fitting and persistent backward roles

Date: 2026-10-19. Research-only, prospectively specified development screen.
The five completed terminal study stores are immutable; their complete file
inventories and SHA-256 hashes are pinned before implementation. No serving
changes, clinical promotion, oncology expansion or email sending.

## Scientific target and hypotheses

Four binary decisions at months 0/6/12/18 maximize continuous B24 at month 24.
N=1,000 complete randomized trajectories; no censoring or death. Known assignment
probability is 0.5. The objective remains complete-policy value, not immediate
reward, averaged component Q scores or the number of recommendations.

Predictions fixed before running the screen:

1. Full-patient out-of-fold scoring will reduce aggregate contrast RMSE relative
   to the first held-out fold; repeat averaging may improve it further. These
   compare errors against EACH design's own fitted-policy mixture, not one
   common fixed policy. The estimators and target policies both differ.
2. Persistent patient roles will eliminate role migration among retained
   patients and reduce common-history action flips and negative size-change
   magnitude. Zero migration is a design property; improved values are a testable
   hypothesis, not guaranteed. Changing role counts/support is part of this
   allocation ablation and cannot be separated from migration alone.
3. The primary spline/repeated/consensus selector may improve complete-policy
   gains, but no superiority, calibration or low loss-rate claim is expected
   from two cohorts per world.

## Frozen procedures

Menu: selected-single, three-fit shuffled-role backward majority, three-fit
persistent-role backward majority. Every outer training fold refits the entire
menu, including three-fold internal selection of the single learner. Seven
individual learner full-cohort policies are retained as separate baselines.

Outer design: two repeats of three patient-level folds. Each patient contributes
one held-out sequential DR score per repeat. Average repeats WITHIN patient;
N remains 1,000, not 2,000. Two matched scorers: existing legacy fixed-policy
sequential DR and the existing train-standardized hinge/interaction ridge
recipe with penalty 10. No penalty or learner-library tuning in this screen.

Selectors: one-fold control, one-repeat, repeat-average and consensus. All use
the existing one-empirical-SE regularizer against selected-single. Consensus
also requires positive estimated gain in each repeat. Primary is spline with
consensus; all other selectors are prespecified diagnostics. These empirical
SEs ignore dependence induced by shared training sets and adaptive selection;
they are NOT confidence bounds or validated inference.

Persistent roles: SHA-256 of a versioned patient-ID/member-seed key assigns ten
buckets: five core, one anchor and one for each of four stage-tuning blocks.
No outcome/covariate inputs, rebalancing or seed retries. Require five observed
patients per action at all core/anchor stages and the relevant tuning stage;
support failures remain failures in the scheduled denominator. Roles do not
change under subset restriction or expansion. Actual counts may differ from
the shuffled allocation's balanced counts. Held-out outer patients enter NO
training, role tuning, preprocessing or nuisance fits for their scores.

Algorithmic seeds (forests, candidate proposals and component roles) stay fixed
across outer folds and the full refit. Only outer membership changes between
repeats. This deliberately isolates patient-composition/allocation effects;
it is not a new independent-algorithm-seed experiment.

## References and measurements

Retain all six fold policies and the full-cohort refit. With common fresh
16,384-particle stochastic trajectories, measure:

- S: observed held-out scores; F: fold-policy value mixture weighted by fold
  validation size and averaged over repeats; R: full-cohort policy value.
  Report contrast score error S-F and contrast refit shift R-F separately.
- First fold (~666 training patients) versus full N=1,000, using identical
  algorithmic seeds: signed value changes, negative-change magnitude over ALL
  cohorts, negative-change frequency and absolute changes. Improvements from
  more data must not be called adverse instability.
- Action disagreement on 512 fresh common randomized-history profiles, by
  stage. This is NOT disagreement under each learned policy's occupancy.
- Internal role migration for shared patient IDs, per component; all raw
  fold scores, role audits, selections, profile actions and rollout endpoints.
- Selected policy gains against selected-single, all individual baselines,
  world-specific gains/losses, fit failures and numerical reference failures.
  The reference oracle is used only after all decisions are frozen.

Gate: exact oracle versus Monte Carlo within six MCSE; no evaluated policy
exceeds the oracle beyond six paired MCSE; maximum paired two-MCSE half-width
for candidate/size/score-target/refit contrasts <=0.03. Failed gates are reported,
not repaired by dropping cases or changing fitted policies.

## Fresh screen and integrity

New namespace `terminal-crossfit-persistent-roles-v1`; fixture and screen seeds
are disjoint. Screen: two independent cohorts per each of eight existing worlds,
16 total, N=1,000 each. This is a NEW development screen, not untouched paper
confirmation. Frozen source, protocol and numerical environment are copied to
`artifacts/terminal_crossfit_roles_20261019/source` before the screen. Completed
records are never rerun; failures stay in the denominator. Resume checks source,
environment and preservation hashes. All raw audits must reconstruct summaries.

Equal-world MCSE uses within-world independent replicate variation, not pooled
heterogeneity between worlds. With only two replicates per world this is highly
unstable. Report per-world observations; do not use the screen to tune penalties.

After this screen, choose a single scientific objective (mean value gain versus
selected-single plus per-world loss reporting is the current proposal), then
prospectively size and freeze a NEW confirmation. The sizing calculation can
use this screen's paired SD but must show sensitivity to its considerable
uncertainty. No automatic larger confirmation or release is authorized by a
successful numerical gate.

## Commands

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_crossfit --root artifacts/terminal_crossfit_roles_20261019 --phase init
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONPATH=artifacts/terminal_crossfit_roles_20261019/source/src python3 -m treatmentrx.feedback.terminal_crossfit --root artifacts/terminal_crossfit_roles_20261019 --phase screen --jobs 4
```
