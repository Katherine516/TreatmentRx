# Real-Data Feasibility Protocol — Review Required

Status: technical draft prepared for review. No professor, clinical specialist,
data custodian, privacy officer or ethics committee has approved this protocol.
No data-access application, patient contact, upload or clinical deployment is
authorized by this document. Existing research gates remain closed.

The [2026-10-08 confirmation-readiness checklist](CONFIRMATION_READINESS_20261008.md)
adds an aggregate-only feasibility packet and explicit pending sign-off fields.
The new synthetic support-omission calculations are not clinical recruitment
requirements and do not resolve the scientific target.

## Objective and decision before acquisition

Determine whether ONE explicitly defined sequential treatment question can be
supported by obtainable patient-level longitudinal data. Select one disease
setting, treatment line, decision landmark, exposure catalog, outcome, horizon,
continuation strategy and target population before requesting an extract.
Do not combine RA, breast cancer, primary brain tumors or breast brain
metastases into a common clinical estimand merely because an interface accepts
them. Use [the existing oncology feasibility checklist](ONCOLOGY_DATA_FEASIBILITY.md)
and [clinical decisions register](OPEN_CLINICAL_DECISIONS.md) rather than
duplicating or silently approving their unresolved choices.

## Required review and sign-off

| Reviewer | Required decision | Current status |
| --- | --- | --- |
| Biostatistics professor | Estimand, identification assumptions, selection/inference separation, multiplicity family, precision/error-risk goals | Pending |
| Disease specialist | Eligible setting, clinically meaningful comparison, utility/endpoint, minimum benefit, safety and laboratory freshness | Pending |
| Data custodian | Obtainable fields, timestamp semantics, linkage, eligible counts, follow-up and actual treatment detail | Pending |
| Privacy/ethics team | Permitted purpose, consent/waiver, minimization, access, retention, disclosure and sharing conditions | Pending |
| Research team | Frozen protocol, provenance, software/environment snapshot, execution/audit ownership | Draft only |

## Minimum feasibility extract

Request an aggregate dictionary/count review first. A later authorized extract
must use pseudonymous patient IDs with stable linkage across decisions and
modalities. One image, prescription fill or claim is not one treatment decision.

| Domain | Required information and why |
| --- | --- |
| Decision time | Time zero, stage/line, eligibility and outcome-free landmark; avoid immortal-time and future-information bias |
| Exposure | Actual drug components, dose, route, schedule, start/stop, dose changes and reasons; distinguish prescribed from administered |
| History | Prior treatment, response, toxicity, organ function, severity and treatment-selection confounders available before the decision |
| Timing | Measurement date AND availability date; identify retrospective documentation |
| Outcome | Prespecified definition, event/assessment dates, adjudication, scale, horizon and competing events |
| Observation | Last contact, loss, administrative censoring, death ascertainment and reasons for missing visits |
| Safety | Contraindications, allergies, interacting drugs, pregnancy where applicable, laboratory values/units/freshness |
| Agent/fallback | Versioned suggestion/status, displayed alternatives, abstention reason, clinician's actual action/dose, override reason and later course |
| Sampling | Site, calendar period, inclusion/exclusion process, recruitment/registry/imaging selection and linkage losses |

For candidate sources and their limitations, consult
[disease-demographic sources](DISEASE_DEMOGRAPHICS_SOURCES.md) and
[oncology feasibility](ONCOLOGY_DATA_FEASIBILITY.md). Their existence does not
establish permission, representativeness, dose resolution, sequential treatment
support or causal identification. Population demographic tables alone are not
a treatment-outcome cohort. Imaging/genomic collections require a separate
assessment of who was eligible at the actual treatment decision.

## Identification and feasibility questions

1. Is each treatment strategy sufficiently well-defined for consistency,
   including dose and permitted changes? Are relevant versions collapsed?
2. Are sequential treatment-selection confounders measured before treatment?
   Specify a causal diagram and explain what remains unmeasured.
3. Do all clinically feasible comparisons have support in each relevant
   history and later-stage survivor population? Report action-by-history
   counts, raw probabilities, weight tails and effective sample sizes.
4. Can clinical termination be separated from lost observation? State what
   censoring assumptions are needed; plan informative-loss sensitivity analyses.
5. Is the endpoint comparable across sites, calendars and disease settings?
   Define competing death, progression, rescue and treatment discontinuation.
6. What population does the sampling process represent? Demographic reweighting
   alone cannot remove treatment-confounding or selection mechanisms that were
   not measured.

Insufficient information is a feasibility finding, not permission to impute a
normal lab, fabricate a dose, use post-decision covariates, drop inconvenient
comparators or replace a longitudinal cohort with a response-prediction set.

## Partitioning and prospective precision planning

Keep all decisions and modalities from one patient in one partition. Specify
development/cross-fitting, model selection, any calibration, and a locked final
test before use. Prefer an independently governed external site/time cohort
when feasible; site/time clustering must enter design and uncertainty analyses.

Size for action-by-history information, later-stage survivors, event counts,
observation loss, local audit precision and independent simulation Monte Carlo
error. No single total-patient number is approved. In particular, the 61,440
synthetic dose-audit planning result and the 12k/16k/32k proposed assignment
grid are NOT clinical recruitment requirements. Population restrictions or
overlap-target changes require prospective scientific review and a new target.

## Evaluation and fallback

Prespecify bias/coverage diagnostics where truth is available, interval
availability, false-benefit declarations, recommendation and abstention rates,
reasons, subgroup differences, and complete-system value. In real data, causal
value also depends on identification assumptions; observed outcomes alone do
not reveal every patient's counterfactual response.

Keep the action-policy track distinct from the clinician-agent track. The
latter requires actual clinician decisions and outcomes after abstention; do
not substitute the model's top score or a convenient hypothetical fallback.
Maintain a silent research phase with prospective logging before considering
any human-facing intervention. Advancing a phase requires named human review,
not a successful software test or an automatic retraining event.

## Communication profiles

Patient communication/preferences records must be evidence-linked, dated,
updateable and permission-controlled. They may adapt presentation, not causal
covariates, inferred treatment effects, exposure probabilities or safety rules.
A preference can affect a utility definition only through a separately approved
and versioned elicitation/analysis process, never by text-to-number inference.
External personas are synthetic stress-test inputs, not real patient evidence.

## Go / revise / no-go record

Record the reviewed question, source versions, field availability, denominators,
limitations, legal/access status, reviewer/date and decision. Proceed to model
development only if the question and extract agree. Revise the question before
analysis if essential variables or support are absent. Stop if lawful access,
critical confounding histories, valid endpoints or feasible comparisons cannot
be obtained. An empty or failing feasibility template is not approval.
