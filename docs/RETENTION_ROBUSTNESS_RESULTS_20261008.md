# Retention robustness: implementation, evaluation and next priorities

The requested unblocked priorities are complete: a prespecified five-world
retention stress screen, local-support and penalty checks, a new stage-zero
numerical candidate, and a regression check on the previously failing profiles.
Clinical choices, external data access, serving promotion and confirmation remain
on hold. The professor email was not sent.

## Main conclusion

**Precision gains do not survive every structural assumption.** In the
within-group heterogeneity world, hard grouping narrows intervals but achieves
only **8.3% family coverage**, compared with **95.8%** for full logistic.
Auxiliary data with incompatible follow-up and omission of stage dependence
also reduce coverage despite useful RMSE/width gains. Do not select a model by
coverage, RMSE or interval width alone, or promote hard grouping from its
favorable-world result.

The separate joint-path integration candidate resolves the observed numerical
refinement failures on the evaluated histories. It does not repair statistical
misspecification or create support in sparse histories.

## What was implemented

- Explicit synthetic retention worlds: matched baseline, within-group arm
  heterogeneity, stage-dependent retention, auxiliary case mix and auxiliary
  follow-up shift. The default cohort is unchanged, checked by exact equality.
- A validated research dropout callback and reference-world identity. References
  always describe the target population, not the auxiliary source. Analytic
  checks independently verify the specified log-odds changes and recursion.
- A v5 worker protocol preserving shared-backbone refits, separate retention
  fits, patient-bootstrap accounting, target compatibility and durable records.
- Read-only analysis retaining all candidates, failed-attempt denominators,
  per-arm probability errors, original prediction checks and reference-band
  sensitivity of recommendation labels. Missing metrics cannot become a win.
- Joint-path stage-zero quadrature, finer patient-deduplicated terminal support,
  terminal penalty sensitivity, and checks on historical failed profiles.
- An unsent clinical/data-custodian decision sheet covering target semantics,
  follow-up windows, stage dependence, grouping, transportability and overlap.

See `RETENTION_ROBUSTNESS_PROTOCOL_20261008.md`, frozen with package source in
commit `4e26eee` before new results, and `RETENTION_DATA_REQUIREMENTS_20261008.md`.
The historical numerical addendum is explicitly labeled as a later, selected
regression; it is not represented as prospective validation.

## Completed experiment and denominators

Each world has eight independent datasets, N=800 policy training, N=800 main
estimation, N=3,200 independent auxiliary retention patients with a nested first
800 subset, three complete assessment trajectories and 40 bootstrap draws.
Seven candidates retain the previous fixed specifications. There is no candidate
selection or assessment-based retuning. The policy is externally trained and
frozen inside each bootstrap.

All **40 workers**, **280 candidate point fits**, and **11,200 candidate bootstrap
evaluations** completed without failure. The candidates share **1,600 freshly
refitted bootstrap backbones**, not 11,200 independent datasets/backbones.
All 1,680 requested method/profile/stage intervals are available.

There are **24 requested stage-1 profiles per method per world**, clustered in
eight datasets. Family coverage refers to all 15 unordered action-pair intervals
at one profile/stage. It is not simultaneous coverage across all patients,
methods or scenarios. The small number of independent replications and B=40
make this a stress screen, not calibration acceptance. The prior v4 used B=80;
therefore a fresh matched baseline was included. Different worlds use independent
seed blocks; cross-world comparisons are descriptive, not paired interventions.

## Stage-1 results

The table shows the main-cohort full logistic comparator, hard grouping, and
independent N=3,200 auxiliary fit. All seven candidates, including complete
follow-up (a different target), linear retention, shrinkage and auxiliary N=800,
are retained in `docs/results/retention_robustness_v5_20261008.json`.
Width is median interval **half-width**. Coverage MCSE uses dataset clusters.

| World | Retained-value model | Contrast RMSE | Family coverage (MCSE, pp) | Half-width | Recommendations / 24 |
| --- | --- | ---: | ---: | ---: | ---: |
| Baseline | Full logistic | 0.02516 | 95.8% (4.17) | 0.05253 | 5 |
| Baseline | Hard grouped | 0.01325 | 91.7% (5.46) | 0.03559 | 8 |
| Baseline | Auxiliary N=3,200 | 0.01179 | 95.8% (4.17) | 0.03461 | 8 |
| Group violation | Full logistic | 0.02531 | 95.8% (4.17) | 0.06096 | 9 |
| Group violation | Hard grouped | **0.03480** | **8.3% (5.46)** | **0.03627** | 8 |
| Group violation | Auxiliary N=3,200 | 0.01456 | 100% (0 observed) | 0.04237 | 11 |
| Stage shift | Full logistic | 0.02621 | 70.8% (9.83) | 0.05345 | 4 |
| Stage shift | Hard grouped | 0.01807 | 75.0% (8.33) | 0.03870 | 8 |
| Stage shift | Auxiliary N=3,200 | 0.01627 | 79.2% (10.80) | 0.03746 | 8 |
| Auxiliary case mix | Full logistic | 0.01599 | 95.8% (4.17) | 0.05058 | 7 |
| Auxiliary case mix | Hard grouped | 0.01219 | 100% (0 observed) | 0.03678 | 9 |
| Auxiliary case mix | Auxiliary N=3,200 | 0.01206 | 95.8% (4.17) | 0.03708 | 9 |
| Auxiliary follow-up shift | Full logistic | 0.02286 | 91.7% (5.46) | 0.05372 | 7 |
| Auxiliary follow-up shift | Hard grouped | 0.01392 | 95.8% (4.17) | 0.03935 | 8 |
| Auxiliary follow-up shift | Auxiliary N=3,200 | 0.01998 | 79.2% (8.77) | 0.04474 | 7 |

A zero estimated MCSE when every sampled dataset covers is **not** certainty
about true coverage. No candidate made an observed below-margin recommendation
in this small screen, including the misspecified grouped model. Its eight
recommendations in the group-violation world do not validate its severely
miscalibrated pairwise intervals. Errors can involve nonleading alternatives;
abstention and a favorable small recommendation sample do not establish safety.
No clinician fallback actions or complete-system clinical value were observed.

## Original predictions: successes and failures preserved

1. **Group-violation prediction met.** Grouping's value RMSE is 37.5% higher
   than full logistic and coverage is 87.5 percentage points lower. This is
   strong evidence against an unconditional hard-sharing assumption in this
   fictional world, not an estimate of real drug-specific heterogeneity.
2. **Auxiliary-follow-up prediction only partly met.** Predicted RMSE
   deterioration of at least 20% did not occur: the large auxiliary model's
   value RMSE is **12.6% lower** than main full logistic. Predicted narrower
   intervals did occur: half-width is **16.7% smaller**. Nevertheless coverage
   falls by 12.5 points. Probability-probe RMSE is 0.13667 versus 0.09228, with
   mean signed retention error -0.11269 versus -0.01331. Improved value-contrast
   RMSE can coexist with worse absolute probability accuracy and miscalibration.
3. **Case-mix-versus-follow-up prediction met descriptively.** Auxiliary-large
   value RMSE ratios against main full logistic are 0.7545 under case mix and
   0.8741 under follow-up shift; probability RMSE ratios are 0.4188 and 1.4811.
   These independent worlds do not form a paired causal experiment or prove
   real-world transportability.
4. **Stage-shift probability prediction not met.** Full-logistic fixed-grid
   probability RMSE increases **10.6%**, short of the predicted 20%. Its family
   coverage nonetheless falls from 95.8% in the fresh baseline to 70.8% here.
   The large auxiliary model remains at 79.2% coverage and has mean signed
   probability error +0.05408. Stage pooling warrants a targeted correction
   study, not a retrospective change to the prediction or a claim that all
   error is explained by this one nuisance model. Target-world changes also
   change observed-history selection and can interact with weight/transition fits.
5. **Terminal identity check met.** All **432,000** common terminal bootstrap
   contrasts agree exactly across candidates within a world. This verifies
   multiplier-only comparison wiring, not correctness of the terminal model.

The 576 probability probes per method/world are correlated fixed design points
(responses 0.3, 0.5, 0.7 and 0.9), not independent patients or the actual response
distribution. Per-arm breakdowns are saved. The analysis additionally checks
recommendation labels over the recorded reference error bands; none of the
observed stage-1 recommendations straddles the minimum-benefit margin. This
descriptive sensitivity check was added after the baseline became available;
it does not alter the original hypotheses or repair interval calibration.

All reference precision checks pass. None of 1,680 integration-resolution checks
exceeds 0.001; the maximum 256-to-1,024-node contrast change is 0.0004624.
Terminal family coverage ranges from 87.5% to 100% across these small worlds.
Neither numerical agreement nor a favorable terminal world clears inference.

## Stage zero and support

See `STAGE_ZERO_NUMERICAL_RESULTS_20261008.md` for the complete separate study.

- Fresh diagnostic: eight target/profile checks; the 16-node nested rule exceeds
  the budget in four. Joint-path 1,024-to-4,096 and shifted-rule comparisons
  all pass, with maximum difference 0.0001223.
- Historical regression: all six original point fits/policy identities reproduce
  exactly; all 12 method/profile refinement checks pass, maximum 0.0001470.
  No historical bootstrap was repeated. This is selected numerical regression,
  not fresh validation or correction of nonlinear transition misspecification.
- Finer terminal histories contain as few as **three distinct patients** in
  the fresh N=800 cohorts. No tested cell is empty or endpoint-only. Terminal
  ridge sensitivity is small on the four assessed histories, but does not
  establish adequate local information or overturn old one-patient failures.

## Current layers and implementation boundary

| Layer | Current state | Remaining requirement |
| --- | --- | --- |
| 1. Data | Default ingestion/cohort pins unchanged; review sheet prepared | Approved dropout/window definitions, source comparability, real authorized cohort |
| 2. Estimation | Robustness worlds and joint-path candidate implemented and evaluated | Stage-aware retention, auxiliary calibration and local support; no hard-group promotion |
| 3. Decision | Target-compatible scoring and simultaneous lower-bound rule unchanged | Calibrated intervals under a reviewed target, MCID/error criteria and full fallback evaluation |
| 4. Safety | Audit unchanged; no clinical deployment | Synthetic fixtures do not establish observed harm prevention |
| 5. Explanation | Audit unchanged; no persona-derived treatment scores | Evidence/governance requirements remain separate from estimation |
| 6. Feedback | Raw attempts, failures, predictions and numerical checks retained | SILENT gate remains; no independent confirmation or model-learning-process inference |

The intervals remain conditional on a frozen continuation policy. They do not
represent an individual's counterfactual treatment effect, a realized-response
prediction interval, or uncertainty from selecting/learning a policy. All six
serving-layer audit sections match the previous audit exactly; only cross-cutting
runtime measurements differ. No fitted research candidate was promoted.

## Next implementation priorities, based on these results

1. **Stage-aware retention first.** Add an explicit stage/risk-window input
   rather than leaking a future event into the covariates. Prespecify a small
   stage-intercept model and a partially pooled stage-by-response candidate,
   retaining unpooled-action/full-logistic and fixed-shrinkage controls. First
   change the multiplier alone; separately ablate stage-aware observation
   weights so their effects are not conflated. Refit every affected component
   within patient bootstraps and assess both stages, tails, width and coverage.
2. **Target-population calibration of auxiliary models.** Compare direct
   target fitting with auxiliary borrowing plus target-labeled stage/site
   recalibration. Use a new protocol and new development seeds. Include source
   incompatibility and small calibration samples; re-estimate calibration in
   each bootstrap and jointly resample components sharing main-cohort patients.
   More patients and covariate balance alone do not establish comparability.
3. **Do not promote hard grouping.** Keep it as a sensitivity/negative-control
   candidate. Clinical rationale plus observed heterogeneity/transport evidence
   is needed before structural equality can be assumed. If pooling is revisited,
   compare soft arm deviations with full-action models under violated assumptions;
   do not tune the grouping on these consumed assessments.
4. **Then qualify whole-horizon inference.** Expand joint-path numerical checks
   around frozen-policy switching boundaries and low-support histories, set a
   reproducible numerical rule, and use that same rule in every bootstrap.
   Retention-only data cannot increase outcome/transition support. Numerical
   success is not permission to bypass these statistical checks.
5. **Clinical review and confirmation remain separate gates.** Resolve the
   dropout target, time windows, paper question and acceptable error/abstention
   criteria. Obtain authorized aggregate feasibility information before any
   patient-level extract. Freeze one reviewed procedure before using the still
   untouched confirmation block 203010081. No email or data request was sent.

## Verification and provenance

The full regression run exercised **1,224 tests** in 1,591.313 seconds. Its only
failure was the stale documented count (1,213 versus 1,224) after adding 11 tests.
That documentation was corrected and all **23 documentation tests passed** on
rerun. There were no code-test failures. The original log is preserved rather
than rewritten to say the initial full run passed. Numerical/retention tests,
baseline pins and reference checks also passed separately; analysis checks cover
missing metrics and reference-margin orientation.

- Frozen package/protocol checkpoint: `4e26eee`.
- Package-source SHA-256:
  `105b5929b04e6a3ec3ec2e1fa258d4351f218518a674426f65d2d465e9d605d3`.
- Raw stores, logs and serving audit:
  `artifacts/retention_robustness_20261008.G00JPp/`.
- Final v5 analysis: `docs/results/retention_robustness_v5_20261008.json`.
  SHA-256 `e55f6c65f2481fb6928e259e897a945585e8f4de5bd4e0a56db9e35bf61994bf`.
- Read-only reproduction: `scripts/analyse_retention_robustness.py`; an independent
  analysis rerun matches the tracked JSON byte-for-byte, without refitting.
- Intermediate `*_analysis.json` files in the raw directory use the older v4
  helper for descriptive inspection; only the final v5 analysis adjudicates
  the v5 predictions.
- Source archive:
  `/Users/dongli/Documents/TreatmentRx-archives/retention-robustness-source-4e26eee.tar.gz`,
  SHA-256 `dfa7e29370f4070c385ead3c78048cc41a81876ee2a4c245b1dadb61f853164c`.
- Raw archive (all 77 regular files verified byte-for-byte against originals):
  `/Users/dongli/Documents/TreatmentRx-archives/retention-robustness-v5-20261008-4e26eee.tar.gz`,
  SHA-256 `cb7e34bb2aa192f67c907111afee2491fbecb6fce34f0b7a01aa9e1422604fc8`.

All new blocks are now consumed development data, not future confirmation.
Original artifacts, reports, drafts and files are retained.

## Follow-up checkpoint (2026-10-09)

The recommended stage-awareness and target-calibration comparisons are completed
in `STAGE_RETENTION_RESULTS_20261009.md`. Calibration helps under the declared
auxiliary log-odds shift; adding stage terms to the main cohort misses its
value-accuracy prediction. Terminal interval calibration remains unresolved.
The newer report defines the next priorities without replacing this study's
original results, predictions or provenance.
