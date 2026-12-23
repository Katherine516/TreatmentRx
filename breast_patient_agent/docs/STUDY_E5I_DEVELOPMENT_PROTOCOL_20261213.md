# Study E5i · Which reassessment visit changes progression?

13 December 2026 · Synthetic development only · Recorded before the fresh run

[Study E5h](STUDY_E5H_DEVELOPMENT_RESULTS_20261213.md) found fewer sustained declines but more advanced outcomes than E5d. The month-6 predicted progression gap motivated this experiment. No earlier outcome enters the new estimates.

## Design

Each letter in a schedule specifies the rule used at months 6, 12 and 18, in order. K uses E5d at that visit. H uses the corresponding E5h rule, meaning E5f optimization at 6, protected month-12 optimization retaining E5e's predicted prevention, and E5e at 18. Test HHH, KHH, HKH, HHK, KKH, KHK, HKK and KKK, plus D (oldest reports first throughout). KKK and HHH reproduce E5d and E5h. KHH is the priority candidate. Recompute each decision on its own visible history, preserving local D slots by age, comorbidity, starting fitness and any prior request. Cache identical decisions only within the same service, cohort and policy prefix. Require exact state and action agreement before any switch. Later decisions respond to changed histories.

Use 20 independent blocks indexed 0–19. Train on 1,000 synthetic S3 histories per block at seed 131212000 + 1,000 × index, then assess 10,000 different histories at the next seed. Share starting cases and draws across arms. Keep the six E5h services, 1,667 / 1,667 / 1,666 requests, ten rolling deadline windows, clinician and treatment receipt assumptions, observation process, costs, forecasting model, search budget and physiology fixed. No hidden states, outcome labels or future actions enter allocation.

## Estimands

Primary mechanistic contrast is KHH minus HHH for advanced disease at 24 months under base service. Compare KHH with KKK and D. Also report all schedules versus D, KKK minus HHH and all twelve single-visit K minus H differences. Assess whether the priority switch lowers progression without sacrificing function, net benefit, access or sustained decline. Against HHH report upper bounds ≤ 0 for advanced disease and sustained decline, lower bounds ≥ 0 for mean function and net B24 and the same observed-group request and reach tolerances. Keep KHH prespecified regardless of which estimate looks best.

For each visit average the four simple contrasts over the other two rules. For each pair take a difference of differences averaged over the remaining rule. The three-way interaction is the difference of the two conditional two-way interactions (K minus H). Separately compare month-6 with month-12 and month-18 main effects within block. Do not attribute the whole KKK versus HHH difference to one visit using only the ordering of point estimates. Include downstream effects. Use unadjusted two-sided 95% paired t intervals over the 20 equally weighted blocks. Report per 10,000 starters for event differences. Scenarios are sensitivity analyses on the same cohorts. Interactions, subgroup and alternative-schedule estimates are exploratory.

## Patient histories and checks

Partition first advanced disease by the follow-up at which it has occurred (6, 12, 18 or 24 months). Inside each interval distinguish progression during the reassessment wait from subsequent progression after an order changed following reassessment and all other progression. Exclude wait events from the order-change category to avoid reverse timing. Compare with switching treatment intensity since the preceding visit as a separate description. These categories use all starters as denominator. They cannot identify treatment effects in selected subsets. Check that advanced disease is absorbing, interval counts sum to terminal advanced disease, first events before a switch match, and wait counts reconcile. Track orders, requests, reassigned slots, mean function, sustained decline, first qualifying pair, recovery, repeated decline, raw and net B24 and E5h subgroup definitions. Compare progression and sustained decline by baseline attributes and prior requests. Use request status strictly before each switch and only within pairs sharing that history. Compare predicted local progression differences with realized effects without summing forecasts across visits.

## Decision

Use the unchanged nine E5h criteria for each schedule versus D. Require upper bounds ≤ 0 for advanced disease and sustained decline, lower bounds ≥ 0 for mean function, > 0 for raw B24 and > 0.001 for net B24. All ten marginal raw B24 mean differences must exceed −0.01. At all six observed subgroup levels require advanced upper ≤ 0 and request and reach lower ≥ −0.01. Hidden attributes and intersections are for evaluation only. Do not change thresholds, pool earlier cohorts, select a confirmatory winner or launch confirmation. Retain D on failure. Real workflow calibration and independent validation remain separate requirements.
