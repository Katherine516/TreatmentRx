# E5m · Observable function and reassessment access

13 December 2026 · Recorded before replay · Synthetic development

## Decision rule

Following [E5l](STUDY_E5L_DEVELOPMENT_RESULTS_20261213.md), test whether a scheduler can preserve access across four visible groups at each visit without reverting to oldest first (D). Use mutually exclusive bands for below personal baseline, at baseline 2, at baseline 3 and above personal baseline. Use the current and starting function only. Hidden recovery, true disease and future observations cannot enter selection.

Retain the existing age band × comorbidity × fitness × prior-request slot counts of D in each service window. A additionally preserves the D counts by function band × prior-request status as separate margins. B adds nonnegative total predicted reduction of advanced disease versus local D within each function band per window. Preserve quotas of 1,667, 1,667 and 1,666. Compare each decision to D on its own incoming queue. These constraints do not imply identical future eligibility or equal realized outcomes.

Every changed demographic cell must improve predicted net B24, meet the original E5d progression buffer, avoid predicted terminal function loss and avoid worsening sustained decline. At month 12 preserve at least T's nonnegative forecast prevention in changed cells as in E5h. D fallback is exempt from positive gains and buffers. Use the existing 1e−10 tolerance. Use deterministic bounded search over weighted rankings within bands, allowing paired one-slot transfers across demographic cells with the same prior status. Recheck whole assignments. Report inactive windows, sparse groups, ties and unchanged cells separately. Failure to find an improvement does not prove an optimum.

## Feasibility before outcomes

Replay the first three E5l batch and rolling futures of each of the 40 E5i and E5j blocks on archived HHH histories. Verify HHH actions and visit accounting against the archived records. Only month 6 has a fixed incoming list, counted once per cohort and service. Evaluate H, A and B on identical queues without feeding candidate choices forward. Report both forecasts and actual changes in assignments. No outcome data or hidden labels enter the gate.

Require all integrity checks, positive forecast net gain in at least half of blocks and at least 10% of H's summed predicted net gain in **each** month and service, plus reassignment of at least 1% of D slots in each. These development thresholds exclude nearly inactive rules while allowing a substantial cost for protection. They are design choices. Select B if qualified, otherwise A only if independently qualified. Stop if neither qualifies. Lock the evidence and choice before generating fresh cohorts.

## Conditional development experiment

Use 20 independent training seeds 171212000 + 1,000 × block, 1,000 training histories and 10,000 separate assessment starters per block (next seed). Use E5k's 20 paired futures, both service models, DDD, HHH and the frozen candidate applied at all three visits. Recompute later actions on each schedule's own history. Keep the E5 patient, treatment and service models unchanged. Audit first and repeat access, completion, order changes, intensification, waiting progression, onset and terminal outcomes by baseline recovery group. Recheck constraints at each decision.

Average paired differences over futures within each block and use unadjusted two-sided 95% t intervals across 20 equal-weight blocks. Report comparisons with both DDD and HHH. For eligibility for further study require the [original nine checks](STUDY_E5I_DEVELOPMENT_PROTOCOL_20261213.md#decision) versus DDD plus upper bounds ≤ 0 for advanced disease differences in each recovery group versus DDD. Against HHH require improved slow-group reach (positive lower bound), no increase in overall progression (upper bound ≤ 0), and no loss in net B24 (lower bound ≥ 0). Report the signed gap and both component rates. Require both services. These strict zero margins avoid accepting a narrower gap through worsening outcomes or accepting an unpriced loss of overall benefit. No retuning, confirmation or clinical use.
