# Continuation stability and paired ALT comparison: development protocol

Status: prespecified before inspecting the new seed blocks below. Research only;
no clinical release, adaptive candidate selection or confirmation. Both dropout
targets remain open scientific alternatives. Do not send the professor email.

## Changes and hypotheses

1. The old terminal failures are reproduced in dataset 202920171, resamples 8
   and 10. Their terminal rituximab/no-prior-TNF subgroups contain respectively
   one and three records, all at the upper outcome bound. A nearly separated
   likelihood explains continued EM drift; more EM iterations is not a repair.
2. The opt-in `newton` solver minimizes the weighted, two-sided censored-normal
   negative log likelihood using theta = beta/sigma and precision = 1/sigma.
   The explicit penalty is 1e-6 times squared theta norm / 2. Damped Newton steps
   use analytic derivatives, positivity checks, backtracking and a Newton
   decrement convergence criterion. This is a slightly different regularized
   estimator, not an arithmetic-only replacement or proof of identification.
   The default EM and serving pipeline are unchanged.
3. Prediction: the two historical failures converge in fewer than 30 Newton
   iterations; finite differences agree with analytic gradient/Hessian and the
   objective decreases. These are retrospective repair tests, not fresh coverage.
4. On fresh shared data, integration is predicted to reduce stage-1 RMSE by at
   least 25% relative to bounded ALT-history regression for each target. Whether
   it improves operational coverage is unresolved; narrower intervals alone
   cannot establish that. Compare linear ALT as an additional simple candidate.
5. Weak-support and nonlinear-transition screens are expected to expose failures
   or loss of calibration. Their tiny replication counts are implementation and
   failure-mode checks, not robust coverage estimates.

The reparameterization follows the censored-regression likelihood approach
described in [William Greene's maximum-likelihood course notes](https://people.stern.nyu.edu/wgreene/Econometrics/Econometrics-I-18.pdf),
which cite Olsen (1978). The two-sided likelihood, penalty, derivatives and
failure handling are independently implemented and numerically tested here.

## Frozen experiments

Each seed below begins dataset triples spaced by 10: policy training = seed,
estimation = seed + 1, assessment = seed + 2. All six candidates share those
patients, the frozen policy snapshot and whole-patient bootstrap indices.

| Scenario | Base seed | Independent triples | Entry patients per training cohort | Assessment trajectories | Bootstrap draws | Stages | Integration / audit nodes |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Baseline paired development | 202930081 | 12 | 800 | 5 | 40 | 1, 2 | 128 / 512 |
| Initial-stage plumbing | 202940081 | 2 | 400 | 1 | 8 | 0, 1, 2 | 16 / 64 |
| Weak support | 202950081 | 2 | 200 | 1 | 8 | 0, 1, 2 | 16 / 64 |
| Nonlinear transition | 202960081 | 2 | 400 | 1 | 8 | 0, 1, 2 | 16 / 64 |

The initial-stage screens deliberately use coarse integration and must report
their resolution failures. They do not establish stage-0 numerical accuracy or
interval calibration. A full stage-0 study is conditional on those checks.
Implementation-only seeds 911–919 are consumed, not evaluation evidence.
Confirmation seed 203010081 remains reserved and uninspected.

The nonlinear world adds `20*((current ALT-40)/40)^2` to next ALT for the two
synthetic hepatotoxic arms, with the original state bounds. This intentionally
violates the candidate's linear transition mean. Generation and reference use
the same explicit stress dynamics; estimation never reads them. Other noise,
reward, assignment and dropout definitions stay unchanged. Zero stress retains
the historical generator exactly. This is a mechanism stress, not oncology.

## Inference and accounting

Candidates: linear ALT backward, bounded ALT backward, integrated continuation,
each under complete follow-up and retained benefit. Newton applies to every
bounded reward/transition fit in the new protocol. Each bootstrap refits all
model components including fitted censoring; the external policy remains fixed.
There is no selection, policy-learning uncertainty or ensemble uncertainty claim.

Intervals use bootstrap SD and a normal critical value with Bonferroni over
15 action pairs per patient/stage. Any failed draw makes that candidate/dataset's
intervals unavailable at every stage. No failed attempt is retried into success.
The recommendation threshold remains 0.02 and all leader-versus-other lower
bounds must exceed it. Failed points/workers remain in requested denominators.

The matched reference uses 3,200 independent common-random-number paths and an
analytic terminal reward. It evaluates the frozen policy at every realized
successor, including stage 0, without a noisy inner maximum. No optimal-policy
reference is computed in v2; its fields are null rather than falsely equated to
the frozen policy. Reference qualification remains 3.5*MCSE <= 0.002. Integration
qualification remains a maximum contrast difference <= 0.001 after increasing
resolution. The audit is diagnostic; it does not change frozen predictions.

Report bias/RMSE, requested-denominator family coverage with dataset-level MCSE,
interval availability, recommendations, below-margin recommendations, abstention,
fit failures, reference qualification and quadrature resolution. Compare coverage
using paired dataset differences, not unpaired cross-study percentages. Forty
bootstrap draws are a modest development approximation, not adequate validation
of the bootstrap distribution's tails. Eight-draw screens are even more limited.

## Support and sizing

Binary transition cells retain observed stage/action/prior-history counts and
patient-cluster weight ESS. Empty cells still fail; there is no invented
probability or post hoc pooling. A planning helper computes the empirical
bootstrap-omission probability `(1-k/n)^n` and a union bound across 24 cells and
all requested draws. It also uses simultaneous approximate Wilson lower rates
to project an entry-cohort size for <=1% family omission risk. A zero cell has
no finite projected size. These are support diagnostics, not effect-precision
or clinical recruitment requirements.

The baseline's 800 is a resource-bounded increase over the previous 400, not a
claim that every cell is adequately sized. Later-stage survival, endpoint
clamping, local treatment-history support and conditional-effect precision must
still be examined. Regularization does not manufacture patients.

## Stop and next decision

No serving promotion from this screen. If solver failures remain, diagnose them
before another larger run. If cell failures remain, prioritize support-aware
cohort sizing or a scientifically reviewed pooling assumption. If quadrature
checks fail, stabilize stage-0 integration before evaluating its coverage at
scale. If fitted models are numerically stable but coverage remains deficient,
separate bias/misspecification from uncertainty estimation on a new development
block. Freeze confirmation only after clinical target, error-risk and abstention
criteria have named approval and the complete procedure is specified.

Every run requires a StudyStore manifest binding source, Python and protocol;
retain raw draws/failures and archive outside Git with checksums. Existing studies
are historical records and are not overwritten or rerun as fresh evidence.
