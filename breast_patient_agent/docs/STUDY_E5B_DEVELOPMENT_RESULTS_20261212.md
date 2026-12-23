# Study E5b · Can reassessment reduce progression at a fixed workload?

**12 December 2026 · Completed synthetic development study · No clinical use**

**Recommendation for discussion.** Keep the constrained policy P as a development candidate at **0.5 requests per starting patient**. At **1.0**, retain oldest reports first (D) as the research reference. P reduced the simulated advanced-disease share at both capacities. Only the lower capacity also showed a clear gain in burden-adjusted benefit. **Average function fell slightly at both capacities.** A zero-loss requirement for function would reject P in both settings. Hold confirmation until the objective and workflow assumptions are resolved.

[Recorded protocol](STUDY_E5B_DEVELOPMENT_PROTOCOL_20261212.md) · [Reproduction guide](../e5b/README.md) · [Audited tables](e5b/) · [Workflow data and linkage audit](E5B_WORKFLOW_DATA_20261212.md)

## 1. The primary comparison

Each number is P minus D at equal visit-level request counts. Brackets give paired 95% intervals across 20 independent training and evaluation blocks. The advanced-disease row is in percentage points (pp). Lower is better for that row. Higher is better for the other outcomes.

| Month 24 outcome | 0.5 requests per starting patient | 1.0 request per starting patient |
|---|---:|---:|
| Advanced disease, pp | **−0.1155** [−0.1553, −0.0757] | **−0.1195** [−0.1491, −0.0899] |
| B24 | +0.001168 [+0.000661, +0.001674] | +0.000284 [−0.000081, +0.000649] |
| Burden-adjusted B24 | **+0.001167** [+0.000660, +0.001674] | **+0.000286** [−0.000079, +0.000650] |
| Function, 0–3 | −0.001525 [−0.002757, −0.000293] | −0.003180 [−0.004459, −0.001901] |
| Lowest of ten subgroup mean B24 changes | +0.000371 | −0.000614 |
| Prespecified development screen | **Pass** | **Fail on raw and net B24** |

At the lower capacity, advanced disease fell from 8.7350% to 8.6195%. That is 231 fewer advanced outcomes across 200,000 matched synthetic histories. Net benefit improved in 19 of 20 cohorts. At the higher capacity, the corresponding rates were 8.2470% and 8.1275%, with net improvement in 11 of 20 cohorts. The higher-capacity interval allows both a small loss and a gain. These paired counts describe the simulator and do not estimate effects in patients.

Both comparisons met the prespecified function lower bound of −0.05. Both intervals lie below zero. The distinction matters because B24 multiplies a disease score by function, so greater disease control can conceal a functional loss. There is no clinically validated interpretation of these synthetic margins. A pass at lower capacity does not establish that a smaller budget is preferable. Each comparison asks how to allocate a given budget.

![Differences from oldest reports first across four policies and two budgets](e5b/comparison.png)

[Paired intervals](e5b/contrasts.csv) · [All decision criteria](e5b/screen.csv) · [Absolute outcomes](e5b/policies.csv)

## 2. What the agents did

[Study E4](STUDY_E4_DEVELOPMENT_RESULTS_20261212.md) left the guarded treatment-selection hypotheses unsuccessful. [Study E5](STUDY_E5_DEVELOPMENT_RESULTS_20261212.md) found that its benefit ranker G could improve the composite while increasing progression relative to D. Both remain completed results. E5b changes how reassessment slots are allocated. It holds the treatment rule and the patient response model constant.

- Each block fits a model to 1,000 usual-care histories and assesses 10,000 separate patient agents. The 20 fresh blocks share no seeds with E5. All strategies replay the same patients and underlying draws within a block. The uncertainty calculation uses 20 paired differences, with no adjustment for exploratory comparisons.
- At months 6, 12 and 18, the agent considers stale reports for eligible patients. It uses only released observations, prior reconciled disease states and received orders. It estimates what a new assessment could change in expected net B24 and advanced disease at month 24. Later visits are modeled using D's training-log request fractions by age of report. Each policy then acts again on its own evolving observations. The forecast approximates that continuation.
- P reserves half the slots for the greatest predicted **reduction** in progression from a new assessment. It fills the remainder by net benefit. It then swaps unreserved selections until projected progression reduction reaches D's projected reduction plus 25% of the distance to the best possible reduction in that queue. These are design choices. The guarantee applies only to predicted scores on one queue.
- Patient agents can wait, receive an unusable or incorrect report, need another visit, or progress while waiting. The same simple advice rule applies to the final available information with 90% acceptance and full receipt of the resulting order. The base service assumes seven days, 90% completion conditional on no waiting event and 98% accuracy on completion. Net B24 subtracts synthetic charges for attempts, extra visits and waiting.

Each cohort allocated exactly 1,667 / 1,667 / 1,666 requests at low capacity and 3,334 / 3,333 / 3,333 at higher capacity. Every quota matched. Repeat requests were allowed. At the two capacities, 41.39% and 68.10% of P's starting patients were reassessed at least once. Under D the corresponding shares were 41.86% and 69.57%.

## 3. What drove the result

The following base-service means compare each policy with D. Net changes are multiplied by 1,000 for readability.

| Policy | Advanced, pp at 0.5 | Net × 1,000 at 0.5 | Advanced, pp at 1.0 | Net × 1,000 at 1.0 |
|---|---:|---:|---:|---:|
| G · E5 benefit ranking | +0.5050 | +3.813 | +0.3280 | +2.824 |
| V · Benefit with future reassessments | +0.5080 | +3.844 | +0.3290 | +2.816 |
| R · Half reserved for progression reduction | +0.2300 | +2.788 | +0.1655 | +2.075 |
| P · Reserve plus progression constraint | **−0.1155** | +1.167 | **−0.1195** | +0.286 |

Forecasting later reassessments alone changed little. The reserve reduced the excess progression seen with V. Only P reversed its sign. In the base scenario, P's extra constraint replaced 24,238 of 100,000 provisional slots at low capacity and 25,618 of 200,000 at higher capacity. Compared with D on P's current queues, 36.4% and 16.9% of slots went to different recipients. These are local allocation comparisons. D's independently simulated histories can diverge after the first visit.

P passed the full screen against random allocation C and no requests A at both capacities. Relative to random allocation, advanced disease fell by 0.4475 and 0.6580 pp. P gave up net benefit relative to G in both settings. Evaluating only against random allocation would have missed the higher-capacity failure against D.

[Queue diagnostics](e5b/queues.csv) · [Visit flows](e5b/visits.csv) · [Cohort results](e5b/cohorts.csv)

## 4. Function, subgroups and feasibility

All ten overlapping subgroups had lower mean progression under P than D at both capacities. The slow-recovery group had the smallest B24 difference at each capacity and a mean function difference of −0.00536 at 1.0. At 0.5, patients with simulated comorbidity received 0.0355 fewer requests per person than with D. Broad subgroup means can obscure individual losses. Latent recovery and susceptibility were available only for evaluation. [Subgroup differences and denominators](e5b/subgroups.csv)

| Scenario | P − D net × 1,000 at 0.5 | Full screen | P − D net × 1,000 at 1.0 | Full screen |
|---|---:|---|---:|---|
| Base | +1.167 | Pass | +0.286 | Fail |
| Instant and perfect | +0.739 | Pass | −0.512 | Fail |
| No added wait hazard | +0.852 | Pass | −0.299 | Fail |
| Slower, less reliable | +1.280 | Pass | +0.277 | Fail |
| Higher wait hazard | +1.435 | Pass | +0.468 | Pass |
| Ten sequential deadline windows | +1.051 | Pass | +0.130 | Fail |

P met the progression criterion in all scenarios. Only higher wait hazard produced a complete pass at 1.0. That sensitivity cannot rescue the primary result. The sign change in net benefit under perfect or hazard-free service makes calibration important. The window exercise used equally sized, randomly ordered synthetic arrivals and fixed quotas. It did not reproduce actual clinic congestion, cancellations or deadlines.

## 5. Next decision

1. **Agree on the function requirement.** Keep the zero-additional-progression constraint. Ask whether a small functional decline is acceptable and how function should be measured. If zero functional loss is required, retain D at both capacities and develop an explicit function constraint in a separate study. Preserve the original E5b criteria.
2. **Obtain one linked oncology workflow.** The [public demo linkage exercise](E5B_WORKFLOW_DATA_20261212.md) tests time ordering only. Establish real coverage, service turnaround and failure, decision and receipt times, extra visits and actual deadlines before tuning or sizing a confirmation study.
3. **Prioritize low-capacity replication after calibration.** Use historical arrivals for a chronological replay, retain D as the active comparator and track the groups receiving fewer slots. Prespecify the smallest meaningful net improvement and functional margin. Size a fresh independent study for the most demanding outcome. Keep the 1.0 result separate. No confirmation has started.

## 6. Audit trail

The experiment ran with Python 3.9.7 and four workers from detached snapshot `5757e7db6839b9a5b46392330fc529bcf3bdbfa0` after archiving completed E5 at `9621d550e6084be02302302685165deb763faa29`. All 20 blocks finished without failure. The [audit](e5b/audit.json) covers 287 input files, block checksums, service flows, window quotas, predicted constraints, subgroup totals and seven CSV tables. No-request and perfect universal controls reproduced the E4 state paths. A separate replay of block 0 matched the saved checksum. The 45 E4, E5 and E5b tests passed. The historical E4 and E5 records and tables still match their hashes.
