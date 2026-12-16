# Study E5l · Recovery-related access and progression by visit

13 December 2026 · Synthetic development · Recorded before visit substitutions

## Question

The [E5k exploratory analysis](STUDY_E5K_DEVELOPMENT_RESULTS_20261213.md) found fewer requests and more progression among agents assigned a hidden slow-recovery propensity at baseline. Test whether selecting the oldest reports first at one visit changes either result. This is an evaluation stratum only. No action, threshold, model fit or quota may use the hidden label. A change under a policy substitution can reflect both the selected report and all subsequent responses. It cannot establish an individual effect of receiving a reassessment.

## Replay

Reconstruct both E5k populations and their original 20 post-month-6 futures per block with shared exogenous draws across policies and services. Preserve all 40 blocks, 1,000 training histories and 10,000 separate assessment agents per block, batch and ten-window rolling deadlines, request quotas of 1,667 / 1,667 / 1,666, treatment, service and physiology assumptions. Verify the E5k state, initial requests, draw streams and D, HHH and JHH endpoint summaries. Recompute subsequent allocation against each arm's own history. Cache only identical policy prefixes on a common draw or the fixed first requests.

Each schedule names the month-6, 12 and 18 rules. D is oldest first within the current queue, H is the visit-specific E5h rule, and J is the frozen E5j midpoint at month 6. Primary contrasts replace one visit of HHH by D (DHH, HDH, HHD minus HHH). Repeat for JHH (DHH, JDH, JHD minus JHH). DHH is shared. Include DDD as the overall reference. Complete the two overlapping factorial designs with DDH, DHD, HDD and JDD to attribute the full schedule differences from DDD. For attribution use the average marginal effect of inserting each optimized visit over the six possible orders (Shapley decomposition). Verify that contributions sum to the full effect. These descriptive contributions can differ from removing only one visit.

## Outcomes

For slow recovery, all other starters and everyone, report the probability of any request (reach), request count, advanced disease at 24 months and sustained decline (two successive visits below baseline). Negative event differences and positive reach differences favor the substituted rule. Measure function, raw and net B24 and the original nine D checks. Estimate slow minus other differences within each block. The priority outcomes are reach and advanced disease in slow recovery and the corresponding between-group differences. Keep all policy failures.

By decision month record eligibility, local oldest-first selection on the arm's own queue, first and repeat requests, completed and failed service, correctness, report revisions, treatment order changes, intensified treatment, waiting progression and total new advanced events through the next visit. Measure report age, missingness, prior low or falling function and prior requests at selection. Use starting group size as denominator. Separate changes in eligibility, selection conditional on eligibility and completion conditional on request. Report the local scheduling component separately from differences already present in the incoming queue. Conditional and path-specific measures are descriptive.

Use equal-weight paired t intervals on block means after averaging the 20 futures. Report unadjusted 95% intervals, within-block variability and paired slow-minus-other differences. Report the two sources separately and combined. The two service models are sensitivities on the same draws. No multiplicity-adjusted inference, external validation or clinical eligibility claim.

## Independent development check

After replay, freeze a single HHH substitution to retest on 20 new independent training and assessment blocks, each with 20 new paired futures in both services. Among substitutions improving slow-group reach and reducing both slow-group progression and the progression gap in both services by point estimate, take the largest batch reduction in slow-group progression (earlier visit breaks a tie). If none qualify, retest the largest batch reduction as an explicitly diagnostic check. Use DDD and HHH as controls. Seeds are 161212000 + 1,000 × block for training, one higher for assessment, and the E5k redraw algorithm with those independent seeds. Do not pool new outcomes with replay.

For the selected visit require a positive lower bound on slow-group reach and negative upper bounds on slow-group progression and its slow-minus-other gap relative to HHH in both services for mechanism support. Also report the cost to other agents and the overall nine checks against DDD. Require no excess slow-group progression versus DDD (upper bound ≤ 0) in addition to the existing nine checks for further consideration. A mechanism result alone never promotes a policy. Keep D as research reference and hold confirmation. No replacement policy tuning on these outcomes.
