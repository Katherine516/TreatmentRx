# Study E5f · Can a broader search satisfy the early reassessment constraints?

12 December 2026 · Synthetic development only · Recorded before queue replay and new cohorts

The [E5e findings](STUDY_E5E_DEVELOPMENT_RESULTS_20261212.md) motivate two distinct questions. Could E5e have found better feasible assignments on the original queues? Do such assignments improve outcomes when the policy is run on fresh patients? A predicted gain is insufficient evidence for the second question. No clinical workflow calibration or confirmation is part of this run.

## 1. Replay before fresh evaluation

Reconstruct all 20 archived E5e base-service histories for T from seeds 91212000 + 1000 × index (0–19) with training size 1,000 and assessment size 10,000 at the next seed. Match the saved T queue records and visit flows, including the first/repeat split. On these identical visible queues evaluate the alternatives below at months 6 and 12. Keep T's actual assignments for subsequent replay. Do not use the fresh cohorts for this diagnostic. Verify archive hashes first.

Report separately by month for all flexible cells, T fallbacks and positive-target T fallbacks. A flexible cell has more eligible people than its positive quota. Count cells and slots, continuous feasibility of positive net improvement, validated whole-patient alternatives, missed feasible assignments, and unresolved searches. Slot counts are opportunities in affected cells. They are not counts of patients whose assignments would change. For continuous failures rerun one relaxation at a time, removing the positive progression buffer while keeping zero additional progression, dropping the function guard, or dropping the sustained-decline guard. These are diagnostic bounds only. Do not change the experimental rules in response.

## 2. Search and numerical rules

Use the unchanged [E5e forecasts and definitions](STUDY_E5E_DEVELOPMENT_PROTOCOL_20261212.md) and its original 273 rankings. Each cell is defined by observed age band, comorbidity, baseline fitness and any earlier request. Fix each window's D slot counts by cell. The score for each eligible patient comprises predicted net B24 gain, advanced disease reduction, terminal function gain and sustained-decline prevention. The progression target is the original 25% of the best feasible predicted improvement on E5d's 91-ranking grid. It remains fixed even when T falls back to D.

Within each flexible cell group identical four-score vectors exactly. A variable is the change in number selected from that group relative to D. Its lower bound removes all D selections and its upper bound fills all available places. Changes sum to zero. Maximize summed predicted net gain relative to D, subject to the progression target and nonnegative function gain and prevention. Require positive net gain for a changed choice. Use E5e's 1e−10 tolerance for guard comparisons and improvement ties. Retain T on ties. Break ties within identical vectors by preassigned uniform. Recheck every proposed assignment with the original patient scores.

Use the continuous linear program (LP) as a bound only. No patient receives fractional care. An integral LP solution is a valid integer solution. Otherwise check all cardinality-preserving floor/ceiling combinations for up to eight fractional variables and run the integer program with SciPy HiGHS, one solver thread, a 16-node search budget and 1% relative objective gap. Use the best independently verified integer choice including T as incumbent. Record the solver outcome, bounded-search incumbents and LP gap. Do not claim exact optimality from a tolerance or a search limit. Keep no-positive LP results, integer impossibility, numerical uncertainty and unresolved limits separate. Retain T on unresolved searches without a verified improvement, including its fallback to D. No guard is relaxed in allocation.

## 3. Fresh development experiment

Use 20 new independent blocks indexed 0–19. Train only on 1,000 synthetic S3 usual-care histories at seed 101212000 + 1000 × index and assess 10,000 other histories at the next seed. Share initial patients and random draws across policies. Hold the treatment rule, clinician response, full receipt and observation assumptions fixed. Budget 0.5 requests per starting patient, split 1,667 / 1,667 / 1,666 at months 6, 12 and 18. Use base, instant, no-hazard, slow, high-hazard and rolling scenarios with E5e parameters and ten separate deadline windows in rolling. No future-window access, hidden traits or counterfactual care histories enter ranking.

- D, J, K and T replay oldest-first, E5c, E5d and E5e on the new patients.
- R searches only cells where T's grid would fall back on R's visible history.
- F searches every flexible cell at months 6 and 12 and adopts a strictly better verified whole-patient solution when available. Both F and R use unchanged T at month 18 on their own histories.

The primary comparison is base F minus D. Prespecify F minus K and F minus T for the head-to-head evaluation, F minus J for context, R minus T and F minus R to separate fallback repair from broader optimization. Also report every policy against D and T against K. Never pool archived histories into fresh effects.

## 4. Decision criteria

Carry forward all E5e criteria. Use two-sided 95% paired t intervals on 20 equally weighted block differences. Require upper bounds ≤ 0 for advanced disease and sustained decline (two consecutive post-baseline visits below starting function), lower bounds ≥ 0 for mean function, > 0 for raw B24 and > 0.001 for net B24. Keep all ten marginal mean B24 differences > −0.01. For all six observed subgroup levels require advanced upper ≤ 0 and both request and reach lower bounds ≥ −0.01. Report hidden traits and eight intersections only for evaluation. Keep all endpoint definitions, burden charges and visit times unchanged. Report first-event timing, change from baseline, queue coverage and sensitivity in all six services.

As secondary descriptions report number of follow-ups below baseline, maximum depth below baseline, return to baseline after an observed decline, and timing of first progression relative to first decline. Retain denominators and avoid causal comparisons of selected post-treatment subsets. Scores are synthetic. These summaries do not change the decision rule. No multiplicity adjustment, winner selection or threshold retuning. Keep D as research reference on failure. A pass would still require calibration and independent validation.
