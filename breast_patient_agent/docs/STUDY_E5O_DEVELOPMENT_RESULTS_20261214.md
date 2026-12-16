# Study E5o · Better forecasts improved scheduling, with limits

14 December 2026 · Synthetic development · [Protocol](STUDY_E5O_DEVELOPMENT_PROTOCOL_20261214.md) · [Reproduction](../e5o/README.md) · [Audit and decision](e5o_replay/audit.json)

**Decision — retain E5o as a completed development result. Keep new cohorts and confirmation on hold.** Using a larger independent training sample halved month-18 forecast error on fixed assignments. Wider search and forecast correction together improved the full path over E5n's strongest protected policy. The best protected arm reached 64% of the net target in batch and 32% in rolling service. At month 6 it moved slots without a clear realized benefit.

![Forecast calibration, full-path gain and factorial contrasts](E5O_COMPARISON_20261214.png)

## 1. What changed

E5o repeated [E5n](STUDY_E5N_DEVELOPMENT_RESULTS_20261213.md) on the same 40 synthetic cohorts of 10,000 agents each. For each cohort we used three paired futures in both services, giving 240 cohort-service draws. The main comparison uses the 36 cohorts outside E5m's exploratory solver probe. The four earlier cohorts and all 40 are sensitivities. Every cohort has been used in development. Services share draws.

All four arms retain NB protection. Each deadline window preserves oldest-first counts by demographic cell and previous request status, and by observable function band and previous request status. Each band must avoid a forecast increase in progression. Changed cells retain E5n's safeguards, including the original progression and month-12 sustained-decline floors. Quotas stay at 1,667, 1,667 and 1,666. Rolling service has ten windows per visit and batch has one.

| Arm | Net B24 score | Search |
|---|---|---|
| OR | Original local model | E5n restricted. This reproduces NB. |
| OW | Original local model | Keep the better verified result from restricted and all-group searches. |
| CR | Corrected model | E5n restricted |
| CW | Corrected model | Keep the better verified result from both searches. |

**Correction** means refitting the same model on 40,000 separate usual-care histories at seed 191212000, replacing a 1,000-history local fit for the net score only. Transition estimates use the first two reconciled intervals. Continuation rates use training queues. The larger model is shared across cohorts. No assessment outcomes enter fitting. This experiment estimates the joint effect of increased training size and sharing a fit. It cannot separate those effects or quantify uncertainty from retraining the larger model. The original local models still set the non-net protections. Hidden recovery and current disease truth are evaluator-only.

**Outcomes** use net B24, the simulator's disease-weighted terminal function less service costs. Higher is better. DDD uses oldest first at every visit. HHH is the earlier E5h optimizer with fewer protection requirements. Each full policy reacts to its own subsequent queues. Intervals average the three paired differences within each cohort, then use equal-weight two-sided 95% t intervals across cohorts. All intervals are unadjusted, including the subgroup and factorial comparisons.

## 2. Why was month 18 overoptimistic?

We held the original NB assignments fixed on incoming HHH queues and changed only their evaluation. For each eligible agent the evaluator paired the final transition with and without a request using the same draws. The allocation effect adds gains for agents given a slot and subtracts gains for those displaced. Across all 40 cohorts that covered 1,836,129 eligible agent-visits, including 119,244 switches. These include repeat observations and shared agents across services.

**[Fixed-assignment forecasts](e5o_replay/fixed.csv)** are reported in net B24 × 10,000 per starter. RMSE measures error in the cohort-average gain for the same OR assignment versus D. The exact column integrates remaining randomness given simulated state and traits. It is available for diagnosis only.

| Service | Original prediction | Corrected prediction | Exact | Realized | Original → corrected RMSE | Zero-change RMSE |
|---|---:|---:|---:|---:|---:|---:|
| Batch | 7.016 | 4.432 | 3.252 | 3.171 | 4.856 → 2.413 | 3.822 |
| Rolling | 3.955 | 2.534 | 1.933 | 1.996 | 3.102 → 1.534 | 2.683 |

The corrected model beat zero change in both services. It still overstated the observed gain by 1.260 [0.554, 1.967] in batch and 0.539 [0.046, 1.031] in rolling. The [exploratory paired squared-error differences](e5o_sensitivity/paired.csv) favored correction against both realized and exact outcomes. On the earlier four pilot cohorts the corresponding predictions moved from 5.916 to 3.420 in batch and 3.409 to 2.062 in rolling. Realized pilot gains were only 0.516 and 1.125.

### Two ways of accounting for the error

The [decomposition](e5o_replay/decomposition.csv) below adds to realized minus predicted, up to rounding. First replace the model's belief with current disease truth. Then replace its transition estimates with the simulator's law conditional on actual traits. The final residual is variability under the paired draws.

| Service and score | Current state | Transition model | Random residual | Total |
|---|---:|---:|---:|---:|
| Batch original | −0.661 | −3.103 | −0.081 | −3.845 |
| Batch corrected | −0.374 | −0.805 | −0.081 | −1.260 |
| Rolling original | −0.318 | −1.705 | +0.063 | −1.960 |
| Rolling corrected | −0.155 | −0.446 | +0.063 | −0.539 |

Most of the original average discrepancy arose in the transition step. This step includes unobserved heterogeneity, smoothing and structural assumptions. The contribution depends on substitution order. Randomness still contributes to uncertainty in individual trajectories.

A separate accounting uses disease weight × normalized function. Expanding both around 1 separates disease, function and their interaction. Service costs enter separately. For the original score those four errors were −0.931, −3.222, +0.308, +0.001 in batch and −0.413, −1.612, +0.064, +0.002 in rolling. The function term shrank to −0.569 and −0.103 after correction. During-wait progression has zero benefit. For splitting components only, the fitted model uses E5c's active-standard function proxy following that event. Do not add these two decompositions together.

### Who was misranked?

[Individual results by visible history](e5o_replay/strata.csv) use request minus no request per agent. The sign for displaced agents reverses when forming the allocation effect. The original model overvalued the added agents and undervalued the displaced agents. In batch, the added agents' mean predicted benefit fell from 0.02854 to 0.02319 against 0.01722 realized. For the displaced agents it rose from 0.00394 to 0.00725 against 0.00617 realized.

Mean within-draw Spearman correlation with the exact conditional effect increased modestly across all eligible agents, from 0.346 to 0.363 in batch and 0.346 to 0.364 in rolling. Among OR switches it improved from 0.382 to 0.426 and 0.331 to 0.375. Important weaknesses persisted.

- Among switches below baseline, corrected rank correlations were 0.566 in batch and 0.559 in rolling. At baseline level 3 they were −0.093 and −0.095. Above baseline they were −0.066 and −0.063. Range restriction and ties within bands limit interpretation.
- For switches with prior reconciled disease code 1, mean predictions exceeded observations by 0.0071 and 0.0068, compared with 0.0006 and 0.0001 for code 0. Prior order 1 also showed larger errors than order 0 in each service. These overlapping strata are descriptive.
- Individual RMSE barely moved across the eligible population, from about 0.1052 to 0.1050. The large improvement concerns the average value of an allocation. It does not demonstrate accurate patient-level prediction.

## 3. What changed across complete treatment paths?

[Paired full-path estimates](e5o_replay/effects.csv) on the 36 cohorts. Gains are in original net B24 units relative to DDD. The development rule requires mean gain ≥0.001 and a positive lower bound in **each** service. HHH is shown for context and lacks the full NB protections.

| Arm | Batch gain [95% interval] | Rolling gain [95% interval] | Activity | Value |
|---|---:|---:|---|---|
| OR | 0.000404 [0.000294, 0.000514] | 0.000222 [0.000140, 0.000305] | Pass | Fail |
| OW | 0.000575 [0.000437, 0.000713] | 0.000261 [0.000136, 0.000386] | Pass | Fail |
| CR | 0.000545 [0.000464, 0.000626] | 0.000284 [0.000233, 0.000336] | Fail | Fail |
| CW | 0.000640 [0.000514, 0.000767] | 0.000321 [0.000242, 0.000399] | Fail | Fail |
| HHH | 0.001734 [0.001511, 0.001957] | 0.001190 [0.001028, 0.001352] | Reference | Reference |

### Isolating the two changes

The following differences are in net B24 × 10,000. Main effects average over the other factor. The interaction is the difference in search effects between corrected and original scores.

| Paired contrast | Batch [95% interval] | Rolling [95% interval] |
|---|---:|---:|
| Correction at restricted search, CR−OR | +1.410 [0.512, 2.308] | +0.622 [−0.188, 1.431] |
| Correction at combined search, CW−OW | +0.654 [−0.839, 2.147] | +0.597 [−0.610, 1.805] |
| Search at original scores, OW−OR | +1.709 [0.538, 2.880] | +0.386 [−0.546, 1.317] |
| Search at corrected scores, CW−CR | +0.953 [−0.266, 2.172] | +0.362 [−0.473, 1.196] |
| **Correction main effect** | **+1.032 [0.075, 1.989]** | **+0.610 [−0.204, 1.423]** |
| **Search main effect** | **+1.331 [0.422, 2.240]** | **+0.374 [−0.248, 0.995]** |
| Interaction | −0.756 [−2.308, 0.796] | −0.024 [−1.281, 1.233] |
| **Both changes, CW−OR** | **+2.363 [0.981, 3.744]** | **+0.983 [0.025, 1.942]** |

Both main effects were positive by interval in batch. In rolling neither main effect was individually resolved. The combined contrast was positive in 27/36 batch and 23/36 rolling cohorts. Its rolling lower bound was only 0.00000246 in original units. Both interaction intervals included zero, so evidence of synergy is weak.

On all 40 cohorts CW gained 0.000589 and 0.000300 over DDD. On the four exploratory cohorts alone the corresponding estimates were 0.000126 and 0.000119. The main decision is unchanged.

## 4. Where did optimization help?

For the [activity check](e5o_replay/activity.csv), each arm needs a verified gain in at least half the cohorts, at least 1% of slots reassigned and at least 10% of the archived H forecast gain over local D. Apply all three checks at each visit in both services, separately on 36 and 40 cohorts. The table shows each arm's share of H's gain on the 36. The final column shows CW's [one-visit realized difference](e5o_sensitivity/paired.csv) versus local D in net B24 × 10,000 with paired exploratory intervals.

| Service | Month | OR | OW | CR | CW | CW slots moved | CW realized gain [95% interval] |
|---|---:|---:|---:|---:|---:|---:|---:|
| Batch | 6 | 21.3% | 31.8% | 3.5% | 7.0% | 15.4% | −0.226 [−0.746, 0.294] |
| Batch | 12 | 28.5% | 45.1% | 15.1% | 28.6% | 20.2% | +1.364 [0.653, 2.075] |
| Batch | 18 | 58.8% | 60.7% | 43.5% | 46.4% | 27.5% | +4.526 [3.716, 5.336] |
| Rolling | 6 | 21.1% | 28.7% | 1.7% | 2.9% | 4.3% | −0.014 [−0.261, 0.233] |
| Rolling | 12 | 17.3% | 32.7% | 8.1% | 19.2% | 11.6% | +0.792 [0.247, 1.338] |
| Rolling | 18 | 49.0% | 57.3% | 34.3% | 42.5% | 18.2% | +2.954 [2.284, 3.624] |

**The month-6 activity failure is sensitive to the score scale.** Under the locked rule, corrected numerators are compared with the original H denominator. Rescoring the identical CW assignments with the original model gives 21.3% in batch and 13.2% in rolling. Thus assignments satisfying all protections existed and moved slots. The prespecified forecast shares missed 10% in both services. CR additionally fell short at rolling month 12. The same settings failed on all 40. Rescoring cannot change the separate realized-value failure.

Each single-visit comparison uses a common HHH prefix and D on subsequent queues. At month 18, CW improved over OR by 1.355 [0.518, 2.192] in batch and 0.958 [0.305, 1.612] in rolling, in the same scaled units. At months 6 and 12 the CW−OR intervals included zero. These effects overlap and cannot be summed. A weak return from **changing who receives a month-6 slot** does not tell us the value of **having that slot**.

**Search cost.** Across 3,080 common windows, wider search improved the verified objective in 2,261 with original scores and 2,128 with corrected scores. In the latter case, 437 wider attempts returned no integer witness and the verifier rejected 214. The restricted result remained available in every window. Across those common queues with corrected scores, the restricted step took 447 summed seconds and the additional search took 10,038 summed seconds. These are concurrent worker times. No loose emergency bounds were used. At month 18 in batch, CW retained 46.4% against a 48.3% relaxed upper bound. At month 12 in rolling the figures were 19.2% and 51.3%. A fractional upper bound cannot certify implementable gains. See [solver diagnostics](e5o_replay/solver.csv).

## 5. Did protection benefit both recovery groups?

[Subgroup effects](e5o_replay/effects.csv) are per 10,000 members of each baseline group, with paired 95% intervals. Reach counts agents receiving at least one request. Negative progression and sustained decline differences are favorable. Sustained decline means two consecutive visits below personal baseline. Membership was hidden from scheduling.

| CW vs oldest first | Reach | Advanced disease | Sustained decline |
|---|---:|---:|---:|
| Batch, slow recovery | +3.98 [−3.98, 11.93] | −1.74 [−3.35, −0.13] | −2.63 [−5.44, 0.19] |
| Batch, other | −8.16 [−18.29, 1.96] | −3.25 [−4.76, −1.74] | −7.18 [−9.55, −4.82] |
| Rolling, slow recovery | +7.56 [2.88, 12.24] | −1.47 [−2.72, −0.21] | +0.86 [−0.46, 2.18] |
| Rolling, other | −7.08 [−12.49, −1.67] | −1.66 [−2.72, −0.61] | −3.83 [−5.31, −2.34] |

Against DDD, both groups had fewer simulated progression events under CW. Overall, CW reduced progression by 2.43 per 10,000 in batch and 1.56 in rolling. OW had the largest estimated reductions among the protected arms at 3.87 and 1.93. Paired CW−OW intervals included zero in both services. CW's net advantage does not establish superior progression control.

**The comparator changes the conclusion.** Against HHH, CW reached 182 more slow-recovery agents per 10,000 in batch and 159 more in rolling. Slow-group progression fell by 5.81 [3.60, 8.03] and 2.91 [0.79, 5.03] events per 10,000. In the other group, reach fell by 229 and 193 per 10,000 and progression rose by 7.87 [5.53, 10.21] and 7.13 [5.15, 9.11]. Rolling slow-group sustained decline also rose by 5.45 [1.38, 9.51] versus HHH. Neither optimizing aggregate value alone nor measuring slow-group access alone captures this trade-off.

## 6. Recommended next move · E5p capacity and timing study

**Measure the value of a slot before moving it.** Keep DDD as the reference, HHH as the distributional comparator, OW as the progression comparator and CW as the leading protected net policy. Preserve the 5,000-slot budget, information boundary and all protections. Do not advance a candidate or ease the threshold.

1. **Separate early ranking from early capacity.** With the original quotas, compare CW throughout against D at month 6 followed by CW at months 12 and 18. Use each policy's own queues. E5o's month-6 substitution used D continuation, so the effect under later protected optimization remains unknown.
2. **Measure marginal capacity on archived cohorts.** Predeclare a small symmetric shift of 100 slots between month 6 and either 12 or 18, including reverse shifts. In rolling service shift ten per window. Test feasibility and early progression first. Recompute D and the protected comparisons under each quota vector. Retain original-quota DDD as an absolute reference. A change relative to a moving reference alone could be misleading.
3. **Separate model quality and distributional effects.** Use the same score for both sides of a new activity comparison alongside the historical definition. Preserve the absolute 0.001 realized target in both services. Track first requests, progression by visit, terminal function and persistent decline for both recovery groups. A positive aggregate result with increased harm in either group should stop promotion pending review.
4. **Check robustness before spending fresh cohorts.** Repeat the larger fit with independent training seeds and compare with a local fit of matched training size. This tests the dependence on a single shared model. If the rolling shortfall persists, report the attainable trade-off under the current service assumptions and revisit the intervention with the research team.

## 7. Verification and limits

The [protocol](STUDY_E5O_DEVELOPMENT_PROTOCOL_20261214.md) and replay code were locked at `b37d036` before assessment. One worker stopped unexpectedly after 115 completed draws. All saved draws passed checksum verification. The run resumed with 11 workers instead of 14, without changing the policy, thresholds or seeds. All 80 cohort-service blocks finished. No fresh assessment cohorts were generated.

All 136 E4–E5o regression tests passed. [Independent checks](../e5o_analysis/verify.py) reproduced 1,836 effect intervals and the decision, checked 22,880 scheduling records, compared all 1,320 matched E5n search windows and reconciled both component accounts. The [month-18 evaluator](../e5o_analysis/calibration.py) recovered the simulator's final states under actual HHH requests and verified the signed allocation differences for all four policies.

These results describe fictional agents, synthetic transition laws and repeated work on the same archive. Model uncertainty, service realism, multiple comparisons and reuse of development cohorts limit inference. The experiment does not validate real-world clinical outcomes or guide individual care.
