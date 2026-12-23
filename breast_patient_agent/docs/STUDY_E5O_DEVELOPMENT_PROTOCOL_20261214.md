# Study E5o · Forecast estimation and search under joint protection

14 December 2026 · Synthetic development only · [E5n findings](STUDY_E5N_DEVELOPMENT_RESULTS_20261213.md)

## Design fixed before scoring

Use all E5n E5i/E5j archived assessment seeds, the first three E5l futures for each and the same batch and rolling services. The earlier four search-probe blocks (indices 0 and 1 in each source) are separate. The other 36 are the primary development set. No new assessment cohorts or confirmation. No real patient data.

Hold NB fixed because its function-band progression safeguards make it the central search question. Retain D counts by demographic cell and prior request, function band by prior request, nonnegative band progression reductions, all E5n changed-cell tests and quotas of 1,667 / 1,667 / 1,666. Calculate progression, function, sustained decline and the T floors with the original local models throughout. Evaluate positive net per changed cell under the assigned net model. Preserve simulated treatment, patient and service mechanisms. No hidden traits, contemporaneous disease truth or future events enter scheduling.

| Arm | Net forecast | Integer search |
|---|---|---|
| OR | Original local 1,000 | E5n restricted |
| OW | Original local 1,000 | Better verified result of restricted and wider |
| CR | Corrected | E5n restricted |
| CW | Corrected | Better verified result of restricted and wider |

Correction tests sampling noise in the transition estimates. Fit one independent 40,000-history S3 usual-care model at seed 191212000. Use only the first two reconciled intervals with E5n estimation, smoothing, belief update and continuation method. Replace only the net score at each visit. This changes training volume and pooling. Inference is conditional on the shared fit. No fitting, variable selection or threshold tuning on assessment data. The common model is fixed before the month-18 evaluation. Both searches start with the best verified available ranking including D. Use E5n restricted settings, then E5m's all-group eight-node, 1% gap search with a single thread in W. Retain the restricted incumbent on ties or failed proposals. Record numerical failures, rejected assignments, time and remaining relaxation gaps. No global optimality claim.

## Month 18

Use the common incoming HHH queues. Compare forecasts on all eligible agents and on fixed original restricted NB additions and displacements relative to local D. Pair each agent's final transition with and without a request using the identical exogenous draws. Check the signed sum against E5n's archived local gain. Use true state, trait and the simulation kernel only in the evaluator. Decompose realized minus predicted into replacing the belief by current truth, replacing fitted transitions by the exact conditional kernel and residual randomness. Split net benefit into disease, function, interaction and service cost. Report mean bias, error versus zero, ranking, and heterogeneity by visible function band, previous disease, previous treatment and service. The fixed-switch test isolates estimation from reselection. Also check the reselected assignments. Earlier decisions include continuation error, so use complete paths for value.

## Factorial comparison and decision

Run each arm on its own evolving queues plus DDD and HHH. Verify OR against E5n. Use paired contrasts CR−OR, OW−OR, CW−OW, CW−CR, both equally weighted main effects, the interaction CW−CR−OW+OR and CW−OR. Measure net B24, advanced disease, sustained functional decline, terminal function and reach. For both hidden recovery groups report reach, progression and sustained decline. Average futures within blocks before equal-weight two-sided unadjusted 95% t intervals. Services share draws. Do not pool services or treat repeated futures as independent cohorts.

Keep the E5n development requirements. On matched HHH queues at each month and service require verified gains in at least half the blocks, at least 10% of original H's total forecast gain and 1% of slots moved on all 40 and the remaining 36. Report common original-score retention as well as the arm's own score. Count month 6 once. For each service on the 36 require a full-path mean net increase over DDD of at least 0.001 with a positive lower bound. Examine harms in both recovery groups and differences from HHH before considering any fresh study. Passing is necessary but insufficient for confirmation. No automatic new experiment.
