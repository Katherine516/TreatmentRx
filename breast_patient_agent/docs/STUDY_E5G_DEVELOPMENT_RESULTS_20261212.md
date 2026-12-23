# Study E5g · The month-12 decision changes late functional decline

**12 December 2026 · Completed synthetic development study · Hold confirmation**

**Prioritize a focused month-12 experiment.** Averaged over both month-6 strategies, replacing E5e with E5f at month 12 increased sustained decline by 3.95 per 10,000 simulated patients (95% interval 0.81 to 7.09). It also improved mean function and net benefit. The excess first appeared at the final assessment. The month-6 effect on total sustained decline and the interaction between visits remained uncertain.

Preserving both benchmark forecasts proved possible in 371 of 480 archived allocation groups. The new policy P attempted full protection in fresh cohorts, falling back to E5e where necessary. It produced 396 fewer sustained declines than E5d and 36 fewer advanced outcomes than E5e across 200,000 paired histories. Against E5f, its event differences remained uncertain while net benefit fell. P missed the primary decision rule against oldest reports first. All results describe the simulator.

[Protocol](STUDY_E5G_DEVELOPMENT_PROTOCOL_20261212.md) · [Reproduction and definitions](../e5g/README.md) · [Audit](e5g/audit.json) · [Decision checks](e5g/screen.csv)

![Joint protection feasibility and paired base-service results](e5g/comparison.png)

## 1. Can the two protections be met on the same waiting list?

We reproduced all 20 archived [E5f](STUDY_E5F_DEVELOPMENT_RESULTS_20261212.md) base-service runs of T (E5e) from seeds and matched the complete saved T evaluation, including queue records and visit flows. On each visible queue we recalculated K (E5d) and T before solving. We kept T's actions for all later replay visits.

Each allocation group combines age band, comorbidity, baseline fitness and whether a patient had a prior request. D (oldest reports first) determines how many slots each group receives. Flexible groups have more eligible patients than their positive quota. A feasible solution must select exactly that many actual patients, improve predicted net benefit over local D and retain the existing function and progression constraints. It must also meet the specified fractions of K's predicted reduction in advanced disease and T's predicted prevention of sustained decline. All gains are relative to the same local D. Zero retention still keeps the original E5f requirements.

| K and T forecast retention | Month 6 feasible / 160 | Month 12 feasible / 320 | Month 6 slots covered | Month 12 slots covered |
|---|---:|---:|---:|---:|
| 100% of both | 124 (77.5%) | 247 (77.2%) | 25,229 | 26,562 |
| 75% of both | 144 (90.0%) | 286 (89.4%) | 29,858 | 31,569 |
| 50% of both | 159 (99.4%) | 301 (94.1%) | 33,059 | 32,937 |
| 25% of both | 160 (100%) | 306 (95.6%) | 33,340 | 33,210 |
| Original floors only | 160 (100%) | 306 (95.6%) | 33,340 | 33,210 |
| Full K only | 127 (79.4%) | 268 (83.8%) | 25,824 | 28,950 |
| Full T only | 160 (100%) | 306 (95.6%) | 33,340 | 33,210 |

Each month has 33,340 slots across cohorts. Slots count capacity in the groups where an assignment exists. A slot is neither a unique person nor necessarily a changed decision. Repeated tests use the same queues. These are descriptive feasibility counts. See [the full curve](e5g/feasibility.csv) and [individual searches](e5g/searches.csv).

**Full protection was feasible in 371 of 480 groups.** Among the 221 groups where both benchmarks added a positive requirement beyond the original floors, the counts were 40/48 at month 6 and 136/173 at month 12. A full solution was missing in at least one group in 17 of 20 cohorts at month 6 and all 20 at month 12. High group coverage does not imply cohort-wide protection.

| Full-retention search result | Month 6 | Month 12 |
|---|---:|---:|
| Verified assignment | 124 | 247 |
| No positive solution even with fractional allocation | 33 | 56 |
| Fractional solution but integer step excluded a positive assignment | 2 | 12 |
| Unresolved | 1 | 5 |

The six unresolved searches comprise one limit without a verified solution at month 6 and five unverified candidates at month 12. We did not count them as infeasible. The fractional test bounds what is possible even with divisible slots. All selected assignments passed patient-level checks. The integer search has a finite budget and does not guarantee an exact optimum.

**What drove the loss of feasibility?** Relative to the original floors, retaining K alone reduced the number of verified groups by 33 and 38. Requiring T as well removed another 3 and 21. T alone matched the original coverage at both visits. The contrast is especially important at month 12, where both added targets apply more often.

Among the same groups with full solutions, the best verified predicted net gain fell from 111.10 to 89.89 units at month 6 (19.1%) and from 159.19 to 122.11 at month 12 (23.3%) relative to zero additional retention. These totals are model forecasts on comparable groups. Do not add them across visits because they include overlapping future outcomes.

## 2. How the fresh experiment separates timing and protection

Twenty independent cohorts each used 1,000 simulated usual-care histories for training and 10,000 different patient agents for assessment. Each of eight policies received the same initial patients and random draws within a cohort. Every policy made 1,667, 1,667 and 1,666 requests per cohort at months 6, 12 and 18. Each service therefore used 100,000 requests per arm across the 200,000 assessment histories. Services reuse the same cohorts. The treatment rule, patient dynamics and receipt assumptions remained fixed.

| Policy | Month 6 | Month 12 | Month 18 |
|---|---|---|---|
| D | Oldest reports | Oldest reports | Oldest reports |
| K | E5d | E5d | E5d |
| T | E5e | E5e | E5e |
| E | E5f | E5e | E5e |
| L | E5e | E5f | E5e |
| F | E5f | E5f | E5e |
| R | Repair T fallbacks | Repair T fallbacks | E5e |
| P | Joint protection | Joint protection | E5e |

**P is the E5g development policy.** It seeks full retention on its own queues, accepting a verified solution even when net gain falls relative to T. Otherwise it uses T and records an exception. T can itself fall back to D. The partial-retention rows above were diagnostics only. Earlier results were preserved and excluded from all fresh estimates.

The timing experiment uses E, L, F and T. Two comparisons isolate each visit, depending on whether the other switch is enabled. All means and intervals are calculated from within-cohort differences. Reported intervals are unadjusted two-sided 95% t intervals across the 20 independent cohorts. A policy change can alter later queues and treatment actions. Each effect includes these downstream consequences.

## 3. When did optimization change outcomes?

Sustained decline requires two consecutive scheduled follow-ups strictly below starting function, even if the patient later recovers. First events are dated at the second observation. Lower rates of advanced disease at month 24 and sustained decline are favorable. Higher net B24 is favorable. Net B24 deducts request, delay and extra-visit charges from the simulator's terminal score.

| E5f switch relative to E5e | Sustained decline per 10,000 | Advanced disease per 10,000 | Net B24 × 1,000 |
|---|---:|---:|---:|
| Month 6 with E5e later, E − T | −1.35 [−5.31, 2.61] | −1.65 [−4.10, 0.80] | +0.652 [0.381, 0.923] |
| Month 6 with E5f later, F − L | −2.15 [−6.05, 1.75] | −0.95 [−3.84, 1.94] | +0.695 [0.403, 0.988] |
| **Month 6 average** | **−1.75 [−5.55, 2.05]** | −1.30 [−3.90, 1.30] | +0.674 [0.403, 0.944] |
| Month 12 after E5e, L − T | +4.35 [1.06, 7.64] | +0.20 [−1.06, 1.46] | +0.282 [0.101, 0.462] |
| Month 12 after E5f, F − E | +3.55 [0.24, 6.86] | +0.90 [0.003, 1.80] | +0.325 [0.160, 0.490] |
| **Month 12 average** | **+3.95 [0.81, 7.09]** | +0.55 [−0.35, 1.45] | +0.303 [0.149, 0.457] |
| Interaction, F − E − L + T | −0.80 [−2.80, 1.20] | +0.70 [−0.54, 1.94] | +0.043 [−0.115, 0.201] |
| Both switches, F − T | +2.20 [−2.93, 7.33] | −0.75 [−3.39, 1.89] | +0.977 [0.662, 1.291] |

**Why the timing result matters.** The main effects sum to the combined difference. The month-6 estimate partly offsets the month-12 excess. The combined comparison alone would obscure that pattern. The interaction interval includes zero, leaving the extent of dependence between the switches uncertain. The earlier E5f development sample had a larger F − T excess of 7.95 per 10,000. These new cohorts provide a separate estimate without pooling.

| Average effect on first sustained decline per 10,000 | At 12 months | At 18 months | At 24 months | Total |
|---|---:|---:|---:|---:|
| Switch at month 6 | −3.85 | +1.65 | +0.45 | −1.75 |
| Switch at month 12 | 0 | −2.80 | +6.75 | +3.95 |

The month-12 action cannot affect the function measurement already taken that day. The two relevant pairs matched through that assessment. The switch produced fewer first events at month 18 [−3.96, −1.64] and more at month 24 [4.12, 9.38]. Averaged over the two comparisons, this is 56 fewer first events at month 18 and 135 more at month 24 per 200,000 histories. Total sustained decline increased in 16 of 20 cohorts. Mean terminal function still improved by 0.000903 [0.000394, 0.001411]. This combination is possible because the mean at a single visit and persistence below an individual's baseline measure different aspects of function.

**Forecast check.** With T at month 6, month-12 optimization predicted 4.28 additional sustained declines per 10,000 and produced 4.35. With F at month 6 it predicted 4.38 and produced 3.55. The model already anticipated the direction of the trade-off. Agreement in two aggregate contrasts does not validate individual forecasts. The [forecast table](e5g/forecast.csv) compares one decision's predictions with later whole-policy effects. See [factorial intervals](e5g/timing.csv) and [all paired comparisons](e5g/contrasts.csv).

## 4. Did joint protection improve the new cohorts?

P found verified solutions in 117/160 groups at month 6 and 242/320 at month 12, covering 49,421 of 66,680 slots. Across both visits **359/480 groups (74.8%)** achieved full retention. Of the other 121, 91 failed the fractional test, 27 were integer-blocked and three were unresolved. All 121 retained T. In 66 of those groups T itself retained D. Every cell met its local slot count. Of groups where both incremental requirements were active, 163/218 had verified solutions.

| Policy | Advanced at 24 months | Sustained decline | Mean function | Net B24 | Reached at least once |
|---|---:|---:|---:|---:|---:|
| D · oldest first | 17,606 | 65,323 | 2.277495 | 0.617881 | 83,743 |
| K · E5d | 17,534 | 65,626 | 2.279990 | 0.619616 | 83,807 |
| T · E5e | 17,596 | 65,221 | 2.278695 | 0.618906 | 83,751 |
| R · repair only | 17,550 | 65,208 | 2.280255 | 0.619661 | 83,732 |
| F · E5f | 17,581 | 65,265 | 2.281105 | 0.619882 | 83,722 |
| E · month 6 only | 17,563 | 65,194 | 2.280095 | 0.619557 | 83,701 |
| L · month 12 only | 17,600 | 65,308 | 2.279490 | 0.619187 | 83,753 |
| **P · E5g joint** | **17,560** | **65,230** | **2.279495** | **0.619370** | **83,747** |

Counts use 200,000 starters per arm. A patient can have both events. Gains on one outcome should not be subtracted from losses on the other.

| Paired contrast | Advanced per 10,000 | Sustained decline per 10,000 | Net B24 × 1,000 |
|---|---:|---:|---:|
| P − D | −2.30 [−5.44, 0.84] | −4.65 [−12.71, 3.41] | +1.489 [0.883, 2.095] |
| P − K | +1.30 [−1.14, 3.74] | −19.80 [−26.88, −12.72] | −0.246 [−0.629, 0.137] |
| P − T | −1.80 [−3.54, −0.065] | +0.45 [−3.46, 4.36] | +0.464 [0.180, 0.749] |
| P − F | −1.05 [−3.24, 1.14] | −1.75 [−5.93, 2.43] | −0.513 [−0.795, −0.230] |
| P − R | +0.50 [−1.44, 2.44] | +1.10 [−2.44, 4.64] | −0.291 [−0.527, −0.054] |
| P − E | −0.15 [−2.40, 2.10] | +1.80 [−1.78, 5.38] | −0.188 [−0.485, 0.110] |

- **Versus E5d**, P reduced sustained decline by 396 events. Its 26 additional advanced outcomes remain uncertain. The timing split was 104 more first sustained events at month 12, then 240 and 260 fewer at months 18 and 24.
- **Versus E5e**, P produced 36 fewer advanced outcomes and nine more sustained declines. The advanced interval barely excludes zero and is one of many unadjusted comparisons. Net benefit improved.
- **Versus E5f**, P produced 21 fewer advanced outcomes and 35 fewer sustained declines. Neither difference was decisive. P lost 0.001610 mean function points and 0.000513 net B24. First sustained events at month 24 fell by 116, offset partly by 81 additional earlier events.
- **Versus fallback repair**, P had lower net benefit without a clear difference on either event. P also did not establish an advantage over optimizing month 6 alone.

## 5. Primary decision and patient trajectories

**P did not qualify for confirmation.** Against D there were 46 fewer advanced outcomes and 93 fewer sustained declines. Both intervals include zero, missing the requirement that their upper limits be at most zero. Net benefit improved in 17 cohorts, but the lower bound of +0.000883 missed the +0.001 minimum. The observed-group progression requirement also failed. All six point estimates favored P but each upper bound exceeded zero. The largest was +3.12 per 10,000 for the older group.

Mean function improved by +0.002000 [0.000292, 0.003708] and raw B24 by +0.001488 [0.000883, 0.002094]. Both passed. The smallest marginal B24 difference was +0.001355 in the hidden slow-recovery group, above −0.01. The lowest request and reach bounds were −0.000327 and −0.001676, both within the −0.01 allowance. See [observed levels](e5g/observed.csv), [all groups](e5g/groups.csv) and [queues](e5g/queues.csv).

The patient histories show why a higher terminal mean does not resolve every question about recovery.

- Compared with D, P had 338 more people ever below starting function and a mean maximum drop smaller by 0.001440 points. The difference of +0.000875 below-baseline visits per person was uncertain [−0.001286, 0.003036].
- Among those who first declined before month 24, 26,372/82,085 under P (32.13%) and 26,133/82,006 under D (31.87%) later returned to baseline or above. The denominators change with policy, so this comparison cannot establish improved recovery in the same people. There were 3,721 versus 3,671 observed declines after a return. These count functional fluctuations, not cancer recurrences.
- Under P, 11,509 people experienced both advanced disease and a functional decline. Advanced disease appeared first in 1,800 histories, both were first recorded together in 5,046, and decline appeared first in 4,663. Scheduled observations cannot establish ordering within a visit.

## 6. Sensitivity to service assumptions

| Service | Month-12 E5f switch, sustained decline per 10,000 | Joint P − D net B24 × 1,000 |
|---|---:|---:|
| Base | +3.95 [0.81, 7.09] | +1.489 [0.883, 2.095] |
| Instant | +5.10 [2.52, 7.68] | +1.645 [1.065, 2.225] |
| No waiting hazard | +4.45 [1.67, 7.23] | +1.553 [0.977, 2.129] |
| Slow | +2.88 [0.34, 5.41] | +1.383 [0.915, 1.851] |
| High waiting hazard | +5.23 [3.35, 7.10] | +1.401 [0.791, 2.010] |
| Rolling deadlines | +0.98 [−1.18, 3.13] | +0.865 [0.476, 1.254] |

The month-12 excess was clearest in the five batch services. Under rolling deadlines, the smaller groups restricted feasible choices. Joint protection was verified in 923/1,600 flexible groups at month 6 and 1,289/3,005 at month 12. Exact enumeration in 59 small rolling groups excluded a qualifying assignment in each. Across all six services, 140 of 7,005 fresh joint searches remained unresolved, including 123 in rolling. They retained T. No arm passed all criteria under any service. The six scenarios share random draws and should not be treated as six independent replications.

## 7. Recommended next move

**Keep D as the research reference. Develop a targeted E5h comparison before considering confirmation.**

1. **Use E as the development comparator.** E uses E5f at month 6 and T thereafter. It had 129 fewer sustained declines and 43 fewer advanced outcomes than D, with net B24 +0.001677 [0.001179, 0.002175]. Both event intervals still include zero and the subgroup progression rule failed. The favorable point estimates make E useful for studying timing. They do not establish a winner.
2. **Vary only month 12.** Hold month 6 at F and month 18 at T. Compare the unchanged T decision, F's original optimizer and a candidate retaining 100% of T's predicted prevention while keeping the original E5f progression floor, function guard and quotas. Retain T on failure or when the candidate cannot improve on T's predicted net gain. In replay, full T protection alone preserved zero-retention feasibility at month 12 and retained 172.46 of 192.59 forecast units. This combined policy has yet to be tested. Its selection here is exploratory and requires fresh cohorts. Keep K and D as benchmarks.
3. **Make late effects explicit.** Prespecify total sustained decline, its first occurrence at month 24, advanced disease, net benefit and access before launch. Check whether fewer late events simply shift first occurrence earlier. Audit the month-18 continuation model against the actual T decision and stratify by previous requests. Keep the current decision criteria. Review whether severity, duration or repeated declines should receive separate weight with the professor and patient partners before any change.
4. **Calibrate before confirmation.** Obtain site-specific queue sizes, report dates, reassessment completion and turnaround, treatment receipt, serial function measures, progression and missing follow-up. The [workflow audit](../e5c/README.md#local-workflow-timing-audit) is a starting point. Reserve later records for independent assessment. Synthetic protection thresholds and B24 are research assumptions.

## 8. Verification

Both phases ran from snapshot `c9c24cef04f7dd34d8e78e747cfaf34aac000795` using Python 3.9.7 and seven workers. The [audit](e5g/audit.json) covers 406 locked inputs, 20 exact archived matches, 20 fresh blocks and 11 CSV files. Both phases completed without execution errors. All 93 E4–E5g tests passed. Independent recalculation reproduced 5,760 paired overall comparisons, 20,736 group comparisons, 720 timing estimates and intervals, and all 42 decision rows. Counts were checked across 10,365 searches. See [policy means](e5g/policies.csv) and [cohort data](e5g/cohorts.csv). Earlier studies and their unsuccessful hypotheses are preserved. No clinical deployment or confirmation was launched.
