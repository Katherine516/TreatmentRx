# Study E5q • Where the early progression difference went

**15 December 2026 • Synthetic development analysis**

[Additional recovery-group analysis and month-6 retraining](STUDY_E5Q_EARLY_RESULTS_20261215.md)
[Plan](STUDY_E5Q_PROTOCOL_20261215.md) · [Training check](STUDY_E5Q_REFIT_PLAN_20261215.md) · [Tables](e5q/tables.md) · [Audit](e5q/audit.json) · [Reproduction and definitions](../e5q/README.md)

**Decision for the project.** Retain the original slot split and equal CW as research comparators. Hold new confirmation cohorts. Earlier access changed treatment for some simulated patients. Patients who lost later access accounted for much of the offset in the paired progression counts. The evidence fails the original two-service criteria. Measure reassessment delays, completion, accuracy, burden and actual receipt before testing another transfer.

## 1. What changed

We shifted 100 of 5,000 slots from month 12 to month 6. Quotas at months 6, 12 and 18 went from 1,667 / 1,667 / 1,666 to 1,767 / 1,567 / 1,666 per 10,000 synthetic starters. Each arm developed its own reports, orders and queues under shared exogenous draws. A request costs a slot even when uncompleted. DDD gives oldest reports priority at every visit. CW optimizes throughout with fixed eligibility, observable group and first/repeat quotas, function margins and forecast protections. DCW starts with oldest first and then uses CW. The batch service has one queue per visit. Rolling uses ten windows.

We reconstructed 480 cohort-service-schedule-future combinations with three policies each. All 1,440 cohort policy paths matched their E5p archived arm outcomes. We checked the common movement draws and initial requests and used the original single-matrix numerical repair. All 810 overlapping effect estimates and their interval bounds matched to absolute tolerance 1e−11. No new assessment patients were drawn. [E5p](STUDY_E5P_DEVELOPMENT_RESULTS_20261215.md) and E5q reuse the same evidence.

For every contrast we averaged three paired futures within each cohort before calculating equal-weight means and descriptive, unadjusted 95% paired t intervals across the 36 cohorts outside four earlier solver probes. Each cohort is the unit because appointments are shared. The two services likewise share patients. Main results below refer to the 36. The numerical supplement includes the four and all 40 separately. All signs are shifted minus original unless indicated.

## 2. Separate capacity from optimization

| Service and rule | Net score change per starter | Change beyond DDD and 95% interval |
|---|---:|---:|
| Batch DDD | +0.0000506 | Reference |
| Batch CW | +0.0000061 | −0.0000445 [−0.0001627, +0.0000737] |
| Batch DCW | −0.0000055 | −0.0000561 [−0.0001679, +0.0000557] |
| Rolling DDD | +0.0000703 | Reference |
| Rolling CW | +0.0000734 | +0.0000031 [−0.0000900, +0.0000961] |
| Rolling DCW | +0.0001154 | +0.0000451 [−0.0000417, +0.0001319] |

The strongest E5p signal motivated the following rolling DCW description. Its net interval was +0.0000255 to +0.0002053. Subtracting the shift under oldest first leaves an uncertain increment. The increment was +0.0000480 in the four probes and +0.0000454 in all 40. Net deducts 0.0017 per service request and 0.001 per extra visit from the 24-month score. These are modeled costs.

![Cumulative advanced cases and the first change in scheduling](e5q/mechanism.png)

## 3. What happened to the early difference?

All counts here are means per 10,000 starters. We paired by synthetic index and used the first scheduled visit with advanced disease. No differences occurred at month 6. Rolling DCW showed −1.37 advanced cases at month 12 [−1.67, −1.07], −0.06 at month 18 [−0.63, +0.52] and −0.50 at month 24 [−1.20, +0.20]. Six times the sum of nonadvanced snapshots at these four visits gave +11.56 nonadvanced months **in total per 10,000** [3.68, 19.43]. This right-endpoint approximation ignores within-interval timing.

- At month 12, 1.500 were advanced only under the original schedule. In 1.315 of these pairs the patient remained nonadvanced through month 24 under transfer. Of the 0.130 advanced only under transfer at month 12, 0.120 remained discordant at month 24. Most early differences were still observable.
- Across the full horizon, 9.03 were advanced only under the original schedule and 8.53 only under transfer. Among patients advanced under both, onset was later under transfer for 0.45 and earlier for 0.35 per 10,000 starters. Absence through month 24 cannot establish prevention.
- The following disjoint accounting groups each pair by its **first** differing request. Later changes are included in that group’s outcome. The sum recovers the total, up to rounding.

| First difference | Starters | Contribution to month-24 advanced cases | 95% interval |
|---|---:|---:|---:|
| Month 6, added | 100.00 | −1.222 | [−1.550, −0.894] |
| Month 12, added | 152.65 | −1.963 | [−2.322, −1.603] |
| Month 12, displaced | 254.15 | +3.028 | [+2.585, +3.470] |
| Month 18, added | 185.95 | −3.009 | [−3.357, −2.661] |
| Month 18, displaced | 182.31 | +2.667 | [+2.289, +3.044] |
| **All starters** | **10,000** | **−0.500** | **[−1.201, +0.201]** |

The first month-12 differences contributed +1.065 cases, offsetting much of the −1.222 among those first differing at month 6. First month-18 differences contributed −0.343 even with unchanged capacity. The analogous batch contributions were −1.083, +0.759 and +0.102. Shared draws define a particular pairing. These partitions describe downstream events and cannot identify the causal effect of an individual reassessment.

## 4. Access, information and treatment

Across all month-6 additions, reports were 180 days old. Of 100 extra requests, 89.67 returned a result at seven days, 10.19 failed and 0.15 had a waiting event. Of the results, 1.67 were incorrect and 32.48 changed the report. There were 89.59 accepted offers and 10.26 fallback decisions. Compared with using the pre-request report on the same history, 30.53 orders changed. Actual receipt differed across schedules for 30.60. The distinction includes waiting events, which suppress advice. This experiment assumes full receipt.

At month 12, **256.71 requests were displaced and 156.71 added**. These visit counts can overlap the month-6 additions. Displaced requests included 19.98 repeats. Among displaced patients 230.78 would have obtained results, 63.17 of those reports would have changed, and receipt differed between schedules for 59.97. Overall month-12 first requests fell by 98.66 and repeats by 1.34. At month 18, 206.39 requests changed hands in each direction. Across the study 2.179% of starters changed at least one order. Mean function changed by +0.000340 [0.000118, 0.000561]. Sustained decline fell by 2.97 per 10,000 [1.66, 4.29 fewer]. The [flow table](e5q/flows.csv) records report age, waiting time, advice, exposure and function totals. No analysis conditions eligibility for the primary comparison on successful service.

## 5. Who experienced different outcomes?

For rolling DCW, the month-12 difference in advanced cases was −2.53 per 10,000 in low sensitivity versus −0.20 in high sensitivity. The direct difference was −2.33 [−2.83, −1.82]. By month 24 it was −0.36 [−2.08, +1.35]. Slow minus fast recovery gave −3.14 sustained declines per 10,000 [−5.17, −1.11] and +0.000544 function [0.000096, 0.000991]. The net interactions with recovery, susceptibility and sensitivity all included zero. The [supplement](e5q/tables.md) gives direct comparisons and all eight mutually exclusive trait combinations. Effects use each subgroup’s own starter denominator. Multiple exploratory comparisons preclude a subgroup selection rule.

A separate [exact order analysis](e5q/order_response.csv) holds initial disease and function fixed in S1. Give one intensified versus standard order, then use simple unrestricted advice with 90% acceptance. In active disease with full function, high susceptibility and high sensitivity, changing the baseline order reduces advanced disease at month 24 by about 5.52 percentage points under either recovery speed. Mean function changes by −0.044 with fast recovery and −0.285 with slow recovery. The composite changes by +0.0327 and −0.0452. This explains how the assumed dynamics can reverse a trade-off even when disease effects are similar. These latent traits are unavailable to the advisor. The exercise is distinct from scheduling and from evidence about breast cancer.

## 6. What independent training changed

At month 6, equal CW moved slots in 157 of 360 rolling windows. In 146 active windows at least one forecast progression margin was near zero. Structural zeros are included, so this diagnostic cannot identify a binding constraint by itself. At month 18, for shifted DCW the corrected forecast summed to 371.13 score units across 1,073 active rolling windows and three futures. Integration of the final simulator transition on the same incoming queues gave 276.73. In 176 active windows the expected gain was nonpositive. Fixed-assignment rescoring measures forecast sensitivity only.

We also **reoptimized** month 18 on original equal CW rolling queues for the first future, with two independent 40,000-history objective fits. We kept the local protection forecasts and search unchanged. The comparison is local oldest first at the same quota. Counts and values come from [360 windows](e5q/refit_summary.csv).

| Objective seed | Original slots retained | Moved vs oldest | Common additions vs oldest | Forecast per starter | Exact | Realized |
|---|---:|---:|---:|---:|---:|---:|
| 191212000 | 100% | 10,445 | 10,445 | 0.000335 | 0.000243 | 0.000195 |
| 201212000 | 90.95% | 10,654 | 7,770 | 0.000311 | 0.000242 | 0.000227 |
| 211212000 | 91.49% | 10,758 | 7,974 | 0.000355 | 0.000244 | 0.000217 |

The fits had similar expected value despite different appointments. An evaluator choosing the best of the three feasible assignments and oldest first separately in each window attains 0.000358 in expectation. Relaxing protections beyond cell quotas and eligibility gives an optimistic ceiling of 0.003611. This wide range cannot exclude larger feasible gains. Both bounds use hidden information after allocation. They concern one terminal queue and cannot certify a new sequential policy.

## 7. Decision against the original criteria

The [screen](e5q/screen.csv) reproduced E5p. Net gains over original DDD were 0.000647 and 0.000394 for shifted CW in batch and rolling, and 0.000612 and 0.000423 for DCW. Each falls short of 0.001. CW also failed rolling activity. Neither policy excluded excess progression by months 12 and 24 for both recovery groups in both services. For example, the rolling DCW month-24 upper bounds versus its own original schedule were +0.09 and +0.83 per 10,000 for slow and fast recovery. Compared with original HHH, shifted rolling DCW lost 0.000767 net and increased advanced cases by 1.90 per 10,000. Compared with original OW, it gained 0.000162 net with an uncertain +0.63 cases.

The [additional research screen](e5q/guard_bounds.csv) checks the upper bounds on progression and sustained decline and the lower bound on function against zero, within each recovery group versus both the original rule and original DDD. Neither transfer clears it. Failure to exclude deterioration is different from demonstrating deterioration. These post hoc criteria have no clinical approval. The [historical simulation and review packet](postoperative_v1/README.md) address the separate clinical design question.
