# After E1 · Timing, observation quality, learning and patient choice

**12 December 2026 · Exploratory development only · Fictional population**

**Decision for the research meeting.** Retain simple advice at every two-option visit as the S1 benchmark. The transparent timing rule merits testing if an interruption budget has practical value. For personalized treatment selection, resolve the trade-off between function and disease progression before a larger experiment. In the delayed-report world, most of the apparent opportunity disappears when action changes that raise expected progression are vetoed.

[Implementation and reproduction](../followup/README.md) · [Audit](followup/audit.json) · [Frozen E1 findings](STUDY_E1_CONFIRMATION_RESULTS_20261212.md)

The four experiments isolate different decisions. Only E2 reuses the **20 development fits**. No confirmation fit was used for tuning or estimation. The new experiments do not change the E1 protocol, the clinical service or the patient-agent transition tables. There is no real patient evidence in these results.

![Each point compares timing rules at the same visit volumes. The two bar charts show changes in B24 and advanced disease for model-informed policies.](followup/screens.png)

## How to read the scores

Patients start with different visible personas and hidden sensitivity, susceptibility and recovery. At months 0, 6, 12 and 18, the clinician can order standard or intensified treatment. Advanced disease is absorbing and allows only standard treatment. A clinician follows advice with probability 0.90 and otherwise uses the usual-care rule. The simple recommendation intensifies for reported active disease and recommends standard treatment for controlled disease.

B24 equals month-24 function divided by three, multiplied by 1 for controlled disease, 0.5 for active disease or 0 for advanced disease. Higher B24 and higher function are preferable in the simulator. Lower advanced share is preferable. **A higher mean B24 can coexist with more advanced disease.** None of these quantities estimates a clinical response rate.

## 1. E2 · Can a transparent rule time simple advice?

The intervention keeps the recommended action fixed. Within each visit the transparent rule prioritizes active disease without a recent function fall, then controlled disease, then active disease following a fall. The first visit has no prior fall. The fixed ordering tests whether a rule can prioritize advice without a fitted confidence model. It is a design assumption.

For each archived fit, SG applies the original TreatmentRx confidence gate to the simple action. The rule and random control each match SG's expected offers per **starting patient at each visit**, propagating their own earlier actions before allocating the next quota. Ties are randomized. No patient outcomes enter the allocation. This uses the known development population for workload calibration. Real-world drift could break the match. The maximum visit discrepancy was 1.67 × 10⁻¹⁴ against a tolerance of 10⁻⁸. Workload varied from 0.347 to 1.614 across SG fits.

| Policy | Offers per patient | B24 | Advanced | Function, 0–3 |
|---|---:|---:|---:|---:|
| Usual care | 0 | 0.598970 | 11.56% | 2.269 |
| Random, matched by visit | 0.961 | 0.607702 | 10.55% | 2.273 |
| SG, learned timing with simple action | 0.961 | 0.608505 | 11.17% | 2.293 |
| Transparent, matched by visit | 0.961 | **0.609528** | 9.93% | 2.256 |
| LG, original learned timing and action | 0.961 | 0.608492 | 11.22% | 2.294 |
| S-full, simple at every two-option visit | 3.876 | **0.632825** | 7.54% | 2.286 |

LG is included to reconnect to E1. Its actual offer count differs slightly from SG's. The transparent rule's paired difference against SG averaged **+0.001023** with a between-fit standard error of 0.000300. It won in 15 of 20 fits and ranged from −0.001675 to +0.003490. Restricting the rule to the same eligible histories as SG gave +0.001116 and 16 wins. The random control under this restriction averaged 0.607787. These are development comparisons. The old E1 random arm used a different rate-matching definition.

The transparent rule changed at least one order relative to the coupled usual-care patient in 16.85% of trajectories, compared with 13.87% for SG. Function decreased by 0.0372 versus SG while the advanced share decreased by 1.24 percentage points. Among high-susceptibility classes, the B24 gain over usual care was 0.00803 under the rule versus 0.01279 under SG. For low susceptibility it was 0.01198 versus 0.00770. Susceptibility was available only to the evaluator.

No latent class lost at least 0.01 expected B24 against usual care for either timing rule. Against S-full, the population weight of classes reaching that loss threshold was 100% for the transparent rule and 98.18% for SG, averaged across fits. This describes expected scores within simulated classes. It cannot count harmed individuals.

| Assumed offers per starting patient, split evenly across visits | Random B24 | Transparent B24 | Difference |
|---|---:|---:|---:|
| 0.5 | 0.603385 | 0.605325 | +0.001940 |
| 1.0 | 0.607791 | 0.610431 | +0.002640 |
| 2.0 | 0.616578 | 0.618658 | +0.002080 |

These fixed-budget values are exact population calculations, repeated identically across fits. They give no additional independent replications. The native confidence gate is never forced to speak beyond its own recommendations. No empirical burden limit was available.

[Policy totals](followup/timing.csv) · [Fit-level comparisons](followup/fits.csv) · [Paired summaries](followup/paired.csv) · [Subgroups](followup/subgroups.csv)

## 2. E3 · Which information can improve decisions?

This screen uses known simulator probabilities. It asks what can be achieved with a restricted observable record. History contains the current disease and function reports, a recent fall indicator, and the last order or a missing marker. The persona arm adds visible age band, comorbidity, activity, support and fitness when available. Reporting type and latent traits remain hidden.

For each visit, the evaluator asks how changing that action would affect B24 if subsequent visits used simple advice. It averages over hidden paths within each visible cell before choosing the action. It then evaluates the four choices together under their own induced histories. Individual visit gains cannot be added. These are model-informed examples of attainable policies under known probabilities. They are neither fitted predictions nor a global optimum.

| Scenario | Change from S1 | Simple B24 | History | History + persona | Persona increment |
|---|---|---:|---:|---:|---:|
| S1 | Original observation model | 0.632825 | 0.634775 | 0.635221 | +0.000447 |
| S2 | 20% chance of reporting an adjacent function level, uniformly among valid neighbors | 0.632645 | 0.633596 | 0.634078 | +0.000483 |
| S3 | Non-advanced disease reports lag one visit after entry. Advanced disease remains visible immediately | 0.586783 | 0.602640 | 0.605835 | **+0.003196** |
| S4 | Hide fitness | 0.632825 | 0.634775 | 0.634997 | +0.000222 |
| S5 | High susceptibility under intensification converts 40% of otherwise non-falling paths into a one-level drop if possible | 0.620507 | 0.624239 | 0.626169 | +0.001930 |
| S6 | Independently mask the last order in 30% of follow-up reports | 0.632825 | 0.634775 | 0.635225 | +0.000450 |

Only S5 changes the transition probabilities. All perturbations are hypothetical stress tests. They need independent justification before any clinical interpretation. The tiny S6 difference from S1 is compatible with the limited one-visit optimization and the changed distribution of later histories. It does not imply that missing records help.

**S3 is the strongest diagnostic.** At month 6 the persona rule changed the proposed action for 53.48% of the starting population, compared with 3.67% in S1. The one-visit B24 gain there was 0.01206. Across the entire S3 pathway the persona rule gained 0.019052 over simple advice. History alone accounted for 0.015856. The principal opportunity came from coping with stale reports. Even the persona rule in S3 scored below simple advice with timely information in S1.

**Why that gain is problematic.** S3 function rose from 2.258 to 2.404, while advanced disease rose from 11.82% to 15.12%. After observing this result, I added a separate diagnostic that vetoes a proposed change when it raises the expected probability of advanced disease in its observable cell, holding future decisions at the simple policy. I then propagated all remaining changes together and rechecked the final outcomes. With this restriction the S3 persona gain fell to **+0.002081**, advanced share fell by **1.12 percentage points**, and function fell by **0.0225** relative to simple advice. History alone gained 0.000220. A local check cannot guarantee a bound for the whole pathway or for individual patients. This is a post hoc sensitivity analysis.

[Joint outcomes](followup/worlds.csv) · [Single-visit gains and disagreements](followup/visits.csv) · [Progression sensitivity](followup/progression_check.csv)

## 3. Can a learned policy recover the opportunity?

The learner test uses S1 and S3, three independent training seeds per world, 1,000 usual-care trajectories per training set, and 8,000 separate assessment patients per seed. Shared draws pair the policies and the two worlds. The score is noise-free simulator B24. Training sees noisy terminal scores only. Each method offers advice at every two-option visit. This isolates action choice from confidence gating.

The native four-learner combination is unchanged. The experimental LS-11 adapter uses the eleven learner families and original loss-weighting routines with patient-agent features and the actual logged propensities. Each patient belongs to one outer fold across all visits. The adapter excludes forced decisions from contrast estimation. It compares penalty-selected weights, unpenalized nonnegative weights, equal weights and a single learner chosen by the same held-out contrast loss. A separate LS-11 fit removes persona features. This adaptation differs from the earlier uniformly randomized terminal benchmark.

| Selection method | S1 B24 | S1 change vs simple | S3 B24 | S3 change vs simple |
|---|---:|---:|---:|---:|
| Simple advice | 0.631944 | — | 0.583563 | — |
| Original four-learner combination | 0.624813 | −0.007132 | 0.569021 | −0.014542 |
| Equal weights | 0.621750 | −0.010194 | 0.577708 | −0.005854 |
| Loss-selected single learner | 0.632972 | +0.001028 | 0.580944 | −0.002618 |
| Unpenalized combination | 0.631639 | −0.000306 | 0.581063 | −0.002500 |
| LS-11, history alone | 0.631819 | −0.000125 | 0.571222 | −0.012340 |
| LS-11, history and persona | 0.631611 | −0.000333 | 0.578326 | −0.005236 |

**The current learner did not reliably recover the opportunity.** With persona, LS-11 exceeded simple advice in one of three runs in each world. In S3 its paired gains were +0.000729, −0.004729 and −0.011708. These fits disagreed with simple advice on average 1.196 times per starting patient. Their average advanced share was 14.26% versus 12.42% under simple advice. The loss penalty selected equal deployment weights in two S3 runs. The loss-selected single learner ranged from −0.020271 to +0.014521 against simple advice in S3. Three training sets cannot establish a reliable ranking or a persona effect.

The S3 screen used known probabilities and a compact history. The fitted learners used finite noisy logs and a richer record. The gap between them motivates testing whether an explicit estimate of current disease from delayed reports can help. The progression veto was evaluated only in the exact screen. It was never supplied to a trained policy.

The sampled simple scores differ from the exact population values. Compare policies within each paired sample. In a separate simulator check with 150,000 patients per policy and world, seed 12614000, all 12 comparisons of B24, advanced share and function against the exact S1 and S3 usual and simple policies fell within 1.4 simulation standard errors. This check concerns simulator agreement only.

[All assessment results with paired simulation errors](followup/bridge.csv) · [Weights, penalties, fold losses and support counts](followup/bridge_audit.json)

## 4. Study F · What changes when patients can decline intensification?

The isolated S1 choice experiment used 100,000 paired synthetic patients under usual care and simple advice. Every visit records the recommendation, whether the clinician followed it, the order, and actual receipt. A declined intensification leads to standard exposure. Outcomes follow receipt. The model includes no untreated branch. A recent fall in function after receiving intensified treatment is an observable burden signal. Its cause is unknown.

| Scenario | Assumption for accepting intensification | Orders per patient | Received per patient | Simple B24 | Advanced | Function | Usual B24 |
|---|---|---:|---:|---:|---:|---:|---:|
| F0 | Always | 1.142 | 1.142 | 0.632383 | 7.53% | 2.286 | 0.599645 |
| F1 | 90% | 1.153 | 1.038 | 0.627247 | 9.04% | 2.310 | 0.597210 |
| F2 | F1 with a 30-point reduction after a recent post-intensification fall | 1.157 | 0.997 | 0.626593 | 9.68% | 2.323 | 0.598020 |
| F3 | F2 with a stable personal preference adding or subtracting 10 points with equal probability | 1.159 | 0.996 | 0.626818 | 9.63% | 2.323 | 0.597997 |

Orders, receipt, advanced share and function in the table refer to the simple advice arm. Only intensified orders count in the two exposure columns. The F0 switch reproduced recorded paths exactly with the same draws in the sampled simulator. Its means differ slightly from exact S1 expectations due to finite sampling.

In F2 with simple advice, clinicians ordered intensification 115,727 times. Patients received it 99,680 times and declined 16,047 times, including 5,998 after a recent fall following intensification. The paired B24 difference from F0 was −0.005790 with simulation standard error 0.000410. Function rose and advanced disease increased. **A refusal is a choice event.** The outcome score contains no measure of a patient's preference satisfaction. It cannot determine whether that patient made a poor decision.

This experiment does not model partial courses, missed visits, permanent discontinuation, changing trust or confirmed treatment toxicity. It cannot identify the causal effect of received treatment from order propensities.

[Choice summaries](followup/choice.csv) · [Monthly order and receipt counts](followup/orders.csv)

## Decisions for the professor

| Decision | Recommended starting position | Evidence needed before a larger study |
|---|---|---|
| Should advice have a budget? | Keep unlimited advice as the reference. Count one displayed suggestion as an interruption for sensitivity analyses, including agreement with the intended order. | Measure time, disruption, value of reassurance and whether repeated suggestions count separately. |
| What trade-off is acceptable? | Keep B24, function and advanced disease visible together. Require a predeclared limit on worsening progression before selecting a winner. | Agree on the comparator, time horizon, subgroup protections and tolerable losses. No clinical margin follows from the simulator. |
| Which observation problem is credible? | Prioritize timeliness of disease reports and compare delayed records with an intervention that restores timely reporting. | Obtain dated assessments, report availability, orders, receipt and function measurements. Estimate delays and measurement error independently. |
| What would justify new replication? | Use fresh paired fits after freezing the observations, margins, primary comparison and decision rule. | Size for the binding endpoint and account for multiple endpoints and contrasts. Reuse no pilot seeds. |
| How should patient agency enter? | Preserve separate advice, order and receipt logs. Add elicited preferences before scoring preference alignment. | Distinguish refusal, clinically directed dose changes, access problems and missing records. Obtain a directly measured burden or preference outcome. |

For planning only, the observed paired standard deviation of 0.001341 for transparent timing versus SG gives an approximate two-sided 5% level, 90% power requirement of 19 independent fits for a 0.001 B24 difference, or 76 fits for 0.0005. This uses the normal approximation rounded up, with the paired standard deviation multiplied by the sum of the 97.5th and 90th normal quantiles and divided by the target difference, then squared. These illustrative resolutions have no clinical authority. They ignore pilot uncertainty, multiplicity and the progression constraint. No replication was launched.
