# Study E5m · Can observable function protect reassessment access?

13 December 2026 · Synthetic development · [Protocol](STUDY_E5M_DEVELOPMENT_PROTOCOL_20261213.md) · [Reproduction guide](../e5m/README.md) · [Fresh audit](e5m/audit.json)

**Decision — keep DDD as the research reference and hold confirmation.** Function-based count protection (A) passed feasibility at all visits. In 20 new cohorts it substantially restored slow-group access and reduced simulated progression in both recovery groups compared with oldest first. Its net benefit fell short of the required improvement. Compared with HHH it increased progression among other agents and lost net benefit in every cohort in both services.

The stronger rule (B) passed only one of six replay settings. A separate solver later found valid improvements in 113 of 132 sampled windows under the same constraints. This suggests a better next experiment than relaxing the protection requirement.

![Forecast benefit retained and realized progression versus the two controls](e5m/comparison.png)

## 1. Why test function?

[E5l](STUDY_E5L_DEVELOPMENT_RESULTS_20261213.md) found that HHH improved average outcomes while reaching fewer agents with a hidden slow-recovery propensity. The month-6 substitution left excess progression in that group. An exploratory diagnostic implicated agents still at their lower starting function at months 6 and 12, and those below their personal baseline at month 18.

At each visit E5m assigns four **observable** categories using current and initial function on the simulator's 0–3 scale. An agent may be below baseline, at baseline 2, at baseline 3 or above baseline. An agent whose score returns to baseline belongs to the corresponding baseline category. Slow recovery is a separate, fixed, hidden propensity that the evaluator uses only after decisions.

- **DDD** takes the oldest eligible reports first at all visits. Local D applies the same rule to the strategy's own current queue.
- **HHH** uses the optimized [E5h rules](../e5h/policy.py) at all three visits. It already preserves local D's slots by age, comorbidity, initial fitness and previous request.
- **A** also matches local D's counts for every function category separately for first and repeat requests. These are marginal counts within the service window. The same individuals need not be selected.
- **B** adds a nonnegative predicted progression reduction versus local D in every function category in the window. This forecast combines first and repeat requests. It cannot guarantee realized protection.

The [scheduler](../e5m/policy.py) searches 40 weighted rankings and allows paired one-slot exchanges between demographic cells of the same prior-request status. Each changed cell must improve forecast net B24, meet the historical progression buffer, avoid mean function loss and preserve sustained-decline protection. Cells with no acceptable change can keep D. A can use B's whole assignment if it offers greater forecast net gain. Both use only as-of information. All arms share the existing treatment and service models. The [reproduction guide](../e5m/README.md) gives the exact rules and limitations.

## 2. Archived feasibility

We reconstructed the first three paired futures from each of the 40 archived E5i and E5j cohorts in E5l. All HHH visit records matched. Month 6 is identical across futures, so it counts once. The 40 batch and 400 rolling month-6 windows plus 120 batch and 1,200 rolling windows at each later visit give 3,080 distinct decision windows across the two services. We compared H, A and B on these identical incoming histories, giving [9,240 records](e5m_replay/windows.csv). No candidate action changed a later archived queue.

The [gate](STUDY_E5M_DEVELOPMENT_PROTOCOL_20261213.md) required integrity checks, positive forecast net improvement over D in at least 20 of 40 cohorts, at least 10% of H's summed net improvement and at least 1% of D slots reassigned **at every visit in both services**. Those thresholds test whether the rule is sufficiently active for a development run. They have no clinical meaning. All percentages in the next table are ratios of totals in that row. Active cohorts have at least one improving window. Unchanged windows include full fallback to D.

| Service | Month | A active cohorts | A benefit retained | A slots moved | A unchanged windows | B active cohorts | B benefit retained | B slots moved | B unchanged windows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Batch | 6 | 36 | 19.78% | 6.56% | 4/40 | 1 | 0.16% | 0.03% | 39/40 |
| Batch | 12 | 40 | 11.06% | 6.53% | 5/120 | 25 | 0.38% | 0.17% | 91/120 |
| Batch | 18 | 40 | 57.40% | 21.83% | 1/120 | 35 | 5.82% | 2.29% | 44/120 |
| Rolling | 6 | 40 | 28.20% | 7.35% | 91/400 | 28 | 4.73% | 1.11% | 281/400 |
| Rolling | 12 | 40 | 18.77% | 6.58% | 238/1,200 | 40 | 3.89% | 1.07% | 669/1,200 |
| Rolling | 18 | 40 | 61.64% | 16.22% | 4/1,200 | 40 | 22.33% | 6.56% | 129/1,200 |

**[A qualified](e5m_replay/decision.json) in all six settings. B qualified only in rolling month 18.** The preferred stronger rule therefore stayed in replay. Month 12 in batch was the closest pass for A, at 11.06% of H's predicted net gain. B preserved its forecast floors but rarely improved on D at early visits. All bands could always keep D. This is a failure of the bounded search to demonstrate sufficient gain.

**Fallback and sparsity.** For A, 218/320 flexible demographic cells kept D in batch month 6 and 1,433/1,920 in batch month 12. In rolling month 12, 171/9,600 present function-by-prior groups had no free choice because all or none could be selected. The [summary](e5m_replay/summary.csv) also counts ties. For example, batch month 6 had 1,211 tied marginal scores on the net-only ranking across flexible cell-by-band queues. A common preassigned uniform broke ties. A changed 68 seats across function categories within demographic cells that month while preserving every required marginal count.

### Equal counts can still conceal forecast differences

Predicted reduction in advanced events versus local D for A, summed within each category and averaged per 10,000-person queue. Negative numbers indicate higher predicted progression. These contributions use **all starters** as the denominator. They are neither observed event rates nor per-category risks.

| Service | Month | Below baseline | At baseline 2 | At baseline 3 | Above baseline |
|---|---:|---:|---:|---:|---:|
| Batch | 6 | +0.004 | −0.526 | +0.602 | +0.192 |
| Batch | 12 | +0.425 | −0.289 | +0.004 | +0.161 |
| Batch | 18 | −1.206 | −0.028 | +1.663 | +0.370 |
| Rolling | 6 | −0.023 | −0.529 | +0.642 | +0.202 |
| Rolling | 12 | +0.310 | −0.282 | +0.121 | +0.169 |
| Rolling | 18 | −0.640 | −0.039 | +1.127 | +0.183 |

A restored counts but changed which patients received slots. The lower starting level was disadvantaged in both services early, and the largest month-18 forecast loss was below baseline. These forecasts assume the historical continuation model. Neither their magnitudes nor the candidate's sequence of future queues can be inferred by adding across visits.

## 3. Fresh 20-cohort development experiment

We froze A after replay and evaluated A, DDD and HHH on 20 new blocks, each with 1,000 separate training histories, 10,000 simulated starters and 20 paired futures. The 200,000 distinct assessment agents included 109,512 with the hidden slow propensity. The two services and three arms yielded 2,400 cohort trajectories. Repeated futures share starters and initial decisions. After month 6 each policy responds to its own history. The treatment model and 5,000 total requests per cohort stayed fixed.

[Effects](e5m/effects.csv) use the candidate minus the named reference. Reach means at least one reassessment request. Progression means advanced disease by month 24. Sustained decline means two consecutive visits below personal baseline. Event differences are per 10,000 starters of the indicated group. Brackets give unadjusted paired 95% intervals across the 20 equal-weight cohort means after averaging the futures. Service models share draws.

### Compared with oldest first (DDD)

| A minus DDD | Batch | Rolling |
|---|---:|---:|
| Slow reach, percentage points | −0.100 [−0.148, −0.051] | −0.048 [−0.102, +0.006] |
| Other reach, percentage points | +0.139 [+0.082, +0.196] | +0.053 [−0.019, +0.125] |
| Slow progression | −1.08 [−1.96, −0.20] | −0.75 [−1.20, −0.29] |
| Other progression | −2.31 [−3.18, −1.43] | −1.93 [−2.54, −1.32] |
| Overall progression | −1.635 [−2.435, −0.835] | −1.280 [−1.666, −0.894] |
| Overall sustained decline | −4.73 [−5.98, −3.48] | −3.76 [−4.85, −2.67] |
| Mean function | +0.000438 | +0.000501 |
| Net B24 | +0.000498 [0.000376, 0.000620] | +0.000384 [0.000299, 0.000469] |

Both recovery groups benefited on average. The other group benefited more, so the slow-minus-other progression difference still widened by 1.23 per 10,000 in batch and 1.18 in rolling relative to DDD. Equal local counts in the observable categories do not force equal reach across hidden traits.

**A passed eight of the original nine criteria and both added recovery-group progression checks in each service.** The failing criterion required the lower bound on net B24 improvement to exceed 0.001. Even the upper bounds fell short. Net B24 combines the simulator's disease-weighted terminal function with service costs. The observed gain is positive but smaller than the prespecified target. The cutoff is a research design choice.

### Compared with optimized scheduling (HHH)

| A minus HHH | Batch | Rolling |
|---|---:|---:|
| Slow reach, percentage points | +1.611 [1.515, 1.707] | +1.331 [1.221, 1.440] |
| Other reach, percentage points | −1.958 [−2.086, −1.829] | −1.620 [−1.762, −1.479] |
| Slow progression | −5.49 [−7.14, −3.85] | −3.32 [−4.70, −1.94] |
| Other progression | +8.43 [7.40, 9.46] | +6.69 [5.53, 7.85] |
| Slow-minus-other progression gap | −13.93 [−15.94, −11.91] | −10.01 [−12.06, −7.96] |
| Overall progression | +0.795 [−0.190, +1.780] | +1.205 [+0.422, +1.988] |
| Overall sustained decline | +3.41 [0.76, 6.07] | +2.36 [0.58, 4.14] |
| Mean function | −0.002614 | −0.001100 |
| Net B24 | −0.001284 [−0.001399, −0.001168] | −0.000734 [−0.000813, −0.000655] |

A recovered approximately 94% and 97% of HHH's slow-group reach deficit against DDD in batch and rolling respectively. Slow reach rose in all 20 blocks in both services, and slow progression declined in 17 of 20 in each. Other progression increased in all 20 blocks in each service. Overall progression was uncertain in batch and higher in rolling. The [HHH comparison](e5m/priority.csv) passed only the slow-reach criterion. The narrower progression gap includes substantial losses among other agents compared with HHH.

For context, absolute batch progression per 10,000 slow starters was 883.53 under DDD, 887.95 under HHH and 882.45 under A. Among others it was 871.99, 861.26 and 869.69. These [absolute means](e5m/outcomes.csv) explain why a cost relative to HHH can coexist with improvement over DDD. HHH passed the original batch screen but failed slow-group protection in both services. Neither alternative passed the [extended screen](e5m/screen.csv).

### Where access changed on fresh histories

[Visit contrasts](e5m/flow_effects.csv) for A versus HHH, per 10,000 slow starters. New advanced events cover the ensuing six-month interval including the wait. First requests sum to the change in reach, subject to rounding.

| Service | Decision month | First requests | Repeat requests | Completed | Order changes | Intensified orders | New advanced events |
|---|---:|---:|---:|---:|---:|---:|---:|
| Batch | 6 | +37.10 | 0.00 | +33.75 | +9.58 | +10.73 | −1.86 |
| Batch | 12 | +70.40 | +17.45 | +78.69 | +0.51 | +24.58 | −1.78 |
| Batch | 18 | +53.64 | +39.52 | +83.80 | +13.21 | +15.01 | −1.86 |
| Rolling | 6 | +34.94 | 0.00 | +32.10 | +9.38 | +1.76 | −1.12 |
| Rolling | 12 | +64.51 | +10.15 | +66.53 | +7.30 | +9.70 | −1.21 |
| Rolling | 18 | +33.62 | +32.17 | +58.90 | +9.57 | +9.97 | −0.99 |

Month 12 added the most newly reached slow starters in both services. In contrast, month 18 reallocated the largest share of D slots on A's own queues, 21.99% batch and 16.44% rolling. The [fresh allocation audit](e5m/allocation.csv) recorded zero function-margin violations across 9,020 windows, counting the fixed first visit once. Later histories are affected by prior decisions. These intervals locate changes over time and cannot identify a causal effect of a single visit or of an individual request.

## 4. Why did B fall short?

After freezing A, we ran an **exploratory solver diagnostic** on the first two E5i and first two E5j archived cohorts, first future only, both service models. These comparisons use HHH queues and forecast scores only. We replaced the short ranking list with a grouped mixed-integer search across a whole window. The solver permits simultaneous exchanges while retaining the same count margins and band progression protections. Every accepted integer solution was checked against the original patient scores. We also computed a continuous relaxation, which can permit fractional assignments.

[Results](e5m_bounds/bounds.csv) are shares of H's predicted net gain over local D in the four-cohort sample. The integer column takes the better verified assignment from the two searches in each window, including D when neither improves. An optimistic bound is not an attainable treatment effect.

| Service | Month | Original B | Best verified | Relaxed bound | New verified improvements over B |
|---|---:|---:|---:|---:|---:|
| Batch | 6 | 0.0% | 37.6% | 41.7% | 4/4 |
| Batch | 12 | 0.3% | 30.9% | 73.4% | 2/4 |
| Batch | 18 | 4.1% | 64.8% | 68.4% | 4/4 |
| Rolling | 6 | 3.3% | 33.9% | 51.3% | 33/40 |
| Rolling | 12 | 5.4% | 38.1% | 79.6% | 34/40 |
| Rolling | 18 | 24.1% | 56.9% | 75.1% | 36/40 |

The solver improved on B in 113/132 windows. Of those, 42 had verified assignments despite hitting the search limit. Fourteen more searches returned no usable assignment and five proposals failed verification. We excluded those proposals. Month 12 has a particularly wide gap between verified and relaxed results. These four reused cohorts cannot establish feasibility across all 40 or realized benefits. There was no fresh B arm. The difference between A and HHH also includes changes in the search algorithm, so it cannot be attributed entirely to the cost of protecting access.

## 5. Recommended next move · Study E5n

**Change the search while keeping the protections fixed.** The small diagnostic shows enough room to justify a larger solver comparison. A's failure against HHH makes confirmation premature.

1. Replay the same archived queues using a common grouped solver with three settings. Keep the H demographic constraints alone, add A's function margins, then add B's band progression floors. Keep HHH and both E5m rankings as controls. Report results on the four diagnostic cohorts separately from the other 36. This separates lost opportunity from limited search and the additional cost of each constraint.
2. Use the existing ranking as an incumbent, check every integer assignment and retain the best valid result. Increase the search budget for unresolved windows, especially month 12. Report forecast gains, changed slots, fallbacks, solution bounds and runtime. Treat unknown feasibility separately from a verified exclusion.
3. Keep E5m's activity thresholds as a minimum. Also require a credible path to the 0.001 net target before spending another fresh experiment. Check forecast reliability against archived rollouts without adding overlapping visit forecasts. Freeze one selected rule, its runtime budget and its screens before generating new outcomes.
4. If justified, use 20 independent blocks with 20 paired futures and both services. Retain DDD and HHH, add A as the access-only comparator, and preserve the recovery-group, progression, function and value checks. A narrower signed gap alone remains insufficient. If the gain disappears under better search, document the trade-off and revisit simulation calibration before changing thresholds.

## 6. Verification and limits

The protocol snapshot was `7b3be5ff7c57ce7fb9760478efd857e410c3e96b`. We stopped the initial replay after identifying a label in a numeric aggregation. The corrected [replay](e5m_replay/decision.json) used `a2b6316ead79c5ee3ede0f93127a38a37f22be40` with identical policies and thresholds. The [fresh launch](e5m/audit.json) used `779e35ebae700a1cdbbcd0b2a7e2af19ebfcf1aa`. All 123 E4–E5m tests passed. The independent check reproduced the gate from 9,240 replay records, 144 paired effect intervals, 360 flow intervals and both service decisions.

All findings are synthetic. The model assumes reliable function observations, fixed reassessment capacity, simplified service and order receipt, and artificial recovery transitions. Repeated futures reduce simulation noise without validating those assumptions. The sign of a forecast within an observable band need not match a policy effect across hidden baseline groups. The conclusions cannot establish clinical benefit, individual harm or a real-world disparity. No serving code, patient treatment model or past study result was changed.
