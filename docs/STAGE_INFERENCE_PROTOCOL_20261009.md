# Stage-1 interval diagnosis with bootstrap noise removed: prospective protocol

Written before any outcome of this study was generated. This implements
recommendation 1 of `TERMINAL_INFERENCE_RESULTS_20261009.md`. Research only:
no interval rule is selected, serving is unchanged, and confirmation block
203010081, clinical decisions and the professor email are untouched.

## Question

The terminal study showed that at N=800 the B=40 normal rule loses about 3
family-coverage points to bootstrap Monte Carlo noise alone, and that t(B-1)
recovers them. Every v5/v6 stage-1 coverage figure used that rule. With the noise
removed (B=200, t(199)), what remains at stage 1? Specifically, is it estimator
bias or tails, measured against an oracle SD from independent point fits, or
bootstrap SE miscalibration? And does the answer differ between the complete
follow-up and retained-benefit targets?

## Candidates

Exactly the v6 `integrated_complete` (complete follow-up) and
`integrated_retained_full` (pooled 17-term logistic retention multiplier, floor
0.05). Both are built by `stage_retention_study.batch` with v6's retention
settings and shared backbone. Inference is conditional on a frozen
continuation policy.

## Design

| Element | Setting |
| --- | --- |
| World | `retention_worlds` baseline, N=800 |
| Seed block | 204510091 (does not overlap any protected block, including the terminal study's) |
| Frozen policy | Q-pooled greedy policy fitted once on the cohort at seed 204510091; its identity is recorded and checked in every worker |
| Panel | 30 uncensored assessment patients (seed 204510092) at stages 1 and 2; stage 2 is a terminal control |
| Bootstrap datasets | 100, estimation cohort seeds block+101+10i, B=200 simple patient bootstrap |
| Oracle | 500 independent point fits (seeds block+5001+10k) |
| References | Matched frozen-policy contrasts, 32,000 paired draws per profile/target (10x the screens); stage 2 exact |
| Integration | 32 antithetic pairs (v1-v5 setting, within the 0.001 budget in v4/v5); datasets 0-9 re-audited at 128 pairs |

**Deliberate differences from the screens.** One fixed policy replaces
per-dataset policy learning. This gives each contrast a single sampling
distribution, but the study is silent on variation between learned policies. A
fixed panel replaces per-dataset profiles. v6's integration node count is
replaced by the cheaper audited setting. v6's stratified resampling is not
needed without calibration candidates. Comparisons with earlier screens are
therefore indicative, not controlled replications.

Interval rules, paired on the same draws (B=40 is a prefix of the 200):
`bootstrap_40_normal` (v5/v6 rule), `bootstrap_200_normal`, `bootstrap_40_t`,
`bootstrap_200_t` (the rule recommended for future whole-horizon studies) and
`oracle_sd_normal` (diagnostic ceiling). Bonferroni over 15 pairs; z = 2.935,
t(39) = 3.127, t(199) about 2.97.

Reported per candidate and stage: family coverage with dataset MCSE and paired
differences; SE ratio to oracle SD; standardized bias (MCSE 0.045 SD units);
standardized-error tails; contrast RMSE; reference precision against the
3.5-SE <= 0.002 budget; and per-profile coverage and bias alongside current ALT
and DAS28, descriptively. Failed fits and unavailable intervals stay in the
denominator. Per-prefix SDs and bootstrap means are stored; draws are
regenerable from recorded seeds.

## Predictions frozen before the run

For each candidate at stage 1, unless stated:

1. **P1:** complete-follow-up oracle-SD family coverage >= 94%.
2. **P2:** retained-benefit oracle-SD family coverage >= 94%.
3. **P3:** median B=200 SE / oracle SD lies in [0.95, 1.05].
4. **P4:** `bootstrap_200_t` coverage is within 2.0 points of oracle coverage.
5. **P5:** `bootstrap_200_t` exceeds `bootstrap_40_normal` by >= 1.0 point.
6. **P6 (control):** stage-2 `bootstrap_200_t` coverage >= 94% for both candidates.

These are hypotheses with honest uncertainty. P2 in particular could fail,
because retained benefit adds a floored, estimated multiplier inside the
integration.

## Decision rules fixed in advance

- P1/P2 fail for a target: the stage-1 estimator itself is biased or heavy-tailed
  for this policy. Next is per-profile bias diagnosis (continuation switching,
  ALT, retention floor). Changing the critical value is not a remedy.
- P1/P2 hold but P3/P4 fail: the stage-1 bootstrap SE is miscalibrated; compare
  across targets and inspect where the ratio departs from 1.
- All hold: stage-1 inference for this policy and world is consistent with
  nominal coverage under t(B-1), B=200. That would be a conditional,
  single-policy, synthetic result. It qualifies no serving change and says
  nothing about stage 0, transport, or real data.
- P6 fails: the terminal-study finding did not transfer to these fits; report
  that before interpreting stage 1.

## Execution

`PYTHONPATH=src python3 -m treatmentrx.feedback.stage_inference --output-dir <new-dir> --jobs 13`

`StudyStore` binds records to protocol and package-source SHA-256; failed
workers are retained and not retried. Raw records go under `artifacts/`; the
summary is copied to `docs/results/`.
