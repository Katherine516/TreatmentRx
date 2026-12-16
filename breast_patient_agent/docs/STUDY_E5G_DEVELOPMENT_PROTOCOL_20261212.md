# Study E5g · Joint protection and timing

12 December 2026 · Synthetic development · Recorded before replay and new outcomes

[Study E5f](STUDY_E5F_DEVELOPMENT_RESULTS_20261212.md) improved net benefit against D but missed the progression and persistence requirements. Separate whether joint forecasts can be met on one queue, when E5f changes outcomes, and whether protecting two forecasts translates into better histories.

## 1. Same-queue feasibility

Recreate T in all 20 archived E5f base cohorts. Require the original hashes and exact saved T evaluation, including queues and visit flows. At months 6 and 12 evaluate K and T on that same visible queue with identical tie uniforms, quotas and earlier requests. Do not substitute K's separate trajectory. Keep T's actions for replay.

Within each flexible cell, D fixes slots by age band, comorbidity, initial fitness and prior request. Let k be K's predicted reduction of advanced disease relative to local D, t T's predicted prevention of sustained decline, and b the original E5d progression floor. Maximize predicted net B24 subject to positive gain over D, nonnegative terminal function gain, progression reduction ≥ max(b, α × max(0,k)) and prevention ≥ β × max(0,t). Retain the original 1e−10 tolerance. Test full retention (1,1), common retention 75%, 50%, 25% and zero, plus (1,0) and (0,1). Zero keeps all original E5f constraints. Fractions apply to absolute forecast gains. Count groups with both incremental requirements active (k > b + tolerance and t > tolerance) separately. Report slots, LP status, verified integer solutions, blocked and unresolved counts, and net opportunity relative to zero retention on comparable feasible groups. Do not tune fractions using new outcomes.

Use E5f grouped counts, LP bounds, cardinality-preserving rounding, one HiGHS thread, 16 nodes and 1% relative objective gap. Recheck integer assignments against original scores. Include T and K as candidate witnesses when valid, prefer T on ties, and carry stricter witnesses to nested looser replay problems. For unresolved joint searches with at most 5,000 possible assignments enumerate all. Separate numerically unverified or limited searches from infeasibility. Record small-window checks in rolling service. A bound alone cannot authorize an assignment.

## 2. Fresh paired policies

Twenty blocks use training seed 111212000 + 1000 × block (0–19) for 1,000 synthetic S3 histories, and the next seed for 10,000 separate assessment histories. Use identical patients and draws within block, all six E5f services, fixed treatment and receipt, and 1,667 / 1,667 / 1,666 requests at months 6 / 12 / 18. In rolling service restrict decisions to ten deadline windows. Hidden traits and outcomes enter evaluation only.

| Arm | Month 6 | Month 12 | Month 18 |
|---|---|---|---|
| D | Oldest report | Oldest report | Oldest report |
| K | E5d | E5d | E5d |
| T | E5e | E5e | E5e |
| E | E5f | E5e | E5e |
| L | E5e | E5f | E5e |
| F | E5f | E5f | E5e |
| R | E5f fallback repair | E5f fallback repair | E5e |
| P | Joint | Joint | E5e |

P tests full retention on its own history. Accept the best verified positive joint solution even if it trades net gain relative to T. If unavailable, retain T (including T's D fallback), label the exception and count it separately. A mixed strategy with exceptions cannot claim universal protection. No lower fraction is substituted. R is the original fallback-only comparison.

## 3. Estimands and checks

Use unadjusted two-sided 95% paired t intervals over the 20 independent block differences. For F versus T, report simple month-6 effects E−T and F−L, month-12 effects L−T and F−E, the average of each pair, and interaction F−E−L+T, formed within each block. Primary timing outcome is sustained decline, with advanced disease and net B24 as companion outcomes. Later decisions respond to history. These are effects of policy switches including downstream consequences. Verify equal decisions and states through the shared prefix and zero month-12 difference in first sustained events when the first switch is at month 12.

Primary policy comparison is base P−D. Compare P against K, T, R and F on the same patients. Retain all E5f endpoints, first-event timing, recovery, below-baseline visits, maximum drop and ordering of progression and decline. Add repeated decline after return as an unconditional rate. Compare forecast patterns with realized changes without summing overlapping forecasts over time. Hold confirmation unless every E5f criterion passes, and require separate calibration and independent validation even after a pass.

For advancement require upper bounds ≤ 0 for advanced disease and sustained decline, lower bounds ≥ 0 for mean function, > 0 for raw B24 and > 0.001 for net B24. All ten marginal B24 means must exceed −0.01 in difference. Each of six observed subgroup levels must have advanced upper bound ≤ 0 and request and reach lower bounds ≥ −0.01. Hidden traits and intersections are for evaluation only. No subgroup or service selection, margin changes or new confirmatory claims.
