# Study E4 · Better disease estimates did not ensure better treatment decisions

**12 December 2026 · Synthetic development study · No clinical use**

**Recommendation for the meeting.** Keep simple advice on the latest available report as the reference. Test whether getting a current assessment when the report is old or missing is more useful than changing treatment on an estimate. Defer independent confirmation of the current guarded LS-11 policy. It failed the progression criterion.

[Protocol recorded before launch](STUDY_E4_DEVELOPMENT_PROTOCOL_20261212.md) · [Implementation and reproduction](../e4/README.md) · [Aggregate data](e4/) · [Audit](e4/audit.json) · [Previous development study](FOLLOWUP_RESULTS_20261212.md)

## What changed

The previous screen showed that a higher composite outcome could coexist with more advanced disease. E4 asks whether a model trained on finite records can estimate disease reliably and use that estimate to improve the four decisions while protecting function and disease outcomes.

- **Patient agent.** The simulator records assessment, release and decision times separately. A disease change can occur on any day of each 180-day interval. The agent sees the latest available report, current function, earlier reconciled results and receipt to date. Current hidden disease and latent traits stay with the evaluator. Advanced disease is always signaled immediately.
- **TreatmentRx research adapter.** A Bayesian update combines report age, the earlier reconciled state, exposure and a transition table learned from completed training intervals. It supplies the probability of active disease to the simple rule or LS-11. Outer patient folds exclude held-out patients from the transition table as well as the treatment models. The training features also exclude each patient's own transitions. A separate comparator integrates the known probability model without reading individual hidden traits.
- **Outcome checks.** A pair of learned outcome predictions estimates advanced disease probability and physical function at month 24 for each order assuming subsequent simple advice. The guard falls back to simple advice if the proposed change increases predicted progression or reduces predicted function by more than 0.05 units. Every eligible visit still receives an offer. The final evaluation follows all four actual decisions, which can differ from the continuation assumed by the guard.

B24 is month-24 physical function divided by three, multiplied by 1 for controlled disease, 0.5 for active disease and 0 for advanced disease. Higher B24 and function are preferable in the simulator. Lower advanced disease is preferable. None of these outcomes is a clinical risk estimate.

## 1. Did the guarded policy pass?

**No.** The primary comparison was H minus A in the variable-delay scenario, S3. Each interval below uses 20 paired cohort differences. These are exploratory, unadjusted 95% t intervals. The margins are simulation choices that still need review.

| Criterion | Mean change | 95% interval | Development decision |
|---|---:|---:|---|
| Advanced disease, percentage points | **+1.195** | +0.834 to +1.556 | Fail. Upper bound had to be at most zero |
| Function, 0–3 | +0.02312 | +0.01498 to +0.03126 | Pass, including the stricter zero-loss check |
| B24 | −0.001399 | −0.002971 to +0.000173 | Fail. Lower bound had to exceed zero |
| Worst of ten subgroup mean B24 changes | −0.003437 | Descriptive | Pass. No subgroup mean lost 0.01 or more |

H increased advanced disease in 19 of 20 cohorts. It exceeded A on B24 in nine. A local check cannot guarantee that the resulting sequence of actions will meet the population limits. The check uses estimated effects under a simple future policy and can make mistakes repeatedly. E4 does not separate prediction errors from incorrect continuation assumptions.

![Differences from simple advice for B24, progression and physical function, with paired intervals](e4/e4_outcomes.png)

## 2. What each comparison tells us

In S3 the assessment age at return visits was sampled equally from 0, 7, 30, 90 and 180 days. Ten percent of reports were independently missing, with fallback to the prior reconciled result. The hidden transition model was unchanged from S1. The earlier follow-up study's S3 used a fixed one-visit delay. Its absolute scores are not directly comparable to this mixture.

| S3 policy | B24 | Advanced | Function | Mean intensified orders |
|---|---:|---:|---:|---:|
| A · Simple on last report | 0.612737 | 9.36% | 2.272 | 1.178 |
| B · LS-11 on last report with persona | 0.603697 | 12.42% | 2.320 | 1.023 |
| C · Learned state estimate + simple | 0.616803 | 10.46% | 2.317 | 1.015 |
| D · Learned estimate + LS-11, history only | 0.610830 | 11.86% | 2.334 | 0.977 |
| E · Learned estimate + LS-11 with persona | 0.608322 | 12.16% | 2.332 | 0.978 |
| F · Known probability model + LS-11 with persona | 0.607938 | 12.31% | 2.334 | 0.969 |
| G · Timely observations + simple | **0.632954** | **7.55%** | 2.287 | 1.144 |
| H · E with outcome checks | 0.611338 | 10.55% | 2.295 | 1.087 |

- **Get a current report, G versus A.** Mean B24 rose by 0.020217, advanced disease fell by 1.812 percentage points and function rose by 0.01442 units. All three moved favorably in every cohort. G restores timely information for both clinician and agent. It assumes no cost or delay to obtain that information, so it is an information benchmark.
- **Use a better estimate, C versus A.** B24 increased by 0.004065 and advanced disease increased by 1.096 percentage points. Both increases occurred in every cohort. A classification threshold of 0.5 does not account for the different consequences of each decision error.
- **Use the filter in LS-11, E versus B.** B24 improved by 0.004625. E still fell short of simple advice on the delayed record. Using the known transition model in F instead of E changed B24 by −0.000384, with an interval of −0.002429 to +0.001660. There is limited evidence that better state estimation alone would close the remaining gap.
- **Add persona features, E versus D.** B24 decreased by 0.002508 on average. This applies to these features and this training size. It does not show that patient heterogeneity is unimportant or that those attributes lack value in other settings.
- **Apply the outcome checks, H versus E.** The guard reversed 0.311 proposed changes per starting patient. H improved B24 by 0.003017 and lowered advanced disease by 1.603 percentage points versus E. The residual gap against A still prevents advancement.

[Policy outcomes and class loss](e4/policies.csv) · [Paired contrasts](e4/contrasts.csv) · [Screen decisions](e4/screen.csv) · [Subgroup differences](e4/groups.csv) · [Cohort rows](e4/cohorts.csv) · [Model weights](e4/weights.csv)

## 3. Was state estimation itself successful?

The evaluator used the same eligible return visits under A for all predictors. The Brier score is mean squared error of the active-disease probability. Lower values are better. Calibration error uses ten probability bins. The latest report is taken literally as probability 0 or 1.

| Predictor | Brier score | Accuracy | Calibration error | Brier on stale reports |
|---|---:|---:|---:|---:|
| Last report | 0.11757 | 88.24% | 0.11757 | 0.14351 |
| Logistic regression | 0.07835 | 89.50% | 0.01659 | 0.09563 |
| Learned Bayesian filter | **0.07730** | 89.52% | 0.00778 | 0.09435 |
| Known-model filter | 0.07698 | 89.52% | 0.00420 | 0.09396 |

The learned filter reduced mean squared probability error by about 34%. It assumes the correct within-interval observation mechanism and access to earlier reconciliations. Those assumptions make this a favorable test of filtering.

### Where the 0.5 action threshold matters

Fixed-age scenarios remove missing reports and reuse the mixed-delay training fits. A and C produced the same mean outcomes through 90 days, even while prediction scores differed. With a 180-day report, the filtered rule increased function by 0.1211 but also raised the advanced share by 2.894 percentage points.

| Assessment age | A B24 | C B24 | A advanced | C advanced |
|---|---:|---:|---:|---:|
| 0 days | 0.632954 | 0.632954 | 7.55% | 7.55% |
| 7 days | 0.630707 | 0.630707 | 7.73% | 7.73% |
| 30 days | 0.623920 | 0.623920 | 8.33% | 8.33% |
| 90 days | 0.608113 | 0.608113 | 9.75% | 9.75% |
| 180 days | 0.586413 | 0.597369 | 11.78% | 14.68% |

These simulated ages do not define a real-world waiting-time cutoff. The assumption of one uniformly timed change and a six-month decision interval directly shapes this pattern.

[Filter performance](e4/filters.csv) · [Fixed-age comparisons](e4/delays.csv)

## 4. Controls and patient choice

H missed the progression and benefit requirements in all three scenarios. The higher-intolerance world S5 shifts the effect of intensified exposure on function for highly susceptible patients. Like S1, it supplies timely reports. In the two timely controls, A, C and G produced identical paths. B, E and F had the same feature matrices and reused the same fitted policies.

| Scenario | A B24 | H B24 | H minus A advanced share | H minus A function |
|---|---:|---:|---:|---:|
| S1 · Timely reports | 0.632954 | 0.630143 | +0.718 pp | +0.00844 |
| S3 · Variable delay | 0.612737 | 0.611338 | +1.195 pp | +0.02312 |
| S5 · Higher intolerance | 0.620745 | 0.618455 | +1.099 pp | +0.02009 |

The 10 broad subgroup means under H passed the B24 loss check, yet finer joint classes showed more variation. In S3, an estimated 13.20% of the population was in classes with a mean B24 loss of at least 0.01 versus A. The 256 classes combine visible attributes and hidden traits. The smallest had only 31 assessment patients across all 20 cohorts. This estimate is sensitive to sampling noise and cannot be interpreted as the fraction of individuals harmed.

When patients could decline intensification, the excess advanced share under H relative to A remained positive. It was +1.046 percentage points for binary choice, +0.908 for choice influenced by a recent function fall after intensification, and +0.914 with an additional stable preference. Corresponding B24 changes were −0.001113, −0.001836 and −0.001970. These policies were evaluated without learning from patient choice. A refusal carries no penalty in the score, and preference alignment was not measured.

[Orders, receipt and paired differences](e4/choice.csv)

## 5. What to do next

**Proposed E5 question.** When timely information has a cost, can targeted reassessment retain most of its value at a feasible workload?

1. **Measure the workflow first.** Obtain pseudonymous assessment, first release and decision timestamps for one specific treatment decision and measurement type. Audit whether the prior status is actually reconciled, whether severe findings arrive sooner, and whether missingness is related to treatment or burden. The [local timestamp audit](../e4/README.md#timestamp-audit-for-future-data) distinguishes old information, pending newer results and a complete absence of available reports. No suitable linked extract was available here.
2. **Hold the simple action fixed.** Compare no refresh, universally current information, and limited reassessment triggered by report age, missingness or estimated decision uncertainty. Include a random comparator matched on expected reassessments at each visit. Count reassessments separately from advice. Start with the same paired patients across arms.
3. **Represent the costs.** Model result turnaround, incomplete refreshes, a possible delay in the decision, extra visits and patient burden. Use measured distributions where available. The free, instantaneous G comparator cannot establish that an actual reassessment program would work.
4. **Keep the outcome limits.** Agree on progression and function margins with the professor and clinical collaborator. Evaluate final outcomes and subgroup losses before choosing a policy. Fit and tune on development data only, then size an independent study after identifying a feasible policy.
5. **If treatment selection remains the primary research focus**, first audit the direction of changed orders and the calibration of predicted progression under each action. Compare the current simple continuation with estimates under the learned continuation. Keep the filter and information schedule fixed during that test.

## Reproducibility

The development engine ran from detached commit `cf109c6fe2425b230a7380fbefe57a37a26da862` on 12 December 2026, from 07:42 to 08:03 UTC, with Python 3.9.7 and ten workers. All 60 world-by-seed blocks finished with no failure records. The audit matched all source and record hashes, seed identities, class totals, timely control values and treatment flows. Fifteen dedicated tests passed. The engine and reporting scripts are separate from the clinical service and the earlier E1 experiment.

Each world had 20 independent training seeds, 1,000 training records per seed and a separate 10,000-patient assessment sample per seed. Shared random draws paired arms and worlds. The assessment denominator per world was 200,000 synthetic patients across 20 fits. The statistical unit for the paired intervals is the cohort, not the individual simulated patient. Clinician acceptance was 90%, and patient receipt was complete in the primary comparison. The 95% intervals are descriptive for development and carry no adjustment for exploratory comparisons. No confirmation study was launched.
