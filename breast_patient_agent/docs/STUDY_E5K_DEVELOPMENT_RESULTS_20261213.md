# Study E5k · What changes when we repeat the same patients’ futures?

**13 December 2026 · Completed synthetic development diagnostic · Hold confirmation**

Repeating the future narrowed the E5i–E5j discrepancy. The full month-6 switch reduced simulated progression on both cohort sets, with more sustained functional decline. The midpoint also reduced progression on average. It left overall sustained decline close to unchanged while reducing mean function and net benefit relative to E5h. **Forecast quality depended on the endpoint.** The forecasts were useful for progression and unreliable for ranking the midpoint's effect on sustained decline.

The most important follow-up is an access and progression study. E5h and the midpoint passed the combined batch checks against oldest first. In an exploratory analysis both reached fewer agents with a hidden slow-recovery trait, and that subgroup had more advanced outcomes. Keep oldest reports first as the research reference. No schedule is ready for confirmation.

[Protocol](STUDY_E5K_DEVELOPMENT_PROTOCOL_20261213.md) · [Reproduction and definitions](../e5k/README.md) · [Audit](e5k/audit.json) · [All contrasts](e5k/contrasts.csv) · [Exploratory recovery analysis](e5k_exploratory/recovery.csv)

![Original one-run differences, month-6 forecasts and repeated policy means relative to E5h](e5k/comparison.png)

## 1. What was held fixed

The [E5i](STUDY_E5I_DEVELOPMENT_RESULTS_20261213.md) and [E5j](STUDY_E5J_DEVELOPMENT_RESULTS_20261213.md) archives each supplied 20 training and assessment blocks. Each block retained its original 1,000 training histories, 10,000 distinct assessment histories, observed and hidden characteristics, state and information through month 6, and each policy's first reassessment list. E5k reproduced the archived queue summaries and outcomes. JHH on E5i's original draws is a reconstruction because that schedule was introduced later. All historical draws were excluded from the repeated estimates.

We generated 20 new futures per block, refreshing reassessment completion, accuracy, waiting events, clinician actions, patient transitions and subsequent reports and tie draws. The two services and all five policies used matched random numbers within each future. Month-12 and month-18 queues responded to each path. The decision model had no access to future outcomes or hidden traits. Each arm kept the same 1,667 / 1,667 / 1,666 reassessment slots per cohort.

| Schedule | Month 6 | Month 12 | Month 18 |
|---|---|---|---|
| D | Oldest first | Oldest first | Oldest first |
| KKK · E5d | E5d | E5d | E5d |
| HHH · E5h | E5h | E5h | E5h |
| KHH · E5i | E5d | E5h | E5h |
| JHH · E5j | E5j midpoint | E5h | E5h |

The midpoint targets half of the positive local forecast gap between E5d and E5h while protecting E5h's predicted prevention of sustained decline. It uses H on infeasibility. The full switch applies the entire E5d rule at month 6.

**Sample size** was 40 independent cohorts with 400,000 synthetic starters. There were 800 paired futures per service and 8,000 cohort-level policy trajectories across both services. We averaged differences across 20 draws within each block before forming unadjusted two-sided 95% t intervals over blocks. Source-specific results use 20 blocks, combined results use 40. All event differences below use 10,000 starters as denominator unless specified. Lower is favorable for events, higher for function and net B24.

## 2. Why did the earlier experiments disagree?

[Historical comparison](e5k/historical.csv) for the full month-6 switch minus E5h in batch service. Each original experiment simulated a single future per cohort. The final column describes the central 95% range from sampling one new future per cohort, repeated 20,000 times from the stored draws.

| Cohort set | Original advanced difference | Repeated mean [95% interval] | Single-run reference range |
|---|---:|---:|---:|
| E5i | −3.05 | −1.46 [−2.15, −0.77] | −3.10 to +0.15 |
| E5j | −0.30 | −1.00 [−1.78, −0.21] | −2.70 to +0.70 |
| E5i minus E5j | −2.75 | −0.46 [−1.48, +0.55] | −2.85 to +1.90 |

The original discrepancy was near the edge of the [single-run range](e5k/replication.csv). Its magnitude shrank by about 83% when we averaged new futures. The Welch interval for the remaining difference spans zero. Downstream variability can plausibly account for much of the apparent disagreement. Cohort differences and selection of earlier results remain possible contributors. These conditional ranges are descriptive and reuse the original patients.

On the E5j cohorts the midpoint originally produced +0.15 advanced outcomes per 10,000 versus HHH. Its repeated estimate was −0.54 [−0.84, −0.23]. The original observation lies within the single-run range of −1.35 to +0.25. The earlier result remains a valid record of that draw.

## 3. Average effects and variability

[Combined differences](e5k/contrasts.csv) relative to HHH through month 24. The full switch and midpoint use the same later rules as HHH. Net B24 is the simulated terminal score after charges for reassessment, delay and extra visits.

| Service and policy | Advanced [95% interval] | Sustained decline [95% interval] | Mean function change | Net B24 change |
|---|---:|---:|---:|---:|
| Batch · full | −1.23 [−1.73, −0.72] | +5.62 [4.25, 6.99] | −0.000515 | −0.000105 |
| Batch · midpoint | −0.65 [−0.85, −0.45] | −0.01 [−0.38, 0.36] | −0.000341 | −0.000068 |
| Rolling · full | −1.01 [−1.50, −0.52] | +6.85 [5.85, 7.85] | −0.000231 | −0.000013 |
| Rolling · midpoint | −0.37 [−0.54, −0.21] | −0.21 [−0.49, 0.08] | −0.000163 | −0.000026 |

In batch service JHH lost 0.000341 [−0.000450, −0.000231] in mean function and 0.0000677 [−0.0000993, −0.0000360] in net benefit versus HHH. These were small changes on the simulation scales. The forecast constraints allow both losses relative to HHH because the required lower bound is based on D. Against KHH, JHH recorded +0.58 [0.15, 1.00] advanced outcomes and −5.63 [−7.03, −4.23] sustained declines. Against KKK, the differences were +2.12 [1.59, 2.64] and −20.99 [−22.72, −19.26].

### How noisy is a single run?

| Batch comparison with HHH | Within-cohort SD | Monte Carlo SE after 20 draws per cohort | Adjusted between-cohort SD | Within-cohort share of single-run variance | Cohorts with both signs |
|---|---:|---:|---:|---:|---:|
| Full · advanced | 3.93 | 0.88 | 1.31 | 90.0% | 38/40 |
| Midpoint · advanced | 1.83 | 0.41 | 0.46 | 94.1% | 38/40 |
| Full · sustained | 7.23 | 1.62 | 3.97 | 76.8% | 33/40 |
| Midpoint · sustained | 3.45 | 0.77 | 0.87 | 94.0% | 40/40 |

For the full switch, 460 of 800 paired batch futures had fewer advanced cases, 77 tied and 263 had more. Among 38 cohorts the direction reversed at least once. The table measures variability in **policy differences**. It does not partition individual disease risk or give the probability that a particular person benefits. Adjusted between-cohort variance subtracts the estimated simulation noise remaining after 20 draws from the variance of block means.

### When did functional losses appear?

Sustained decline means two consecutive post-baseline visits below initial function, even if function later returns. Under KHH, first qualifying events changed by −0.13, +7.98 and −2.23 per 10,000 at months 12, 18 and 24 versus HHH. JHH produced **+1.74 at month 12, −1.72 at month 18 and −0.03 at month 24**. Earlier qualification changes who can qualify later. A near-zero overall midpoint difference therefore masks a change in timing. The return-to-baseline count fell by 2.74 per 10,000 under JHH, using all starters as denominator. This measure also depends on how many fell below baseline.

## 4. Which forecasts were useful?

[Forecast reliability](e5k/reliability.csv) compares month-6 predictions with 20-draw means per block. The forecast assumes a training-based approximation of later reassessment. The subsequent simulation applies actual dynamic decisions. The difference therefore includes both prediction error and continuation mismatch. Correlation measures ranking across 40 cohorts. Root mean squared error (RMSE) measures the size of misses, with smaller values preferred.

![Cohort forecasts compared with repeated means for progression and sustained decline](e5k/forecast.png)

| Batch endpoint vs HHH | Predicted | Repeated | Correlation | RMSE | Zero-change RMSE | Other-cohort mean RMSE |
|---|---:|---:|---:|---:|---:|---:|
| Full · advanced | −1.19 | −1.23 | 0.58 | 1.27 | 1.98 | 1.60 |
| Midpoint · advanced | −0.49 | −0.65 | 0.56 | 0.53 | 0.89 | 0.62 |
| Full · sustained | +8.47 | +5.62 | 0.66 | 4.29 | 7.04 | 4.34 |
| Midpoint · sustained | −0.065 | −0.009 | −0.37 | 1.17 | 1.15 | 1.18 |

- **Progression** showed useful signal. For KHH, realized minus predicted was −0.03 [−0.44, 0.38] per 10,000. For JHH it was −0.16 [−0.32, 0.002]. Both progression RMSEs improved on predicting zero and the exploratory leave-one-cohort-out mean. Forecast and realized directions agreed in 31 of 40 full-switch and 35 of 40 midpoint comparisons. Projection errors remain substantial for a specific cohort.
- **Sustained decline** showed different behavior. The full switch overpredicted excess declines by 2.85 [1.81, 3.89] per 10,000. The midpoint predicted small improvements and got the direction right in only 22 of 40 cohorts. Its RMSE exceeded that of predicting zero change. A near-zero average error offers little assurance for ranking individual queues.
- **Rolling service** weakened the full switch's progression correlation to 0.38. The midpoint's progression correlation was 0.51, while its sustained-decline correlation was 0.07. The midpoint's near-zero batch effect also differed across source populations, −0.47 in E5i versus +0.45 in E5j. The exploratory difference was −0.92 [−1.61, −0.23] per 10,000. This warrants replication.
- **Function and net benefit** already had forecast losses for both month-6 changes. Batch predicted versus repeated net changes were −0.000165 versus −0.000105 for KHH and −0.000096 versus −0.000068 for JHH. The midpoint tracked direction in 33 of 40 cohorts. These scores cannot be interpreted as clinical utility.

## 5. Decision screens and the recovery subgroup

[All nine criteria versus D](e5k/screen.csv) were retained. Combined results below are descriptive and use 40 previously studied cohorts.

| Policy | Batch advanced vs D | Batch sustained vs D | Batch status | Rolling criterion missed |
|---|---:|---:|---|---|
| E5d | −5.09 | +13.32 | Missed sustained decline | Sustained decline |
| E5h | −2.33 | −7.66 | Passed | Observed-group progression |
| E5i | −3.55 | −2.04 | Missed sustained decline | Net benefit and sustained decline |
| E5j | −2.97 | −7.66 | Passed | Net benefit |

E5h missed observed-group progression in both source-specific batch analyses. Combining the two sets narrowed the intervals. E5j passed on E5i cohorts and missed observed-group progression on E5j cohorts. In rolling service E5h's upper progression bound among agents with comorbidity was +0.29 per 10,000. E5j's net lower bound was +0.000981, below the required +0.001. Neither alternative passed all [six criteria versus E5h](e5k/priority.csv) in any analysis. Keep the original E5i and E5j decisions unchanged.

### Exploratory finding that changes the research priority

The original screen checks progression across six observed group levels. It checks the hidden recovery trait only through raw B24. After seeing the [marginal results](e5k/groups.csv), we directly compared each policy's effect in the simulator's two baseline recovery groups. The [additional analysis](e5k_exploratory/recovery.csv) subtracts the other group's policy effect from the slow-recovery group's effect **within the same block**. It is separate from the prespecified decision.

| Batch outcome vs D, per 10,000 in each group | E5h | E5j |
|---|---:|---:|
| Slow recovery · ever requested | −183.03 | −183.11 |
| Other recovery · ever requested | +222.54 | +222.75 |
| Slow recovery · advanced | +4.71 [3.73, 5.69] | +4.17 [3.19, 5.16] |
| Other recovery · advanced | −10.86 [−11.82, −9.89] | −11.64 [−12.59, −10.68] |
| Difference between groups in advanced effects | +15.57 [14.12, 17.02] | +15.81 [14.37, 17.25] |

Both schedules reached fewer slow-recovery agents in all 40 batch cohorts. Advanced outcomes increased in that group in 38 of 40 cohorts for E5h and 37 of 40 for E5j. The estimated increase appeared in both archived sets separately and persisted in rolling service (+3.49 for E5h, +3.09 for E5j). The group still showed fewer sustained declines and higher raw B24 in batch service. An aggregate score can obscure differences among its components.

Slow recovery here is a hidden baseline trait assigned by the simulator, distinct from a later observed failure to recover. Access and progression were measured using all starters in each group. Different histories can influence both selection and outcomes. This analysis does not establish mediation, clinical harm, or a usable real-world classification.

## 6. Recommended next move · Study E5l

**Test why access and progression diverge by recovery propensity before tuning another buffer.** Retain D as reference, HHH as benchmark and JHH as the candidate. Keep calibration and confirmation on hold.

1. **Localize the divergence on archived histories.** At every visit decompose group differences into eligibility, requests, first versus repeat requests, receipt of updated results, changes in intensity and first advanced events. Use all starters as the primary denominator. Describe eligible-only comparisons separately. Measure report age, missingness and prior function changes before allocation.
2. **Test the timing mechanism.** On the same paired draws replace HHH with local oldest-first allocation at one visit at a time. Preserve quotas and recompute later decisions. Repeat with JHH if its timing pattern differs. Evaluate changes in reach and progression together. The hidden trait remains evaluator-only. No downstream outcome or recovery label should enter selection.
3. **Check model sensitivity.** Hold policy rules fixed and test sensitivity to the synthetic relationship between functional recovery, observable history and disease transitions. Assess whether observable function history can identify where the model misses progression risk. Avoid choosing a policy by inspecting latent labels. If the disparity persists, prespecify an observable access constraint and test feasibility before running a new policy.
4. **Require fresh evaluation.** Use 20 new training and assessment blocks with 20 paired futures each for one frozen follow-up comparison. Use the cohort as the uncertainty unit, retain both services, preserve the nine criteria and prespecify a separate simulator-only recovery-group diagnostic. Seek [real workflow data](../e5c/README.md#local-workflow-timing-audit) on serial function, report quality, timing, reassessment and progression before translating any result.

## Verification and limits

Launch snapshot `42d358479c63715690a6d0d5bf5c00d6fdf573b8` used Python 3.9.7 and 13 workers. The run completed 80 cohort-service tasks with 511 locked input files. The audit covers 10 main CSV exports. All 112 E4–E5k tests passed. A separate calculation checked 960 paired estimates, 2,100 subgroup estimates, 72 forecast rows, 24 D screens and 12 priority screens. The 192 marginal estimates in the supplementary analysis matched the main analysis. Earlier studies remain intact.

This is a synthetic development diagnostic. Repeating the future reduces simulation noise while keeping the same training samples, populations and model assumptions. It cannot measure model misspecification against real patients. The intervals have no multiplicity adjustment. The supplementary recovery comparison was motivated by these results. No new clinical workflow, real-patient inference or confirmation experiment was launched.
