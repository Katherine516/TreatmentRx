# Study E1 confirmation · The value of choosing when to speak

12 December 2026 · 100 independent fits · S1 simulation · Frozen commit `2a499dcde41ff1a310463018d96d03044858557b`

[Protocol](STUDY_E1_CONFIRMATION_PROTOCOL_20261212.md) · [Freeze manifest](e1_confirmation_manifest.json) · [Development pilot](STUDY_E1_DEVELOPMENT_PILOT_20261212.md) · [Audit](e1_confirmation/audit.json) · [Fit-level table](e1_confirmation/paired.csv)

## Decision for the professor

**The timing result replicated.** When the learned action was held fixed, choosing the visits at which to offer it improved expected 24-month benefit by 0.002130 compared with randomly offering it at the same visit-specific rates. The result remained positive under the prespecified simultaneous inference procedure. At the agent's chosen visits, substituting a simple action rule changed the mean by only about 0.000022. The selection comparison was inconclusive.

**The strongest practical comparator was still the simple rule offered at every two-option visit.** It beat selective TreatmentRx in all 100 fits, averaging 3.876 offers per patient compared with 0.936. Use this rule as the S1 reference when communication is unrestricted. If advice volume matters, first test how much of the gate's value a simpler, transparent timing rule can retain.

All results describe the fictional S1 environment. B24 is a 0–1 function-weighted disease score at month 24. These numbers cannot be read as changes in recovery rates, survival or clinical safety.

![Pilot and confirmation estimates on separately scaled axes](e1_confirmation/comparison.png)

## What was confirmed

Each fit used 1,000 new usual-care trajectories. The 20 development fits and three verification fixtures contributed no observations. Within a fit, every policy used the same model and uncertainty estimates. The exact evaluator recomputed each policy's downstream history probabilities. Clinicians followed 90% of suggestions, otherwise reverting to usual care. Patients followed all orders. The outcome uncertainty below is across training cohorts in this fixed world.

| Prespecified contrast | Pilot mean (20) | Confirmation mean (100) | Change from pilot | 97.5% paired t interval in confirmation | Adjusted p | Decision |
|---|---:|---:|---:|---:|---:|---|
| Selection, LG − SG | −0.0000133 | −0.0000215 | −0.0000083 | [−0.0000554, +0.0000123] | 0.301 | Inconclusive |
| Timing, LG − LR | +0.0023074 | +0.0021303 | −0.0001771 | [+0.0016540, +0.0026066] | 8.88 × 10⁻¹⁷ | Positive |

The paired t intervals and two-sided p-values use Bonferroni adjustment across the **two primary comparisons only**. Both estimates were inside the pilot intervals. The pilot is a descriptive reference and is never pooled with confirmation. The timing interval lies above the study's 0.001 engineering target. The selection interval is narrow relative to that target, but the protocol did not include an equivalence test.

| Contrast | Paired SD | SE | 97.5% bootstrap interval, 5,000 paired resamples | Positive / tied / negative in pilot | Positive / tied / negative in confirmation |
|---|---:|---:|---:|---:|---:|
| Selection | 0.0001486 | 0.0000149 | [−0.0000592, +0.0000072] | 1 / 15 / 4 | 21 / 68 / 11 |
| Timing | 0.0020927 | 0.0002093 | [+0.0016708, +0.0026048] | 17 / 0 / 3 | 88 / 1 / 11 |

Ties are within 1e−10. A positive selection difference occurred more often than a negative one, but the negative differences were larger on average. The primary statistic is the mean paired difference, not a vote across fits. The complete [contrast table](e1_confirmation/contrasts.csv) identifies the two primary rows. Other intervals are descriptive.

## What explains the pattern?

**The gate rarely lets action disagreements through.** LG and SG apply the same decision to speak at any given history. LG suggests the model's preferred feasible action. SG suggests the intensified option exactly when disease is active. Under LG the two selectors disagreed on 0.370% of offers, compared with 0.409% in development. Under LR the share rose to 5.750%. In 68 fits the gated policies never disagreed on a reached offer. A small selection effect under this gate tells us little about choosing actions at histories the agent avoids.

**Timing helped more when the learned selector was used.** When offers were randomly timed, learned actions averaged 0.001410 less than simple actions. Changing from random to agent timing increased the simple policy's value by 0.000741. The interaction was +0.001389. The total LG advantage over randomly timed simple advice was +0.000720. It equals the simple timing gain plus the gated selection difference. Adding the two primary estimates would double-count LG. These results are consistent with selective advice avoiding poor learned choices. They do not establish which aspect of the gate caused that pattern.

**Workload matching preserved the timing advantage.** LG and LR averaged 0.936108 and 0.936433 offers. Both match conditional rates per eligible visit number, while earlier treatments change later eligibility. A separate control matched the total expected offers per starting patient with a constant random rate for each fit. LG gained +0.002662 over that learned-action control, positive in 90/100 fits, compared with +0.003034 and 19/20 in the pilot. SG gained +0.001217 over its own workload control. Both roots were found in every fit. The largest absolute count error was below 2 × 10⁻¹².

**Fixed histories give the same directional timing result.** The following diagnostic evaluates a single intervention at a given month on histories reached under usual care, then returns to usual care. Each row is weighted per starting patient. These differences must not be summed into a four-visit effect.

| Month | Mean LG and LR offer rate among eligible visits | One-visit LG − LR | One-visit LG − SG |
|---:|---:|---:|---:|
| 0 | 14.95% | +0.000319 | −0.000009 |
| 6 | 23.05% | +0.000409 | −0.000007 |
| 12 | 30.24% | +0.000620 | +0.000001 |
| 18 | 31.73% | +0.000757 | −0.000009 |

The effect of timing grew with assumed acceptance. With rates recalibrated, the estimates were +0.001179 at 50%, +0.001654 at 70%, +0.002130 at 90% and +0.002369 at 100%. Absolute selection effects remained below 0.000024 throughout. This sensitivity varies clinician behavior only. See [visit diagnostics](e1_confirmation/visits.csv) and [acceptance results](e1_confirmation/audit.json).

## Benefit, workload and downside

![Mean B24 gain versus advice frequency in the confirmation](e1_confirmation/workload.png)

S is the disease-only action rule and L the learned action. A offers at every shared eligible visit, R at visit-matched random opportunities and G when the native agent recommends. S-full bypasses the model's support and calibration requirements but only acts when both options are feasible. O is the best policy with the same observed information and perfect execution.

| Policy | Pilot B24 | Confirmation B24 | Gain vs U | Offers per patient | Fits below U | Mean material loss vs U |
|---|---:|---:|---:|---:|---:|---:|
| U · usual care | 0.59897 | 0.59897 | — | 0 | 0 | 0% |
| S-full | 0.63283 | 0.63283 | +0.03385 | 3.876 | 0 | 0% |
| SA | 0.63268 | 0.63234 | +0.03337 | 3.797 | 0 | 0% |
| LA | 0.62423 | 0.62508 | +0.02611 | 3.772 | 1 | 2.8563% |
| SR | 0.60779 | 0.60770 | +0.00872 | 0.938 | 0 | 0% |
| LR | 0.60618 | 0.60628 | +0.00731 | 0.936 | 0 | 0.1933% |
| SG | 0.60851 | 0.60844 | +0.00947 | 0.936 | 0 | 0% |
| LG | 0.60849 | 0.60842 | +0.00944 | 0.936 | 0 | 0.0023% |
| O | 0.63941 | 0.63941 | +0.04044 | — | — | — |

The exact U, S-full and O reference values do not depend on the training sample. A fit is below U when its population mean falls by more than 1e−9. Material loss is the population weight of classes whose **expected** B24 is at least 0.01 below the reference. It is neither an individual adverse event nor an observed toxicity rate. The [full policy table](e1_confirmation/arms.csv) includes all 15 policies and controls, both reference comparisons, upper tails and worst-class weights.

- **A legitimate no-advice fit.** Cohort 008 had calibration error 0.05095, above 0.05. The shared gate excluded all opportunities, producing usual care and a tie. It remained in all comparisons. LG beat usual care 99 times and tied once.
- **Loss relative to usual care.** In development LG had no material class loss. In confirmation cohort 067, 0.230% of class weight met the threshold, even though the cohort mean gained 0.00863. This was the only such LG fit. The worst class lost 0.01300 and had weight 0.0783%. LG's 95th percentile of material loss was zero. LR's 95th percentile was 0.307% and its maximum was 15.48%. LA's maximum was 61.83%.
- **The baseline changes the conclusion.** LG lost 0.024410 on average versus S-full, with 94.53% of class weight meeting the loss threshold relative to that stronger comparator. SA's mean gap to S-full was 0.000481. Speaking every eligible time with the learned action gained 0.016663 over LG, with more downside against usual care.
- **Communication cost is an assumption.** S-full supplies 2.940 more offers per patient than LG. Under an illustrative linear cost per offer, their mean net values cross at about 0.00830 B24 units per offer. This post hoc calculation compares only these two policies. No cost was measured and no workload restriction was established.
- **Different components moved differently.** LG versus LR improved mean function at 24 months (2.2955 versus 2.2836 out of 3), while the advanced disease share was slightly higher (11.314% versus 11.155%). The composite gain cannot be interpreted as improved disease control. LG's mean accepted offers were 0.8425 per patient and 13.10% of coupled patient histories had at least one different order from U, compared with 16.86% for LR.

### Patient heterogeneity

| Patient classes | LG gain vs U | LG material loss vs U | LR material loss vs U |
|---|---:|---:|---:|
| Age 50+ | +0.01042 | 0.0028% | 0.1455% |
| Age under 50 | +0.00826 | 0.0017% | 0.2516% |
| Some comorbidity | +0.01208 | 0% | 0.0898% |
| No comorbidity | +0.00838 | 0.0032% | 0.2148% |
| Higher fitness | +0.00856 | 0.0045% | 0.2760% |
| Lower fitness | +0.01037 | 0% | 0.1072% |
| Fast recovery | +0.00809 | 0% | 0.3736% |
| Slow recovery | +0.01057 | 0.0042% | 0.0437% |
| Higher susceptibility | +0.01301 | 0.0064% | 0.0816% |
| Lower susceptibility | +0.00743 | 0% | 0.2562% |

[Subgroup data](e1_confirmation/subgroups.csv) include weights and all core policies. Subgroups overlap. Recovery and susceptibility are hidden from the agent. The small nonzero LG losses all came from one fitted model. These results describe assumed transitions in S1 and cannot establish which real patients would benefit from a policy.

## Recommended next experiment

**Test whether a simpler rule can decide when advice is useful.** Preserve S1 and the frozen E1 results. If there is no reason to limit offers, retain S-full as the benchmark and prioritize observation quality over additional optimization on S1.

1. **Define a realistic advice limit independently.** Ask the clinical collaborator what creates a meaningful interruption, whether a suggestion duplicating the intended order has value, and how to count burden. Until such evidence exists, report a range of budgets and the unlimited case.
2. **Hold the simple action fixed.** Compare the TreatmentRx gate with a transparent rule based on visit number, current disease and recent function change, a visit-matched random control, and S-full. Include LG as a bridge to E1. SG still depends on the learned model for its timing and does not establish that a simpler gate would perform equally well.
3. **Use separate training and assessment data.** Fit any prioritization thresholds on development histories only. Compare expected B24 at the same offers per patient, with explicit tolerance for workload error. Report disease progression and function separately, class loss against both reference policies and subgroup effects. Predefine the acceptable loss and power calculation before replication.
4. **Study personalized choices in a separate world.** If deciding between actions is the scientific priority, introduce independently justified measurement error or delay in physical function. Keep evaluator truth hidden, compare history alone with history plus persona and retain an unchanged S1 control. Check that the new world yields observable disagreements before committing to a large experiment. Defer LS-11 and patient autonomy until each can be isolated.

## Integrity and scope

The lock was recorded at 05:55:28 UTC before launch at 05:55:56 UTC on 12 December. Completion was at 06:45:14 UTC after about 49 minutes. The detached checkout ran 12 workers. Each fit used 100 ordinary trajectory bootstrap draws and 9,920 native decision keys. The protocol reused the pilot's already verified simulation and gate. Three prespecified confirmation fits also passed class-level scalar cross-checks. All 100 blocks completed with distinct frozen seeds and no unresolved failures.

The [independent report script](../selection_timing/confirmation_report.py) checked source provenance against the launch manifest, record hashes, seed identities, probability totals, rate matching, reference comparisons, paired means, standard errors, intervals and adjusted p-values. The frozen runner verified source and dependency identities at launch and completion. The [audit file](e1_confirmation/audit.json) records both summary and per-block hashes. The original summary SHA-256 is `6030478758264ed23bc89a92df8ebebf1a98ce5c4a54bfbd79f48f6a6cd66275`.

This run covers the 100-cohort main confirmation and fixed-fit sensitivity analyses. Separate experiments at different training sizes or under different usual-care rules were outside this run. There was no real-patient training, clinical deployment or change to the operative decision layer.
