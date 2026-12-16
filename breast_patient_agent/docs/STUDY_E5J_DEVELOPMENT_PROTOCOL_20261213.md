# Study E5j · Partial progression protection at month 6

13 December 2026 · Synthetic development · Fixed before replay

## Intervention

Use the [E5i](STUDY_E5I_DEVELOPMENT_RESULTS_20261213.md) simulator and its paired D (oldest first), KKK (E5d), HHH (E5h) and KHH (E5i) benchmarks. JHH changes only the first H decision. Recompute H on each arm's own history at months 12 and 18. Preserve the original treatment, service, receipt and population model. All decisions use visible forecasts only.

At month 6 compute K and H on the same eligible queue, with the same tie draws and local D quota per age, comorbidity and baseline fitness group per deadline window. Gains below are predicted relative to local D. For a flexible group (positive quota below eligible count) define P as predicted progression reduction and G = max(0, P(K) − P(H)). Require at least max(original K buffer, P(H) + αG). Preserve H's predicted prevention of sustained decline (floored at zero), nonnegative mean function gain and the E5g positive net gain requirement for a new allocation. Use the existing bounded whole-patient search and tolerances to maximize predicted net benefit. Use H and K as witnesses. Keep H unchanged when it already satisfies the target. Otherwise retain H if the search fails, explicitly counting the target miss. A fallback is never a feasible solution. Separate fractional or integer exclusions from inconclusive searches.

## Feasibility before new outcomes

Reconstruct the 20 archived E5i month-6 queues for base and rolling service. Verify original inputs and both K and H allocation summaries against archive. Stop replay before month-6 outcomes. Evaluate α = 0, 0.25, **0.50**, 0.75, 1 independently. Summarize all flexible groups and groups with G above 1e−10. Report assignments changed, predicted costs, target coverage, actual incremental reduction and the share of total positive gaps recovered including fallbacks. Only the midpoint is eligible for the new experiment.

To operationalize meaningful movement for a **development** run, require verified quota, eligibility and protection checks, at least one changed allocation with positive incremental protection in at least 10 of 20 cohorts and recovery of at least 10% of summed positive gaps **in each** of base and rolling service. The latter is one fifth of the nominal midpoint aim. These are design choices to avoid testing a nearly inactive rule, not clinical thresholds or guarantees of uniform feasibility. Do not substitute an alternative fraction on failure.

## Conditional development experiment

On a pass run 20 independent S3 blocks, each with 1,000 training and 10,000 distinct assessment histories. Training seed 141212000 + 1000 × index for indices 0–19, assessment seed one higher. Pair initial histories and random draws across the five arms and six E5i services. Hold requests at 1,667 / 1,667 / 1,666 per block, with ten windows in rolling. Track decisions, verified gains, fallback, first progression including waits, first sustained decline (second consecutive visit below baseline), recovery, function, raw and net B24, and subgroup access. Focus on first qualification at month 18. Compare forecast with realized progression and functional changes without pooling replay or earlier outcomes.

Primary comparison is JHH minus HHH in base service. Use two-sided unadjusted paired 95% t intervals on 20 equal block differences. Require upper bounds ≤ 0 for progression and sustained decline, lower bounds ≥ 0 for function and net B24, and all six observed-level request and reach lower bounds ≥ −0.01. Also compare JHH with KKK, KHH and D. Apply the [unchanged nine E5i criteria](STUDY_E5I_DEVELOPMENT_PROTOCOL_20261213.md#decision) to every schedule against D. Service scenarios and subgroup diagnostics are exploratory. Retain D on failure. No confirmation, clinical implementation or parameter fitting to these outcomes.
