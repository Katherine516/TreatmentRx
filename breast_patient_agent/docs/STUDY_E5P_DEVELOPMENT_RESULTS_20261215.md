# Study E5p · Should reassessment capacity move earlier or later?

15 December 2026 · Synthetic development · [Protocol locked 14 December](STUDY_E5P_DEVELOPMENT_PROTOCOL_20261214.md) · [Reproduction](../e5p/README.md) · [Screen](e5p_replay/screen.csv) · [Audit](e5p_replay/audit.json)

**Keep the original split for further research.** Month-6 prioritization had little detectable effect on net benefit, yet replacing it with oldest first increased simulated progression by month 24. Removing early slots increased progression at month 12 in both recovery groups. Moving 100 slots from month 12 to month 6 looked promising in rolling service, but the improvement did not generalize to batch. No protected schedule passed the two-service target or qualified for fresh cohorts.

![Paired differences for month-6 priority and capacity, overall and by recovery group](E5P_COMPARISON_20261215.png)

## 1. What was isolated

[E5o](STUDY_E5O_DEVELOPMENT_RESULTS_20261214.md) found that reallocating month-6 slots had an uncertain benefit when later appointments used oldest first. E5p asked what happens when subsequent visits actively optimize on their own evolving queues. It then changed the number of available slots independently of the priority rule.

- **CW** applies the corrected forecast and combined solver at all three visits. **DCW** uses oldest first at month 6 with CW at months 12 and 18. Both keep E5o's function-band, prior-request, demographic and predicted progression protections at optimized visits. A request uses one slot even when reassessment fails.
- **DDD** uses oldest first throughout. **HHH** uses E5h's earlier optimizer with fewer constraints. Both were rerun under each schedule. Equal-quota **OW** from E5o provides an additional progression comparator using original scores and combined search.
- **Capacity** compares each shifted schedule with the same policy at the original split. **Priority** compares DCW with CW at the same quotas. The **interaction** measures how much the priority effect changes with capacity. The fixed reference for the value decision is DDD at the original split. Comparing with DDD at the same shifted quotas shows what prioritization contributes at that capacity.
- Forty archived cohorts of 10,000 synthetic agents each × three paired futures × two services × five schedules × four policies yielded 4,800 full policy paths at cohort level. Each service uses identical exogenous draws across alternatives. Batch schedules once per visit. Rolling uses ten windows, moving ten slots in each. No new assessment patients were generated.
- The primary set comprises 36 cohorts outside the exploratory E5m solver probe. The four earlier cohorts and all 40 are reported separately. Results use means of paired differences across the three futures per cohort, then equal-weight unadjusted two-sided 95% t intervals across cohorts. Services share draws. These are development estimates with many comparisons.

## 2. Month-6 priorities at the original capacity

Each entry below is DCW minus CW. Positive event differences mean more agents experienced the event. Event and reach differences are per 10,000 starters. Net B24 is simulated disease-weighted function at month 24 minus service costs. Its scaled row uses 10,000 times that score difference.

| Outcome | Batch [95% interval] | Rolling [95% interval] |
|---|---:|---:|
| Net B24 × 10,000 | −0.229 [−1.385, 0.926] | −0.132 [−0.675, 0.412] |
| Advanced disease by month 12 | +0.731 [0.165, 1.298] | +0.204 [−0.027, 0.434] |
| By month 18 | +1.269 [0.409, 2.128] | +0.269 [−0.170, 0.707] |
| **By month 24** | **+1.037 [0.014, 2.060]** | **+0.759 [0.212, 1.306]** |
| Sustained functional decline | −0.583 [−2.362, 1.195] | −0.407 [−1.111, 0.296] |
| Distinct agents reached | +1.259 [−1.486, 4.004] | −0.611 [−2.173, 0.951] |

Changing month-6 priority had no clear net advantage. The progression difference was small and the lower bound was close to zero in batch. The direction persisted on all 40 cohorts, with +1.142 [0.143, 2.141] and +0.633 [0.009, 1.257] events per 10,000. The four exploratory cohorts alone gave +2.083 and −0.500 with wide intervals. Month-6 onset itself was identical across arms, as required by the timing of the simulation. The estimates include all downstream scheduling responses.

## 3. Moving 100 slots under a fixed budget

### Absolute value screen

[Full-path gains](e5p_replay/effects.csv) are in original net B24 units relative to equal DDD. The development threshold was a gain of at least **0.001** with a positive lower bound in **both** services.

| Transfer | Slots at 6 / 12 / 18 | Batch CW | Batch DCW | Rolling CW | Rolling DCW |
|---|---|---:|---:|---:|---:|
| None | 1,667 / 1,667 / 1,666 | 0.000640 | 0.000617 | 0.000321 | 0.000307 |
| 6 → 12 | 1,567 / 1,767 / 1,666 | 0.000547 | 0.000615 | 0.000299 | 0.000291 |
| 6 → 18 | 1,567 / 1,667 / 1,766 | 0.000559 | 0.000574 | 0.000296 | 0.000289 |
| 12 → 6 | 1,767 / 1,567 / 1,666 | 0.000647 | 0.000612 | 0.000394 | **0.000423** |
| 18 → 6 | 1,767 / 1,667 / 1,566 | **0.000655** | 0.000578 | 0.000292 | 0.000267 |

Even the upper ends of the 95% intervals for the largest point estimates were below the target. Batch CW under 18 → 6 gained 0.000655 [0.000501, 0.000810]. Rolling DCW under 12 → 6 gained 0.000423 [0.000326, 0.000520]. These are different policies and the highest estimates were identified after comparing schedules.

### What did the capacity change itself achieve?

This table holds CW fixed, comparing each shift with equal CW. Each progression column is cumulative events per 10,000. Net uses the scaled units from Section 2.

| Service | Transfer | Net change | By month 12 | By month 18 | By month 24 [95% interval] |
|---|---|---:|---:|---:|---:|
| Batch | 6 → 12 | −0.932 | +1.593 | +0.333 | +0.352 [−0.832, 1.536] |
| Batch | 6 → 18 | −0.818 | +1.593 | +1.593 | −0.426 [−1.627, 0.775] |
| Batch | 12 → 6 | +0.061 | −0.944 | +0.528 | +0.583 [−0.801, 1.968] |
| Batch | 18 → 6 | +0.146 | −0.944 | −0.861 | +0.509 [−0.800, 1.819] |
| Rolling | 6 → 12 | −0.218 | +1.481 | +0.065 | +0.130 [−0.614, 0.873] |
| Rolling | 6 → 18 | −0.247 | +1.481 | +1.343 | −0.204 [−1.004, 0.596] |
| Rolling | 12 → 6 | +0.734 | −1.250 | −0.120 | −0.250 [−0.996, 0.496] |
| Rolling | 18 → 6 | −0.283 | −1.250 | −1.454 | +0.574 [−0.194, 1.343] |

Removing 100 early slots increased progression at month 12 by 1.593 [0.900, 2.285] in batch and 1.481 [1.090, 1.873] in rolling. The same early effect appears in both later transfers because their month-6 assignments are identical. Moving slots earlier reversed the early effect, with −0.944 [−1.549, −0.339] in batch and −1.250 [−1.587, −0.913] in rolling. The month-24 intervals all included zero for CW. A smaller cumulative difference later can arise from additional events among the comparison agents. Advanced disease remains absorbing.

### Why 12 → 6 merits a closer look

In rolling service under DCW, shifting from 12 to 6 improved net B24 by 0.0001154 [0.0000255, 0.0002053] versus equal DCW. In batch the change was −0.0000055 [−0.0001274, 0.0001164]. On all 40 cohorts the estimates were +0.0001134 rolling and +0.0000047 batch. The four exploratory cohorts alone gave +0.0000956 and +0.0000970 with wide intervals.

Three checks temper the rolling result.

1. Moving the same slots under DDD alone gained 0.0000703 [0.0000281, 0.0001125]. Subtracting that capacity effect leaves 0.0000451 [−0.0000417, 0.0001319] for the additional change under DCW. This gives little evidence that the improvement is specific to the protected optimizer.
2. Under CW, the rolling change was 0.0000734 [−0.0000166, 0.0001633]. The difference between the DCW and CW capacity effects was 0.0000420 [−0.0000317, 0.0001158]. All eight service-by-shift interaction intervals included zero.
3. Rolling DCW reduced sustained decline by 2.972 [1.658, 4.287] per 10,000 relative to equal DCW. The corresponding change in progression by month 24 was −0.500 [−1.201, 0.201]. The latter interval still allows harm.

The contrast with 18 → 6 is instructive. Under rolling CW, 18 → 6 reduced progression through month 18, but had a positive month-24 point estimate and a smaller net gain than equal CW. Retain month-18 capacity while investigating earlier access.

## 4. Recovery disparities

Groups are fixed at baseline using a simulated recovery propensity that the scheduler cannot see. Rates use all starters in the respective group. A request measures access to a reassessment slot. Successful reassessment is a separate outcome. Sustained decline means function below personal baseline at two consecutive visits.

### Similar reach coexists with a large functional disparity

With equal CW, sustained decline affected **41.91% versus 21.88%** of slow versus other agents in batch, and **41.94% versus 21.93%** in rolling. The gap was around 20 percentage points in both services. In contrast, the slow-minus-other gaps in distinct reach were −10.57 [−36.43, 15.29] and −3.14 [−29.25, 22.96] per 10,000. The corresponding month-24 progression gaps were +10.49 [−3.38, 24.36] and +8.74 [−5.15, 22.63]. These comparisons describe the simulator's group differences. They cannot establish how much of the functional gap is attributable to scheduling.

### Which group was affected by priority?

At equal capacity, switching to oldest first at month 6 changed progression by month 24 as follows, per 10,000 in each group.

| Service | Slow | Other | Change in slow minus other |
|---|---:|---:|---:|
| Batch | +0.545 [−0.680, 1.770] | +1.631 [0.224, 3.039] | −1.086 [−2.729, 0.556] |
| Rolling | +1.097 [0.375, 1.820] | +0.349 [−0.316, 1.015] | +0.748 [−0.120, 1.616] |

The largest estimated increase occurred in different groups by service. Both direct gap-change intervals include zero. Evidence of a difference within one group alone is insufficient to establish differential effects.

### Which group gained or lost from capacity?

When CW moved 100 slots out of month 6 to either later visit, month-12 progression rose in both groups. In batch the increases were +1.69 [0.71, 2.67] slow and +1.48 [0.67, 2.29] other. In rolling they were +1.50 [0.98, 2.03] and +1.45 [0.94, 1.97].

The strongest rolling candidate went in the opposite direction. Below are **12 → 6 DCW minus equal DCW**, per 10,000 group starters.

| Service and group | Progression by 12 | By 18 | By 24 [95% interval] | Sustained decline | Distinct reach |
|---|---:|---:|---:|---:|---:|
| Batch slow | −1.27 | +0.01 | +0.07 [−0.97, 1.10] | −1.73 | +7.16 |
| Batch other | −1.54 | −0.65 | −0.58 [−2.41, 1.26] | +0.28 | −4.90 |
| Rolling slow | −1.39 | −0.20 | −0.73 [−1.55, 0.10] | −4.39 | +2.53 |
| Rolling other | −1.35 | +0.12 | −0.23 [−1.29, 0.83] | −1.25 | +0.21 |

In rolling service, about 101 and 99 additional first requests at month 6 per 10,000 slow and other agents were offset by about 100 and 97 fewer at month 12. The sustained decline gap narrowed by 3.14 [1.11, 5.17] per 10,000, or roughly 0.031 percentage points. This is small compared with the underlying disparity. All four month-24 progression intervals allow an increase. **None of eight policy–transfer combinations cleared the progression requirement** across both groups at months 12 and 24. Failure to exclude harm is distinct from observing harm.

The choice of comparator matters for 12 → 6 DCW.

- Against equal DDD, month-24 progression point estimates fell in both groups. The slow-group intervals included zero in both services. Other-group changes were −2.20 [−3.81, −0.59] in batch and −1.55 [−2.71, −0.38] in rolling.
- Against equal HHH, slow-group progression fell by 5.20 [3.02, 7.38] in batch and 2.54 [0.65, 4.43] in rolling. Other-group progression **rose** by 8.93 [6.86, 11.00] and 7.25 [5.21, 9.28]. A narrower gap can conceal losses in one group.
- Against [equal OW](e5p_replay/ow.csv), overall progression changed by +2.26 [0.77, 3.75] in batch and +0.63 [−0.32, 1.57] in rolling. The largest rolling net estimate is insufficient to establish a preferred progression policy.

## 5. Verification and forecast stability

### Month 6 remains difficult in rolling service

The [activity check](e5p_replay/activity.csv) compares protected switches with H on the same incoming queue, scoring both against oldest first with the same forecast. At each optimized visit we required a positive H denominator, at least 10% of H's aggregate forecast gain, gains in at least half of cohorts and changes to at least 1% of slots, in both the 36 and the full 40. All DCW schedules passed at months 12 and 18. DCW makes no optimized switches at month 6. CW passed all five schedules in batch and missed the gain fraction at month 6 in all five rolling schedules.

At equal capacity CW changed 15.4% of batch slots and 4.3% of rolling slots at month 6. Estimated fractions of H gain on the 36 were as follows.

| Forecast used to rescore fixed assignments | Batch | Rolling |
|---|---:|---:|
| Corrected 40,000-history fit used for the decision | 11.7% | 5.6% |
| Independent shared fit 1 | 16.8% | 8.9% |
| Independent shared fit 2 | 9.1% | 3.8% |
| Independent 40,000-history fit per cohort | 13.7% | 7.2% |
| Historical 1,000-history fit on both sides | 21.3% | 13.2% |

The historical mixed-score ratio was 7.0% in batch and 2.9% in rolling. The choice of scoring model changes the apparent amount of useful activity. All three independent large fits left rolling below 10%. Two fits are shared across cohorts, so cohort intervals do not capture training uncertainty. Rescoring measures the stability of the estimated gains on fixed choices. It leaves open whether retraining would select different agents.

### Replay integrity and numerical exception

The [window log](e5p_replay/windows.csv) and [outcomes](e5p_replay/results.csv) passed budget, eligibility, protection, baseline, first-request and common-draw checks. The independent verifier reconstructed 32,088 interval records, checked 28,600 optimized windows and reproduced the empty advancement list. The E4–E5 regression suite passed 144 tests. The solver recorded 274 linear relaxation retries and one loose bound. Feasibility checks remained in force. A feasible schedule carries no general guarantee of global optimality.

One integer problem repeatedly stalled in the all-group search for E5j-02 rolling, 12 → 6, draw index 1, month 18, window index 3. Both CW and DCW encountered the same matrix. After the other 239 blocks finished, the worker was stopped and the affected search was retried with presolve disabled only for the [recorded matrix fingerprint](e5p_sensitivity/audit.json). Both searches returned optimal status with verified improvements. Quotas, constraints and node limits were unchanged. The original recovery script expected one invocation. Its final count check caught the second identical invocation after output was written. We corrected the count and independently reproduced both paths.

As a [sensitivity check](e5p_sensitivity/windows.csv), keeping the restricted feasible solution instead left aggregate net and all progression outcomes unchanged. In the affected draw, retry minus fallback added one sustained decline per 10,000 overall and changed distinct reach by +3.65 and −4.43 per 10,000 slow and other agents respectively. Each group reach change averaged less than 0.042 per 10,000 over the 36 cohorts and three futures. The decision was unchanged.

## 6. Next experiment

**Keep equal CW as a research reference. Hold fresh cohorts and confirmation.** Neither replacing month-6 prioritization nor shifting 2% of total capacity produced sufficient value across services. The strongest rolling signal could largely reflect earlier service under simple oldest-first scheduling. Another search over quotas on these same cohorts risks selecting noise.

I recommend **E5q as an agent-level analysis of early gains and later losses**, with three decisions fixed in advance.

1. **Keep month 18 and the total budget fixed.** Compare equal versus 12 → 6 for DDD, CW and DCW in both services. Pair the same agents and draws. Track who gained a first or repeat request, who lost one later, whether service succeeded, and whether the subsequent treatment changed. Retain HHH and OW as progression benchmarks.
2. **Separate delayed progression from durable differences through month 24.** Tabulate paired onset times including no onset. Count early differences that disappear, persist or reverse and new later differences among agents displaced at month 12. Report each group separately and reconstruct the total difference. Treat post-assignment categories as descriptive. A causal claim about an intermediate step would require a separate intervention.
3. **Test the rolling bottleneck before another policy search.** Preselect independent training seeds, rerun the optimizer under each fit, and compare assignment overlap, feasible changes, predicted gains and realized outcomes by window. Estimate the value available from feasible switches under the fixed protections. Retain the 0.001 two-service target and group checks. If credible gains remain too small, revisit modeled service delays, success probabilities and costs with external data before spending new cohorts.

All findings concern a fictional simulator with repeated development use and unadjusted intervals. They provide no evidence for changing real breast cancer follow-up or treatment. TreatmentRx serving and patient transition rules remain unchanged.
