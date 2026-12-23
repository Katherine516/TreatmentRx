# Study E5h · Protecting function at month 12

**13 December 2026 · Completed synthetic development study · Hold confirmation**

The month-12 constraint reduced sustained decline relative to full E5f in 19 of 20 fresh cohorts. Across 200,000 simulated patients, H produced 94 fewer sustained declines than E5f. It improved net benefit over the early-only policy E, but the comparison with E left a possible increase in sustained decline unresolved. **Progression remains the main barrier.** Compared with E5d, H produced 459 fewer sustained declines and 68 more advanced outcomes. Keep oldest reports first as the reference.

[Protocol](STUDY_E5H_DEVELOPMENT_PROTOCOL_20261213.md) · [Code and reproduction](../e5h/README.md) · [Audit](e5h/audit.json) · [Decision checks](e5h/screen.csv)

![Paired comparisons and timing of first sustained decline](e5h/comparison.png)

## 1. What changed

[Study E5g](STUDY_E5G_DEVELOPMENT_RESULTS_20261212.md) identified higher sustained decline when full E5f replaced E5e at month 12. Here E, F and H share the same E5f actions at month 6 and patient histories through the month-12 assessment. E then uses E5e (T), F uses E5f and H adds a requirement that predicted prevention of sustained decline must at least match T. All three subsequently apply T at month 18 on their own histories. D uses oldest reports first throughout. K uses E5d throughout.

H preserves the original progression buffer, nonnegative predicted mean function gain and group quotas. It keeps T unless a verified whole-patient selection strictly improves predicted net B24 while meeting every requirement. A forecast constraint does not guarantee protection for individuals or for the realized cohort.

Twenty new independent blocks each trained on 1,000 synthetic usual-care histories and assessed 10,000 other agents. Random draws, treatment selection, observation and receipt were paired across arms. Each arm made 1,667, 1,667 and 1,666 requests per cohort at months 6, 12 and 18, or 100,000 per service. The six services reuse these cohorts. The estimates below use unadjusted two-sided 95% paired t intervals over 20 block differences. No archived outcome enters a fresh estimate.

## 2. Outcomes at the same workload

[Base-service means](e5h/policies.csv) and [cohort data](e5h/cohorts.csv) use all starters. Sustained decline means at least two consecutive post-baseline visits below starting function, even after later recovery. Advanced disease is measured at month 24. Both events may occur in one person. Net B24 deducts reassessment, delay and extra-visit charges from the synthetic terminal score.

| Policy | Advanced disease | Sustained decline | Mean function | Net B24 | Reached at least once |
|---|---:|---:|---:|---:|---:|
| D · oldest first | 17,350 | 65,585 | 2.276805 | 0.6189845 | 83,727 |
| K · E5d | 17,269 | 65,842 | 2.278665 | 0.6205610 | 83,731 |
| E · early only | 17,337 | 65,377 | 2.279730 | 0.6204934 | 83,741 |
| F · full E5f | 17,332 | 65,477 | 2.280535 | 0.6208040 | 83,770 |
| **H · E5h** | **17,337** | **65,383** | **2.280350** | **0.6207300** | **83,759** |

[Paired differences](e5h/contrasts.csv) subtract the right-hand policy. Lower event rates and higher net benefit are favorable.

| Contrast | Advanced per 10,000 | Sustained decline per 10,000 | Net B24 × 1,000 |
|---|---:|---:|---:|
| H − D | −0.65 [−3.50, 2.20] | −10.10 [−15.65, −4.55] | +1.746 [1.303, 2.188] |
| H − K | +3.40 [0.72, 6.08] | −22.95 [−27.70, −18.20] | +0.169 [−0.135, 0.473] |
| H − E | 0.00 [−1.38, 1.38] | +0.30 [−2.21, 2.81] | +0.237 [0.051, 0.422] |
| H − F | +0.25 [−0.61, 1.11] | −4.70 [−6.26, −3.14] | −0.074 [−0.184, 0.036] |
| F − E | −0.25 [−1.99, 1.49] | +5.00 [1.92, 8.08] | +0.311 [0.098, 0.523] |

**Mechanism result.** The unprotected month-12 switch reproduced the late excess seen in E5g. Compared with E, F produced 100 additional sustained declines. H produced six additional declines. H therefore removed 94 of the 100 excess events on a net-count basis. The interval for H − E still exceeds zero at its upper end, so the prespecified protection requirement against E was missed. H retained about 76% of the estimated incremental net gain of F over E. The net difference between H and F remained uncertain.

## 3. When the differences arose

| Difference in first sustained events | Month 12 | Month 18 | Month 24 | Total |
|---|---:|---:|---:|---:|
| F − E | 0 | −36 | +136 | +100 |
| H − E | 0 | −34 | +40 | +6 |
| H − F | 0 | +2 | −96 | −94 |

All three recorded 35,383 first events by month 12, before the changed decision. Against F, the reduction at month 24 was 4.80 per 10,000 [3.32, 6.28]. There was no clear compensating increase at month 18. Against E, the small overall difference combines fewer earlier events with more late events. A total alone obscures that distinction.

**Patient trajectories.** Compared with D, H produced 315 more people ever observed below baseline but 202 fewer with sustained decline. The mean maximum drop was 0.00227 points smaller. There were 3,718 repeated declines after return under H and 3,679 under D. Of those declining before month 24, 26,591/82,532 (32.22%) later returned under H and 26,224/82,423 (31.82%) under D. The denominators depend on the policy, so these percentages are descriptive. Visits cannot establish continuous duration or cancer recurrence.

## 4. Forecasts and the month-18 replay

In the base service, 313/320 flexible groups admitted a verified positive solution relative to local D. In 233 groups H strictly improved on T, changing 4,152 of 33,340 month-12 recipients. The other 87 groups kept T, including seven that fell back to D. Two of those seven lacked a positive fractional solution, three failed the integer step and two were unresolved. H preserved the predicted prevention requirement in every group. Of the recipient changes, 3,250 occurred in groups with essentially zero T prevention gain. See [searches](e5h/searches.csv), [protection totals](e5h/protection.csv) and [queues](e5h/queues.csv).

The [month-12 forecasts](e5h/forecast.csv) predicted 5.80 fewer sustained declines per 10,000 for H versus F. The simulated reduction was 4.70. Against E, the prediction was 0.47 fewer while the simulation showed 0.30 more. The net gain forecast against E was +0.000331 and the realized gain was +0.000237. Aggregate agreement cannot establish individual calibration.

We replayed each policy's own first two decisions and replaced only month 18 with actual oldest-first allocation, keeping draws and quotas fixed. All states through month 18 matched their original paths. In H, the training-based age model implied approximately 34,984 requests on the observed waiting lists versus 33,320 available. T and D agreed on 22,121 recipients, changing 11,199 selections while preserving the same prior-request split. The oldest-first replay tests a concrete alternative continuation. It does not reproduce the training probabilities exactly.

| Sustained decline per 10,000 | T at month 18 | D at month 18 | Change from D to T [95% interval] |
|---|---:|---:|---:|
| H − E | +0.30 | +0.30 | 0.00 [−0.61, 0.61] |
| H − F | −4.70 | −4.80 | +0.10 [−0.35, 0.55] |
| F − E | +5.00 | +5.10 | −0.10 [−0.81, 0.61] |

The late excess persisted under D. This test provides little support for the month-18 continuation rule as its main explanation. H versus F showed 14 fewer declines among 33,340 agents requested at month 6 and 80 fewer among the remaining 166,660. The [prior-request comparisons](e5h/continuation.csv) use common pre-switch status. The [allocation breakdown](e5h/allocation.csv) instead uses requests through month 12.

## 5. Decision and service sensitivity

**H passed seven of nine base requirements.** Against D, mean function improved by 0.003545 [0.002380, 0.004710] and raw B24 by 0.001746 [0.001304, 0.002188]. Net benefit improved in every cohort and its lower bound exceeded 0.001. Sustained decline passed. The smallest of ten marginal B24 differences was +0.001269 in the hidden slow-recovery group. Worst request and reach lower bounds were −0.000245 and −0.002255, both above −0.01.

Overall progression and [observed subgroup progression](e5h/observed.csv) failed. Thirteen fewer advanced outcomes versus D did not rule out worsening. All six observed subgroup upper bounds exceeded zero. Comorbidity present had the largest upper bound, +5.77 per 10,000. [All subgroup intervals](e5h/groups.csv) are descriptive beyond the specified checks.

| Service | H − F sustained decline per 10,000 | H − D net lower bound | H − D advanced upper per 10,000 |
|---|---:|---:|---:|
| Base | −4.70 [−6.26, −3.14] | 0.001303 | +2.20 |
| Instant | −5.40 [−6.72, −4.08] | 0.001467 | +2.21 |
| No waiting hazard | −4.65 [−5.90, −3.40] | 0.001404 | +1.13 |
| Slow | −4.15 [−5.72, −2.58] | 0.000744 | +5.42 |
| High waiting hazard | −4.60 [−5.83, −3.37] | 0.001231 | +2.70 |
| Rolling deadlines | −2.35 [−3.43, −1.27] | 0.000775 | +1.49 |

All six services favored H over F on sustained decline. Slow and rolling missed the net threshold against D. No policy passed all criteria in any service. Across 4,598 searches, 81 remained unresolved, including 71 in rolling. Exact enumeration excluded a qualifying solution in 52 additional rolling groups. All unresolved cases retained T.

## 6. Recommended next move

**Study E5i should isolate where E5d gains progression protection.** Keep D as reference and H as the functional benchmark. Start with month 6 because K's summed predicted progression reduction was 46.57 versus 16.23 for H on the same initial queues. The later forecasts use different histories and cannot localize the difference. H and E had identical final advanced counts despite different month-12 choices. Tightening month 12 alone has limited support.

1. Prespecify a paired 2 × 2 × 2 comparison that independently switches between the K and H rules at months 6, 12 and 18. Include D. Use 20 fresh development blocks with fixed budgets. The first contrast should replace only H's month-6 rule with K. Track first advanced disease, progression during waits, downstream allocation and treatment changes.
2. Preserve the month-12 prevention constraint in the candidate with K at month 6. Require progression improvement without giving back the gains on sustained decline, net benefit or access. Report visit interactions and all failed comparisons. Keep current thresholds and reserve independent data for any later confirmation.
3. Obtain real service deadlines, report ages, prior requests, receipt, longitudinal function and progression data before translating the synthetic results. The [workflow audit](../e5c/README.md#local-workflow-timing-audit) provides a starting point.

## Verification

The development run used snapshot `2a244398996d5e9a4a7b3c0cc87c7477856ad325`, Python 3.9.7 and seven workers. All 20 blocks finished without execution errors. The [audit](e5h/audit.json) records 431 locked inputs and 12 CSV checksums. All 97 E4–E5h tests passed, including earlier-policy reproduction on an independent fixture. Independent calculations reproduced 2,400 overall, 8,640 subgroup and 1,296 continuation intervals, all 24 decision rows and allocation checks across 4,598 searches. Earlier results remain intact. No clinical serving change, calibration or confirmation was performed.
