# Confirmation readiness and the next authorized data step

This is a readiness checklist, not a frozen confirmation protocol or approval.
No email, access application, patient contact or deployment is authorized.
See `CONTINUATION_STABILITY_PROTOCOL_20261008.md` for the current development
screen and `REAL_DATA_FEASIBILITY_PROTOCOL.md` for the data-review framework.
The later retention robustness and stage-zero numerical screen is specified in
`RETENTION_ROBUSTNESS_PROTOCOL_20261008.md`. It is development work, not a change
to the confirmation hold. The reviewer decision sheet is in
`RETENTION_DATA_REQUIREMENTS_20261008.md`.
The 2026-10-09 stage-aware retention/target-calibration follow-up is specified in
`STAGE_RETENTION_PROTOCOL_20261009.md`. It uses new development blocks only;
adding stage terms or calibration does not lift any confirmation requirement.

## What must be fixed before confirmation

| Required item | Evidence to retain | Current decision |
| --- | --- | --- |
| Scientific target | Outcome, horizon, complete vs retained benefit, information set, feasible actions, continuation identity | Clinical target unresolved; show both research targets |
| Statistical procedure | Candidate/basis, preprocessing, nuisance fits, regularization, quadrature, support refusal, bootstrap and any selection | Opt-in candidates implemented; not selected for release |
| Numerical reliability | Reproducible fit failures, derivative checks, integration error audit at every assessed stage | New solver tested; stage-0 calibration requires more than a smoke screen |
| Information support | Independent action/history counts, weight ESS, surviving patients, endpoint masses, extrapolation | Measured in new worker records; total entry N alone is insufficient |
| Error criteria | Family coverage target and tolerance, false-benefit risk, reference precision, unavailable-fit limit | Requires professor approval; nominal 95% is not a complete acceptance rule |
| Decision usefulness | Recommendation/abstention by subgroup, reasons, value of defined fallback | No observed clinician fallback dataset; no full-system value claim |
| Validation independence | Development seed register, locked source/protocol, inaccessible final outcomes, explicit failure denominators | Development blocks consumed; confirmation seed 203010081 remains untouched |
| Confirmation size | Monte Carlo precision across independent dataset replicates, patient-level precision and bootstrap stability | Not approved; 12-fit development and eight-draw stress screens cannot substitute |

A conditional frozen-policy study holds an externally learned policy fixed in
each bootstrap. It does not quantify uncertainty from learning that policy or
selecting among candidates. If the intended paper concerns a learning procedure,
the confirmation procedure must regenerate policy training and repeat selection
within its prespecified partitions. If it concerns conditional inference for a
frozen policy, state that narrower question explicitly.

Before confirmation, allocate Monte Carlo error at the independent-dataset level
(not the many correlated pairwise contrasts). A starting approximation for R
independent Bernoulli family-coverage outcomes with probability p and target
Monte Carlo SE e is R >= p*(1-p)/e^2. Per-dataset patient averages are clustered;
use pilot between-dataset variance for their actual design. Treat this as
precision planning, not an automatic pass/fail criterion or clinical sample size.

## Aggregate-only feasibility packet to prepare with a data custodian

Choose one reviewed RA question before expanding to a distinct oncology setting.
For each candidate source, ask for the following *after access-review approval*;
no record-level extract is needed to answer this first feasibility screen.

1. Dictionary of drug/dose/route/schedule, administration vs prescription,
   decision-time histories, endpoint, measurement and availability timestamps.
2. Flow counts: source population, eligible first decisions, later decisions,
   observation loss, death/clinical termination, endpoint ascertainment and linkage
   losses. Keep disease setting, site and calendar period visible.
3. Disclosure-safe cross-tabs of treatment/dose by stage and prespecified history
   groups. Include observed outcomes, interior vs endpoint mass where meaningful,
   follow-up completeness and reasons that observations become unavailable.
4. Whether actual clinician decisions after model abstention could be captured.
   A top-scored action is not the observed fallback.
5. Access permissions, consent/waiver, IRB/data-use agreement, secure environment,
   disclosure limits and responsible custodians. Apply source-specific small-cell
   suppression; do not export rare patient combinations for convenience.

The research support planner's Wilson/omission output can organize simulation
questions, but must not be pasted into a clinical recruitment request. It omits
treatment-effect precision, unmeasured confounding, correlated site practices,
measurement error and clinical feasibility. A data dictionary that cannot
separate loss of observation from end of benefit triggers question revision,
not imputation of a clinical answer.

## Decision record to complete before the next phase

- Paper question and disease setting: pending.
- Selected scientific target and dropout interpretation: pending.
- Approved endpoint, minimum benefit and multiplicity/error criteria: pending.
- Approved missingness, death and comorbidity rules: pending.
- Statistical procedure/version and permitted subgroup targets: pending.
- Data source, authorized purpose and aggregate feasibility result: pending.
- Named reviewers, review dates and go/revise/no-go rationale: pending.

Keep all gates closed until their own requirements are satisfied. Software
completion does not resolve any of these scientific or governance decisions.
