# Study E5l · Who receives reassessment, and when?

13 December 2026 · Synthetic development only · [Protocol](STUDY_E5L_DEVELOPMENT_PROTOCOL_20261213.md) · [Reproduction guide](../e5l/README.md) · [E5k](STUDY_E5K_DEVELOPMENT_RESULTS_20261213.md)

## Decision

**Keep oldest first as the research reference and hold confirmation.** The optimized schedule shifted reassessments away from slow-recovery agents at all three visits. Restoring oldest first at month 6 improved their reach in new cohorts. The progression reduction was uncertain in rolling service, and the smaller gap came mostly from more events among other agents. The month-6 change failed both the cross-service mechanism test and the extended policy screen. Test access by observable function level and change across all visits next.

![Changes in reach and advanced disease when one optimized visit switches to oldest first](e5l/comparison.png)

## 1. What changed in the experiment

E5k found lower access and more progression in a group defined by the simulator's slow functional recovery propensity. E5l tracks requests, service, intensification and outcomes through month 24. Only the evaluator sees that baseline trait. An observed low function score and the hidden propensity are different variables. No serving code or treatment rule changed.

- **Replay** used 40 archived E5i and E5j blocks with 400,000 distinct synthetic starters, including 219,125 with slow recovery. Each block had 1,000 separate training histories, 10,000 assessment agents and 20 paired futures. A batch queue and ten rolling windows share random draws. They test sensitivity to service organization.
- **Schedules** name the rules at months 6, 12 and 18. D selects the oldest eligible reports first. H uses the E5h rule for the visit. J uses E5j's midpoint at month 6. All 12 schedules across two overlapping factorial designs use 1,667, 1,667 and 1,666 requests. Only the named scheduling choice changes. Later decisions respond to each arm's own history.
- **Fresh development** used the [locked choice](e5l_replay/selection.json) and two controls in 20 new blocks with 20 futures and both services. Fresh results stay separate. Repeated futures share the same starters and initial queue. Each interval uses the cohort as its unit, averaging paired effects over futures first. All 95% intervals are unadjusted.
- **Reach** means at least one request. Progression means entering the absorbing advanced state by month 24. A smaller signed gap (slow minus other) can arise when the other group does worse. Always read the component rates. Differences are per 10,000 starters in each named group unless stated otherwise. Percentages are equal-weight cohort means.

## 2. Why the aggregate result misleads

[Batch replay means](e5l_replay/outcomes.csv) across both archived sources are shown below. Each progression column gives the absolute rate per 10,000.

| Schedule | Slow reach | Other reach | Slow progression | Other progression | Gap | All progression |
|---|---:|---:|---:|---:|---:|---:|
| DDD | 41.83% | 41.97% | 881.69 | 874.11 | 7.58 | 878.28 |
| HHH | 40.00% | 44.20% | 886.40 | 863.25 | 23.15 | 875.96 |
| JHH | 40.00% | 44.20% | 885.86 | 862.47 | 23.39 | 875.31 |
| DHH | 40.39% | 43.73% | 884.69 | 866.87 | 17.82 | 876.66 |

HHH improved overall progression by 2.33 per 10,000 relative to DDD. The slow group had **4.71 more** [3.73, 5.69] and the other group **10.86 fewer** [9.89, 11.82]. The gap widened by 15.57 [14.12, 17.02]. Overall reach barely moved, while slow-group reach fell 1.83 percentage points. JHH retained a slow-group excess of 4.17 [3.19, 5.16]. Under rolling service the excesses were 3.49 for HHH and 3.09 for JHH. The original scheduling checks protected selected observable groups, which did not guarantee protection within this hidden group.

## 3. Where access changed

[HHH minus DDD, slow group, batch](e5l_replay/flow_effects.csv). Positive entries indicate more events under HHH. Each column starts at the named decision. A report revision or order change can go in either direction.

| Measure per 10,000 slow starters | Month 6 | Month 12 | Month 18 |
|---|---:|---:|---:|
| Eligible | 0.00 | −1.00 | −2.40 |
| Requests | −48.31 | −95.97 | −104.55 |
| Due to incoming queue under local D | 0.00 | −0.43 | −0.79 |
| Due to local scheduling | −48.31 | −95.53 | −103.76 |
| First requests | −48.31 | −75.32 | −59.41 |
| Repeat requests | 0.00 | −20.65 | −45.14 |
| Completed | −43.47 | −87.14 | −93.84 |
| Correct completed results | −42.83 | −85.94 | −92.02 |
| Failed service | −4.88 | −8.79 | −10.62 |
| Report revisions | −10.92 | −2.19 | −16.56 |
| Order changes after revision | −11.26 | −1.82 | −16.44 |
| Intensified orders across all starters | −10.63 | −21.31 | −11.10 |
| New advanced events during wait | +0.03 | −0.03 | −0.09 |
| New advanced events through next visit, including wait | +1.32 | +1.66 | +1.73 |

**Selection explains most of the request difference.** On the same incoming queues, nearly the full deficit appears when H replaces local D. A separate decomposition into eligibility and selection conditional on eligibility attributes only 0.00, −0.21 and −0.51 requests to eligibility. The probability of being selected among eligible agents fell by 0.60, 1.23 and 1.36 percentage points. Each completion-per-request interval included zero difference. Fewer failed services reflect fewer attempts. Differences in waiting events were small. Receipt equals order in this simulator.

The selected slow group's average report age decreased by 4.52, 4.38 and 4.23 days. HHH requested 423, 414 and 376 fewer missing reports per 10,000 slow starters, partly offset by more observed reports, including reports aged 180 days. Changes in the number selected after two consecutive low function scores were 0, −88.55 and −228.67. These overlapping characteristics describe who moved. They cannot independently identify why an individual progressed.

## 4. Isolating months 6, 12 and 18

[Single-visit substitutions](e5l_replay/effects.csv) below replace H by D at one visit. The comparison is always with HHH. Reach changes are in percentage points. Event changes are per 10,000. A negative progression change favors the substitution.

| Service | Visit changed | Slow reach | Slow progression [95% interval] | Other progression | Gap change | All progression |
|---|---|---:|---:|---:|---:|---:|
| Batch | 6 · DHH | +0.385 | −1.72 [−2.45, −0.98] | +3.62 | −5.33 | +0.70 |
| Batch | 12 · HDH | +0.759 | −1.65 [−2.12, −1.19] | +3.81 | −5.47 | +0.82 |
| Batch | 18 · HHD | +0.804 | −1.48 [−1.92, −1.04] | +3.09 | −4.57 | +0.59 |
| Rolling | 6 · DHH | +0.348 | −1.48 [−2.23, −0.74] | +3.22 | −4.70 | +0.64 |
| Rolling | 12 · HDH | +0.706 | −1.40 [−1.87, −0.92] | +3.35 | −4.75 | +0.75 |
| Rolling | 18 · HHD | +0.573 | −0.73 [−1.06, −0.40] | +2.21 | −2.94 | +0.60 |

**Month 6 qualified by a narrow margin in the ranking.** All three met the prespecified directional criteria in both services. DHH had the largest estimated batch reduction in slow progression. Its lead over HDH was just 0.0646 per 10,000. E5i favored month 6 (−1.86 versus −1.41) and E5j favored month 12 (−1.57 versus −1.90). This selection rule does not establish a uniquely best visit.

For DHH, first requests among slow starters increased by 48.31 at month 6, then fell by 3.38 and 6.44 at later visits. The corresponding changes in first advanced events were −1.32, −0.41 and +0.02. For HDH the changes in events were 0, −1.37 and −0.28. HHD changed only the last interval (−1.48). HDH and HHD also raised overall sustained decline by 5.56 and 3.08 per 10,000 in batch. DHH's change was −1.45 [−3.01, 0.11].

**E5j sensitivity.** Relative to JHH, substituting D at months 6, 12 and 18 raised slow reach by 0.386, 0.749 and 0.799 percentage points and reduced slow progression by 1.18, 1.56 and 1.40 per 10,000 in batch. Other progression rose by 4.40, 3.89 and 3.06. The three rolling slow reductions were 1.07, 1.31 and 0.73. [All pooled replay mechanism checks](e5l_replay/mechanism.csv) passed. No alternative passed the [extended screen](e5l_replay/screen.csv) against DDD.

### How much each visit contributed

[Factorial attribution](e5l_replay/attribution.csv) reverses the direction. It **adds** an optimized rule into DDD, averaging its marginal effect over all six insertion orders. Unlike the single removals above, the three contributions add to the full difference, apart from rounding.

| Slow-group outcome, batch | Month 6 | Month 12 | Month 18 | Total |
|---|---:|---:|---:|---:|
| HHH reach per 10,000 | −35.64 | −70.63 | −76.76 | −183.03 |
| HHH progression per 10,000 | +1.62 | +1.56 | +1.53 | +4.71 |
| JHH reach per 10,000 | −36.40 | −70.15 | −76.56 | −183.11 |
| JHH progression per 10,000 | +1.13 | +1.53 | +1.51 | +4.17 |

Months 12 and 18 together accounted for about 81% of HHH's batch reach loss and 66% of the extra progression. In rolling service the three HHH progression contributions were +1.42, +1.30 and +0.78. A month-6-only change leaves much of the difference in place.

## 5. Fresh development check · month 6 only

We froze DHH before generating these 200,000 new starters, including 109,637 with slow recovery. [Differences from HHH](e5l/effects.csv) show the effect of replacing only month 6. Brackets give 95% intervals.

| DHH minus HHH | Batch | Rolling |
|---|---:|---:|
| Slow reach, percentage points | +0.286 [0.198, 0.373] | +0.227 [0.155, 0.299] |
| Other reach, percentage points | −0.364 [−0.463, −0.264] | −0.283 [−0.371, −0.195] |
| Slow progression per 10,000 | −1.15 [−2.27, −0.04] | −0.70 [−1.90, +0.50] |
| Other progression per 10,000 | +4.08 [2.98, 5.17] | +3.30 [2.28, 4.33] |
| Progression gap change per 10,000 | −5.23 [−6.96, −3.50] | −4.00 [−5.89, −2.12] |
| All progression per 10,000 | +1.21 [0.52, 1.90] | +1.11 [0.49, 1.73] |
| All sustained declines per 10,000 | −2.65 [−4.92, −0.38] | −1.35 [−3.75, 1.04] |
| Mean function | −0.000758 | −0.000402 |
| Net B24 | −0.000419 | −0.000288 |

**Mechanism test failed across services.** Slow reach increased and the progression gap narrowed in both. The [third required result](e5l/mechanism.csv), a clear slow-group progression reduction, passed in batch by a small margin and failed in rolling. The absolute batch gap changed from +12.68 to +7.44 per 10,000. About 78% of the narrowing in batch and 83% in rolling came from increases in the other group's event rate. These percentages describe the arithmetic of a signed gap. Individual effects cannot be inferred from them.

Across 20 block means, slow-group progression fell in 12 batch and 11 rolling blocks. Other-group progression increased in 20 batch and 19 rolling blocks. The slow-group within-block SD of a single paired future was 7.07 and 7.43 per 10,000 respectively, large relative to the average changes. The [visit records](e5l/flow_effects.csv) show +36.14 first requests at month 6 in batch, partly offset by −2.10 and −5.48 later. The month-6 change in intensified orders was +3.53 [−7.39, 14.45]. Access improved more clearly than the subsequent treatment response.

**Policy screen failed against DDD.** DHH still produced +2.90 [1.92, 3.88] extra slow-group progressions per 10,000 in batch and +1.76 [0.90, 2.62] in rolling, with reach lower by 1.50 and 1.26 percentage points. Overall progression improved by 1.67 and 1.80 versus DDD. Both DHH and HHH passed the original nine criteria in batch and missed the net B24 criterion in rolling. DHH's rolling net improvement was 0.000861 [0.000736, 0.000987], below the required lower bound of 0.001. Neither schedule passed the [additional slow-group protection requirement](e5l/screen.csv) in either service. Months 12 and 18 remain replay-only findings. Switching to one of them after inspecting fresh results would require another independent test.

## 6. Is this a property of the simulator?

These exploratory checks use the 40 archived populations and only their first three batch futures. Neither fed into visit selection. They evaluate **next-interval** progression under the simulator's known equations. The main 24-month results use realized trajectories.

### Change only the assumed recovery difference

The [patient model](../patient_agents/sequential.py) assigns separate propensities for disease sensitivity, susceptibility to functional decline and functional recovery. Recovery affects upward movement in function, which influences later decisions. It has no direct coefficient in the disease transition given the action and disease sensitivity. We varied the functional transitions of assessment agents while keeping fitted models, initial traits, disease probabilities and policy rules fixed. The original upward-movement parameters are 0.05 and 0.60 when improvement is possible, conditional on no decline. Both become 0.325 when equalized.

[Insert H once on the DDD history](e5l_sensitivity/summary.csv). Each entry is the change in the slow-minus-other gap due to H relative to D at that visit. Negative request changes mean relatively fewer requests in slow recovery. Positive progression changes mean a less favorable progression difference for that group.

| Assumed difference | Requests, month 6 / 12 / 18 | Expected new advanced events, month 6 / 12 / 18 |
|---|---:|---:|
| Original | −106.8 / −212.4 / −231.9 | +4.59 / +5.54 / +5.31 |
| Half | −50.9 / −110.1 / −117.2 | +2.28 / +2.93 / +2.93 |
| Equalized | +6.4 / −5.7 / +2.6 | −0.02 / +0.79 / +0.03 |

All three equalized request intervals include zero. The remaining month-12 progression difference is +0.79 [0.24, 1.35]. Equalizing one parameter leaves group composition, earlier treatment and other traits intact. The large attenuation shows dependence on the synthetic assumptions. It does not quantify a clinical effect of recovery speed.

### What observable function tells us

The [history analysis](e5l_history/summary.csv) instead uses HHH's incoming queues and compares H with local D. It applies the fitted model's final-step equation at each visit to match the simulator's next-interval horizon. Only at month 18 does that horizon coincide with the allocator's full forecast. The simulator integrates waiting risk, completion, reporting errors, clinical response and disease sensitivity conditional on each state.

| H minus local D, progression gap per 10,000 | Month 6 | Month 12 | Month 18 |
|---|---:|---:|---:|
| Predicted by one-step equation | +3.68 | +4.49 | +5.11 |
| Expected under simulator | +4.59 | +5.38 | +5.22 |
| Expected minus predicted | +0.91 | +0.89 | +0.11 |
| 95% interval for residual | [−0.07, 1.90] | [0.24, 1.55] | [−0.53, 0.74] |

The one-step model already anticipates most of the difference. At month 12, agents at or above baseline at both visits account for +0.72 of the +0.89 residual. At month 18, agents below baseline twice account for +2.26 of the +5.22 expected gap and those at or above twice account for +2.75. This argues against relying on a sustained-decline flag alone. Each contribution uses the whole recovery group's denominator. It depends on both group composition and within-category reassignment.

### A more specific observable pattern

A [post hoc breakdown](e5l_levels/summary.csv) separates current function from the change since baseline. Synthetic starters begin at level 2 or 3 on a 0–3 scale. The table shows **contributions to the expected progression gap change** under H versus local D. Equal to baseline describes the current visit and permits interim changes.

| Current function | Month 6 | Month 12 | Month 18 |
|---|---:|---:|---:|
| Below personal baseline | −0.08 | −0.10 | +2.28 |
| Equal to baseline at 2 | +4.03 | +3.51 | +0.69 |
| Equal to baseline at 3 | −1.51 | −0.74 | +0.53 |
| Above baseline | +2.16 | +2.70 | +1.72 |

At month 6, 25.60% of slow starters and 9.65% of other starters were at their starting level of 2. That category contributed −177.08 and −72.11 requests per 10,000 respective starters when H replaced local D. Its +4.03 progression gap contribution [3.48, 4.57] is driven in part by the different prevalence. It does not establish worse ranking for slow agents within that category. At month 18, below-baseline function contributed +2.28 [1.97, 2.59]. Both current level and departure from baseline merit a prospective simulation check. This post hoc pattern has no independent replication in E5l.

## 7. Recommended next move · E5m development

**Test whether visible function can protect access without sacrificing progression elsewhere.** Keep DDD as the research reference, HHH as the optimized comparator and JHH and DHH as completed comparisons. Hold confirmation and clinical use.

1. **Check feasibility first.** On archived queues, classify agents into the four observable function categories above, before the request. Retain HHH's original age, comorbidity, fitness and prior-request counts. Within each window preserve local D's marginal first and repeat counts by function category. Start with marginal constraints to limit sparse intersections. Allow a D fallback and report how often only D remains feasible. The hidden trait, current true disease and downstream events stay outside the scheduler.
2. **Measure the trade-off explicitly.** Require non-worse forecast progression versus local D by function category, alongside existing functional and net-benefit criteria. Report attainable benefit, reassignments, ties, sparse groups and fallback frequency separately for months 6, 12 and 18 in both services. D itself always meets its own counts. A useful result needs feasible improvement over D. Compare counts alone with counts plus progression protection to distinguish access from recipient selection.
3. **If feasible, freeze one rule for new development blocks.** Use 20 independent cohorts with 20 paired futures, both services and DDD and HHH controls. Keep the nine checks and slow-group bound relative to DDD. Add an explicit no-excess progression bound for the other group versus DDD and report losses versus HHH in each group and overall. Prespecify acceptable trade-offs before running. A narrower gap alone is insufficient. If benefit disappears or disparities persist, retain DDD and investigate model structure before tuning more thresholds.
4. **Validate the assumptions separately.** Prioritize linked longitudinal function measurements, report dates and missingness, queue eligibility, requests, completed results, service delays, treatment receipt and progression dates. The [workflow audit](../e5c/README.md#local-workflow-timing-audit) describes the data gap. A dataset of completed tests alone cannot estimate who was never offered reassessment.

## 8. Verification and limits

- [Replay launch and audit](e5l_replay/audit.json) used snapshot `95a2a88145750546369c808b48d7e8635a73cccc`. All 80 cohort-service tasks and 19,200 schedule trajectories completed. DDD, HHH and JHH reproduced E5k's archived results and initial lists. The independent calculation checked 2,592 paired effect intervals, 1,080 visit intervals, 576 factorial contributions and the visit selection.
- [Fresh launch and audit](e5l/audit.json) used snapshot `e09c95fb79865cb2be89afa896077d4082ae60be`. All 40 tasks and 2,400 schedule trajectories completed. The independent calculation checked 144 paired effect intervals and 360 visit intervals. The solver logged a numerical phase change near feasibility in the fresh run. The existing solver rechecks accepted assignments, and every saved quota and accounting check passed. No claim of globally optimal allocations is made.
- The E4–E5l regression run passed 116 tests. Two additional recovery sensitivity tests passed separately. Audits for [recovery sensitivity](e5l_sensitivity/audit.json), [function history](e5l_history/audit.json) and [level breakdown](e5l_levels/audit.json) are separate from the selection lock. Individual agents are simulated. Repeated futures, schedules and services do not multiply the number of independent cohorts.
- These results concern a synthetic mechanism with assumed transitions, a fixed budget and simplified treatment receipt. The interventions change competing queues and later decisions. They cannot identify an individual's benefit from reassessment, validate a treatment choice or establish a real-world disparity. No clinical deployment or confirmation experiment was performed.
