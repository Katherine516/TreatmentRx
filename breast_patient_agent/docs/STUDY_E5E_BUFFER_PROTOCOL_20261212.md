# Study E5e, part 1 · Isolating the E5d progression buffer

12 December 2026 · Synthetic development only · Recorded before launch

[The E5d study](STUDY_E5D_DEVELOPMENT_RESULTS_20261212.md) changed two things together when moving from A to K. It enforced predicted outcomes inside each access cell and reserved a fraction of the best feasible predicted progression improvement. This first experiment separates those changes on the same patients. The [trajectory experiment](STUDY_E5E_DEVELOPMENT_PROTOCOL_20261212.md) is specified separately before running either part. The second part will not be tuned to results from the first.

Use 20 independent blocks indexed 0–19. Each fits the E5c forecaster on 1,000 synthetic S3 usual-care histories with seed 91212000 + 1000 × index and evaluates on 10,000 new patients at the next seed. Pair all policies on the same patients, initial states, service and clinician draws within each block. Retain E5d's simple treatment rule, full receipt, service charges and forecast assumptions. Use 0.5 requests per starting patient, exactly 1,667, 1,667 and 1,666 across months 6, 12 and 18. Include base, instant, no-hazard, slow, high-hazard and rolling services. The last uses ten sequential windows with each quota split evenly and remainders to earlier windows. No borrowing. No linked site workflow was available. The 1.0 setting remains closed.

Run the following before evaluating the trajectory candidate in each service and block.

- D ranks oldest reports first. J is the unchanged E5c policy. A preserves local first and repeat access counts with a common ranking as in E5d. K is the unchanged E5d policy.
- Z uses exactly K's 91 candidate rankings, access cells, observable histories, function and progression constraints, net objective, ties and fallback. Set only the 25% progression buffer to zero. Positive net gain and no predicted progression or function loss relative to D remain required within each cell. Use the E5d tolerance of 1e−10 on totals.
- Compare Z minus A to assess local optimization and constraints, K minus Z to estimate the effect of adding the buffer and K minus A for the combined change. Report overall advanced disease, mean function, net B24, sustained decline, access and subgroup outcomes, including any unfavorable directions. Record when K selects a different allocation from a zero-buffer choice on the same visible queue in a separate diagnostic if available. Realized arm comparisons include downstream differences in histories.

Use the paired development analysis specified in part 2. These mechanism comparisons cannot replace the primary candidate. No historical cohorts enter the new estimate. No confirmation, care recommendations or clinical deployment.
