# Study E5b · Prioritizing reassessment under a progression constraint

Development protocol · 12 December 2026 · synthetic S3 only

## Decision before observing results

Within each of **0.5 and 1.0 requests per starting patient**, compare P against D (oldest report, missing first at equal age). Evaluate both capacities separately. The primary outcome constraint is zero additional probability of advanced disease at month 24. Then seek greater burden-adjusted B24. Keep D as the research reference wherever P misses any screen. No post hoc substitution of another arm, pooled budget, confirmation, clinical use or efficacy inference. E4 and E5, including all missed hypotheses, remain separate completed studies.

Use 20 fresh paired blocks indexed 0–19. Fit each block from 1,000 usual-care histories (seed 61212000 + 1000 × index). Assess on 10,000 new agents at the next seed with common patient and service draws across arms. Reuse E5's [protocol and endpoint definitions](STUDY_E5_DEVELOPMENT_PROTOCOL_20261212.md), including the simple treatment rule, acceptance, full receipt, immediate advanced signal and synthetic service costs. Assert pathwise agreement of no requests and perfect universal reassessment with E4 controls. Allocate the exact budget over months 6, 12 and 18 with remainder to earlier visits. Fail if supply cannot fill the quota. Month 0 is current.

## Policies and information

Compare A (none), C (random), D, G (E5 benefit with timely future information), V (net benefit with future reassessment), R (reserve) and P (reserve with a progression floor). Use only visible histories, preassigned random ties, known scenario parameters and training logs. No same-visit latent truth or future outcomes enter scoring.

- Estimate two request-minus-no-request changes using the E5 active-state posterior and the first two reconciled transitions in training. Use E5's smoothed, factorized disease and function model. Integrate clinician behavior, unsuccessful and erroneous results, progression while waiting and expected service burden. Use positive scores for greater net B24 and **reduced** probability of advanced disease.
- Recurse through month 24. At later visits average over the S3 report ages and missingness, accounting for the shorter interval since a delayed order. Approximate subsequent requests by D's age-specific selection fractions at each visit in the training logs at the chosen capacity. This common continuation is an approximation. Actual policies rerank their own evolving histories at every visit.
- V takes the largest predicted net gains. R reserves half the slots (round up) for largest predicted progression reductions, breaking ties by net gain, then fills by net gain. Even negative estimates can be selected under fixed quotas.
- P starts from R. On the **same visible queue**, target D's total predicted progression reduction plus 25% of the predicted gap from D to the maximum. If short, replace the lowest-reduction unreserved selections with highest-reduction omissions until the target is met. Break equal reductions by net gain and finally independent uniform. Fail on infeasibility. Record swaps, differences from D and predicted margins. Half and 25% are development choices. This local constraint gives no guarantee on realized trajectories.

## Evaluation and sensitivity

Use paired cohort mean differences and two-sided 95% Student intervals with 19 degrees of freedom. For each base capacity require all of the following for P minus D.

1. Upper bound on advanced disease ≤ 0.
2. Lower bounds on both net and raw B24 > 0. B24 is (1 − disease category / 2) × function / 3. Net deducts 0.001 per attempt, 0.001 per additional visit and 0.0001 per waiting day.
3. Function lower bound ≥ −0.05 on the 0–3 scale. Show zero-loss sensitivity.
4. Each of the ten E5 binary subgroup mean B24 differences > −0.01. Show progression by subgroup too. These overlapping group checks do not certify individual protection.

Report secondary comparisons against random, G and no requests, reserve and value ablations, absolute outcomes, visit flows, workload and burden. Include E5 instant, no-hazard, slow and high-hazard scenarios at both capacities. Also split base-service queues into ten successive equal arrival windows per visit in iid patient generation order. Close each window before the next arrives, distribute visit capacity evenly with earlier windows receiving the remainder, and allow no borrowing or future-window ranking. This synthetic deadline exercise does not establish operational feasibility. No multiplicity adjustment or selection of a best scenario. Interpret all screens as exploratory.

Separately test timestamp linkage on available data and document missing oncology fields. Before confirmation obtain a linked workflow extract, recalibrate service assumptions, agree on margins and burden with investigators, repeat prospective queue testing with observed arrivals and deadlines, and plan precision around the limiting endpoint using independent data.
