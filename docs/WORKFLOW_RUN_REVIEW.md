# End-to-end workflow review — 27 September 2026

## What was run

Both workflows were exercised: the existing six-layer RA research agent and the
new fictional-dose study. These are **synthetic experiments**, not clinical
validation. Existing uncommitted work was preserved.

```bash
PYTHONPATH=src python3 -m treatmentrx.cli demo
PYTHONPATH=src python3 -m treatmentrx.cli audit
PYTHONPATH=src python3 -m treatmentrx.cli regimens --patients 360 --seed 20260927 --bootstrap 20 --output artifacts/workflow_run_dose_case.html
PYTHONPATH=src python3 -m treatmentrx.feedback.workflow_run --study artifacts/workflow_run_dose_case.model.json --output artifacts/workflow_run_audit.json
PYTHONPATH=src python3 -m unittest discover -s tests
```

The earlier seed-42 report was retained. The new seed was selected before viewing
its results. Because this is continuing software development with a known
simulator, even a patient-disjoint held-out split is not independent external
validation. No selection thresholds were adjusted after inspecting this run's
final-test outcomes.

## Reproduced problems and fixes

1. **Invalid schedules resolved as valid exposures.** A frequency of −1 divided
   by a period of −1 produced a positive daily frequency. Numeric components are
   now independently checked before conversion; booleans, fractional FHIR
   frequency values, nonfinite and nonpositive components are rejected.
2. **Malformed route coding crashed ingestion.** Null/non-object coding entries
   now produce an unresolved exposure with a reason, rather than a `TypeError`.
3. **Equivalent action IDs differed by Python numeric type.** A 5 mg action and
   an otherwise identical 5.0 mg action received different hashes. Numeric ID
   serialization is now canonical, preserving the existing catalog IDs. Invalid
   duration values are also rejected.
4. **Supply was assigned to unrelated prescriptions.** The old adapter attached
   all dispenses inside a date window to each overlapping order. Attribution now
   requires an explicit order reference or exactly one same-drug/time match.
   Ambiguous records remain preserved but do not establish a switch or adherence.
   Cross-drug substitution tests now contain the explicit order link they require.
5. **Stage types were inconsistent.** `True` was treated as stage 1, whereas 0.0
   passed the range check then failed as a list index. Only integer stage indices
   inside the declared horizon are now accepted.
6. **Policy evaluation depended on dictionary order.** Reversing the library
   changed a frozen policy's value by approximately 0.00514 on the reproduction
   cohort because the first dictionary entry supplied its nuisance model. That
   model is now selected by a declared algorithm/feature ordering and recorded
   by ID. Reordering the registry produces identical evaluation output.
7. **Adequate pointwise probabilities could mask inadequate sequential support.**
   Policy selection now also checks aggregated OOF sequential effective sample
   size and propensity convergence. A zero-supported-path candidate cannot win
   merely through outcome-model extrapolation. The ESS threshold of 10 is an
   explicitly synthetic screening rule, not a validated clinical power target.
8. **Benchmark fallbacks were not visible in the trace.** Fixed-regimen benchmark
   policies can use a prespecified low-dose fallback when their requested action
   is infeasible. The requested/actual actions and reason are now reported and
   evaluation counts fallback decisions. This is not treatment authorization.
9. **Artifact and reporting checks were incomplete.** Loaders now verify registry
   consistency, frozen weights, nonempty/disjoint partitions, preprocessing
   validity and bootstrap library identity. Non-HTML report destinations are
   rejected to prevent HTML/JSON output collisions. Terminal-outcome diagnostics
   are now available for every model rather than an unlabeled first model.
10. **Some audit wording overstated evidence.** Positive synthetic estimates no
    longer imply independent validation or that a fitted outcome model proves
    identification. The diagnostic assumptions are stated explicitly.

Fifteen new regression tests cover these fixes, supplementing the 31 dose-study
tests and the existing layer tests. **All 781 tests passed** (339.9 seconds).
The focused 15-test fixes suite, 31-test dose suite and 59-test data-layer suite
also passed separately. `git diff --check` was clean. The HTML and JSON artifacts
were generated from the fitted models; no browser-rendering claim is made.

## Current state of each layer

| Layer | Observed state | Remaining gap | Best next action |
|---|---|---|---|
| 1. Data and history | RA ingestion recovered stage counts and visit intervals for all 40 audit patients. Structured doses survive stage construction. Supply attribution and malformed-input checks are hardened. | Clinical timestamps, dose changes, adherence, lab freshness and longitudinal endpoints are not validated on a real cohort. The fictional and RA schemas remain separate. | Write one versioned longitudinal cohort contract and a source-to-action mapping protocol before connecting real data. |
| 2. Estimation | All 16 dose-aware variants fit. This run selected stage-specific weighted learning with history features. The legacy worst terminal blip parameter error was 0.0251 on its simulator. | The winner changes across outer folds and resamples. A model's Q-function uses its own future policy; observed prediction performance alone does not validate another policy's effect estimates. | Add policy-specific/common-continuation fitted evaluation with explicit estimand compatibility; retain mandatory adjustment variables. |
| 3. Decision and uncertainty | The RA simulation returned 13 recommendations and 107 equipoise results among 120 cases; all 13 matched that simulator's oracle. The dose workflow remains review-only. | This selected subgroup is not proof of broad accuracy. Selection-aware simultaneous treatment-effect intervals are still unvalidated. | Benchmark the full minimum-benefit rule under repeated simulated datasets, near ties and weak support before enabling decisions. |
| 4. Safety | The RA audit detected all 12 expected removals across 20 labeled cases, with no false removals or publication violations. Dose constraints apply in learning and final proposals. | Rules and doses remain illustrative. These tests do not establish clinical safety, and only one legacy case directly removed its leading arm. | Broaden adversarial leader-removal cases; obtain clinician-approved dose/combination/monitoring rules before using clinical actions. |
| 5. Agent explanations | Legacy attribution checks matched the source model in all 30 evaluated cases; no PHI leaks were found in 31 scanned cards. Dose reports show explicit regimens, model IDs, support and fallback reasons. | The legacy `recommend`/`calibrated` terminology and the dose workflow's review-only contract can be confused by downstream consumers. | Unify the output schema: research candidate, statistical decision, clinical authorization, and distinct uncertainty types. |
| 6. Feedback and governance | Legacy retraining and advancement to shadow mode remain blocked. Dose artifacts reload without fitting and reproduce their decisions. | No observed human response to abstention, real adherence/outcomes, or prospective validation exists. | Collect a prospective shadow dataset only after data/protocol approval; evaluate the complete human-agent policy, not the candidate policy alone. |

## Dose-study results and how to read them

- Development: 216 patients; calibration diagnostics: 72; final test: 72.
- Selected implementation: `dwols_stage:history:8e00353087`.
- OOF sequential ESS: **35.53**; 54 development trajectories matched its full
  fitted-fold policy. The OOF selection score is not a post-selection confidence
  lower bound.
- Final-test estimated cumulative utility: **1.0965**, descriptive SE **0.0276**.
  Sequential ESS was **13.11**, with **18/72** matching trajectories. No raw
  propensity violations were detected. This is still a small information base.
- Nested selection-procedure estimate: **1.0619**. Outer folds selected two
  different Q-shared feature sets and the prespecified reference benchmark;
  selection is not resolved robustly by this experiment.
- Selected model terminal observed-action RMSE: **0.0586**. This is neither
  counterfactual calibration nor treatment-effect interval coverage.
- Example-patient selection across 20 full-procedure resamples: low-dose A **2**,
  high-dose A **15**, B **3**. A count of 15/20 is not a 75% probability that the
  high-dose action is causally optimal. Twenty draws are a smoke/stability study,
  not enough to calibrate tail probabilities.
- Eight end-to-end scenarios passed all asserted invariants; eleven invalid
  inputs were rejected. These checks cover both stages, reduced renal function,
  elevated toxicity, extrapolation, missing covariates and invalid stage types.
- Every dose scenario remained review-only, with no authorized treatment.

## Recommended next move, in order

**The next development milestone should be a prespecified uncertainty and
decision-rule validation study, not another expansion of the algorithm list.**

1. Unify action/estimand/output contracts across the two workflows. Specify the
   continuation policy, outcome horizon, utility scale and clinically meaningful
   delta. Do not transplant the synthetic 0.02 threshold into practice.
2. Fit evaluation nuisances for the declared target continuation. The sequential
   DR recursion can use arbitrary working Q-functions when behavior probabilities
   are correct; robustness to a misspecified behavior model requires suitable
   target-policy outcome models, not merely a well-fitting model of its own
   greedy policy.
3. Run repeated-dataset simulations covering weak dose support, near ties,
   omitted effect modifiers, nonlinear benefit, delayed harm, model-selection
   instability and data shift. Add censoring/death/rescue scenarios only together
   with their supported estimands and estimators.
4. Compare honest sample splitting and appropriate selection/nonregularity-aware
   inference. Report simultaneous coverage, false recommendations relative to
   the minimum-benefit margin, regret, abstention and subgroup results, each with
   Monte Carlo uncertainty. Enable no confidence-based release merely because
   an ordinary bootstrap or one seed looks favorable.
5. Use those simulations to determine data requirements per dose/stage and a
   meaningful precision target. In parallel, curate the real cohort and obtain
   clinical approval of the action catalog and outcome definitions. Keep external
   validation data untouched by all of the above development choices.

Method references: [FHIR R4 data types and Timing](https://hl7.org/fhir/R4/datatypes.html#Timing)
and [sequential doubly robust policy evaluation](https://proceedings.mlr.press/v48/jiang16.html).

Artifacts: `artifacts/workflow_run_dose_case.html`, its JSON and frozen model,
and `artifacts/workflow_run_audit.json`. The audit records the actual numerical
outputs rather than replacing the open clinical-release gates with a pass flag.
