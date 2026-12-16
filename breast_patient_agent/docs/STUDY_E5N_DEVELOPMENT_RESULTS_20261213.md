# Study E5n · Function protection, solver feasibility and realized benefit

13 December 2026 · Archived synthetic development · [Protocol](STUDY_E5N_DEVELOPMENT_PROTOCOL_20261213.md) · [Gate decision](e5n_replay/decision.json) · [Reproduction guide](../e5n/README.md)

**Decision — no fresh 20-cohort experiment.** Both protected rules passed the scheduling requirements at months 6, 12 and 18 in both services. Neither met the separate value requirement in both services. Keep oldest first as the research reference and hold confirmation. The next priority is to explain why forecasts systematically overstated the benefits of the selected assignments.

![E5n forecast gains, relaxed bounds and realized gains over D](E5N_COMPARISON_20261213.png)

## 1. Design and decision rule

[E5m](STUDY_E5M_DEVELOPMENT_RESULTS_20261213.md) found that preserving access by observable function could reduce the hidden recovery-group disparity at a substantial cost to aggregate benefit. Its stronger rule rarely found useful assignments early. A four-cohort solver diagnostic suggested additional valid assignments were available.

E5n replayed the same 40 archived E5i and E5j blocks, comprising 400,000 synthetic starters. Each block had 1,000 separate training histories, 10,000 assessment agents and three paired futures from E5l. The four blocks previously examined with the solver are shown separately. The remaining 36 are the primary development comparison. All 40 have been used in earlier research. The service models share random draws. The fixed month-6 decision enters the window analysis once per block and service. Repeated futures are averaged within each block for intervals.

The [solver](../e5n/solver.py) searches across each whole deadline window, retaining the strongest valid assignment it finds, including the prior ranking. A batch has one window per visit. Rolling service has ten windows with separate deadlines. Every arm uses 1,667, 1,667 and 1,666 slots. Clinical response, service, transitions and treatment receipt remain as in E5m.

| Strategy | Protection relative to local oldest first (D) |
|---|---|
| HHH | Existing E5h optimized rule at each visit. H denotes that rule on an individual queue. |
| NH | Apply the grouped solver with H's demographic and prior-request counts and E5m changed-cell safeguards. Diagnostic control only. |
| NA | Also preserve D's counts for each function category separately for first and repeat requests. |
| NB | Also require no increase in predicted progression in each function category within the window. |

The four categories are below baseline, equal to baseline level 2, equal to baseline level 3 and above baseline. They use current and starting function. The hidden recovery propensity and future events are unavailable to the scheduler. A forecast protection in a visible category does not establish that a hidden subgroup benefits.

**Two requirements applied before generating new cohorts.** At each visit and service, require verified assignments, some gain over D in at least half of blocks, at least 10% of H's forecast net gain and at least 1% of D slots reassigned. Apply those checks to both all 40 blocks and the 36 outside the earlier solver diagnostic. Separately, require mean realized net B24 improvement over DDD of at least 0.001 with a positive lower 95% bound in each service on the 36 blocks. This is a development screen. Final qualification would require a lower bound above 0.001. NB had priority if both qualified.

## 2. Can the scheduler protect access and still change assignments?

**Yes, under the prespecified activity thresholds.** The [same-queue results](e5n_replay/feasibility.csv) below cover the 36 blocks outside the prior solver probe. Each percentage is a ratio of total forecast net gains over local D on the identical incoming HHH queues. H is the 100% benchmark. The arrows compare E5m's ranking with the E5n assignment under the same protections. The last two columns concern NB.

| Service | Month | NH | A → NA | B → NB | NB relaxed bound | NB slots moved |
|---|---:|---:|---:|---:|---:|---:|
| Batch | 6 | 100.0% | 19.4% → 71.7% | 0.2% → 21.3% | 35.9% | 9.2% |
| Batch | 12 | 100.0% | 11.0% → 48.0% | 0.4% → 28.5% | 64.5% | 8.0% |
| Batch | 18 | 110.5% | 57.9% → 86.0% | 6.1% → 58.8% | 62.9% | 17.4% |
| Rolling | 6 | 100.0% | 28.2% → 63.5% | 4.9% → 21.1% | 43.1% | 6.2% |
| Rolling | 12 | 100.0% | 18.5% → 38.1% | 3.8% → 17.3% | 72.6% | 4.6% |
| Rolling | 18 | 119.8% | 61.7% → 77.4% | 22.3% → 49.0% | 74.3% | 12.6% |

- **Month 6.** NB improved over D in 34/36 batch and 32/36 rolling blocks. Early access protection could change assignments, even though the original batch B ranking was nearly inactive.
- **Month 12.** All 36 blocks had some improvement under NB in both services. Rolling retained only 17.3% against a continuous bound of 72.6%. This is the largest NB gap. Some of the gap may be due to fractional assignments that cannot be implemented.
- **Month 18.** Both protected rules retained the most benefit at this visit. In batch, NB was within about four percentage points of its bound. NH also improved over H, so comparisons only against H would understate the difference between the protected and less constrained searches.

Across all 40 blocks, NB retained 20.7%, 28.4% and 58.9% in batch and 21.3%, 17.6% and 49.0% in rolling. On the four earlier diagnostic blocks alone the corresponding values were 15.6%, 27.0%, 60.1% and 23.2%, 20.2%, 49.5%. These are forecast results with one common incoming history per comparison. They do not describe independent patient outcomes.

### Solver performance and uncertainty

Across [9,240 window-level comparisons](e5n_replay/windows.csv), each rule was tested on 3,080 windows. The relaxed bound allows fractional switches. The integer search uses groups active in that solution, keeps the legacy assignment available and verifies the chosen individuals against the original forecasts. Even a successful restricted search can leave a gap to the unrestricted bound.

| Rule | Windows better than prior ranking | Unchanged from D | Flexible cells left at D | Unresolved searches | Summed search seconds |
|---|---:|---:|---:|---:|---:|
| NH | 1,292 | 0 | 13,326 / 44,014 | 4 | 860 |
| NA | 2,681 | 36 | 23,932 / 44,014 | 40 | 1,178 |
| NB | 2,521 | 321 | 28,833 / 44,014 | 56 | 1,152 |

For NB, 318 of the 321 unchanged windows still had a positive relaxed bound above 1e−7. We cannot infer that D was the only useful possibility. Across the three settings 3,087 integer searches retried. The final search attempt hit a limit in 1 NH, 28 NA and 40 NB windows. The verifier rejected 210 proposed assignments and none were used. All 59 numerical retries of the continuous relaxation succeeded. No loose emergency bound was needed. Times are summed across concurrent searches and exclude training, simulation and the additional full-path decisions.

## 3. Do the gains survive the complete treatment path?

The [full-path analysis](e5n_replay/rollouts.csv) recomputed decisions on each candidate's own history at all visits. Net B24 is synthetic disease-weighted terminal function minus simulated service costs. Each cell below gives the difference from DDD with a paired unadjusted 95% interval on the 36 blocks. Progression and sustained decline are per 10,000 starters. Negative event differences favor the candidate. Sustained decline means two consecutive visits below personal baseline.

| Service | Candidate | Net B24 gain | Advanced disease by month 24 | Sustained decline | Value gate |
|---|---|---:|---:|---:|---|
| Batch | NA | +0.001099 [0.000935, 0.001263] | −1.81 [−3.05, −0.56] | −2.45 [−4.86, −0.05] | Pass |
| Batch | NB | +0.000404 [0.000294, 0.000514] | −2.05 [−2.90, −1.19] | −0.40 [−2.39, +1.59] | Fail |
| Rolling | NA | +0.000560 [0.000449, 0.000671] | −1.46 [−2.41, −0.52] | −2.31 [−4.12, −0.49] | Fail |
| Rolling | NB | +0.000222 [0.000140, 0.000305] | −1.28 [−2.08, −0.48] | −0.50 [−1.69, +0.69] | Fail |

NA's batch estimate passed the development value check, though the lower bound was below the stricter final threshold. In rolling service even the upper bound fell short for both candidates. Both reduced simulated progression compared with oldest first. The extra forecast safeguards did not establish an additional overall progression benefit.

**Sensitivity to the cohort set.** On all 40 archived blocks, mean net gains were 0.001044 and 0.000560 for NA in batch and rolling, and 0.000360 and 0.000207 for NB. On the four earlier diagnostic blocks the respective gains were 0.000548 and 0.000558 for NA, and −0.000041 and 0.000066 for NB. The primary decision uses the prespecified 36.

**Exploratory matched comparisons.** [Paired differences](e5n_contrasts/effects.csv) on the same 36 blocks show NB minus NA progression changes of −0.24 [−1.39, +0.91] per 10,000 in batch and +0.19 [−0.82, +1.19] in rolling. NB added 2.06 and 1.81 sustained declines per 10,000, respectively. Relative to HHH, both candidates lost net benefit in both services. In rolling, NA and NB had 1.73 and 1.92 more progression events per 10,000 than HHH. This describes the aggregate trade-off. The archived evaluation does not establish whether the hidden slow-recovery group benefited under either candidate. Those subgroup tests were reserved for the conditional fresh experiment.

## 4. Why forecast gains were insufficient

For each [single-visit comparison](e5n_replay/forecasts.csv) we held the HHH history fixed through the incoming queue, substituted the candidate or D once and used oldest first on each resulting future queue. The [calibration analysis](e5n_replay/reliability.csv) compares local predictions with terminal outcomes. These are distinct interventions whose forecasts overlap in time. We did not add their gains to estimate a whole policy.

Each entry is predicted → realized net gain multiplied by 10,000 on the 36 blocks. One unit equals 0.0001 net B24.

| Service | Month | NH | NA | NB |
|---|---:|---:|---:|---:|
| Batch | 6 | 7.31 → 3.79 | 5.24 → 1.94 | 1.56 → −0.36 |
| Batch | 12 | 8.49 → 6.14 | 4.07 → 2.24 | 2.42 → 1.00 |
| Batch | 18 | 13.19 → 8.23 | 10.27 → 6.64 | 7.02 → 3.17 |
| Rolling | 6 | 5.47 → 2.78 | 3.47 → 1.24 | 1.15 → −0.02 |
| Rolling | 12 | 6.16 → 4.43 | 2.35 → 1.12 | 1.07 → 0.46 |
| Rolling | 18 | 9.68 → 5.74 | 6.25 → 3.82 | 3.96 → 2.00 |

**Mean net gains were overpredicted in all 18 comparisons**, with negative upper bounds for realized minus predicted in every unadjusted interval. For NB at month 18 in batch, the mean error was −0.000384 [−0.000486, −0.000283]. The forecast beat a zero-change prediction on block-level root mean squared error in only 7/18 net comparisons versus 16/18 for progression reduction. The comparisons overlap and are not independent replications.

The final visit is especially informative. No later scheduling decision occurs after month 18, so errors there cannot be explained solely by approximations to later queue decisions. Plausible contributors include disease-state estimation, short-horizon function transitions, and selection of unusually optimistic estimates. E5n cannot distinguish these explanations.

## 5. How much did restricting the search cost?

**The broader search found higher forecast gains in 816 of 1,188 windows outside the pilot.** The faster E5n search won 186 and the other 186 tied within tolerance. This agrees with the earlier four-block [diagnostic](e5n_contrasts/diagnostic.csv), where the broader method won 106 of 132 windows and E5n won 16. Both methods improve on E5m's original ranking in aggregate.

After the gate closed, we extended E5m's eight-node integer search to all candidate groups on the [same 1,320 windows](e5n_broad/windows.csv) from the first future of all 40 blocks. Five rolling tasks required numerical retries of failed continuous relaxations. All matched on H, original B and the relaxed bound to within 1e−7. The broader method searched more groups with fewer nodes. This comparison measures the two search procedures together. It cannot attribute the difference solely to their node budgets.

The [sensitivity results](e5n_broad/summary.csv) below give NB's share of H's forecast gain outside the pilot. Both searches can fall back to the original verified B assignment. Combined means keeping the better verified forecast per window. The first-future restriction explains small differences from Section 2 at months 12 and 18.

| Service | Month | E5n restricted | Wider search | Combined | Relaxed bound |
|---|---:|---:|---:|---:|---:|
| Batch | 6 | 21.3% | 31.6% | 31.8% | 35.9% |
| Batch | 12 | 28.3% | 35.2% | 42.0% | 64.3% |
| Batch | 18 | 58.7% | 59.9% | 60.8% | 63.0% |
| Rolling | 6 | 21.1% | 27.5% | 28.7% | 43.1% |
| Rolling | 12 | 17.2% | 31.1% | 32.9% | 72.0% |
| Rolling | 18 | 48.7% | 53.1% | 57.2% | 74.3% |

Month 12 in rolling service is the strongest reason to retain both searches. The combined result raised the share by 15.7 percentage points. At month 18 in batch the two searches together already approached the bound, yet forecast error was substantial. More search can recover forecast value and still select assignments with overly optimistic scores. This supplemental comparison measures local predictions only. It provides no full-path result for the combined strategy and leaves the locked decision unchanged.

## 6. Recommended next study · E5o

**Start with the month-18 forecast.** Keep the current evidence as development data and hold both the fresh experiment and confirmation. The rolling access rule would need another 0.000440 net B24 to reach the target. Even the upper end of its interval is 0.000329 short. The progression-protected rule would need another 0.000778. Better forecast scores alone cannot close those measured gaps.

1. **Separate the forecast errors.** Fix the month-18 queues, assignments and service draws. For each reassigned agent compare simulated 18-to-24-month outcomes with and without reassessment using paired draws. Include agents losing slots. Decompose net error into disease, function, their joint contribution and service cost. Compare the full eligible pool with the selected switches. Use latent disease and recovery only in a separate evaluator to distinguish hidden-state estimation error from transition error.
2. **Test whether correcting those errors changes decisions.** Fit any correction only on separate training histories. Lock it before scoring the archived assessment agents. Compare bias, paired RMSE against zero change, ranking and realized net gain by function band, observed disease history, treatment and service. A uniform rescaling could improve mean calibration while leaving the assignments unchanged. Only then extend the comparison to months 12 and 6, where later scheduling also matters.
3. **Separate score quality from search quality.** Use a paired 2 × 2 replay of original versus calibrated scores and restricted versus combined search. Keep each verified incumbent and consider all switch groups in the wider search. Lock budgets and log search time, rejected proposals and remaining bounds. Hold the access counts, progression protections, quotas and patient transitions fixed. Evaluate complete paths on all 40 archived cohorts, retaining the 4/36 split and both DDD and HHH references.
4. **Check who benefits before using new cohorts.** Estimate reach, progression and sustained decline for both underlying recovery groups, with paired uncertainty. Keep hidden labels outside the policy. Require the same activity and two-service value thresholds, inspect subgroup harm and lock a single candidate before any fresh run. If either service still fails, report the trade-off and revisit the intervention design with the research team.

## 7. Verification and limits

The [reproduction guide](../e5n/README.md) lists the commands and data dependencies. The initial freeze was `f959d3c`. An unrelated smoke-test seed exposed a numerical false infeasibility. The initial partial replay was excluded and every block restarted at `860c56c` with the documented retry. The final [audit](e5n_replay/audit.json) covers 80 cohort-service records and 240 paired futures across the two services. Each cohort contributes one independent unit to the interval within a service.

- All 129 regression tests passed. Independent recalculation reproduced 54 feasibility summaries, 72 rollout intervals, 108 forecast-error intervals and the null selection. The fresh runner rejected launch under that selection.
- Both conditional policy paths were smoke-tested outside the declared study seeds. The 20 planned cohorts remain unused. The additional search comparison was performed after the decision and cannot qualify a candidate.
- These are repeated simulations of synthetic agents under one set of assumptions. Intervals describe variation across archived cohorts, are unadjusted for multiple comparisons and exclude uncertainty about whether the simulator represents real patients. This study supplies no clinical evidence or treatment recommendation.
