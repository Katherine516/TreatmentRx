# Study E5f · Better allocations on paper, mixed outcomes over 24 months

**12 December 2026 · Completed synthetic development study · Hold confirmation**

**The search worked. The policy missed its full decision rule.** A broader search found valid assignments in 198 of 207 early groups where E5e had reverted to oldest reports first. On 200,000 new simulated histories, E5f cleared the prespecified minimum net benefit against oldest first. Compared with E5d it produced 360 fewer sustained declines and 78 more advanced outcomes. Compared with E5e it produced 159 more sustained declines and 15 fewer advanced outcomes, with the latter difference uncertain.

Keep oldest reports first as the research reference. The next experiment should measure how much of E5d's predicted progression reduction and E5e's predicted decline prevention can be preserved simultaneously. Increasing the search budget alone would leave that question unanswered.

[Protocol](STUDY_E5F_DEVELOPMENT_PROTOCOL_20261212.md) · [Reproduction and data dictionary](../e5f/README.md) · [Audit](e5f/audit.json) · [Decision checks](e5f/screen.csv)

## 1. What the archived queues show

The [protocol](STUDY_E5F_DEVELOPMENT_PROTOCOL_20261212.md) separates feasibility from outcomes. First we reproduced all 20 archived [E5e](STUDY_E5E_DEVELOPMENT_RESULTS_20261212.md) base runs for policy T, checking each saved T evaluation including queue records and visit flows. The alternative assignments below did **not** change subsequent replay histories.

T tests 273 rankings in each allocation group, called a cell. A cell combines age band, comorbidity, starting fitness and previous request status. Its quota equals the number of slots assigned by oldest reports first (D) on the same waiting list. The search can change who receives those slots. It cannot move slots between cells. Flexible cells have more eligible people than their positive quota.

The optimizer maximizes predicted net benefit under the original progression, terminal function and sustained-decline constraints. A continuous linear program allows fractions to establish an upper bound. Only verified selections of whole patients can replace the original choice. A fallback occurs when the ranking grid finds no acceptable improvement and retains D. The positive-target subset has an additional progression reduction requirement from [E5d](STUDY_E5D_DEVELOPMENT_RESULTS_20261212.md).

| Month and subset | Cells | Slots | Positive fractional solution | Valid whole-patient solution | Strict improvement over T |
|---|---:|---:|---:|---:|---:|
| 6 · all flexible | 160 | 33,340 | 160 | 160 | 153 |
| 6 · T fallback | 91 | 23,462 | 91 | 91 | 91 |
| 6 · positive-target fallback | 78 | 20,654 | 78 | 78 | 78 |
| 12 · all flexible | 320 | 33,340 | 319 | 311 | 269 |
| 12 · T fallback | 116 | 11,887 | 115 | 107 | 107 |
| 12 · positive-target fallback | 97 | 11,457 | 97 | 93 | 93 |

Rows within a month overlap. **198 of 207 fallbacks** had a verified alternative, covering 35,252 of 35,349 fallback slots. Those alternatives would actually change 7,728 and 4,074 recipients at the two visits compared with the fallback. A person can contribute at both visits. Of 175 fallbacks with a positive target, 171 had valid alternatives covering 32,046 of 32,111 slots. The limited set of rankings explains most missed opportunities.

At month 12 the nine remaining fallbacks break down as follows.

- Four positive-target cells had no feasible integer solution according to the solver. Two zero-target cells had no positive integer gain.
- One zero-target cell had no above-tolerance fractional gain. Removing the buffer, function guard or prevention guard individually did not produce one. This single case cannot identify a dominant constraint across the population.
- Two zero-target cells remained unresolved. Their fractional bounds were below 3 × 10⁻¹⁰, and integer candidates failed verification. Both retained D. Five other searches hit a limit but still had valid incumbents.

The verified choices reached 140.38 of 142.92 units of summed predicted net gain at month 6 and 182.70 of 187.57 at month 12. The original grid yielded 51.45 and 94.51. These are per-visit model forecasts relative to local D. Adding them across visits would double-count potential future effects. See [feasibility totals](e5f/feasibility.csv) and [individual searches](e5f/searches.csv).

## 2. Fresh paired experiment

Twenty new independent cohorts each used 1,000 synthetic usual-care histories for training and 10,000 different patient agents for assessment. Six policies shared the same starting patients and random draws in each cohort. Each policy had 1,667, 1,667 and 1,666 requests at months 6, 12 and 18 respectively, or 100,000 requests per service across the 200,000 assessment histories. The treatment rule, physiology, observation process and receipt assumptions were unchanged. This experiment changes the timing and allocation of reassessment.

D uses oldest reports first. J, K and T rerun E5c, E5d and E5e on the new patients. R searches only where the original grid falls back on R's own history. F searches every flexible cell at months 6 and 12 and retains T on ties. Both use T at month 18 on their own histories. The primary comparison is F minus D. Earlier study estimates do not enter the paired effects.

Sustained decline means two consecutive post-baseline observations below initial function. A later return does not erase the event. Advanced disease and sustained decline can affect the same person. Counts across the two outcomes should never be subtracted to estimate people helped. B24 is the simulator's terminal score, with request, delay and extra-care charges deducted for net B24. All scales and decision margins are fictional.

| Policy | Advanced at month 24 | Sustained decline | Mean function at 24 | Net B24 | Reached at least once |
|---|---:|---:|---:|---:|---:|
| D · oldest first | 8.6990% | 32.8905% | 2.277555 | 0.619024 | 83,769 |
| J · E5c | 8.6660% | 33.0340% | 2.280760 | 0.620964 | 82,200 |
| K · E5d | 8.6385% | 33.0875% | 2.279230 | 0.620431 | 83,709 |
| T · E5e | 8.6850% | 32.8280% | 2.278575 | 0.619890 | 83,774 |
| R · fallback only | 8.6695% | 32.8670% | 2.279370 | 0.620338 | 83,790 |
| F · E5f | 8.6775% | 32.9075% | 2.280390 | 0.620652 | 83,803 |

On fresh F histories, month 6 had valid choices in 160/160 flexible cells, improving on the grid in 152 and resolving 102/102 fallbacks. At month 12 the corresponding counts were 307/320, 281 and 114/127. Of 13 remaining fallbacks, two lacked positive fractional gain, eight were integer-blocked and three remained unresolved. At month 12 T itself had 119 fallbacks because the preceding decisions created a different queue. All measured cell quotas matched exactly on the respective waiting lists.

## 3. Head-to-head effects and decision

![Paired differences in four simulated outcomes versus oldest reports first](e5f/comparison.png)

Differences are left minus right. Brackets give two-sided 95% paired t intervals across 20 equally weighted cohorts. Rates are expressed per 10,000 starting agents. Lower is better for both event columns. Higher is better for function and net B24. The intervals are unadjusted for multiple comparisons. See [all contrasts](e5f/contrasts.csv), [cohort means](e5f/cohorts.csv) and [absolute outcomes](e5f/policies.csv).

| Contrast | Advanced per 10,000 | Sustained decline per 10,000 | Function × 1,000 | Net B24 × 1,000 |
|---|---:|---:|---:|---:|
| F − D | −2.15 [−6.68, 2.38] | +1.70 [−4.97, 8.37] | +2.835 [1.496, 4.174] | +1.628 [1.136, 2.120] |
| F − K | +3.90 [1.54, 6.26] | −18.00 [−23.17, −12.83] | +1.160 [0.249, 2.071] | +0.221 [−0.033, 0.475] |
| F − T | −0.75 [−3.92, 2.42] | +7.95 [4.26, 11.64] | +1.815 [0.917, 2.713] | +0.762 [0.428, 1.096] |
| F − J | +1.15 [−1.44, 3.74] | −12.65 [−16.72, −8.58] | −0.370 [−1.632, 0.892] | −0.312 [−0.693, 0.069] |
| R − T | −1.55 [−4.37, 1.27] | +3.90 [1.47, 6.33] | +0.795 [0.051, 1.539] | +0.448 [0.180, 0.716] |
| F − R | +0.80 [−0.56, 2.16] | +4.05 [1.74, 6.36] | +1.020 [0.577, 1.463] | +0.314 [0.123, 0.505] |

**Against D**, F produced 43 fewer advanced outcomes and 34 more sustained declines. Both intervals include zero. Net B24 improved in 19 cohorts. Its lower bound of +0.001136 cleared the +0.001 requirement. Raw B24 increased by +0.001628 [0.001135, 0.002120]. Mean function also passed. The smallest of ten marginal mean B24 differences was +0.001026 in the hidden slow-recovery group, above −0.01.

**Against E5d**, F decreased sustained decline in 19 cohorts with one tie, while advanced disease increased in 14. The advanced-disease interval lies above zero. A net benefit advantage over E5d remains uncertain. **Against E5e**, F increased sustained decline in 16 cohorts. The fallback-only change accounted for 78 additional sustained declines, and extending the search to all flexible cells added another 81. Both steps improved average net benefit. These are whole-policy comparisons including later changes in history. They cannot attribute an individual outcome to a particular reassignment.

**Access passed, subgroup progression failed.** Across six observed levels the lowest request and reach bounds were −0.000436 and −0.001821, both above −0.01. All six advanced-disease upper bounds exceeded zero. Comorbidity present had the highest upper bound at +8.65 per 10,000, with a point estimate of +2.14. This leaves potential worsening unresolved. Hidden traits and eight observed intersections are descriptive. See [observed groups](e5f/observed.csv) and [all group estimates](e5f/groups.csv).

## 4. What happened over time?

| F minus reference | First sustained decline at month 12 | Month 18 | Month 24 | Total |
|---|---:|---:|---:|---:|
| D | −81 | +119 | −4 | +34 |
| K · E5d | +8 | −169 | −199 | −360 |
| T · E5e | −77 | +122 | +114 | +159 |

The first event is recorded at the second qualifying visit. F had fewer early events than T, then lost that advantage at months 18 and 24. F and T differed by just two people below baseline at month 24. A terminal measurement alone would miss the change in persistence.

Relative to D, F produced **593 more people with any observed decline** and 468 additional visits below baseline, yet the mean maximum drop was 0.001995 points smaller. At month 24, 275 more people were below baseline despite a higher mean score. Averages and the frequency of below-baseline observations capture different aspects of the trajectory.

Under F, 26,638 of 82,729 people with a decline before month 24 returned to baseline or above at some later visit (32.20%). D had 26,212 of 82,447 (31.79%). These denominators depend on policy. They do not identify an effect on recovery among the same people. A return can be temporary. Under F, 11,426 people experienced both advanced disease and a decline. Advanced disease appeared first for 1,868, both appeared at the same visit for 4,986, and decline appeared first for 4,572. The visit schedule cannot resolve ordering within a visit.

## 5. Service sensitivity and numerical limits

The same cohorts recur under six fictional services. The net column shows F minus D in thousandths of B24. Event columns show upper 95% bounds per 10,000. Each event bound must be at most zero.

| Service | Net gain [95% interval] × 1,000 | Advanced upper | Sustained decline upper |
|---|---:|---:|---:|
| Base | 1.628 [1.136, 2.120] | +2.38 | +8.37 |
| Instant | 1.793 [1.290, 2.295] | +2.60 | +6.72 |
| No waiting hazard | 1.638 [1.119, 2.157] | +2.86 | +8.03 |
| Slow | 1.487 [0.991, 1.984] | +2.64 | +5.67 |
| High waiting hazard | 1.522 [1.007, 2.037] | +3.05 | +10.33 |
| Rolling deadlines | 0.957 [0.542, 1.372] | +1.26 | +5.84 |

F met the net threshold in four services. Slow and rolling missed it. No policy cleared all criteria in any service. Across the two new policies and all services, 7,704 of 11,091 fresh searches had a verified positive assignment. The fractional program ruled out a positive solution in 1,534, the integer step ruled one out in 1,404 and 449 were unresolved. The latter included 417 in the smaller rolling windows. Unverified candidates were discarded. These repeated searches are correlated. The counts describe solver behavior, not independent experimental units.

## 6. Why a feasible allocation can lose protection

**Exploratory analysis after the experiment.** On identical archived T queues, we compared the predicted effects of F's hypothetical selection with T's actual selection. The forecast constraints protect minimum performance against local D. They permit the optimizer to give up additional gains that T or K had achieved.

At month 12, among 204 cells in which T already found an alternative, predicted sustained-decline prevention decreased in 135 and predicted progression reduction decreased in 147. Total predicted prevention in those cells fell from 152.58 to 42.27 while predicted net gain rose from 94.51 to 125.00. Resolving the other 116 fallback cells added only 2.18 predicted units of prevention. At month 6 the corresponding prevention loss among existing choices was much smaller at 2.73. See the [same-queue breakdown](e5f/exploratory/tradeoffs.csv).

This provides a specific mechanism to test. It does not prove that the month-12 changes caused the later excess on fresh patients. The fallback-only arm also experienced more sustained declines than T despite retaining existing grid choices on its own histories. Forecast calibration, changing future queues and the continuation policy remain live explanations.

## 7. Next move

**Hold confirmation. Run a targeted E5g diagnostic before choosing another policy.**

1. **Test compatibility on the same patients.** On archived development queues at months 6 and 12, compute D, K and T from a common visible history. Measure how often whole-patient selections can simultaneously preserve K's predicted progression reduction and T's predicted prevention while retaining the original quotas, function guard and positive net gain. Keep the original progression minimum even when K falls back. Report both full retention and a prespecified range of partial retention as a trade-off curve. Do not choose margins using these outcome results.
2. **Identify the visit responsible.** Use separate paired runs changing month 6 alone, month 12 alone and both, with T at all other visits. Include fallback-only repair. Compare predicted changes to realized first events, progression, depth, visits below baseline and returns. Audit small rolling-window numerical failures separately, using exact enumeration where practical. Preserve every failed or uncertain case.
3. **Agree on the decision before another development run.** Review with the professor and patient partners whether sustained decline, depth or recovery best reflects the intended outcome. Preserve the current decision rule until a replacement is justified and documented. If both protections are compatible and forecasts hold up, prerecord one candidate for fresh evaluation. If they conflict, present the trade-off and retain D.
4. **Validate the workflow before confirmation.** Use [site timing data](../e5c/README.md#local-workflow-timing-audit), request deadlines, assessment completion, treatment receipt, repeated function, progression and follow-up missingness. Reserve later records for independent evaluation. Additional synthetic cohorts cannot establish real-world performance.

## 8. Verification

Both phases ran on detached snapshot `1f60cafb74a41d27e3a7cc440d5bd888f4317e43` with Python 3.9.7 and four workers. The [audit](e5f/audit.json) records 379 input files, 20 matched replay blocks, 20 new blocks, zero execution errors and nine primary CSV checksums. All 86 E4–E5f tests passed. A separate calculation reproduced all 2,574 overall contrasts and 9,504 subgroup contrasts with their paired intervals, all 30 decision rows and the 11,571 search records' cell counts. See [queues](e5f/queues.csv) and the separate [exploratory audit](e5f/exploratory/audit.json). Earlier results remain intact, including unsuccessful hypotheses. No real workflow calibration, confirmation or serving change was performed.
