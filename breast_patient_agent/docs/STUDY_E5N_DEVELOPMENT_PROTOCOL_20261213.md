# E5n · Can better search recover benefit under function protections?

13 December 2026 · Synthetic development · Recorded before replay

## Same-queue comparison

Use the [E5m archive](STUDY_E5M_DEVELOPMENT_RESULTS_20261213.md), 40 E5i/E5j blocks, first three E5l paired futures, batch and rolling service. Month 6 has one unique queue per block and service, later visits have three. Verify archived HHH histories and H, A, B replay records. Keep the first two blocks of each source (four exploratory cohorts) separate from the other 36. None are new data.

D takes the oldest eligible reports first locally in each window. Retain quotas of 1,667 / 1,667 / 1,666, the existing forecast models, demographic × prior-request D counts and all E5m changed-cell protections. Compare three grouped integer searches on each identical HHH queue with the legacy H, A and B assignments as verified incumbents. NH retains H constraints. NA adds D counts by current function band × prior requests. NB also requires nonnegative predicted progression reduction in each band per window. The four bands are below personal baseline, at baseline 2, at baseline 3 and above baseline. Use only information visible before the request. True disease, hidden recovery and future realizations stay out of scheduling.

Maximize forecast net B24. Group identical cell, band, D status and four forecast values. Keep one binary activation flag per flexible cell and the E5m tolerance of 1e−10 for verifying whole assignments. Use LP bounds, a single HiGHS thread per worker, a 1% integer gap and 16 nodes (32 at month 12), up from eight. Retry unresolved searches with no verified improvement and a positive bound at twice the node budget. Retain a valid incumbent even if the solver stops early. Carry a better stricter solution into looser constraints. Distinguish verified improvements, unresolved bounds, rejected solutions, time, moved slots and unchanged windows. No claims of global optimality from a limited search.

## Development gate

Preserve the E5m minimum at each visit in each service. Require verified counts and constraints, some positive forecast gain in at least half the blocks, at least 10% of the incumbent H's total forecast net gain over D, and at least 1% of D slots reassigned. Require this on all 40 blocks and separately on the 36 outside the original solver probe.

For forecast reliability compare one optimized visit versus local D on HHH incoming histories with D continuation on each resulting path. Pair the same exogenous events. Compare forecast net gains and progression reductions with realized differences at 24 months by visit. Do not sum overlapping forecasts. Separately simulate the candidates at all visits on their own histories against DDD on the three archived futures. Use the actual policy result for the value gate. Define a credible path to the existing net target as an average net B24 gain over DDD of at least 0.001 with a positive lower paired 95% bound **in each service on the 36 blocks**. This is a development filter. It is deliberately less demanding than requiring the lower bound itself to exceed 0.001 for final qualification. Prefer NB when it meets both gates. Otherwise allow NA if it independently passes both. NH is a diagnostic control. Do not retune or relax protections on failure.

## Conditional new cohorts

Only after passing both gates, lock one candidate, solver and budgets. Use seeds 181212000 + 1,000 × block, 1,000 training histories and 10,000 distinct assessment starters (next seed) per block. Run 20 blocks with 20 paired futures each in both services using the unchanged E5k redraw process. Include DDD, HHH, the E5m-A access-only comparator and the selected E5n rule. Recompute decisions on each arm's own history. Report the E5m nine criteria plus no excess advanced disease for either baseline recovery group versus DDD (upper bounds ≤ 0). Versus HHH require improved slow-group reach, no increase in overall progression and no loss of net B24 by interval bounds. Require both services. Report function and sustained decline, group-specific reach and progression, and both sides of the signed gap.

For all outcomes average paired futures within each independent block, then use equal-weight two-sided unadjusted 95% t intervals across blocks. Services share draws. Never pool new outcomes with the archive. Keep confirmation on hold. This is a simulator study only.

### Implementation note before the full replay

Timing-only smoke checks on the previously explored E5i block 0 showed a full unrestricted batch probe took about 97 seconds for one draw. For a deterministic computation budget, use the unrestricted continuous relaxation as the bound. Limit the integer search to grouped switches used by that relaxation, first up to their rounded-up counts (ignore numerical use ≤ 1e−8), then up to full group size on retry, with the same safeguards, incumbents and node limits above. No wall-clock cutoff. This can miss an improvement requiring another switch. A reduced-model optimum never certifies the full problem. Preserve the full four-cohort E5m solver results separately as a sensitivity benchmark. The two searches can produce different assignments. Neither the gate nor the evaluation sample changes.

### Numerical correction before restart

A separate test seed outside the study exposed a spurious infeasible LP status. Zero switches always satisfy the relaxation. Discard the partial run and restart all blocks. If an LP fails or contradicts its incumbent, retry without presolve and with 1e−9 primal and dual tolerances. If both attempts fail, keep the verified incumbent, sum only positive contributions as an explicitly loose upper bound and label the search unresolved. No gate or policy constraint changed.
