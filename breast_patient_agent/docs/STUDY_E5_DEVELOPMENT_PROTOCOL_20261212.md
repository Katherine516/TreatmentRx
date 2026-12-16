# Study E5 · Adaptive reassessment under uncertainty

12 December 2026. Exploratory synthetic development study. No clinical use. The local E4 archive at `290a85c52f70375e7d4b2247943a80f3ea6c8d2c` retains the [completed E4 report](STUDY_E4_DEVELOPMENT_RESULTS_20261212.md), unsuccessful hypotheses, source, tests, figure and aggregate results. E5 uses the E4 observation and decision model as a control. It does not refit E4 or replace the E4 result.

## Question and decision rule

Can an adaptive request policy improve outcomes relative to randomly spending the same assessment capacity? The primary contrast is G minus C at **one reassessment per starting patient** in the base service. Also require improvement against A, which does not request new information. D, E, F, the stop option, other budgets and service conditions are exploratory. No clinical margins or resource limits were supplied. The following are development assumptions.

- For advancement, apply the E4 limits against A and C separately. The paired two-sided 95% interval must have a lower B24 bound above zero, upper advanced-disease bound at most zero, and lower function bound at least −0.05 on a 0–3 scale. No mean B24 loss of 0.01 or more is allowed in either level of age band, comorbidity, fitness, latent susceptibility or recovery. Also require a positive lower bound for benefit after the illustrative burden charges. Show the zero-function-loss sensitivity.
- Report each endpoint separately. The score B24 is function/3 times 1, 0.5 or 0 for controlled, active or advanced disease at month 24. Classify alternatives that clear this screen as candidates for further study only. No family-wise inference or automatic confirmation.
- Use 20 fresh paired cohort seeds, 1,000 usual-care logs and 10,000 separate assessment patients per cohort. Training seed 51212000 + 1000 times index 0–19. Assessment seed is training seed + 1. Hold underlying patients, disease changes, clinician uniforms, service uniforms and tie priorities in common. The analysis unit is a paired cohort difference. Use its sample standard deviation divided by √20 and a t interval with 19 degrees of freedom. Repeated arms and scenarios do not increase the sample size.

## Information and workflow

Use variable-delay S3, with the E4 schedule at 0, 6, 12, 18 and 24 months, four orders, and a 180-day interval. At each return visit, report ages 0, 7, 30, 90 and 180 days are equally likely. Independently, 10% of records fall back to the prior visit. The entry record is current. Advanced disease is immediately visible and absorbing. Only stale, non-advanced records are eligible for reassessment at months 6, 12 and 18. The prior decision's status is reconciled for the next visit. A same-visit reference is unavailable to the clinician during a request, including on failure. This is an explicit E5 timing assumption. No linked clinical assessment, release and order timestamps were available to calibrate the delays.

Each request takes a sample at the scheduled decision. A usable result replaces the report for both agent and clinician, with symmetric error between controlled and active according to service accuracy. A failed request retains the old report. While waiting, active disease has a hypothetical independent probability 1 − (1 − daily risk)^days of advancing. Such a progression preempts the pending result and permits only a standard order. Each attempted request consumes its full turnaround, even if unsuccessful. Other disease and function states are held constant during the wait. The original transition probabilities apply after the order, with any disease change timed uniformly over the remainder of the interval. This approximation retains a fixed month-24 horizon and adds an explicit wait-risk stress test. It is not a calibrated biological model.

In every arm, the simple rule recommends intensification on a reported active state and standard treatment on a controlled state. The clinician follows advice with probability 0.90 and otherwise follows the E4 usual-care rule using the same available report. All orders are received. There is no LS-11 selection, advice abstention, patient choice or image interpretation in E5. Advanced disease gives no advice. Distinguish requests, result availability, order changes, offers, clinician acceptance and treatment received.

## Service scenarios and burden

| Scenario | Days | Usable result if no wait event | Accuracy if usable | Extra visit probability | Added daily risk if active |
|---|---:|---:|---:|---:|---:|
| Base | 7 | 90% | 98% | 50% | 0.0005 |
| Instant, perfect information | 0 | 100% | 100% | 0% | 0 |
| No added waiting hazard | 7 | 90% | 98% | 50% | 0 |
| Slow and unreliable | 21 | 75% | 90% | 50% | 0.0005 |
| Higher waiting hazard | 7 | 90% | 98% | 50% | 0.002 |

Keep B24 unchanged. Calculate a separate illustrative net score by subtracting 0.001 per attempt, 0.001 per extra visit and 0.0001 per patient-day of decision delay. Extra visits are independent per attempt. Waive all charges for the instant benchmark. The charges are sensitivity parameters in B24 units. Report the break-even average total charge per request, change in B24 per attempt, share of the ideal gain retained, and the score with double charges.

## Arms

A makes no requests. B refreshes every stale eligible record under each service. B under instant service is the E4 timely-information comparator. C samples eligible records randomly. D prioritizes older reports, breaking equal ages in favor of missing reports. E prioritizes posterior active-state variance. F prioritizes the modeled chance a result would change the clinician order, accounting for completion, errors, waiting and clinician acceptance. G ranks estimated incremental B24 after service risk and expected burden. All ranking policies see only pre-request information. Service outcomes remain hidden until after allocation.

E–G use empirical disease transitions from two reconciled intervals in each training cohort, with half-count smoothing. The age-aware Bayesian update adjusts for time remaining after the prior wait. G also fits functional transitions by disease, function and order with 12 pseudo-observations pooled across disease. Its planning model factors disease and function and assumes future timely simple advice. These approximations can be wrong. No assessment outcomes, hidden patient traits or fitted test-set thresholds enter the ranking.

Compare C–G at 0.5, 1 and 2 requests per starting patient in the base case and at 1 in all other scenarios. Divide total attempts evenly across the three return visits, assigning remainders earlier. These are simultaneous batch quotas over starting patients, not per-patient limits. Do not allow quota drift, including when earlier orders change eligibility. Abort an unfillable fixed quota. Break rank ties with a shared independent random priority. The extra G-stop variant uses the one-request capacity and only positive estimated net gains. C-stop randomly replays its realized visit counts. Fixed-quota G may spend on negative predictions. Flat charges only change stopping behavior within a service.

## Integrity and deliverables

Check A and ideal B pathwise against the original E4 simulator. Check exact counts per visit, temporal ordering, flow conservation, no future information, feasibility, class and subgroup totals, disjoint seeds and all source and output hashes. Preserve failures. A complete run has 20 blocks, five service conditions and 55 arm-by-service rows per block. Report decision and outcome tables, workload and visit flows, confidence intervals, subgroup and class diagnostics, the effect of service assumptions and a recommendation. E4 remains a completed independent development result.
