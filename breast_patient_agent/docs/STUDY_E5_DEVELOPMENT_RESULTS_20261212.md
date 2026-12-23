# Study E5 · Which patients should receive a fresh assessment?

**12 December 2026 · Completed synthetic development study · No clinical use**

**Meeting recommendation.** Use **oldest reports first** as the active comparator in the next experiment. At the same workload, prioritizing estimated benefit improved the composite score and physical function, but the oldest-report rule produced less advanced disease. A follow-up should test whether the model can preserve that progression advantage while improving function.

[Recorded protocol](STUDY_E5_DEVELOPMENT_PROTOCOL_20261212.md) · [Code and reproduction](../e5/README.md) · [Aggregate data](e5/) · [Verification manifest](e5/audit.json) · [Completed E4 study](STUDY_E4_DEVELOPMENT_RESULTS_20261212.md)

## 1. What changed since E4

E4 found that better disease-state estimates did not ensure better treatment choices. The guarded LS-11 policy missed the progression and B24 criteria in all three worlds. In the variable-delay world, it raised the advanced share by 1.195 percentage points relative to simple advice. Adding persona features also reduced mean B24 in that comparison with history alone. Those results remain in the [E4 report](STUDY_E4_DEVELOPMENT_RESULTS_20261212.md), [outcome screens](e4/screen.csv) and [paired tables](e4/contrasts.csv). E4's completed code, analysis, tests and results were preserved in local Git snapshot `290a85c52f70375e7d4b2247943a80f3ea6c8d2c` on `codex/study-e4-completed-20261212`. Its original launch commit remains `cf109c6`.

E5 changes **who receives new information**. It holds simple advice fixed at every two-option visit. The agent recommends intensified treatment for a reported active state and standard treatment for a controlled state. The clinician follows advice with 90% probability and otherwise uses the same available report for usual care. Receipt is complete. New assessments can affect both the recommendation and the clinician's fallback. E5 provides no new efficacy evidence for LS-11.

Each of 20 fresh paired cohorts has 1,000 synthetic usual-care training records and 10,000 other assessment patients. We replayed 200,000 assessment patients across 55 policy and service combinations in 1,100 cohort-level runs. The statistical unit is one cohort. Paired 95% t intervals below describe development uncertainty across the 20 cohorts. They are unadjusted for exploratory comparisons.

## 2. Primary result

**The value-based rule G passed the prespecified development checks against both random allocation C and no reassessment A** at an average of one request per starting patient. Each cohort allocated exactly 3,334, 3,333 and 3,333 requests at months 6, 12 and 18 in each fixed-budget arm. Patients could receive more than one assessment. Entry data were current. The count refers to requested assessments, including attempts that did not yield a usable result.

| G minus comparator | Versus random C, mean [95% interval] | Versus no reassessment A, mean [95% interval] |
|---|---:|---:|
| B24 benefit | +0.008618 [0.008136, 0.009101] | +0.014439 [0.013786, 0.015092] |
| Advanced disease, percentage points | −0.201 [−0.249, −0.153] | −0.716 [−0.792, −0.639] |
| Function, 0–3 | +0.02096 [0.01920, 0.02272] | +0.02330 [0.02136, 0.02524] |
| Benefit after illustrative charges | +0.008617 [0.008135, 0.009100] | +0.012237 [0.011584, 0.012890] |
| Smallest mean B24 change across ten subgroups | +0.00720 | +0.01299 |

B24 multiplies month-24 function divided by three by a disease factor of 1, 0.5 or 0 for controlled, active or advanced disease. Higher B24 and function are preferable. Lower advanced share is preferable. A policy had to improve B24 and the separate burden-adjusted score, show no increase in progression at the upper interval bound, and limit functional loss to 0.05 units at the lower bound. Any broad subgroup with a mean B24 loss of at least 0.01 blocked advancement. G also passed with a zero functional loss limit.

[Paired estimates and intervals](e5/contrasts.csv) · [Criterion-by-criterion decisions](e5/screen.csv) · [Independent cohort rows](e5/cohorts.csv)

## 3. Why the choice of comparator matters

The five limited strategies C–G below all have the same base-service budget of one request per patient. A and B are separate reference policies. The ideal benchmark uses a different service with no waiting, errors, failures or charges.

| Policy | Requests | B24 ↑ | Advanced ↓ | Function ↑ | Gain after charges vs A |
|---|---:|---:|---:|---:|---:|
| A · No reassessment | 0 | 0.613815 | 9.315% | 2.274 | 0 |
| B · Refresh every stale eligible report | 2.351 | 0.627729 | 8.081% | 2.280 | +0.008741 |
| C · Random eligible reports | 1 | 0.619636 | 8.800% | 2.276 | +0.003620 |
| D · Oldest reports first, missing first within ties | 1 | 0.625545 | **8.257%** | 2.279 | +0.009530 |
| E · Highest disease-state uncertainty | 1 | 0.627015 | 8.461% | 2.291 | +0.011000 |
| F · Highest chance of a changed order | 1 | 0.627032 | 8.451% | 2.291 | +0.011017 |
| G · Highest estimated B24 gain after burden | 1 | **0.628254** | 8.599% | **2.297** | **+0.012237** |
| Ideal B · Every stale report corrected instantly and perfectly | 2.356 | 0.633471 | 7.529% | 2.286 | +0.019656 |

**The strongest challenge comes from a simple rule.** Against D, G gained 0.002709 B24 [0.002303, 0.003115] and 0.01765 function [0.01595, 0.01935]. Its advanced share was **0.343 percentage points higher** [0.301, 0.384]. That direction held in all 20 base cohorts. The result amounts to about 34 additional advanced cases per 10,000 simulated patients at the same request budget. G therefore failed the progression check against D. D was an exploratory comparator. Its result motivates a prospectively specified head-to-head study.

Against universal reassessment with the base service, G used about 57% fewer requests and gained 0.000525 B24 [0.000052, 0.000998], but had 0.518 percentage points more advanced disease. G retained 73.46% of the B24 improvement of perfect instantaneous reassessment over A. That fraction describes the composite benefit only.

[All policy totals and charges](e5/policies.csv)

## 4. Capacity changes the conclusion

![At three matched quotas, estimated value gains more B24 and function, while oldest first reduces progression more.](e5/reassessment.png)

The plot expresses all changes in a favorable direction. A point below zero in the middle panel means **more** advanced disease than random allocation.

| Requests per starting patient | D B24 / advanced | G B24 / advanced | G minus random, advanced share | G passes against A and random? |
|---:|---:|---:|---:|---|
| 0.5 | 0.620468 / 8.723% | 0.624267 / 9.243% | +0.193 pp | No |
| 1.0 | 0.625545 / 8.257% | 0.628254 / 8.599% | −0.201 pp | Yes |
| 2.0 | 0.627946 / 8.054% | 0.628532 / 8.143% | −0.123 pp | Yes |

At the lowest capacity, G increased advanced disease against random allocation [0.117, 0.269 percentage points]. Its point estimate was slightly lower than A, but the upper interval bound exceeded zero. D passed against both reference policies at all three budgets. Doubling G's capacity from one to two requests increased B24 by only 0.000278 and reduced advanced disease by 0.456 percentage points. Its burden-adjusted gain versus A fell from 0.012237 to 0.010315.

## 5. What a request actually costs

Under the base assumptions, a reassessment takes seven days. Among attempts without an intervening advanced event, the result is available 90% of the time and correct 98% of the time. An extra visit occurs with probability 0.5. During the wait, active disease faces a hypothetical daily advancement risk of 0.0005. Failed attempts retain the previous report and consume the full turnaround. The model also shifts subsequent transition timing into the remaining interval. These are stress-test assumptions with no established clinical calibration.

For G at one request per starting patient across the 20 cohorts:

- **200,000 requests** resulted in 179,831 completed reports, 19,932 failures and 237 attempts preempted by advanced disease. Of the completed reports, 3,666 contained a simulated error.
- **66.73%** of patients received at least one request. The strategy generated 100,418 additional visits and 1.4 million patient-days of decision delay. The waiting total is summed across people and requests.
- **48,532 orders changed** relative to the order from the prior report at the same visit, with the same clinician draws. This is 24.27% of requests, compared with 13.65% for random allocation. This count excludes progression during the wait and does not establish benefit from each changed order.

The separate burden score subtracts 0.001 B24 units per attempt, 0.001 per extra visit and 0.0001 per waiting day. G incurred 0.002202 units per request on average. Its mean break-even total charge was 0.014439 per request versus A. With all charges doubled, the gain was still 0.010035. These weights are illustrative, with no empirical monetary or patient-utility interpretation. At a fixed quota, a constant fee does not change G's ordering. Charges matter for the stopping variant and for comparing different workloads.

### Sensitivity to service quality

| Service at one request per patient | G gain vs A | G gain after charges vs A | G advanced | D advanced |
|---|---:|---:|---:|---:|
| Immediate, accurate, free | +0.017950 | +0.017950 | 8.298% | 7.947% |
| Base with no added waiting hazard | +0.014936 | +0.012734 | 8.503% | 8.174% |
| Base | +0.014439 | +0.012237 | 8.599% | 8.257% |
| Higher daily hazard of 0.002 | +0.012880 | +0.010678 | 8.844% | 8.500% |
| 21 days, 75% completion, 90% accuracy | +0.007320 | +0.003719 | 9.184% | 8.824% |

G passed against A and C at this budget in all five services. D had lower advanced disease than G in every service. The slow scenario changes several assumptions together, so the difference cannot be attributed to turnaround alone.

Letting G skip requests with nonpositive predicted value used 0.992 requests per patient under the base assumptions. In the slow scenario, it used 0.660 and increased net gain to 0.004415, yet the advanced share reached 9.403% and failed the progression test against A. A positive expected composite gain is insufficient as a stopping rule.

[Visit-level requests and results](e5/visits.csv)

## 6. Who benefits and who gets tested?

In the base one-request G policy, all ten broad subgroup means improved in B24 relative to A. Patients with comorbidity received 0.864 requests on average versus 1.055 for those without it. Low-fitness patients received 0.919 versus 1.078 in the higher-fitness group. Those differences require investigation of eligibility, expected value and burden before drawing conclusions about access. The agent cannot observe the latent traits used in the audit.

The estimated population share of the 256 joint classes losing at least 0.01 B24 versus A was 0.063% under G. The smallest class had 31 assessment patients. This thresholded estimate is sensitive to finite sampling and does not count individuals who were harmed.

[Subgroup counts, workload and outcomes](e5/subgroups.csv)

## 7. Recommended next move

**Run a separate E5b development comparison before confirming a model.** Use D as the main active comparator, keep G as the benefit-focused comparator, and retain random and no-reassessment controls. Specify the comparator before collecting new runs.

1. **Make the ranking sensitive to progression.** Estimate both expected B24 change and expected change in the probability of advanced disease from obtaining information. Compare a policy that reserves capacity for high progression risk with D and G at the same visit-level quotas. Estimate the consequences of repeated future reassessments. G currently approximates future visits as timely.
2. **Choose an explicit objective with the professor.** My default is zero additional progression against D, then improvement in burden-adjusted benefit, with the functional and subgroup checks retained. If no policy clears those criteria, keep D as the research reference. D's advantage here is an exploratory finding.
3. **Calibrate feasibility.** Obtain linked assessment, availability, decision and receipt times for a defined workflow. Measure failure rates, delays, error rates, repeat visits and patient burden. The [timestamp audit](../e4/README.md#timestamp-audit-for-future-data) is available. E5 assumes all patients in each visit batch can be ranked together. Test a prospective queue with actual arrival times and deadlines before drawing operational conclusions.
4. **Keep the low-capacity case.** Treat 0.5 and 1.0 as separate design settings. At the lower capacity the model's apparent composite benefit concealed worse progression versus random allocation. Estimate sample size for the limiting endpoint after calibration, then consider fresh independent confirmation.

## Reproducibility

The study ran from detached development snapshot `c89a5d10987b3fa3da358e0c3e71fe1631cad60f` with Python 3.9.7 and four workers. All 20 blocks completed with no failed records. The audit checked 268 input files, seed pairing, record digests, flow identities, subgroup and class totals, and exact per-visit workload matches. A and ideal B reproduced E4's unrefreshed and timely control paths on E5's fresh patients. All 31 E4 and E5 tests passed. The development results do not establish treatment efficacy, resource requirements or patient safety in real care. No confirmation or clinical deployment was launched.
