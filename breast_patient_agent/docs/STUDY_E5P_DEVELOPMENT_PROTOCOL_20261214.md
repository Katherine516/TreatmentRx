# Study E5p · Timing and capacity under joint protection

14 December 2026 · Archived synthetic development · [E5o](STUDY_E5O_DEVELOPMENT_RESULTS_20261214.md)

## Questions fixed before evaluation

1. Does using oldest first at month 6 and CW thereafter improve the original CW schedule when later prioritization reacts to its own history?
2. Does a fixed transfer of 100 reassessments between visits improve outcomes under either policy? Does it affect early progression or transfer harm between baseline recovery groups?
3. Does the forecast value of the selected switches persist under independently fitted scores?

Retain all 40 E5o cohorts, 10,000 assessment agents each and the same first three post-month-6-decision E5l futures in both batch and ten-window rolling service. Use equal weight per cohort after averaging paired futures. Primary development comparisons use the 36 cohorts outside the four E5m solver probes. Show the four separately and all 40 as sensitivity sets. Report two-sided unadjusted paired 95% t intervals. Do not pool services. All assessment cohorts have been used previously.

## Interventions

| Code | Month 6 | Month 12 | Month 18 |
|---|---:|---:|---:|
| equal | 1667 | 1667 | 1666 |
| 6to12 | 1567 | 1767 | 1666 |
| 6to18 | 1567 | 1667 | 1766 |
| 12to6 | 1767 | 1567 | 1666 |
| 18to6 | 1767 | 1667 | 1566 |

Keep 5,000 slots. Each rolling window receives the same change of ten slots. Keep patient transitions, clinician, service, cost, training fits and forecast continuation fixed to isolate scheduling changes. At each vector evaluate DDD (oldest report first), HHH (E5h comparison), CW (E5o corrected score and combined search at all visits) and DCW (D at month 6 then CW at 12 and 18). Keep E5o's fixed-quota OW outcomes as an additional progression comparator. No changes to the E5o solver or observed function protections. D itself is the zero-switch feasible assignment. Recompute constraints against the local D at the assigned quota. Each arm sees only its own history. True current disease, recovery labels and future draws stay out of allocation. Check archived control outcomes and first-visit reproducibility. Reuse only identical visible month-6 inputs with the same quota. Run the equal comparison before applying the shifts within each cohort and service.

## Estimands and screens

Primary month-6 priority contrast is equal DCW minus equal CW. Estimate each shifted schedule minus its own equal policy, plus the change in DCW minus CW across schedules. Separate direct capacity effects under DDD from added benefit of prioritization with matched-quota DDD. Also report gains against equal DDD, equal HHH and equal OW. Assess cumulative advanced disease through months 12, 18 and 24, first reach, repeat use, terminal function and at least two consecutive visits below starting function. Report rates per group and changes to the signed slow minus other gap. Inspect both sides of gaps. Count onset by month 6 as a negative control. Distinguish a null mean from evidence excluding harm.

Require exact eligibility, window budgets, preserved first/repeat and observable function margins, original changed-cell and forecast progression guards. Use E5o's activity thresholds for optimized visits only, on all 40 and separately on 36. Require gains in half the cohorts, 1% of slots moved, and 10% of H forecast gain. For this comparison, evaluate H and CW on the same incoming policy queue under the same corrected net score relative to D. Require a positive aggregate H denominator. Report the historical local-score denominator too. Month 6 is counted once. On purpose DCW has no prioritization requirement at month 6.

Value requires ≥0.001 net B24 gain over equal DDD with positive lower bound on the 36 in both services. Inspect uncertainty versus matched DDD. Flag increased group progression and sustained decline. Before advancing any transfer require no excess progression by month 12 or 24 for either group versus the unshifted policy by upper interval bounds, plus review of subgroup trade-offs against DDD and HHH. Keep protections and targets fixed. No new assessment cohorts or confirmation.

For forecast sensitivity, rescore fixed CW switches and matched H with two independent 40,000-history S3 fits (201212000 and 211212000) and a separate size-matched local fit per cohort (221212000 plus 1,000 times the E5i/E5j cohort index from 0 through 39). No new scores are used to choose assignments. This sensitivity measures stability of forecast gains. Re-optimization under repeated fits would be required before promotion.
