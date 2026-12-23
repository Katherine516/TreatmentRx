# Oncology Study Decisions for Statistical and Clinical Review

This decision sheet is for the biostatistics professor, disease specialist,
and data custodian. Its purpose is to approve one identifiable research question
before implementing an oncology treatment model. No approvals or cohort access
have been obtained. The current agent remains a synthetic RA research prototype.

## Required decisions

| Decision | Reviewer | Required record |
| --- | --- | --- |
| First pilot | Principal investigator and disease specialist | Breast treatment-value feasibility, breast response prediction, or GBM event preparation; do not merge these targets |
| Population and landmark | Disease specialist and professor | Subtype, setting, line, eligibility, time zero, and treatment-assignment window |
| Actions | Disease specialist | Named regimen and dose strategies, units, schedules, reference, valid combinations, holds and deviations |
| Outcome and horizon | Professor and disease specialist | Endpoint definition, units, duration, direction, and event-adjudication rules |
| Switching and other intercurrent events | Professor and disease specialist | Explicit handling of switching, rescue, toxicity, discontinuation, death, and loss to follow-up |
| Benefit and error tolerance | Professor and disease specialist | Minimum worthwhile benefit, harm trade-offs, comparison family, acceptable false-benefit claims, and coverage target |
| Treatment availability and confounding | Professor and data custodian | Reasons for treatment selection, observed modifiers, overlap, and unmeasured-confounding concerns |
| Abstention output | Disease specialist | Review-only explanation, option set, or no treatment output; record subsequent clinician action |
| Safety | Disease specialist | Organ-function requirements, drug interactions, lab freshness, and versioned rules |
| Data and evaluation approval | Governance and professor | Access, linkage, retention, disclosure, partitions, external validation, and prospective-study authorization |

Record reviewer, decision, rationale, approval date, and protocol version for
each item. Empty fields mean unresolved, not implicit approval. RA benefit
constants and laboratory freshness assumptions must not be copied into oncology.

## Additional statistical question exposed by the RA diagnostic

Should treatment value mean utility while a patient remains in care, or utility
under complete follow-up where dropout is missingness? The present Q fitting and
legacy reference evaluation do not clearly share this choice. Decide the target
before using better agreement with either reference as evidence of improvement.
Likewise, specify optimal versus a particular learned continuation policy and
whether future treatment choices must obey the safety catalog.

For the separate synthetic RA development profile, the user selected total
patient benefit, observation loss as missingness, and a frozen feasible learned
continuation policy. The [implemented research protocol](PATIENT_BENEFIT_PROTOCOL.md)
uses three stages without a calendar-time claim. This engineering direction
does not resolve the oncology estimand, clinical utility weights, or reviewer
approvals listed above, and does not redefine the legacy serving estimator.

## Data custodian request

Begin with a dictionary and aggregate feasibility counts, not direct identifiers
or bulk images. For each candidate source provide the version, access terms,
eligible unique patients, decision counts, action by stage counts, event counts,
follow-up distribution, missingness, result-availability timestamps, and overlap
with other sources. Apply institutional small-cell disclosure rules.

Use the [source inventory template](../examples/oncology_source_inventory_template.json)
to record evidence and unresolved fields, then map an approved cohort to the
[feasibility contract](ONCOLOGY_DATA_FEASIBILITY.md). The structural checker is
not an eligibility, positivity, endpoint, or causal-validity certificate.

An [initial metadata inventory](../examples/oncology_source_inventory_initial.json)
records a readable official I-SPY2 page and unresolved CFB-GBM access checks.
The [official I-SPY2 legacy page](https://wiki.cancerimagingarchive.net/pages/viewpage.action?pageId=70230072)
lists a combined clinical CSV for the imaging cohort. This is a resource lead,
not an acquired or eligible treatment-choice cohort. The current TCIA collection
pages failed direct retrieval in this run; no clinical tables or images were
downloaded, and no study-specific access approval is implied.

## Implementation dependencies

Engineering diagnostics can proceed without clinical approval. Regimen catalogs,
endpoint-specific models, clinical safety rules, and patient sample-size targets
depend on the decisions above. Public response-prediction data cannot silently
replace the longitudinal treatment-choice data needed by the
[treatment-value SAP draft](ONCOLOGY_ESTIMAND_SAP_DRAFT.md).

No email has been sent, institution contacted, controlled data requested, or
clinical workflow activated by creating this document.
