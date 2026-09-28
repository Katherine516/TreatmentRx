# TreatmentRx validation protocol — draft for clinical/statistical sign-off

Status: **not preregistered, not approved, and not a deployment authorization**.
This document makes the next study decisions explicit. The synthetic results in
this repository cannot be substituted for any item marked *pending*.

## 1. Lock the clinical question before accessing real outcomes

The [professor-facing decision-rule question](PROFESSOR_DECISION_RULE_QUESTION.md)
records the current synthetic interval width, overlapping abstention strata,
and specific endpoint, benefit, and error-tolerance decisions needed before
this rule can be considered for clinical validation.

| Item | Proposed specification | Required sign-off |
| --- | --- | --- |
| Intended use | RA treatment-sequencing **research** at a documented decision visit; no autonomous prescription | Rheumatology, patient representatives, safety, regulatory |
| Population | Adults with RA, a prior completed line, a current decision point, and measured current ALT/eGFR | Clinical lead; define exclusions and sites |
| Treatment strategies | The six registered RA arms, including dose/route/combination feasibility; clinician usual care after abstention | Clinical/pharmacy lead; replace illustrative formulary |
| Time zero | The open decision-point visit, before the new treatment is selected | Data/statistics lead |
| Outcome | Select exactly one primary endpoint and horizon. `response_text` is a synthetic-fixture placeholder; measured EULAR/DAS28 requires both measurements or a declared missing-data strategy | Clinical/statistics lead |
| Intercurrent events | Specify death, toxicity, rescue therapy, switching, discontinuation, and loss to follow-up separately | Clinical/statistics lead |
| Contrast | Policy value of the locked agent-plus-abstention pathway versus prespecified clinician usual care; distinguish this from an arm-specific conditional value | Statistics lead |
| Decision thresholds | Prespecify a clinically meaningful minimum benefit and acceptable harm trade-off, with patient input. Do not tune on the final test cohort | Clinical/patient/statistics leads |
| Confounders | Resolve the DAG's unmodelled age, gender, steroid, and comorbidity factors; measure them at or before time zero or explicitly bound residual confounding | Causal inference lead |

The executable research decision rule now filters composite actions for
feasibility before comparing arms, without silently substituting a new leader.
It recommends only when every feasible comparator has a simultaneous interval
and the *smallest lower bound* exceeds the care-goal minimum-benefit threshold.
Failed outcome calibration, unavailable contrasts, or the current OOD flag route
to review; missing ALT/eGFR values in the latest stage and other hard safety findings block.
The thresholds currently encoded in `GOAL_ACTION_THRESHOLD` are illustrative
values on a synthetic outcome scale, **not clinically approved cutoffs**. The
calibration check measures observed-arm outcome prediction, not treatment-effect
interval coverage. A patient-level treatment-overlap gate and independent
external contrast-coverage validation remain pending; a narrow interval alone
must not be taken as evidence of causal identification.

The randomized-trial precision endpoint currently reports a **complete-case
randomized contrast**, not a verified intention-to-treat (ITT) effect. A trial
protocol must additionally identify every randomized participant, record the
randomized denominator, prespecify missing-outcome sensitivity analyses, and
describe treatment discontinuation and rescue therapy. A prognostic score must
be selected before unblinding and independently frozen/validated; a caller's
`externally_validated` field is not evidence. See [ICH E9(R1)](https://www.ema.europa.eu/en/documents/scientific-guideline/ich-e9-r1-addendum-estimands-and-sensitivity-analysis-clinical-trials-guideline-statistical-principles-clinical-trials-step-5_en.pdf)
and the [FDA final covariate-adjustment guidance](https://www.fda.gov/drugs/drug-alerts-and-statements/fda-issues-final-guidance-adjusting-covariates-randomized-clinical-trials).

## 2. Build an auditable real-data cohort

Before fitting, define a source-to-variable map with source system, code,
unit, event time, extraction version, and missingness reason for every field.
Link prescriptions to dispense/administration and record dose, route,
adherence, switching, rescue, safety labs, and outcome assessment dates. Keep
one stable pseudonymous participant key and separate repeated decision points.
The present FHIR adapter and synthetic exporter are not a validated ETL.

Reject or quarantine records with wrong patient linkage, future-dated baseline
features, implausible units/values, absent current safety labs, or unresolved
outcome provenance. Report counts and reasons at each stage of cohort assembly.
Perform source-chart review on a prespecified sample. Do not put raw identifiers
or clinical free text in routine logs or model artifacts.

## 3. Independent evaluation, locked before model selection

The current split is 280 synthetic training and 120 synthetic
calibration/evaluation patients, with **zero untouched final-test patients**.
The same 120 inform estimator selection, ensemble weights, calibration, and
headline performance; they are not an independent confirmation. For a real
study, partition by **participant**, then by site or calendar time for an
external/temporal final test. Record immutable participant-set hashes and the
model/endpoint/threshold/knowledge-base versions before opening final outcomes.

The final report should include cohort flow; outcome availability and
provenance; calibration and interval coverage; policy value with uncertainty;
sequential overlap and effective sample size; abstention and safety-block rates;
clinically defined subgroups; transport across sites/platforms; sensitivity to
missing outcomes and unmeasured confounding; and failure-case review. Estimates
with inadequate overlap are reported as **not identified**, not replaced with
model-only point estimates. All analyses need prespecified confidence intervals
and multiplicity handling where applicable.

## 4. Prospective silent/shadow study before exposure

Keep the agent silent until the validation ladder's live-data gate is met.
In a prospective shadow study, record a unique decision ID, model version,
eligibility and input completeness, agent status and candidate set, safety
flags, clinician's actual action **without showing the model**, date of action,
documented reason for disagreement, outcome at the prespecified horizon,
rescue/switching, and adverse events. Link follow-up to the original decision;
do not treat an absent outcome as treatment failure or success. A data steward
must define secure storage, retention, access, and audit logging before capture.

Prespecify and adjudicate safety events, clinician agreement, calibration,
missing follow-up, and subgroup performance. Do not advance on concordance
alone: a clinician and a model can agree and both be wrong. Advisory use requires
separate utility/fairness review, human-factors testing, governance approval,
and any required ethics/regulatory authorization. The current in-memory
`FeedbackLayer` is not a durable prospective registry.

## 5. Later biomarker, spatial-omics, and survival work

Only after the core pathway passes external validation: register a frozen
biomarker with a signed version, training/validation provenance, endpoint,
horizon, eligible sites/platforms, feature timestamps, calibration, and an
independent external validation report. Spatial assays additionally need
specimen/sample linkage, assay and image QC, segmentation QC, batch/site
effects, patient-level aggregation, leakage checks across slides and patients,
and a transport analysis. Prognostic scores may adjust trial precision; they
must not modify treatment-effect recommendations without separate predictive
validation. The survival estimator remains research-only until its documented
bias is resolved and independently reproduced.

## Current stop conditions

- No real/live data or verified external biomarker is registered.
- No independent final test set exists; sequential IPW effective sample size is
  below the current software gate (about 14.6 versus 30 on synthetic holdout).
- The clinical formulary, evidence passages, utility thresholds, fairness
  criteria, and missing-outcome strategy lack clinical approval.
- No prospective shadow outcomes, safety adjudication, or realized clinician
  actions have been captured.

These are prerequisites, not failures to be toggled away. The software must
remain in research/silent mode until evidence and approvals exist.
