# Retention review and precision experiment

Review scope: changes from `f2e4dab` through Claude's `1a7c8a8` and `d9741a0`,
the retention diagnosis and its raw artifacts, the affected estimation and
feedback paths, and the unchanged operational layer audit. All documentation
is English. The professor email remains unsent; all clinical gates stay closed.

Follow-up completed: `RETENTION_ROBUSTNESS_RESULTS_20261008.md` tests grouping,
stage dependence and auxiliary transport; `STAGE_ZERO_NUMERICAL_RESULTS_20261008.md`
records the numerical/support checks. The favorable results below are retained
as historical evidence, not an endorsement of hard grouping under misspecification.

## Review findings and implemented corrections

| Finding | Evaluation | Action |
| --- | --- | --- |
| Retention diagnosis numerics | Verified against raw records: all 6,400 v3 bootstrap fits retained; stage-1 RMSE and coverage reproduce | Preserve every historical result and its seed block |
| Insufficient-data logistic fallback | New research class silently returned certain retention when it could not fit | Raise explicitly; no alteration of the default serving weight model |
| External multiplier validation | A callback could return a finite value outside [0,1] | Reject invalid probabilities during integration |
| Variance-only causal interpretation | Oracle substitution removes bias and sampling error together | Qualify diagnosis and unsent email; pooling/more-data tests are needed |
| Logistic model dismissed on coverage | RMSE improved modestly while intervals widened; coverage alone cannot declare a wrong repair | Retain joint accuracy, width, coverage and recommendation evaluation |
| RMSE uncertainty wording | A 7% gain with a roughly 4-point jackknife SE is about 1.75 SE from no gain, not within one | Correct prose; preserve ratio and SE |
| Coverage change attributed to seeds | The two screens also changed bootstrap draws from 40 to 80 | Treat it as a different development design, not an isolated seed effect |
| Clinical grouping language | The synthetic low-burden remainder is not an oral-drug category | Require an explicit versioned map; label grouping simulation-only, not clinically approved |
| Reason-for-leaving predictors | Future reasons could leak the outcome; synthetic labels add no independent information | Exclude them; add dated ascertainment and permissible-use requirements |
| Seed protection | Equality with one starting seed misses overlapping worker ranges | New protocol checks requested range overlap against protected blocks |

Claude's principal recommendation is sound: study retention estimation before
spending a larger calibration budget on stage 0. Its stronger statements that
the link does not matter, that variance is the isolated cause, or that a wider
logistic interval is an incorrect repair are not established by v3. Original
predictions remain as written; post hoc accuracy findings are labeled as such.

The v3 tracked summary is byte-identical to its saved summary, SHA-256
`ac0f6905a5ff80ba1e3927f17c871098ef93147460ac05185fd60b59a34a41f8`.
The updated diagnosis links forward without replacing failed/consumed studies.

## New implementation

`estimation/retention_precision.py` implements observed-data logistic
multipliers with either unpooled action deviations, fixed ridge shrinkage of
those deviations, or explicit group sharing. It uses a declared three-stage
horizon, patient-level support checks, return/loss accounting, a damped Newton
fit and inspectable diagnostics. Penalties are fixed before evaluation; this is
not Bayesian model averaging or post-selection inference.

The v4 runner shares one fitted reward/transition/censoring-weight backbone
across candidates. Each bootstrap rebuilds that backbone and every fitted
retention multiplier. Separate model caches prevent candidate cross-talk.
An independent auxiliary cohort contributes only to retention: its small subset
has 800 patients and its large version 3,200. Both are patient-bootstrapped, not
treated as known nuisance estimates. No true probability enters a fitted model.

The new protocol increases integration resolution from 128 to 256 nodes and
audits against 1,024; the scientific targets, minimum benefit, failure rule,
reference and 15-pair family remain unchanged. The known-probability audit is
feedback-only at a fixed response grid, not a population-weighted calibration
claim. Every method retains the same 0.05 prediction floor in this comparison,
with its binding count reported. This is an experimental control, not approval
of flooring all future clinical probability models.

See [the prespecified protocol](RETENTION_PRECISION_PROTOCOL_20261008.md) and
[the data collection requirements](RETENTION_DATA_REQUIREMENTS_20261008.md).
Implementation and protocol were committed as `9f72bad` before new seed results.
The confirmation block remains uninspected; no default serving estimator changed.

### Interpretation boundaries

These intervals quantify estimation uncertainty in conditional expected value
contrasts under a frozen continuation policy. They are not prediction intervals
for one person's response/return event or identified individual counterfactual
treatment effects. Bootstrap fitting is conditional on the externally trained
policy; uncertainty for an adaptive model-selection or policy-learning process
is a different target and is not supplied by this experiment.

Family coverage is averaged over simulated assessment histories and independent
dataset replications, not guaranteed uniformly over every history. A pooled
standardized-error SD near one does not establish well-behaved tails, local
calibration, or simultaneous coverage by itself. Rare-history support and the
stage-0 numerical failures remain relevant even if the new average results
improve. More accurate probabilities in this same-population simulation also
do not establish transportability to a real auxiliary cohort.

## Evaluation and next priorities

The fresh block 203310081 completed all **20 independent dataset replications**.
Each uses 800 policy-training patients, 800 main estimation patients, an
independent 3,200-patient retention cohort (with a nested first-800 subset), five
assessment trajectories and 80 patient bootstrap draws. All **11,200 requested
candidate bootstrap evaluations** completed without failed fits or workers.
These share 1,600 freshly refitted bootstrap backbones; they are not 11,200
independent datasets or separately fitted copies of the same backbone.

There are 100 requested stage-1 assessments per method. All have available
intervals. Coverage MCSE is computed over the 20 independent datasets, not over
the 1,500 correlated arm-pair contrasts.

| Candidate | Stage-1 value-contrast RMSE | Family coverage (MCSE, percentage points) | Median interval half-width | Stage-1 recommendations / 100 |
| --- | ---: | ---: | ---: | ---: |
| Complete-follow-up anchor, different target | 0.00921 | 94% (3.28) | 0.02637 | 29 |
| Retained, existing linear multiplier | 0.02170 | 84% (4.72) | 0.05001 | 14 |
| Retained, full logistic | 0.02152 | 89% (4.47) | 0.05129 | 16 |
| Retained, shrunk logistic | 0.02020 | 90% (4.23) | 0.04827 | 18 |
| Retained, synthetic grouping | **0.01402** | **95% (3.52)** | **0.03754** | **24** |
| Retained, independent N=800 | 0.01918 | 95% (1.99) | 0.05086 | 17 |
| Retained, independent N=3,200 | **0.01374** | **93% (3.00)** | **0.03729** | **20** |

No candidate made an observed below-margin recommendation in this sample.
That does not establish zero error risk, and overlapping recommendations across
methods must not be counted as independent safety observations. Stage-1
abstention remains 76% for grouping and 80% for the larger independent cohort.
No clinician-led fallback was observed or assigned an invented treatment value.

### Predictions against the complete results

- **P1: predicted magnitude not met, but not refuted by its stated rule.** Fixed
  shrinkage reduces value RMSE by 6.2% and pooled median half-width by 5.9%,
  short of the predicted 10% for both. The paired RMSE ratio is 0.9383 with
  exploratory dataset-jackknife SE 0.0187. This does not support calling a
  small ridge adjustment the decisive repair, nor tuning its penalty on these
  now-consumed assessment outcomes.
- **P2: met in the favorable synthetic structural case.** Grouping reduces RMSE
  by **34.9%** and pooled median half-width by **26.8%** versus full logistic,
  with 95% family coverage. The RMSE ratio is 0.6513 (jackknife SE 0.0373).
  Paired coverage gain is six percentage points (MCSE 2.94). The map is known
  to match the generator's structure; this is not clinical validation of a
  burden/route grouping or evidence it remains safe when that structure fails.
- **P3: met.** Increasing the independent retention cohort from 800 to 3,200
  reduces fixed-grid probability RMSE by **50.9%**, value RMSE by **28.3%**, and
  pooled median half-width by **26.7%**. The value RMSE ratio is 0.7168
  (jackknife SE 0.0399); probability RMSE ratio is 0.4912 (SE 0.0619).
  Coverage changes from 95% to 93% despite improved error and precision. This
  again shows why coverage alone cannot rank candidates. The same-population
  auxiliary-cohort transport assumption remains untested in real data.
- **P4: met.** All terminal point summaries agree, and **720,000 common
  successful bootstrap terminal contrasts agree exactly**. Weights remain
  shared. Tests verify that true probabilities and future reason labels do not
  enter fitted retention models.

The pooled median width ratios above are the prespecified descriptive width
endpoint. The saved analysis also reports ratios of mean dataset-level median
widths with exploratory jackknife SEs; these are distinct summaries and their
SEs must not be attached to the pooled medians.

### Direct probability accuracy and information support

| Retention model | Probability probe RMSE | Mean signed probability error |
| --- | ---: | ---: |
| Linear | 0.08876 | +0.01690 |
| Full logistic | 0.08731 | -0.00699 |
| Shrunk logistic | 0.08273 | -0.00141 |
| Synthetic grouping | 0.05748 | -0.00283 |
| Independent N=800 | 0.08537 | +0.00154 |
| Independent N=3,200 | 0.04193 | -0.00391 |

Each row evaluates 2,400 correlated design probes: fixed responses 0.3, 0.5,
0.7 and 0.9 across assessment histories/actions. They are **not** sampled from
the actual conditional response distribution and are not 2,400 independent
patients. Group/response breakdowns are saved in the JSON analysis. The 0.05
floor binds at one full-logistic probe and none of the other candidates' probes;
this does not rule out binding at unassessed histories.

The 800-patient main cohorts contain 154–187 observed losses; auxiliary cohorts
contain 147–189 at N=800 and 646–726 at N=3,200. Grouping reduces coefficients
from 17 to nine. These are descriptive information counts, not proof of a
universal events-per-parameter rule. Point-fit Newton iterations range from
six to eight across these candidates.

The smallest original transition action/prior-history cell contains nine
independent patients. The largest empirical 80-draw omission union bound is
0.00939. Approximate Wilson-based omission-planning entry N has median 1,622.5
and maximum 2,886. These remain **simulation support diagnostics**, not clinical
recruitment requirements or sufficient precision targets. Additional retention
patients do not increase the main cohort's outcome/transition support.

### Numerical checks and unresolved inference

All reference contrasts satisfy their precision budget. None of the 1,400
method/profile assessments exceeds the 0.001 integration-resolution budget
when increasing 256 to 1,024 nodes; the largest difference is 0.0005334.
This is a resolution comparison, not a rigorous absolute integration-error bound.
Stage 0 is not covered by this result.

The common terminal model has RMSE 0.01651 and family coverage **92%** (MCSE
4.21 percentage points). Thus neither the new retention fits nor one stage-1
95% result establishes uniform calibration across stages. Full logistic had
97% stage-1 coverage in v3 but 89% here; do not promote a method on the basis of
one small development block. The present study also changes node resolution
relative to v3, so comparisons across studies are not controlled interventions.

## Current agent layers

| Layer | Current state after this implementation | Remaining boundary |
| --- | --- | --- |
| 1. Data | Existing temporal/reconstruction guards unchanged; retention collection specification added | No real cohort; clinical definition of return, loss and end of benefit still pending |
| 2. Estimation | Seven research procedures evaluated; shrinkage/grouping/auxiliary-data seams and fail-closed checks implemented | No serving promotion; grouping/transport assumptions and local support require validation |
| 3. Decision | Stage-specific target compatibility and simultaneous lower-bound decision rule unchanged | MCID/error criteria need review; marginal simulation coverage is not patient-level certainty |
| 4. Safety | Existing synthetic safety audit unchanged | Limited fixtures and illustrative clinical rules are not observed-harm validation |
| 5. Explanation | Deterministic explanations and memory/score separation unchanged | Communication profiles and evidence governance remain separate work; no probability inferred from persona text |
| 6. Feedback | Complete requested-denominator records, independent development block and numerical audits retained | SILENT gate remains closed to advancement; no independent confirmation or real clinician fallback outcomes |

## Recommended next moves, in priority order

1. **Test probability-model robustness before choosing a winner.** Prespecify
   within-group arm differences, stage-dependent retention and auxiliary-cohort
   population/follow-up shifts. Compare the grouped and larger-cohort candidates
   with full logistic on probability error, conditional value error, width,
   availability, false recommendations and coverage. Do not assume a favorable
   known synthetic grouping or same-population auxiliary sample will transport.
2. **Obtain scientific decisions and assess data feasibility.** Ask reviewers to
   define dropout semantics, the return window and whether any grouping is
   defensible; use the aggregate-first data specification. More comparable
   retention data is supported by this simulation, but N=3,200 is not an
   approved recruitment requirement. The email is still unsent.
3. **Return to local support and stage 0.** Retention precision does not solve
   sparse reward/transition histories. Recheck endpoint-only cells and penalty
   sensitivity, then qualify sufficiently resolved stage-0 integration before
   a whole-horizon coverage study. The prior stage-0 numerical misses remain.
4. **Freeze one reviewed procedure before confirmation.** Specify whether the
   paper concerns a frozen policy or the policy-learning/selection process,
   choose the scientific target and error criteria, and repeat every applicable
   learning/selection step in the evaluation. Keep confirmation block 203010081
   untouched until then. Do not choose the clinical estimand because one target
   is easier to estimate.

## Software and serving verification

The full current suite passes: **1,213 tests in 1,051.142 seconds**. Twelve new
precision tests cover derivatives, shrinkage, exact grouped sharing, independent
support, oracle/reason-label exclusion, sparse-fit refusal, invalid probabilities,
iteration failure, seed overlap, shared-backbone identities and a real small
worker. The prior seven retention-diagnosis tests, three baseline pins and
23 documentation tests also passed separately.

The fresh serving audit matches every prior layer section exactly; only its
cross-cutting timing measurement is excluded from equality. Thus these changes
do not improve or worsen served performance yet. In particular, the existing
served uncertainty limitations remain, the safety fixture is not clinical harm
validation, the feedback gate is SILENT, retraining is disabled, and no real
patient cohort or clinician fallback outcomes have been obtained.

## Reproducibility and preserved artifacts

- Frozen implementation/protocol: `9f72bad`; interpretation and analysis update:
  `9a425bb`. Subsequent result prose does not change the study source.
- Source fingerprint:
  `2c914cafa6f8a0d853229100114f70981a1f1331524f13cfa7d0b8dbfa7bd923`.
- Raw worker store, manifest, summary, logs and layer audit:
  `artifacts/retention_precision_20261008.PyhRsO/`.
- Read-only analysis: `scripts/analyse_retention_precision.py`. Repeating the
  analysis produces a byte-identical tracked result without refitting models:
  `docs/results/retention_precision_v4_20261008.json`, SHA-256
  `15e8d599076f1d12a5b9f87c04fc7085b2973979ead2a2874f944708bbffb073`.
- Source archive:
  `/Users/dongli/Documents/TreatmentRx-archives/retention-precision-source-9f72bad.tar.gz`,
  SHA-256 `5d8c9a385295be2248cb01c62205743bcf29d34112003fd6ef75afb3d3f207e8`.
- Raw-result archive:
  `/Users/dongli/Documents/TreatmentRx-archives/retention-precision-v4-20261008-9f72bad.tar.gz`,
  SHA-256 `ac8e6c5a8e157ac8a20e739952809d4de7686f1110388ba9f3a4b7483c6e8cc1`.

All 25 regular task files in the raw archive were checked byte-for-byte against
their originals. Original directories, prior results, source files and email
drafts are retained. No email, external access request, push or clinical
deployment was performed. This development block is now consumed; it cannot
be relabeled as confirmation.
