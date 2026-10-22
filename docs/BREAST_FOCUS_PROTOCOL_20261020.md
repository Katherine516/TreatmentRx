# Breast-focused TreatmentRx: staged research protocol

Date: 2026-10-20. Status: implementation protocol and **unapproved clinical draft**.
Active application development is breast-focused. The generic statistical engine,
RA prototype, brain-tumor resources and all completed evaluations are retained.
No clinical registration, recommendation threshold or serving behavior changes.

**2026-10-22 update.** Breast cancer is now the default registry's only disease,
registered *closed*: a breast record is refused before any layer reads it, with
the open gates read from `breast_focus_protocol_v1.json` plus the missing
workflow implementation. This names the target; it authorises no fitting or
scoring, and a complete checklist still opens nothing. RA moved behind
`DiseaseRegistry.legacy_ra()` and `serve --legacy-ra`.

## Priority 0: clinical question and decisions

The candidate is one treatment-line transition in adults with HR-positive,
HER2-negative metastatic breast cancer. This remains a candidate, not an approved
cohort. Exact line, eligibility, competing treatment strategies, biomarker assay
semantics, endpoint, horizon and intercurrent-event strategies remain unresolved.
NCI describes metastatic treatment as dependent on subtype, previous treatment
and health status: [official overview](https://www.cancer.gov/types/breast/stages/metastatic-breast-cancer).

The machine-readable review checklist is
[`breast_focus_protocol_v1.json`](../examples/breast_focus_protocol_v1.json).
Every clinical decision starts null; reviewer records require reviewer, date,
protocol ID and an evidence reference. A complete form is NOT verified approval.
Neither this form nor any checker can authorize fitting, confirmation or release.

Required human decisions, in order:

1. Breast oncologist and professor: population, line, landmark and feasible
   regimen/dose comparisons; justify clinically meaningful alternatives.
2. Both reviewers: outcome, horizon, direction and treatment-policy estimand.
   Consider clinically justified survival/response outcomes; do not copy B24,
   the six-month schedule, RA utility constants or RA recommendation thresholds.
3. Data custodian: accessible source, permissions, field dictionary, dates,
   linkage, follow-up and aggregate eligible/action-history counts.
4. Professor: identification assumptions, primary comparator, acceptable loss,
   development and locked evaluation roles, and prospective precision/sizing.
5. Oncologist: regimen/schedule units, safety/freshness, event adjudication and
   patient-facing interpretation. Reviewers record their decisions; no email is
   sent and no access agreement is accepted by this implementation.

If suitable treatment-choice data are unavailable, consider a separately scoped
neoadjuvant response-prediction pilot. It is not a substitute dataset for the
metastatic treatment-value estimand and must not be described as a DTR study.

## Priority 1: data-feasibility matrix

See [source-by-source feasibility](BREAST_DATA_FEASIBILITY_20261020.md). Existing
public snapshots remain unchanged. Start with dictionaries and aggregate counts,
not bulk images. Record missing fields rather than guessing treatment lines,
recurrence dates, unrecorded doses or reasons for treatment choice.

The primary unit is one unique patient at one prespecified eligible landmark.
Repeated rows cannot inflate N. For sequential extension, a new protocol must
define complete histories and admissible later decisions. Baseline trial
randomization is not evidence of later-stage randomization.

## Priority 2: research-only breast audit interface

`feedback/breast_readiness.py` adds a separate single-landmark structural audit.
It does not modify the generic oncology checker or any serving adapter. Fields:

| Component | Required representation |
| --- | --- |
| Identity | Pseudonymous patient/decision IDs, site, partition, protocol ID |
| Eligibility | Adjudication flag, line, decision day; clinician validates meaning |
| Covariates | Age, setting, ER/PR/HER2, performance/organ function, prior therapy, disease burden; value plus measured/available days |
| Alternatives | Versioned catalog and patient-feasible subset; actual action in both |
| Exposures | Separate planned/actual regimen, positive dose, unit, route, schedule; administration day |
| Endpoint | Name, unit, assessment day, adjudication and observation status; missing reason rather than zero |
| Events | Separate progression, death, toxicity, switching, discontinuation and observation-loss events |

The audit flags duplicates, patient overlap, unavailable covariates, inconsistent
times, incomplete exposure information and biomarker measurements after death.
An assignment grace period triggers review; it is never silently treated as
baseline assignment. All rows remain in requested counts. Reports exclude patient
identifiers and values; small-cell aggregate disclosure review is still needed.
Structural correctness does not establish clinical eligibility, positivity,
causal identification, unit compatibility, legal regimens or sufficient power.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.breast_readiness --protocol examples/breast_focus_protocol_v1.json
# Add --cohort path/to/approved-local-extract.json for a structural audit only.
```

## Priority 3: executable engineering fixture (not cancer simulation)

The fictional world in `simulation/breast_pilot.py` exercises the one-decision
research boundary. No clinical field or public cohort is fitted. Binary x/z are
abstract modifiers, NOT assays, race, sex, age or disease stage. Three actions
are fictional A-low, A-high and B, without drug or physical dose mapping.

Four states have declared joint mass (0.35, 0.15, 0.20, 0.30). The invented
terminal marker has normal noise SD 0.4. Utility is marker minus 0.5 times an
invented binary toxicity event; the coefficient has no clinical meaning. No death
occurs. A separate MAR observation stress scenario loses some terminal values
without changing complete utility. Nothing imputes benefit after death.

Population, assignment, marker, toxicity and observation use independent seeded
streams. The exact reference integrates all four states and expected toxicity;
it has no Monte Carlo integration error. No borrowed optimal continuation enters
learning. This is one decision, so continuation modeling is deliberately absent.
It cannot resolve the existing four-stage conditional-reference precision warnings.

Library: arm-pooled, x-stratified, z-stratified and full x/z cells with fixed
shrinkage of eight pseudo-observations toward arm means. Inverse design weights
adjust the fictional assignment/observation mechanisms. No fitted clinical
propensity or double-robustness claim for unknown real-data mechanisms is made.
An entirely unobserved arm fails the fit; empty finer cells use the explicitly
reported arm-mean fallback. Cell support is reported even when a model predicts.

## Priority 4: prespecified development comparison

Design frozen in [`breast_pilot_study_v1.json`](../examples/breast_pilot_study_v1.json)
before the first run. Four worlds: homogeneous, effect modification, weak support
and MAR missing follow-up. Twenty independently seeded datasets per world; N=1000
is an engineering design choice, NOT a clinical sample-size justification.

Each dataset has 600 training, 200 selection and 200 untouched audit participants.
Candidates and nuisance regressions use training only. AIPW selection compares
complete policies on the same utility. Weighted voting uses a fixed simplex grid
with 0.25 steps, deduplicates identical decisions and resolves exact ties toward
selected-single. Empirical ranking does not imply resolved ranking uncertainty.

Primary: exact value difference between the frozen selected weighted vote and
frozen selected-single. Retaining the fitted models for primary evaluation avoids
conflating score error with refitting. A separate 800-patient refit keeps the
selected learner index and weights fixed, excludes audit patients, and reports
the change in relative value. This is a refit diagnostic, not a deployment rule.

Comparators: all four individual learners, honestly selected-single and all three
fixed actions. No clinically endorsed reference policy exists yet. AIPW and IPW
are evaluated on the same audit participants, with per-policy value errors,
contrast errors, weight ESS, observed matches, max weight, exact regret,
subgroup gains and cell-level support. Raw audit contributions are saved.
Failures remain in the planned denominator; means describe successful runs with
failures separately shown. No failed seeds are replaced. No claim of calibrated
patient intervals, full-procedure coverage or ensemble superiority follows.

Fresh namespace: `breast-engineering-study-v1/development_only`. Historical
evaluations are pinned and left untouched. The runner archives source, plan,
records and checksums in a new output directory and refuses overwrite. This is
development evidence, not a locked clinical or paper-level confirmation study.

## Remaining gates and deferred work

| Gate | Current disposition |
| --- | --- |
| Disease registration | Registered closed 2026-10-22; scoring blocked by every gate in this table |
| Reviewed clinical target and action catalog | Pending human decisions |
| Authorized longitudinal cohort | Not obtained |
| Clinical endpoint/survival/observation adapter | Blocked on protocol and dictionary |
| Sequential breast model | Blocked on second-decision support and new protocol |
| Existing generic continuation-reference improvement | Still required before broader sequential attribution; not claimed fixed by the exact one-step fixture |
| Real-data nuisance estimation and sensitivity analysis | Requires source/identification review |
| Clinical safety and evidence library | Requires oncology review |
| Confirmation sizing | Requires reviewed objective, loss tolerance and independent pilot variation |
| External and prospective validation | Not authorized or started |

Next engineering study, after scope review: test higher-precision common-history
conditional references in the generic engine, then one frozen scoring/stability
change with fresh seeds. Retain prior studies; do not retune on their test sets.
The existing selected-single baseline remains essential even if ensembles fail.

Brain-tumor expansion, spatial omics, bulk images, autonomous prescribing and
persona-driven clinical effects are deferred. Communication profiles may affect
presentation only. No files or prior disease resources are deleted.
