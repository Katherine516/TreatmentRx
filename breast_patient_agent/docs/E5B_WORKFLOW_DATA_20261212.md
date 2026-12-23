# E5b · Workflow data feasibility

12 December 2026 · Independent of the [synthetic experiment](STUDY_E5B_DEVELOPMENT_RESULTS_20261212.md)

**The immediate data need is a linked timeline for one breast oncology workflow.** No suitable local export was available. E5b used the E5 timing and service assumptions unchanged. The demo below checks whether we can reconstruct events and measure missing links. It supplies no model inputs.

## Public linkage exercise

The audit uses Johnson et al. (2023), [MIMIC-IV Clinical Database Demo v2.2](https://physionet.org/content/mimic-iv-demo/2.2/), PhysioNet, [DOI 10.13026/dp1f-ex47](https://doi.org/10.13026/dp1f-ex47). See the dataset page for attribution and license terms. This small hospital sample is unsuitable for estimating a breast cancer reassessment service.

We joined the [hospital tables](https://physionet.org/content/mimic-iv-demo/2.2/hosp/) within the same patient and admission. Each new [medication order](https://mimic.mit.edu/docs/iv/modules/hosp/poe.html) serves as a time anchor. Take the latest blood creatinine measurement (item 50912, confirmed against the dictionary) whose [lab storage time](https://mimic.mit.edu/docs/iv/modules/hosp/labevents.html) was strictly before order entry. Exclude missing keys or timestamps and reversed lab times. Find the first [eMAR](https://mimic.mit.edu/docs/iv/modules/hosp/emar.html) entry marked exactly `Administered` with the same order ID at or after order entry. Keep orders with neither link in the denominator.

| Linkage check | Orders | Share of 15,278 |
|---|---:|---:|
| Prior stored lab | 11,026 | 72.2% |
| Matching administration at or after order | 5,155 | 33.7% |
| Both links | 3,800 | 24.9% |

Of 3,003 lab rows, 637 lacked a required key or time. For 57 orders an earlier administration timestamp was present and ignored for the forward link. A later valid event could still qualify. See [aggregate results and source hashes](e5b/hospital_linkage.json). Medians in that file use each applicable linked subset separately. An assessment may be reused for many orders.

Storage, order entry and administration documentation are imperfect proxies. They do not show when a clinician read a report, why a decision was made, or whether missing documentation means nonreceipt. A creatinine measurement and a medication order in one admission can be unrelated. These counts are order-level linkage coverage only. They cannot estimate cancer care delays, service failure, treatment effects or adherence.

The [audit script](../e5b_analysis/timeline.py) reads the four public files in memory. It saves only aggregate statistics and hashes. To repeat, run from the repository root with network access, curl and an unused destination.

```bash
PYTHONPATH=src:breast_patient_agent python3 -m e5b_analysis.timeline /tmp/e5b-public-linkage.json
```

## Minimum authorized oncology extract

Start with one site, one decision type and one consistently defined assessment. Include every eligible decision, even if no request was made, service failed, or a patient never received treatment. Keep record-level extracts in an approved environment outside the repository. Use pseudonymous keys and a common relative time origin that preserves within-patient chronology. For queue reconstruction preserve synchronized arrival and capacity information across patients, for example using shared deidentified service-day and time-slot keys. Independent patient date shifts alone break the queue.

| Records | Required fields | Use |
|---|---|---|
| Eligibility and arrivals | Patient, encounter, decision and site IDs, eligibility, arrival, urgency, latest actionable time, available slots per window | Replay who competed for each slot and who missed the deadline |
| Observations | Report ID and version, measurement type and result, assessment time, first provider-visible release, corrections, missingness reason | Reconstruct exactly what was visible and quantify stale information |
| Reassessment | Request ID and time, repeat collection and release, failure or cancellation reason, adjudicated reference result and release | Estimate turnaround, completion, error and the fraction of prior states reconciled by the next visit |
| Decision and exposure | Decision time and action, order ID and time, first actual receipt, declined or modified care, reason for delay | Separate timing, treatment choice and receipt |
| Burden | Extra encounters, travel or waiting time, patient-reported burden, missed visits | Estimate resource use and elicit defensible weights separately |
| Baseline and follow-up | Baseline disease, comorbidity, functional measure, longitudinal progression dates, function, death, last contact and censoring | Check case mix, differential follow-up and endpoint definitions |

First quantify coverage and ordering anomalies by site, time and patient group with the [as-of audit](../e4/README.md#timestamp-audit-for-future-data). Manually adjudicate a sample of matched and missing links with the site. Distinguish missing data from failed service. Fit service parameters on a development partition and evaluate queue replay on a later period. Physiological transitions, utility weights and an effect of waiting require separate evidence. Observed timing associations cannot identify a causal delay penalty on their own.
