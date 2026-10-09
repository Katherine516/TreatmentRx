# Retention data: what to collect before adding new predictors

Draft for clinical/data-custodian review, not an extract request or approval.
No email has been sent. Complements `REAL_DATA_FEASIBILITY_PROTOCOL.md` and
`OPEN_CLINICAL_DECISIONS.md` section 5. All treatment models remain research-only.

## First define what the event means

Return for another observation, continuation of a medication, continued care at
the same institution and continued treatment benefit are different events.
Discontinuing a medication does not imply that benefit becomes zero, and absence
of a visit does not establish death or discontinuation. Define the time window
and ascertainment process before fitting a probability. A clinical decision
must separate observation loss from end of benefit and competing events.

The original synthetic retention model pools risk records over stages. The
2026-10-09 opt-in research candidates add explicit stage intercepts and an
optional stage-by-response deviation; serving is unchanged. All condition on
current history, action and realized response. At prediction, that response is
integrated over a fitted distribution; it is not supplied as known future patient
information. Changing this information set changes the scientific model.

## Proposed longitudinal event fields

| Field/domain | Required interpretation |
| --- | --- |
| Pseudonymous patient and encounter/decision ID | Stable within authorized linkage, never public identity |
| Risk-window start/end and stage | Explicit eligible decision and prespecified opportunity to return |
| Expected follow-up date and scheduling record | Distinguish no scheduled visit from a missed scheduled visit |
| Actual contact/visit date and last confirmed contact | Include remote/outside contacts if lawfully linkable |
| Drug components, dose, route, schedule | Observed administration/prescription distinction; route is not inferred from an arm label |
| Discontinuation, switch, transfer and administrative end dates | Distinct event types, not a single dropout flag |
| Recorded reason code and free-text provenance | Toxicity, lack of response, access, preference, transfer, unknown, etc.; terminology needs clinical approval |
| Clinical event and death ascertainment | Separate competing events and their source/verification dates |
| Response/toxicity measures | Measurement date, availability date, units and source; preserve temporal order |
| Reporter and certainty | Patient report, clinician documentation, registry linkage; confirmed vs suspected |
| Event date, documentation date, availability date | Essential to prevent using a later explanation as an earlier predictor |
| Source, permission and linkage status | Audit access rights, lawful use, linkage failures and disclosure restrictions |

Unknown reasons remain unknown. Do not infer access barriers, adherence, death,
preferences or clinical termination from demographics or a missing visit.

## Permitted statistical roles

1. Reasons observed only after loss can improve outcome classification,
   missingness descriptions, competing-event definitions and sensitivity analysis.
   They cannot be direct predictors of that same future loss at an earlier
   decision without a separate joint model integrating unknown future events.
2. A documented earlier history of barriers or toxicity may be a candidate
   predictor if available by the relevant decision, consented for this use and
   scientifically justified. It requires a versioned feature definition and a
   fresh evaluation, not retrospective text leakage.
3. An independent retention cohort needs comparable eligibility, time windows,
   definitions, actions, covariates, response measurement and follow-up capture.
   Audit site/calendar transportability and missingness before transferring its
   probabilities. More patients with incompatible follow-up do not solve precision.
   Verify that auxiliary and main cohorts have disjoint patient identities; if
   patients overlap, link them and resample jointly rather than treating repeated
   people as an independent source of information.
4. Report losses/returns and independent patients by stage, action, prespecified
   history and site; include calibration and probability tails. Bootstrap whole
   patients, and account for site dependence if the source design requires it.

The current generator's `censoring_reason` is derived from its existing ALT and
response values. It is not independent auxiliary evidence and was intentionally
excluded from the new precision candidates. It must not be advertised as a
validated clinical reason classifier.

## Grouping decision and next feasible acquisition step

The experimental grouping of IL-6 inhibitor / rituximab versus other actions is
a known **synthetic burden** structure. The other group is not an oral route
category. A clinical specialist must review any real grouping, its exceptions,
effect modification by response, and stability across setting/site/time.
No current grouping has that approval.

First obtain an authorized aggregate feasibility review: dictionary availability,
eligible counts, risk-window completeness, reason ascertainment and disclosure-
safe action/history/event cross-tabs. Next, if approved, define one linked,
pseudonymous longitudinal extract. No real cohort has been obtained or requested
by this implementation. A sample-size plan must address probability accuracy
where policy integration uses it, not merely the total number of patients.

## Reviewer decision sheet (not submitted)

Complete these fields before using a real auxiliary cohort. All entries remain
pending; software experiments must not supply the clinical answers.

| Decision | Required recorded answer | Consequence if unresolved |
| --- | --- | --- |
| Scientific target | Missing observation, end of benefit, or a separately defined intercurrent-event strategy; named owner and date | Keep complete and retained research targets separate |
| Return window | Index decision, expected opportunity to return, grace period, administrative end and ascertainment source | A return label is not comparable across sources |
| Stage dependence | Whether risk windows or follow-up opportunities change across decisions; stage-specific counts | Do not assume pooled probabilities transport across stages |
| Permissible grouping | Named actions, exceptions, response interactions and rationale; explicit approval or rejection | Retain arm-specific estimates; synthetic grouping is not clinical approval |
| Auxiliary transport | Eligibility, site/calendar, capture, time window and variable definitions compared with the target cohort | More auxiliary patients cannot substitute for comparability |
| Patient overlap | Authorized linkage method and disjointness or joint-resampling plan | Do not call overlapping cohorts independent |
| Evidence threshold | Joint precision, calibration, false-benefit and unavailable-fit criteria; subgroup scope | No model promotion based on narrower intervals alone |

The next authorized data interaction would be a disclosure-safe aggregate
feasibility review, not a patient-level download. No custodian has been contacted,
no access request has been submitted, and the professor email remains on hold.

Clinical approval of a rationale is not empirical evidence of equality. The
completed synthetic robustness screen (`RETENTION_ROBUSTNESS_RESULTS_20261008.md`)
finds severe undercoverage when hard grouping is wrong. Require within-group
heterogeneity and transport checks as well as review; do not promote the current
hard-grouped research candidate from its favorable-world precision gain.

## Target calibration requirements (2026-10-09 implementation)

`STAGE_RETENTION_PROTOCOL_20261009.md` compares source stage-aware models with
target-stage intercept calibration. This requires observed target follow-up
labels, not just target age/sex distributions. Target records need the same
action, covariate, response and stage definitions used by the source model.

The implementation checks declared horizon and observation-window identity,
contiguous stage ordering, independent patient support, and observed returns
and losses in each risk stage. A matching identifier cannot verify that actual
measurement practices are equivalent. Review missing visits, outside contacts,
administrative endings, and death before declaring the identifiers compatible.

Calibration estimates one log-odds correction per nonterminal stage using the
source's unfloored latent predictions. It does not repair arbitrary source/target
differences in treatment-response effects, missing predictors, window duration,
or unmeasured selection. Such incompatibility requires re-specification or a
new target, not merely a larger calibration sample.

For this synthetic comparison, calibration patients are nested in the main
outcome cohort. They are jointly resampled with that cohort; source patients
are independently resampled. Both the source fit and target calibration are
refitted every draw. A real source with overlapping patients or clustered sites
needs a corresponding joint/cluster resampling plan before using this procedure.
N=200 and N=800 are research comparisons, not approved clinical sample sizes.
Probability recalibration is not interval calibration: estimating these target
intercepts does not establish 95% family coverage. That requires independent
repeated-dataset evaluation of the entire stated inference procedure.
