# Study E5i · When does E5d reduce progression?

**13 December 2026 · Completed synthetic development study · Hold confirmation**

Month 6 had the largest estimated effect on advanced disease. Switching only that visit from E5h to E5d yielded **61 fewer advanced outcomes and 117 more sustained functional declines** in 200,000 paired simulated patients. Month 12 offered less progression protection at a larger functional cost. Month 18 gave little evidence of protection. Keep oldest reports first as the reference. Investigate a partial change at month 6 before another prospective experiment.

[Prespecified protocol](STUDY_E5I_DEVELOPMENT_PROTOCOL_20261213.md) · [Reproduction and table guide](../e5i/README.md) · [Audit](e5i/audit.json) · [Decision results](e5i/screen.csv)

![Paired visit effects and comparisons of the priority policy with E5h, E5d and oldest first](e5i/comparison.png)

## 1. What was isolated

The [E5h study](STUDY_E5H_DEVELOPMENT_RESULTS_20261213.md) found a trade-off with E5d and a large forecast difference on the initial queue. E5i independently varied the rule at months 6, 12 and 18. Each schedule reads left to right.

- **K** applies E5d at the indicated visit. It protects a predicted progression margin and mean function within the local allocation.
- **H** applies E5h at that visit. It uses E5f optimization at month 6, protects E5e's predicted prevention of sustained decline at month 12, then uses E5e at month 18.
- **KHH** was the prespecified candidate. **HHH** and **KKK** reproduce E5h and E5d. **D** processes oldest reports first. All three benchmarks ran again on the new cohorts.

Twenty independent cohorts each used 1,000 synthetic training histories and 10,000 separate assessment histories. All arms shared initial cases and random draws. Each had 1,667, 1,667 and 1,666 requests per cohort at the three visits, totaling 100,000 per arm per service. Local D quotas use age, comorbidity, baseline fitness and prior requests. Hidden traits and later outcomes were available only to the evaluator.

The simulated treatment rule, receipt, physiology and observation process stayed fixed. Paired arms had to match up to the decision being changed. Later visits used the same rule when specified but responded to each arm's own history. Consequently each contrast includes later changes in allocation and treatment. It cannot isolate the effect of any individual treatment or a single internal constraint of K.

## 2. Results on the same 200,000 starters

[Absolute outcomes](e5i/policies.csv) under base service. Advanced disease is absorbing. Sustained decline means at least two consecutive follow-ups below starting function, even if function later recovers. The events can overlap. Net B24 deducts simulated reassessment, delay and extra-visit costs from the month-24 score. Higher function and net scores are favorable.

| Schedule | Advanced by 24 months | Sustained decline | Mean function at 24 months | Net B24 | Ever requested |
|---|---:|---:|---:|---:|---:|
| D · oldest first | 17,739 | 66,107 | 2.274560 | 0.6170461 | 83,849 |
| HHH · E5h | 17,660 | 65,955 | 2.277325 | 0.6185800 | 83,843 |
| HHK | 17,661 | 65,981 | 2.276980 | 0.6184965 | 83,843 |
| HKH | 17,629 | 66,209 | 2.276710 | 0.6186690 | 83,781 |
| HKK | 17,626 | 66,233 | 2.276455 | 0.6185833 | 83,781 |
| **KHH** | **17,599** | **66,072** | **2.276625** | **0.6185082** | **83,902** |
| KHK | 17,598 | 66,102 | 2.276215 | 0.6183865 | 83,902 |
| KKH | 17,583 | 66,341 | 2.276195 | 0.6186221 | 83,838 |
| KKK · E5d | 17,576 | 66,373 | 2.275870 | 0.6185388 | 83,838 |

[Paired event differences](e5i/contrasts.csv) use the first schedule minus the second. Negative means fewer events. All intervals are unadjusted two-sided 95% t intervals across 20 equally weighted cohort differences. The cohort is the unit of replication.

| Comparison | Advanced count difference | Advanced per 10,000 [95% interval] | Sustained count difference | Sustained per 10,000 [95% interval] |
|---|---:|---:|---:|---:|
| **KHH − HHH** | **−61** | **−3.05 [−4.925, −1.175]** | **+117** | **+5.85 [2.01, 9.69]** |
| KHH − KKK | +23 | +1.15 [−0.19, 2.49] | −301 | −15.05 [−18.05, −12.05] |
| KHH − D | −140 | −7.00 [−9.36, −4.64] | −35 | −1.75 [−7.16, 3.66] |
| KKK − HHH | −84 | −4.20 [−6.21, −2.19] | +418 | +20.90 [16.83, 24.97] |

**Against E5h**, KHH reduced advanced outcomes in 15 cohorts, tied in one and increased them in four. Sustained declines increased in 15 and decreased in five. Mean function fell by 0.000700 [−0.001296, −0.000104]. The net change of −0.0000718 [−0.0002822, 0.0001385] was inconclusive. KHH passed progression and both access checks but missed sustained decline, function and net benefit in the [priority comparison](e5i/priority.csv).

**Against E5d**, KHH reduced sustained decline in all 20 cohorts. Mean function increased by 0.000755 [0.000198, 0.001312]. Both the progression difference and the net change of −0.0000306 [−0.0002228, 0.0001616] remained uncertain. Equal progression protection has not been established. The earlier E5h experiment found 68 fewer advanced outcomes and 459 more sustained declines with E5d than E5h. The fresh comparison reproduced both directions. No earlier observations entered these estimates.

## 3. Which visit mattered?

Each [factorial effect](e5i/factorial.csv) switches H to K at one visit and averages its four paired contrasts across the remaining two visits. KHH versus HHH holds both later rules at H and answers a narrower question. The forecast column averages local predictions for each switch. Do not add forecasts over visits.

| Switch at month | Predicted advanced change per 10,000 | Realized advanced change per 10,000 [95% interval] | Sustained change per 10,000 [95% interval] |
|---|---:|---:|---:|
| 6 | −1.364 | −2.750 [−3.988, −1.512] | +6.375 [2.866, 9.884] |
| 12 | −1.155 | −1.300 [−2.446, −0.154] | +13.075 [10.296, 15.854] |
| 18 | −0.186 | −0.125 [−0.696, 0.446] | +1.400 [0.761, 2.039] |

- **Month 6** reduced advanced outcomes in all four schedule comparisons by 46–63 cases. The direct paired difference in progression effects between months 6 and 12 was −1.450 per 10,000 [−2.848, −0.052]. The upper bound barely excludes zero among many comparisons. The difference between months 6 and 18 was −2.625 [−3.968, −1.282].
- **Month 12** reduced advanced outcomes by 16–35 cases across the four comparisons. Its sustained-decline cost exceeded month 6 by 6.70 per 10,000 [1.96, 11.44]. Most of this emerged at the final assessment.
- **Month 18** ranged from seven fewer advanced outcomes to one more. There was only one subsequent interval in which to see an effect. The study cannot establish a longer-term effect.

All two-way and three-way interaction intervals included zero for both events. The largest estimated progression interaction was month 6 × month 12 at +0.700 [−0.917, 2.317] per 10,000. The data leave room for interactions. The direct KKK versus HHH comparison remains the estimate of changing all visits together.

## 4. What happened after the month-6 decision?

KHH and HHH had identical histories through month 6, including 4,710 already advanced cases each. [Allocation differences](e5i/divergence.csv) count reassigned request slots once per decision. Changes after month 6 arose downstream even though both schedules applied H at those visits.

| Decision → follow-up | Reassigned slots | Different intensity decisions | Difference in first advanced events | Difference in first qualifying sustained declines |
|---|---:|---:|---:|---:|
| 6 → 12 | 5,035 | 3,356 | −37 | +6 |
| 12 → 18 | 1,706 | 1,633 | −12 | +174 |
| 18 → 24 | 1,520 | 1,297 | −12 | −63 |
| Total first events | | | **−61** | **+117** |

The month-18 peak counts patients first meeting the two-visit definition at months 12 and 18. Fewer new events at 24 cannot undo earlier qualifying episodes. Across the factorial, the month-12 switch added 13.675 first qualifying events per 10,000 at month 24, offset by 0.600 fewer at month 18. Count each patient's first event once. Request and intensity changes can involve the same person repeatedly.

For KHH versus HHH, the 61-event progression reduction splits into **2 more during waits, 13 more after reassessment changed an order and 76 fewer in all other circumstances**. The separate count of events following a change in intensity from the previous interval increased by 10. This last category overlaps the others. Allocation changes who appears in each pathway. These descriptive counts cannot establish that changing an order caused progression. The overall gain did not come from fewer events during waits.

[Forecasts](e5i/forecast.csv) for the priority switch predicted −1.364 advanced events per 10,000 versus −3.050 realized. The gap was −1.686 [−3.539, 0.167]. This is too uncertain to justify rescaling the predictor. Later policy responses also affect the realized endpoint.

## 5. Who was affected and how robust was the result?

The average month-6 switch reduced advanced outcomes and increased sustained decline in all ten [marginal group](e5i/factorial_groups.csv) point estimates. The increase in sustained decline was 8.70 per 10,000 in simulated slow recoverers versus 3.56 in the remaining agents. Recovery propensity is hidden. This exploratory comparison cannot establish effect modification or justify using that trait for decisions.

[Prior-request strata](e5i/prior.csv) use the common history before each switch. For HKH versus HHH, agents without a previous request accounted for 30 of the 31 fewer advanced outcomes and 210 of the 254 extra sustained declines. They comprised 166,660 of 200,000 starters. The increase in sustained declines was similar per 10,000 with and without previous requests (+13.20 and +12.60). The two progression intervals both crossed zero. At month 18, HHK versus HHH yielded two fewer advanced outcomes without a prior request and three more with one.

Across five batch services, the average month-6 progression effect had an upper bound below zero. With ten rolling deadlines, the estimate was −1.35 [−3.20, 0.50] per 10,000. The sustained-decline point estimates increased for every switch in all six services. These scenarios reuse the same cohorts. Treat them as sensitivity analyses.

## 6. Decision and next move

**KHH passed eight of nine base checks against D.** The lower bounds for function (+0.001164), raw B24 (+0.001129) and net B24 (+0.001128) cleared their thresholds. The smallest marginal raw B24 estimate was +0.001056. The worst [observed-group](e5i/observed.csv) progression upper bound was −0.426 per 10,000. Worst request and reach lower bounds were −0.000276 and −0.001416, both above −0.01. Overall progression passed. Sustained decline failed because its upper bound was +3.66 per 10,000 even though the point estimate favored KHH.

HHH missed observed-group progression. KKK missed sustained decline. **None of 48 schedule and service combinations passed all nine checks.** Retain D and hold confirmation. Passing different checks under different schedules cannot qualify a combined policy.

### Recommended Study E5j

1. **Keep H at months 12 and 18.** Replay the identical E5i month-6 queues before spending new cohorts. Earlier [E5g feasibility work](STUDY_E5G_DEVELOPMENT_RESULTS_20261212.md) tested K and E5e constraints. E5j would instead preserve the actual H allocation's predicted prevention of sustained decline while testing incremental protection over H.
2. **Prespecify a midpoint target.** Within each flexible group let P be predicted progression reduction relative to local D. Require the larger of the original buffer and P(H) + 0.5 × max(0, P(K) − P(H)). Keep exact quotas, H's predicted prevention, nonnegative predicted function and net gains versus D and existing patient checks. Maximize predicted net benefit within those limits. A midpoint tests whether some extra protection is affordable. It has no established clinical significance.
3. **Check feasibility first.** Use 0%, 25%, 75% and 100% as descriptive comparisons. Report incremental protection, predicted net cost, changed slots, feasible groups, proven infeasibility and unresolved searches separately. Retain H on failure and report that fallback as missing the added goal. If the midpoint produces no meaningful changes or works only under batch service, revisit the forecasts and workflow before advancing.
4. **Freeze one viable rule before fresh outcomes.** Use 20 independent development cohorts against HHH, KHH, KKK and D. Retain the priority and nine D criteria. Track first qualifying decline at month 18 and rolling deadlines explicitly. Do not use E5i realized outcomes to select a winning fraction. Obtain [workflow data](../e5c/README.md#local-workflow-timing-audit) on report ages, requests, deadlines, receipt, serial function and progression for calibration and separate external validation.

## Verification and limits

Launch snapshot `2e5ff6906d7e9ce50f7b59c2142f9deaf3b34f61` used Python 3.9.7 and seven workers. All 20 blocks finished without execution errors. The audit covers 457 locked inputs and 13 CSV checksums. All 102 E4–E5i tests passed. Independent calculations checked 14,136 paired contrasts, 26,784 group estimates, 4,104 factorial estimates, 648 group visit effects, 336 prior-request estimates and all 48 decision rows. Earlier study artifacts remain intact.

These results reflect an uncalibrated simulator and 24 months of follow-up. The intervals measure between-cohort variability under its assumptions. They exclude model uncertainty and have no multiplicity adjustment. No clinical serving change, patient-care recommendation or confirmation run was made.
