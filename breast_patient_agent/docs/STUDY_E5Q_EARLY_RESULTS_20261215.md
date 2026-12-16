# E5q supplement · Who lost later access, and how stable was month-6 priority?

15 December 2026 · Synthetic development · [Main study](STUDY_E5Q_RESULTS_20261215.md) · [Supplement plan](STUDY_E5Q_EARLY_PLAN_20261215.md) · [Data dictionary and reproduction](../e5q_early/README.md) · [Audit](e5q_early/audit.json)

**Keep 1,667 / 1,667 / 1,666 slots and the original protected policy as a research reference.** Moving 100 slots from month 12 to month 6 changed who received later service. A small initial advantage persisted for many early beneficiaries, while outcomes in other patients offset much of that difference. The original two-service benefit and recovery criteria remain unmet. Reserve fresh cohorts.

This addendum separates two sources of evidence. Section 1 uses the original full E5q histories. Section 2 changes the month-6 objective fit and follows decisions only to the next scheduled state. Both use the same 40 archived synthetic cohorts of 10,000 agents. The main estimates use the 36 outside the earlier solver probes. Paired 95% t intervals average the three possible futures for each cohort before comparing cohorts. They are descriptive, with many comparisons on previously used data. The recovery labels are available for evaluation only.

## 1. Earlier appointments displaced other patients

The primary example follows the most promising rolling schedule from E5p, oldest first at month 6 and protected optimization thereafter (DCW). Its net improvement over the same policy with original quotas was 0.0001154. Subtracting the effect of moving slots under oldest first throughout left 0.0000451 [−0.0000417, +0.0001319]. The data cannot establish additional value from optimization in this comparison.

![Progression at each visit and contributions by first change of appointment](e5q/mechanism.png)

The following [visit counts](e5q_early/recovery.csv) are per 10,000 starters in each group. Added means a request only in the earlier schedule. Displaced means a request only in the original schedule. Completions and changed orders refer to the schedule with the request. The last column compares actual treatment received across schedules. Receipt equals the order by design. Service may fail and a waiting event can suppress advice.

| Visit and direction | Group | Requests | Completed | Changed order vs old report | Different receipt |
|---|---|---:|---:|---:|---:|
| 6 added | Slow | 100.71 | 90.21 | 31.10 | 31.18 |
| 6 added | Fast | 99.15 | 89.02 | 29.84 | 29.90 |
| 12 added | Slow | 160.45 | 144.81 | 34.22 | 34.49 |
| 12 added | Fast | 152.22 | 138.00 | 34.48 | 34.71 |
| 12 displaced | Slow | 261.33 | 234.66 | 60.20 | 60.30 |
| 12 displaced | Fast | 251.07 | 226.05 | 59.46 | 59.56 |
| 18 added | Slow | 200.90 | 181.06 | 41.81 | 42.37 |
| 18 added | Fast | 213.08 | 191.02 | 44.62 | 44.99 |
| 18 displaced | Slow | 199.42 | 178.15 | 42.09 | 42.99 |
| 18 displaced | Fast | 214.84 | 192.65 | 45.17 | 46.09 |

The slow group lost **10.25 more month-12 requests per 10,000** [3.71, 16.80] and gained 8.23 more than the fast group. The difference in changed orders among displaced requests was +0.74 [−2.10, 3.59]. A net cut of 100 slots can displace more than 100 requests because changing prior access and treatment changes eligibility and ranking. At month 18 the total capacity stayed fixed, yet many appointments went to different people.

### Persistence and later losses

By month 12, 1.52 slow and 1.48 fast agents per 10,000 had reached advanced disease only under the original schedule. Of those, 1.34 and 1.29 respectively remained free of that simulated state through month 24 under the shift. These counts cannot establish what happens after follow-up.

To avoid double counting, the table attributes month-24 differences to each patient's **first** changed request. Each cell counts additional advanced cases per 10,000 group starters under the shifted schedule. Each row sums to its total before rounding. The grouping is descriptive and depends on decisions already taken.

| Service and recovery | 6 added | 12 added | 12 displaced | 18 added | 18 displaced | Total [95% interval] |
|---|---:|---:|---:|---:|---:|---:|
| Rolling slow | −1.23 | −2.18 | +2.86 | −2.69 | +2.52 | −0.73 [−1.55, +0.10] |
| Rolling fast | −1.21 | −1.70 | +3.23 | −3.40 | +2.85 | −0.23 [−1.29, +0.83] |
| Batch slow | −1.00 | −4.17 | +5.42 | −4.04 | +3.86 | +0.07 [−0.97, +1.10] |
| Batch fast | −1.19 | −4.03 | +4.19 | −4.30 | +4.75 | −0.58 [−2.41, +1.26] |

The direct change in the slow-minus-fast progression gap was −0.50 [−1.75, +0.75] in rolling and +0.65 [−1.71, +3.00] in batch. There is no clear difference between groups in the overall progression effect. The rolling sustained-decline gap narrowed by 3.14 per 10,000 [1.11, 5.17 fewer], small relative to the roughly 20 percentage point baseline gap under equal CW.

## 2. Does month-6 optimization survive retraining?

At the same month-6 queues, we changed only the 40,000-history objective fit. The original fit used seed 191212000 and the two refits used 201212000 and 211212000. All preserve the same local protection models, solver, service conditions and ties. The [terminal check](STUDY_E5Q_RESULTS_20261215.md#6-what-independent-training-changed) had held the incoming month-18 queue fixed. This additional diagnostic isolates month 6. Neither refit experiment retrains the entire sequential policy.

The [screen](e5q_early/activity.csv) asks how much of the less constrained H optimizer's predicted improvement over oldest first is achieved by CW, using the same evaluation model for both. At least 10% is required, alongside gains in half of cohorts and movement of 1% of slots in both the primary and full sets. This is a forecast-based activity measure. It does not measure a percentage reduction in progression.

| Service | Month-6 slots | Original | Refit 1 | Refit 2 | Original appointments retained by refits 1 / 2 |
|---|---:|---:|---:|---:|---:|
| Batch | 1,667 | 11.67% | 17.22% | 9.07% | 89.2% / 87.3% |
| Batch | 1,767 | 11.65% | 17.73% | 9.22% | 89.9% / 91.3% |
| Rolling | 1,667 | 5.58% | **10.16%** | 3.56% | 95.8% / 96.8% |
| Rolling | 1,767 | 5.48% | 9.87% | 3.50% | 96.1% / 96.9% |

**One rolling fit narrowly passed at the original quota when evaluated with its own score.** On all 40 it reached 11.06%. At the shifted quota it reached 10.88% on all 40 but fell short on the primary 36. All three fits made positive gains in enough cohorts and moved enough slots. The unstable component was the fraction of predicted H gain.

### Separate changes in the scoring model from changes in appointments

Each row below fixes the appointments chosen on original-capacity rolling queues. Each column changes the model used to score both those appointments and the H reference.

| Chosen by | Original score | Refit 1 score | Refit 2 score |
|---|---:|---:|---:|
| Original | 5.58% | 8.88% | 3.84% |
| Refit 1 | 5.41% | 10.16% | 2.77% |
| Refit 2 | 4.99% | 7.76% | 3.56% |

The only passing cell fell to 5.41% and 2.77% under the two other scores. Across the 36 cohorts, refit 1 moved 3,222 slots away from oldest first. Only 1,610 of those additions overlapped the original 2,553. The high overall retention includes many unchanged oldest-first choices.

Refit 1 had positive gains in 169 of 360 rolling windows, versus 157 for the original and refit 2. Optimistic continuous solver bounds at this quota were 22.64%, 31.82% and 18.74% of H respectively. These bounds leave room for improvement but cannot establish whether integer assignments can achieve it. The results do not identify a single binding protection.

### What happened by month 12?

[Paired month-12 comparisons](e5q_early/effects.csv) below use the original rolling capacity and compare each refit against original CW. Counts and function sums are per 10,000 starters. Positive progression changes are adverse.

| Outcome | Refit 1 [95% interval] | Refit 2 [95% interval] |
|---|---:|---:|
| Different orders across fits | 41.50 [23.20, 59.80] | 32.31 [19.66, 44.97] |
| Change in completed reassessments | −0.05 [−0.72, 0.63] | +0.34 [−0.28, 0.97] |
| Change in orders altered by a completed report | −3.54 [−5.88, −1.19] | +0.96 [−0.26, 2.18] |
| Change in sum of function levels | −1.29 [−2.37, −0.21] | +0.56 [−0.60, 1.71] |
| Progression overall | +0.31 [−0.02, +0.63] | −0.02 [−0.33, +0.29] |
| Progression in slow recovery | +0.25 [−0.15, +0.66] | −0.05 [−0.52, +0.42] |
| Progression in fast recovery | +0.37 [−0.14, +0.87] | +0.02 [−0.41, +0.45] |

The fit passing its own forecast screen showed no clear progression improvement and a small decrease in simulated function. The function difference for refit 1 is about −0.000129 per person. The fits are shared by all cohorts, so intervals reflect cohort variability conditional on training. Selecting the strongest training seed would give a misleading impression of stability.

Holding each fit fixed and shifting 100 slots earlier reduced month-12 progression per 10,000 by 1.25, 1.68 and 1.41 in rolling and 0.94, 1.19 and 1.63 in batch, respectively. The same shift under oldest first reduced progression by 1.37 and 1.39. All eight unadjusted intervals excluded zero. Earlier service had a consistent early effect across fits. Later displacement remains the unresolved issue.

## 3. Decision and next move

**Hold fresh confirmation and stop searching for a preferred quota or seed on this archive.** The strongest rolling candidate in the main study gained 0.000423 over original oldest first, below the 0.001 target. No transfer cleared both recovery groups' progression checks. Reoptimizing individual visits cannot overturn this full-path result.

For the next development step, measure the service pathway before testing another scheduling rule. Define request, completion, result time, accuracy against a reconciled reference, changed order, treatment actually received and additional visit burden. Separate first from repeat requests and preserve denominators for failures. Prioritize month 12 because that is where deferred access offset much of the early gain. Document which quantities can be estimated from available records and which require explicit sensitivity ranges. The current simulator equates orders with receipt and cannot identify any additional effect of nonreceipt. Keep the protected benchmark and original thresholds fixed.

Verification reproduced the seven E5q tables and audit from 480 paired replay files, including 810 overlapping estimates from E5p. The new analysis matched 36 earlier activity rows and 96 progression intervals, reconciled 162 group-specific progression totals and reproduced the original visit and first-difference summaries. A separate verifier rebuilt 1,440 interval estimates and 108 activity rows and checked accounting in 324 group partitions. These are retrospective synthetic diagnostics, without clinical validation or a change to TreatmentRx serving.
