# Is the retained-benefit undercoverage the retention model? A pre-registered test

Protocol committed 2026-10-08, before the run. Results are added below in a
later commit. Research only: no serving change and no clinical gate opened. The
oracle multiplier is injected only into the explicitly labeled feedback
diagnostic; it is not an observed-data method or a serving candidate.

Review update after `d9741a0`: the numerical results and original predictions
below are retained. Interpretation has been qualified: oracle substitution
removes both probability-model bias and sampling error, so it does not isolate
variance alone. The follow-up is prespecified in
[RETENTION_PRECISION_PROTOCOL_20261008.md](RETENTION_PRECISION_PROTOCOL_20261008.md).
The insufficient-data fallback in the research logistic class now raises rather
than asserting certain return; no saved v3 attempt was replaced.

## Review of the proposed next step

`CONTINUATION_STABILITY_RESULTS_20261008.md` found promising calibration for the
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
   to form stabilised, clipped weights. A prior diagnosis found little benefit
   from substituting true weights; that does not establish adequacy elsewhere.
   As a multiplier its errors enter the value directly. The generator's dropout
   is logistic in response, with a steeper slope on the infusion arms (-8
   against -3).
3. **The other two priorities are less urgent.** Local identification matters,
   but the baseline's smallest transition cell holds 10 independent patients
   and every bootstrap fit completed. Stage-0 precision matters for a
   full-horizon claim, but the default data contract requires a completed line
   plus an explicit open decision (at least two line events), so ordinary
   requests do not reach stage index 0. This is a configured serving limitation,
   not a reason to omit stage 0 from a full-regime research claim. Both remain
   on the list.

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

Run on the committed protocol (`1a7c8a8`), 26 minutes with 8 jobs. All 20
triples completed; every candidate completed 1,600 of 1,600 bootstrap draws
with no fit or bootstrap failures. Tracked summary:
[retention_diagnosis_v3_20261008.json](results/retention_diagnosis_v3_20261008.json)
(SHA-256 `ac0f6905...`), byte-identical to the run's `summary.json`; manifest
`7acf60a6...`. Raw directory archived outside Git at
`~/Documents/TreatmentRx-archives/retention-diagnosis-v3-20261008-1a7c8a8.tar.gz`
(SHA-256 `baf8407d...`). The 20 triples are the independent units.

Stage 1 (100 assessments per candidate):

| candidate | family coverage (MCSE) | RMSE | RMSE ratio vs linear (jackknife SE) | z mean | z SD | median half-width | recommendations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| complete follow-up | 95.0% (2.5) | 0.00937 | | +0.05 | 1.03 | 0.026 | 32 |
| retained, linear retention | 89.0% (3.1) | 0.02043 | 1 | -0.00 | 1.13 | 0.051 | 15 |
| retained, logistic retention | 97.0% (1.6) | 0.01907 | 0.93 (0.04) | +0.03 | 0.95 | 0.054 | 20 |
| retained, true retention | 95.0% (2.5) | 0.01125 | **0.55 (0.03)** | +0.05 | 1.04 | **0.032** | 32 |

Paired stage-1 coverage differences against linear retention: logistic +8.0
points (MCSE 3.0), true retention +6.0 points (MCSE 4.1). All final-stage
results are identical across the retained candidates (coverage 98.0%, RMSE
0.01597). One assessment per candidate exceeded the 0.001 integration-resolution
budget (maximum change 0.0012 from 128 to 512 nodes). No candidate made a
below-margin recommendation. Half-widths, recommendation counts and RMSE
ratios were computed after the run from the saved worker records.

### Predictions against outcomes

- **R5: neither confirmed nor refuted.** Linear-retention SD is 1.13, between
  the 1.10 refutation line and the predicted 1.15; coverage is 89.0%, against
  81.7% on the earlier 12-triple block. The observed coverage deficit is smaller,
  but this is not a pure seed replication: bootstrap draws also increased from
  40 to 80. Dataset variation and bootstrap Monte Carlo precision may both
  contribute; the experiment does not isolate those explanations.
- **R1: retention is a major contributor, the coverage gain short of prediction.** True
  retention brings SD to 1.04, as predicted, but the paired coverage gain is
  6.0 points, short of the 8 predicted and clear of the 3-point refutation
  line. The decisive numbers are the others: stage-1 RMSE falls 45%, the
  median half-width falls from 0.051 to 0.032, and recommendations double from
  15 to 32. These approach the complete-follow-up anchor in this world.
  Oracle substitution removes sampling and specification error together;
  it does not establish equivalence of the targets' difficulty more generally.
- **R2: refuted as written on coverage; accuracy is a post hoc comparison.** Logistic
  retention raises coverage by 8 points, more than the oracle's 6. But it
  reduces RMSE by about 7%, with a jackknife SE of about four percentage points,
  and widens the
  intervals slightly (SD 0.95). The coverage gain accompanies modestly improved
  accuracy and wider intervals. It does not prove that logistic regression is
  the wrong model. Accuracy was not R2's prespecified endpoint; coverage alone
  cannot rank the candidates' accuracy/precision tradeoff.
- **R3: confirmed.** Final-stage results are identical across retained
  candidates; the complete-follow-up SD is 1.03.
- **R4: confirmed.** Every stage-1 mean lies within ±0.05.

### What this establishes

The experiment identifies retention estimation as a major contributor to
retained-value error in this world. Reward and transition error still remain
under the oracle multiplier. The logistic link modestly reduces RMSE and changes
coverage/width; it is too strong to conclude that shape is irrelevant. Precision
is a plausible next target because the 800-patient per-arm design estimates five
indicators and five response interactions from limited dropout events. More-data
and pooling comparisons are needed to distinguish this explanation from residual
bias or misspecification.

Two consequences:

1. **Decision §5 now has a measured price.** In this world, defining dropout as
   the end of benefit costs about twice the interval width and half the
   recommendations for the fitted linear multiplier at N=800. The targets also
   have different true treatment contrasts, so this is not a pure intervention
   on precision. The within-retained oracle comparison is a separate,
   simulation-only benchmark. That is a
   reason to make the decision deliberately, not a reason to choose either
   answer.
2. **The next modelling question is retention precision.** Candidates include
   a more parsimonious design (for example, response slopes shared within
   explicitly reviewed burden/route categories rather than per arm, which is a reviewable
   assumption), more patients, or auxiliary information about why patients
   leave. Each must be pre-registered and judged on RMSE and width as well as
   coverage; no one metric is a sufficient selection rule.

This block (203210081) is now consumed development data. The confirmation
block (203010081) stays uninspected. No serving model changed.
