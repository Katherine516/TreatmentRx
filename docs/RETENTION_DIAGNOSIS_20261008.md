# Is the retained-benefit undercoverage the retention model? A pre-registered test

Protocol committed 2026-10-08, before the run. Results are added below in a
later commit. Research only: no serving change, no clinical gate opened, and the
oracle candidate is a feedback diagnostic that no estimator may use.

## Review of the proposed next step

`CONTINUATION_STABILITY_RESULTS_20261008.md` found that integration fixes the
complete-follow-up target (stage-1 RMSE 0.0092, family coverage 95.0%) but not
the retained-benefit target (RMSE 0.0208, coverage 81.7%). Its first next
priority is to separate fitted-retention bias from reward and transition bias.
That is the right next step, for three reasons:

1. **It is the one difference between the two targets.** In
   `IntegratedContinuationModel.raw_q` the targets differ only by a multiplier:
   the retained target scales future value by `continuation_probability`, the
   complete target by 1. Reward, transitions, policy, bootstrap and nodes are
   shared. Whatever the retained target gets wrong that the complete target gets
   right, the multiplier is the first suspect.
2. **That multiplier comes from a model built for a different job.**
   `CensoringModel` is a linear probability model clamped to [0.05, 1], fitted
   to form stabilised, clipped weights. As weights it is adequate: the coverage
   diagnosis replaced them with the generator's and nothing changed at stage 1.
   As a multiplier its errors enter the value directly. The generator's dropout
   is logistic in response, with a steeper slope on the infusion arms (-8
   against -3).
3. **The other two priorities are less urgent.** Local identification matters,
   but the baseline's smallest transition cell holds 10 independent patients
   and every bootstrap fit completed. Stage-0 precision matters for a
   full-horizon claim, but Layer 1 never serves stage 0. Both remain on the
   list.

The dropout target itself is undecided (`OPEN_CLINICAL_DECISIONS.md` §5). A
cheap diagnosis is still worth running now, because if retention is the
problem it bears on both targets: the complete target uses the same model for
its weights.

## What looking at the existing data already says

Before writing predictions, the saved baseline records were read. This is post
hoc and only informs the predictions. Standardised errors
(estimate - reference) / reported SE at stage 1:

| candidate | pairs | mean | SD | burden-arm pairs SD | other pairs SD |
| --- | ---: | ---: | ---: | ---: | ---: |
| integrated, complete | 900 | -0.03 | 1.03 | 1.07 | 0.99 |
| integrated, retained | 900 | +0.01 | 1.22 | 1.25 | 1.16 |
| bounded ALT, retained | 900 | -0.02 | 0.98 | 0.99 | 0.98 |

There is no global shift; the retained intervals are about 20% too narrow
relative to their error, or the bias varies in sign between patients.

A direct comparison of the linear and a logistic retention fit against the
true return probability, at the responses the integration actually integrates
over (latent mean plus or minus two noise SDs), gave mean absolute errors of
0.036-0.042 (linear) against 0.029-0.042 (logistic) on infusion arms, and
0.028-0.031 against 0.024-0.031 on the others, over three cohorts of 800. The
link misspecification is real but small at relevant states. So a logistic
repair is not expected to do much even if retention is the cause; the oracle
is the decisive arm.

## Test

`feedback.integrated_continuation_study --version v3` runs four candidates on
the same data, frozen policy, assessment histories and bootstrap indices:

| candidate | retention multiplier |
| --- | --- |
| `integrated_complete` | none (complete follow-up) |
| `integrated_retained` | fitted linear probability model (current default) |
| `integrated_retained_logistic` | fitted logistic model, identical design, observed data only |
| `integrated_retained_oracle_retention` | the generator's true P(return): diagnostic only |

Weights always come from the fitted linear model, so only the multiplier
changes.

Settings: fresh development block **203210081** (it overlaps none of 202910081,
202920081-202960081, 203110081, or the reserved confirmation block 203010081,
and the protocol refuses those), 20 dataset triples, cohorts of 800, 5
assessment trajectories, **80** bootstrap resamples (twice the baseline's 40,
since a bootstrap SD from 40 draws has about 11% relative error), 3,200
reference draws, 128/512 integration nodes, Newton bounded solver. Intervals
are normal from the bootstrap SD with the Bonferroni correction over 15 pairs,
as before.

## Predictions

Each states what would refute it.

- **R5, the problem replicates.** The default linear-retention candidate's
  stage-1 standardised-error SD is at least 1.15. *Refuted if below 1.10: then
  the original 81.7% was a 12-triple chance finding.*
- **R1, retention is the cause (decisive).** With the oracle multiplier,
  stage-1 SD falls to 1.10 or below and paired stage-1 family coverage rises
  by at least 8 points over the linear default. *Refuted if the gain is under
  3 points and the SD stays at 1.15 or above: then the error lives in the
  reward and transition fits, and that is where the next step goes.*
- **R2, the link is not most of it.** The logistic candidate recovers less than
  half of the oracle's coverage gain. *Refuted if it recovers 75% or more.*
- **R3, wiring.** Final-stage contrasts are identical across the three
  retained candidates, and the complete-follow-up candidate's stage-1 SD lies
  between 0.9 and 1.15, replicating its earlier calibration.
- **R4, no global shift.** Every retained candidate's stage-1 mean
  standardised error lies within ±0.2.

## Results

Pending: added in the commit after the run.
