# Priority Remediation and Oncology Preparation Results

This implementation addresses the engineering and evaluation prerequisites from
the October 3 review. It does not establish clinical validity or implement a
breast cancer or brain tumor prescribing workflow. The broader evaluation now
exposes undercoverage that the earlier fixed-probe benchmark did not establish.
The next statistical priority is target-aligned inference, not a less restrictive
decision threshold.

## Completed changes

| Priority | Change | Verification or boundary |
| --- | --- | --- |
| P0 input | Preserve missing/null observation values and dataAbsentReason | Missing ALT cannot become zero; legitimate numeric zero is retained; missing or boolean ranged numeric observations are rejected |
| P0 input | Preserve Condition metadata and use exact diagnosis labels | Refuted, unconfirmed and negated diagnoses cannot select RA; missing verification remains explicitly warned legacy research compatibility |
| P0 input | Parse supported standard observation timestamps with baseline and availability | Missing time cannot become day 0; timezone, future availability, bounded periods and conflicting dates have regression coverage |
| P0 evaluation | Reuse serving decision logic in subgroup precision sensitivity | All comparator intervals, candidate membership and minimum-benefit lower-bound rule are retained; unchanged-SE identity tested on 240 patients |
| P0 evaluation | Exclude pending/missing/nonfinite outcomes from trajectory SD | The legacy aleatoric field is labeled descriptive trajectory variability, not conditional noise |
| P0 evaluation | Rename unsupported causal estimand labels | per_decision_policy_hajek, no_arm_change_subset_hajek and observed_outcome_mean replace ITT, per_protocol and as_treated |
| P0 evaluation | Cluster Monte Carlo precision by independent fit | Repeating a probe six times no longer creates six times the independent information; fixed-probe family coverage is separately named |
| P0 evaluation | Add full six-layer refit assessment | Isolated training processes, independent assessment seeds, fitted weights, all 15 pairs, safety outputs and failure denominators |
| P0 reporting | Update model card and documentation | Current subgroup rates are recomputed; historical ranges are not presented as current validation; professor email edits are preserved |
| P0 preparation | Add oncology feasibility checker, empty templates and study draft | No supplied real cohort; no approved clinical choices or treatment recommendations |
| P1 safeguards | Bind RA models to their exact estimand and reject unsupported horizons | Changing disease/endpoint with the same arm menu cannot reuse the RA fit; long histories cannot silently become terminal-stage decisions |

The subgroup sensitivity remains descriptive. Holding estimated effects fixed
while scaling interval widths is not a causal decomposition of why patients
abstain, and it does not create newly calibrated intervals.

## Additional horizon defect and fixture correction

The old default synthetic serving request appended an open decision after the
last observed stage. A three-stage trajectory therefore asked a three-stage
model about a fourth decision; stage_index silently clamped it. The new horizon
check exposed that mismatch.

Serving-evaluation batches now ask about the last observed decision, withholding
its treatment and outcome. Full-history trajectory_to_bundle remains available
for ingestion audits and is not assumed to be a valid scoring request. Existing
ingestion and explanation tests were adjusted to exercise their intended
boundaries. Single-observed-stage trajectories retain an explicit next-decision
research representation because this RA entry point requires prior history;
their future covariate evolution is not thereby validated.

This changes the assessment case mix. Historical and corrected-horizon numbers
must not be compared as an isolated treatment-effect improvement.

## Executed evaluation

The corrected-horizon full-pipeline diagnostic used 40 independently generated
training cohorts of 400 patients, each split into 280 training and 120
selection/calibration patients. Each fit assessed 40 independently generated
patients: 1,600 requested and completed assessments, with zero fit or patient
failures. Seeds were paired as 202610200 plus twice the replication index for
training, with the following integer for assessment. This is exploratory
development evidence, not a preregistered confirmatory study.

| Measure | Result | Interpretation |
| --- | --- | --- |
| All 15 unordered pairs cover per assessment patient | 74.0%; fit-cluster Monte Carlo SE 1.84 percentage points | Below the nominal family target; not a validated simultaneous inference procedure |
| Selected leader comparison family covers | 82.625%; Monte Carlo SE 1.70 percentage points | Selection-aware assessment also exposes undercoverage |
| Research recommendations | 220/1600 | The remainder, 1380, were equipoise |
| Recommendations not meeting the simulator minimum-benefit target | 3/220 recommended; 3/1600 assessed | False minimum-benefit claims under synthetic truth, not observed clinical harm |
| Recommended arms removed by safety | 0 | A software invariant, not proof of clinical safety |
| Stage index 1 all-pair coverage | 87/359, 24.23% | Descriptive patient-level tally across correlated within-fit assessments |
| Terminal index 2 all-pair coverage | 1097/1241, 88.40% | Still below a 95% family target; not the old fixed top-two benchmark |

The three false minimum-benefit claims had true minimum gains approximately
0.00227, 0.00679 and 0.01540 against the illustrative 0.02 threshold. Two were
at stage index 1. This does not by itself establish a single cause: estimand
alignment, sequential bias, selection and covariate support require separate
investigation. No interval or threshold was retuned against these failures.

The earlier pre-horizon-correction diagnostic used a different fresh seed range
and yielded 86.375% all-pair coverage with 2/270 false minimum-benefit claims.
That artifact is retained for traceability, not promoted as the current result.

The corrected six-layer audit yielded 12 recommendations and 108 equipoise
decisions among 120 patients. The separate subgroup run with seed 20261003
scored 240 patients, with 92.08% equipoise. The model card uses the default
subgroup seed 4242 and reports 89.58% with stratum range 61.54% to 100%.
Different sampling frames are named rather than averaged together. All results
are synthetic; the existing clinical validation gate remains closed.

Final regression verification passed all 949 tests in 490.327 seconds, including
28 added regression tests. Earlier runs identified stale full-history serving
fixtures, report wording and model-card ranges; the final run includes their
corrections. git diff --check also passed. Passing software tests does not repair
the statistical undercoverage reported above.

## Compatibility and remaining limitations

- Standard observation timestamps require explicit baselineDateTime plus issued
  or availableDay. Full timezone-aware timestamps are required; partial dates
  and naive timestamps are refused. Day-boundary availability rounding is
  deliberately conservative. Medication and encounter parsing remains the
  custom research subset, not a complete FHIR implementation.
- Exact diagnosis aliases replace substring matching. Source code systems are
  retained but a production terminology mapping and multi-disease request
  intent still require a clinical data adapter.
- The feedback JSON keys have changed to accurate statistical names. Downstream
  consumers must migrate; misleading legacy aliases are not emitted.
- The aleatoric numeric field remains for compatibility, with explicit semantics
  and an unavailable flag when fewer than two eligible outcomes exist. It is
  not a conditional residual-noise estimate.
- Coverage JSON distinguishes independent replications from probe_evaluations.
  Fixed-probe results do not assert full-pipeline validity. The full-pipeline
  report preserves fit failures and explicitly conditions its rate summaries
  on completed fits.
- No real cohort, controlled-access approval, cancer action catalog, disease
  model, oncology safety library or prospective outcome registry was created.
- Full disease dependency injection and validated oncology survival/sequential
  estimation remain P1 work, not completed by adding draft profiles. External
  clinical validation and multimodal extensions remain P2/P3.

## Next dependencies in priority order

1. The professor and disease specialist approve one population, decision point,
   action comparison, endpoint, horizon, minimum benefit and error tolerance.
   Until then, the breast SAP is a draft and the GBM task is data/event preparation.
2. Obtain metadata and feasibility counts, then an approved de-identified cohort.
   Use the checker to describe gaps; complete source-chart and event adjudication
   before calling the dataset analytically valid.
3. Investigate sequential estimand alignment and bias with the new evaluator.
   Compare target-aligned and shrunken continuation models using development-only
   selection. Do not infer that a larger sample alone will fix this failure.
4. Finish disease-specific contracts, temporal regimen schemas, survival models,
   and clinical safety rules after the scientific target is fixed.
5. Freeze a new protocol and fresh confirmation seeds/patients. Evaluate the
   complete learned policy and report failures, simultaneous coverage, false
   recommendations, abstention and support before external or silent studies.

## Reproduction and deliverables

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m treatmentrx.cli audit
PYTHONPATH=src python3 -m treatmentrx.cli subgroups --patients 240 --seed 20261003
PYTHONPATH=src python3 -m treatmentrx.cli coverage --replications 10
PYTHONPATH=src python3 -m treatmentrx.feedback.pipeline_validation --replications 40 --patients 40 --base-seed 202610200
```

- [Oncology data dictionary and feasibility workflow](ONCOLOGY_DATA_FEASIBILITY.md)
- [Initial breast cancer estimand and SAP draft](ONCOLOGY_ESTIMAND_SAP_DRAFT.md)
- [Corrected-horizon pipeline assessment](../artifacts/p0_pipeline_validation_corrected_horizon.json)
- [Six-layer audit](../artifacts/p0_audit.json)
- [Subgroup diagnostic](../artifacts/p0_subgroups.json)
- [Coverage smoke test](../artifacts/p0_coverage_smoke.json)
- [Regression verification log](../artifacts/p0_verification_complete.log)
- [Run summary and artifact hashes](../artifacts/p0_implementation_summary.json)
