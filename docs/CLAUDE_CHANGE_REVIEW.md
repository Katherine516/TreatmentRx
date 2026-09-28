# Review of Claude's four proposed changes

Reviewed against the current code, the six-layer synthetic audit, and a fresh
240-patient subgroup run. This review concerns the six-arm RA serving workflow.
The separate fictional-dose research studies use a different estimator and
must not be treated as clinical validation of this workflow.

## Immediate changes completed

1. **Generated artifacts:** `artifacts/` is now in `.gitignore`. Existing local
   reports and source snapshots remain in place; Git will not add newly
   generated reports by default. A later release process must explicitly decide
   where immutable study reports are stored and shared.
2. **Python compatibility:** `estimation/inference_design.py` now begins with
   the standard future-annotations import after its module docstring.
3. **Safety claims:** the two missing-lab messages now refer to a value in the
   latest stage. `StageHistoryBuilder` carries values observed at or before the
   treatment start into that stage, but `StageRecord` does not carry individual
   observation dates and the safety layer has no maximum lab age. Input and
   validation documentation now state the executable behavior. A regression
   test shows that a lab measured on day 0 can still be used at day 365; this
   makes the remaining freshness gap explicit. The FHIR adapter also defaults
   an observation with no `effectiveDay` or `day` to day 0, so an undated lab
   can enter that same path.
4. **Statistical decision:** the [question for the professor](PROFESSOR_DECISION_RULE_QUESTION.md)
   contains the verified numbers, their denominators, and the decisions needed
   before any clinical threshold or multiplicity method changes.

## Current state by layer

| Layer | What the current checks show | Next work |
| --- | --- | --- |
| 1. Data | The audit ingested 40/40 synthetic records and preserved the checked stage and visit structure. Lab measurement age is lost when observations become stage features; the adapter currently maps an undated observation to day 0. | Preserve observation dates, reject unknown timing for required safety labs, and define a clinically approved freshness window before real-world use. Report lab age and missingness by site. |
| 2. Estimation | The six-arm serving audit reports held-out outcome calibration ECE 0.011, while estimator ranking remains unresolved. The separate dose study found no gain from contrast-based selection alone and diagnosed a larger residual-function error. | Keep serving and dose-research evidence separate. Test regularized first-stage residual models under fresh independent training cohorts. |
| 3. Decision | The serving rule uses the smallest simultaneous lower bound against every feasible comparator. The 240-patient subgroup run abstained for 211 patients. The three overlapping fully abstaining strata cover 207 unique patients. | Obtain an endpoint, horizon, clinically meaningful benefit threshold, error tolerance, and desired human role from the professor, clinicians, and patients before comparing alternative interval methods. |
| 4. Safety | The 20-case synthetic safety audit reports 12 expected removals, all detected, with no spurious removals. Missing or invalid ALT/eGFR values block options. Historical but numeric lab values still pass. | Add measured-time provenance and a bounded lab-age rule when a clinically justified window is supplied; test stale, future, missing, and conflicting results. |
| 5. Agent explanation | The audit reports source-model attribution consistency and no effect of memory on recommendation or Q values. The synthetic demo emits `status: recommend` while the validation rung remains `silent`. | Keep the clinician-facing wording aligned with actual evidence, especially that a stage value may be historical. Continue testing that explanations cannot change safety or inference. |
| 6. Feedback/governance | The audit validation rung remains `silent`; its clinical gate is false and retraining is disallowed. The serving pathway lacks an untouched independent final test and live cohort. | Lock a protocol, obtain a real cohort, test interval coverage and harms externally, and prospectively observe clinician decisions before considering a higher rung. |

These synthetic checks show that the implementation follows its stated software
rules on the tested fixtures. They do not establish benefit, safety, fairness,
or transportability in patients. The latest-stage lab wording corrects the
claim; it does not solve the need for a measured-date freshness contract.

## Decision rule interpretation

For six arms, there are 15 unordered pairs. The current Bonferroni critical
value is 2.9352. Mean contrast SE in the subgroup run is 0.01726, producing a
mean half width of 0.05066. The illustrative induction threshold is 0.02, so
a contrast with that typical SE needs a point estimate above about 0.0707 to
clear the lower-bound rule. At the same SE, an unadjusted pointwise 95% half
width would be about 0.0338. The extra Bonferroni width is about 0.0168.
Thus the rule's lack of recommendations cannot be attributed to multiplicity
alone: ordinary uncertainty and small synthetic treatment gaps also matter.

The anti-CCP-negative (90), TNF-naive (158), and high-DAS28 (80) strata each
had 100% abstention. Their union is 207/240 because the strata overlap; all
207 abstained. Their synthetic mean true top-two gaps are approximately 0.034,
0.038, and 0.032. The current 0.02 induction number is an illustrative software
threshold, not an approved RA MCID; maintenance, toxicity-control, and quality-
of-life goals use different illustrative numbers. No threshold was changed.

## Recommended next sequence

1. Get the professor's response to the attached question and define the
   endpoint, horizon, benefit threshold, comparison family, acceptable error,
   and role of a multi-option output in a prespecified protocol.
2. Design and implement lab timestamp provenance, rejection of undated required
   safety labs, and an approved freshness bound. The current stage
   representation cannot enforce that bound accurately.
3. Compare valid simultaneous interval procedures under fresh, independent
   synthetic and then external cohorts. Include coverage, false recommendations,
   subgroup abstention, and clinician-centered outcomes. A narrower method must
   meet the same error target before it can replace the current bands.
4. Continue the separate residual-model study for the fictional dose workflow;
   do not infer a serving benefit from its results.
5. Keep the six-arm serving workflow at the silent validation rung until real
   cohort, independent test, safety review, and clinical approvals exist.

Focused tests of data, layers, service, missing-lab behavior, decision bounds,
and documentation pass. The live demo and layer audit also execute. The full
907-test suite was not repeated for these narrow code and wording changes.
