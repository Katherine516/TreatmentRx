# Continuation stability: implementation, paired evaluation and next decision

Later same-day work: [the retention diagnosis](RETENTION_DIAGNOSIS_20261008.md)
completed the first diagnostic priority below. It implicates probability
estimation but does not isolate variance from bias. The subsequent
[retention-precision protocol](RETENTION_PRECISION_PROTOCOL_20261008.md) compares
shrinkage, explicit synthetic grouping and independent retention-cohort sizes.
This document remains the original stability study's record; its numbers and
failed numerical checks are not replaced by later experiments.

Research-only checkpoint, 2026-10-08. Implementation/protocol commit: `fc218aa`.
The previous conditional-integration and ALT-history studies are retained;
this study neither replaces their failures nor compares unpaired seeds as if
they were one experiment. No email was sent, no serving model was replaced,
and no clinical gate was opened.

## What was implemented

1. An opt-in damped-Newton solver for the weighted, two-sided bounded-normal
   observed likelihood, with an explicit regularization penalty, stable tail
   calculations, analytic derivatives, backtracking and convergence diagnostics.
   The original EM remains the default; shared serving linear algebra was not
   changed. Every bounded reward/transition fit in the new research protocol
   uses the new solver.
2. Independent-patient counts and patient-cluster weight ESS for binary
   stage/action/history transition cells. Empty cells continue to fail; no
   unobserved probability is invented. A support-planning helper reports
   bootstrap omission risk and conservative approximate entry-N projections.
   Terminal subgroup counts distinguish interior outcomes from endpoint masses.
3. A fresh, paired comparison of integration with linear and bounded ALT-history
   regressions, under both dropout targets. Every candidate sees the same
   estimation patients, frozen continuation policy, assessment histories and
   bootstrap indices. All nuisance/outcome/transition fits are repeated.
4. Opt-in stage-0, weak-support and nonlinear-transition screens, using the
   correct frozen-policy path reference rather than a noisy inner optimum.
   The nonlinear world is outside estimation and leaves default dynamics intact.
5. A [confirmation-readiness checklist](CONFIRMATION_READINESS_20261008.md) and
   aggregate-first data-feasibility packet. These prepare review; they do not
   manufacture clinical choices or data-access permission.

See [the frozen development protocol](CONTINUATION_STABILITY_PROTOCOL_20261008.md)
for all seeds, settings, predictions and failure rules.

## The terminal defect: computation and identification are different

The historical failed bootstrap fits from dataset 202920171 were reconstructed,
not relabeled as successful historical attempts. Their terminal rituximab /
no-prior-TNF cells contained **one independent patient each**, with an outcome
clamped at 1. Resample 8 contained that patient once; resample 10 contained that
patient three times. There were 312 and 287 terminal rows overall. A large total
N concealed an almost unsupported direction in the model.

EM still fails its original 300-iteration rule; previous diagnosis had also
found failure at 1,500 iterations. The new solver converges at the prespecified
1e-6 penalty in **14 and 16 iterations**, with noise SD 0.0414805 and 0.0451446.
Finite-difference checks independently verify gradient/Hessian; the objective
decreases and the same solver recovers effects/noise in identified synthetic
examples. A limited iteration budget still fails explicitly.

This is not proof that the subgroup coefficient is identified. A retrospective
penalty sensitivity check, from 1e-4 to 1e-8, changes some action predictions at
observed terminal histories by **0.08230 and 0.06490**. Those are counterfactual
action evaluations, not evidence that every action is supported at each history.
The result is large enough to prohibit interpreting successful optimization as
reliable personalized inference. Regularization is explicit and fixed before
the fresh study; it was not tuned to produce a desired coverage result.

Reproduce with `scripts/diagnose_bounded_likelihood.py`; retained results are
`docs/results/bounded_likelihood_diagnosis_20261008.json`.

## Fresh paired baseline results

Twelve independent dataset triples, each with 800 policy-training patients,
800 independent estimation patients and five independent assessment
trajectories. Forty whole-patient bootstrap resamples per candidate/dataset;
six candidates; stages 1 and 2. The study completed **2,880/2,880 bootstrap
fits**, all point fits and all workers. There are 60 requested assessments per
stage/method. No fit is removed from an inference denominator.

| Candidate | Target | Stage-1 contrast RMSE | Stage-1 simultaneous family coverage | Coverage MCSE, percentage points | Median interval half-width |
| --- | --- | ---: | ---: | ---: | ---: |
| Linear ALT-history | Complete follow-up | 0.01848 | 81.7% | 4.58 | 0.04645 |
| Bounded ALT-history | Complete follow-up | 0.01894 | 86.7% | 3.76 | 0.04773 |
| Integration | Complete follow-up | **0.00918** | **95.0%** | 2.61 | 0.02554 |
| Linear ALT-history | Retained benefit | 0.05089 | 98.3% | 1.67 | 0.13936 |
| Bounded ALT-history | Retained benefit | 0.05096 | 96.7% | 2.25 | 0.14018 |
| Integration | Retained benefit | **0.02083** | **81.7%** | 5.75 | 0.04958 |

Integration reduces stage-1 RMSE relative to bounded ALT by **51.6%** for
complete follow-up and **59.1%** for retained benefit. Both meet the prospectively
specified 25% reduction prediction. Exploratory delete-dataset jackknife SEs are
3.06 and 2.88 percentage points. Paired coverage differences are +8.33 points
(MCSE 5.20) and **-15.0 points** (MCSE 6.09), respectively.

The complete-follow-up result is promising, not confirmation: 57/60 covered
profiles arose from only 12 independent fitted datasets. Forty bootstrap draws
do not thoroughly characterize uncertainty tails. Retained-benefit accuracy
improved, but its intervals are too narrow relative to its remaining error in
this development screen. High coverage of the much wider backward intervals
does not establish that the backward conditional means are accurate either.

All methods have 60/60 interval availability at each stage. Bounded ALT and
integration terminal predictions agree exactly across 900 contrasts per target;
both have terminal RMSE 0.01498 and coverage 96.7%. Linear ALT has terminal RMSE
0.01759 and coverage 86.7%. Terminal agreement is an expected shared-model check,
not independent validation of two separate terminal estimators.

At stage 1, integrated complete follow-up recommends in 21/60 assessments and
retained benefit in 14/60. Across stages 1 and 2 those counts are 42/120 and
35/120: abstention is 65.0% and 70.8%. Neither produced an observed below-margin
recommendation in this small synthetic screen. That is not zero-risk evidence,
and the candidates' overlapping recommendations are not independent trials.
No clinician fallback was observed or assigned a fabricated value.

The baseline increased entry N and integration resolution as well as changing
the solver. Therefore differences from the previous study cannot be attributed
to the solver alone. The within-study candidate comparisons are paired; the
historical repair experiments isolate the computational change separately.

## Support and numerical qualification

In the 800-patient baseline cohorts, the smallest stage/action/prior-history
transition cell contains **10 independent patients**. The largest empirical
40-draw family omission union bound is 0.001705. There are no nonempty terminal
action/prior-history cells with zero interior outcomes at the point fits; this
does not certify every finer clinical profile or bootstrap subgroup.

Using simultaneous approximate Wilson lower rates, the planner's entry-N
projection for <=1% family omission risk has median **1,207** and maximum
**2,336** across these 12 cohorts. These figures are conservative planning inputs,
not required real-patient recruitment counts or sufficient effect-precision
targets. The old seven-patient transition-cell cohort gives a projected N of
2,090 and empirical 80-draw union bound of 9.33%. The calculation covers empty
resampled cells, not all forms of weak identification, positivity or causal bias.

All reference contrasts meet the 0.002 reference-half-width budget. For the
baseline, increasing integration from 128 to 512 nodes changes no assessed
contrast by more than 0.001: maxima 0.0007373 complete and 0.0005404 retained.
This is a resolution audit, not a rigorous absolute quadrature-error bound.

## Stress screens: implementation completed, robustness not established

Each of the three screens has only two independent triples, one assessment
trajectory per triple, eight bootstrap draws, and stages 0, 1 and 2. All
**288/288** requested stress bootstrap fits complete. Combined with the baseline,
the complete program has **18 workers and 3,168/3,168 bootstrap fits** completed.

| Screen | What was tested | Numerical finding at 16 vs 64 nodes |
| --- | --- | --- |
| Initial-stage baseline | Recursive continuation through two remaining decisions | 1/6 complete and 3/6 retained profiles exceed the 0.001 budget; both retained stage-0 profiles fail it |
| Weak support, N=200 | Fewer observed treatment/history transitions | 2/6 profiles exceed the budget for each target; maximum differences 0.00517 / 0.00488 |
| Nonlinear transition | Omitted quadratic current-ALT contribution to next ALT | 1/6 complete and 3/6 retained profiles exceed the budget; both retained stage-0 profiles fail it |

The weak-support screen had no observed fit failure in its limited draws, but
its empirical omission union bound reached 7.40%. That does not refute the
sparsity concern. In the nonlinear screen, integration stage-1 coverage is only
1/2 for each target; this is a diagnostic observation, not an estimated robust
coverage rate. All references qualify, but coarse candidate quadrature and
eight-draw intervals prevent a clean attribution of the misses to misspecification.
The prespecified caution against interpreting these as calibration studies is
therefore necessary, not cosmetic.

## Current layer status and unchanged boundaries

The fresh operational layer audit remains a synthetic machinery audit, not a
new efficacy claim. Its raw output is retained with the run artifacts.

| Layer | Current evidence | Remaining limitation |
| --- | --- | --- |
| 1. Data | 40/40 fixture records ingested; two corrupt reconstructions refused and three legitimate variants accepted | No real longitudinal cohort; disease/comorbidity decisions still need review |
| 2. Estimation | New solver, support accounting and paired continuation screen implemented, opt-in only | Retained-benefit coverage and sparse-profile identification unresolved; serving models unchanged |
| 3. Decision | Scientific-target exclusions and simultaneous lower-bound rule preserved; audit gives 10/120 recommendations | Legacy audit reference remains explicitly non-exact; new research models are not promoted |
| 4. Safety | 12/12 labeled removals correct, zero violations in 20 cases | Only one case removes the leader; illustrative formulary and clinical freshness rules need review |
| 5. Explanation | Deterministic attribution; memory changes narrative but not scores or recommendations | Evidence verification and permission-controlled communication profiles remain separate unfinished work |
| 6. Feedback | 60 rows: four recommendations and 56 abstentions, no hidden top-action substitution | SILENT gate fails: sequential IPW ESS about 15, no independent final test or live data; retraining disabled |

Public oncology demographics remain simulation inputs, not a disease-specific
treatment-effect cohort. No breast-cancer or brain-tumor treatment workflow is
registered by this change.

## Next priorities, now justified by the evidence

1. **Diagnose retained-benefit error first.** In a newly prespecified development
   ablation, separate fitted retention bias from reward/transition bias using
   truth substitutions only in the feedback diagnostic. Increase bootstrap
   resolution and examine standardized contrast errors, burden-arm strata and
   continuation-switch boundaries. Do not insert true retention into deployment
   or widen intervals after looking until coverage appears acceptable.
2. **Qualify local identification.** Extend profile-level support diagnostics
   beyond broad action/prior cells; measure regularization sensitivity and
   endpoint-only groups. Prospectively compare larger cohorts or a reviewed
   pooling assumption; do not let bootstrap duplicates create information.
3. **Make stage-0 integration numerically adequate before a coverage study.**
   Prespecify higher resolution or a path-based integration method and test it
   against independent high-resolution integration before freezing its study.
   The current coarse smoke results are not ready for a stage-0 performance claim.
4. **Then freeze confirmation and one real-data question.** The research target,
   policy-learning versus conditional-policy scope, error criteria, dropout
   meaning and clinically acceptable abstention need named review. Keep seed
   203010081 uninspected until the complete procedure is locked. Use the
   aggregate feasibility packet before any authorized individual-level extract.

## Reproducibility

Source fingerprint for all four studies:
`70b76b5e8b5495e3f8b5e6944b186604a795c2e9e4d79d691a9c69555bc284d4`.
Raw records: `artifacts/continuation_stability_20261008.yfoqGY/`.
Read-only analysis: `scripts/analyse_continuation_stability.py`.
Tracked combined result: `docs/results/continuation_stability_20261008.json`.
The manifests bind the source, Python runtime and per-scenario protocol. Raw
draws, failed-attempt fields, support tables and integration audits are preserved.

The 12 new targeted tests, 62 continuation-related tests, three default baseline
pins and 23 documentation tests pass. The final full-suite result and archive
checksum are recorded in the completion section below.

### Completion verification

The full current suite passes: **1,194 tests in 646.459 seconds**. The operational
layer audit completes and remains SILENT, with retraining disabled. Source and
raw artifacts are archived outside Git; no existing file was removed.

- Source archive:
  `/Users/dongli/Documents/TreatmentRx-archives/continuation-stability-source-fc218aa.tar.gz`
  SHA-256: `ed9112d1fdb4dc4cc75b0c47fa918cee39386b5cd38f82fe3ffc9f89f266ca1f`.
- Raw results, manifests, logs and audit archive:
  `/Users/dongli/Documents/TreatmentRx-archives/continuation-stability-20261008-fc218aa.tar.gz`
  SHA-256: `ebc28dec6ec06a5f3a9dcf0a187b3203d79041441e252a48a572998cb206f2b2`.

Archive verification compares every regular task file byte-for-byte with its
original. macOS metadata entries are separate from scientific files. The source
snapshot is the prespecified implementation commit; final analysis/report files
are tracked separately in Git. All original run directories remain available.
