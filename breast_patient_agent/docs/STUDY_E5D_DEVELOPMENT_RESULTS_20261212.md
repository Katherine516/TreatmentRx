# Study E5d · Access improved, progression remains unresolved

**12 December 2026 · Completed synthetic development study · Primary criteria missed**

**Keep oldest reports first (D) as the research reference.** The E5d policy K preserved access across the six observed group levels. It reached 2,260 more simulated patients than the E5c policy J with exactly the same 100,000 requests. This came with lower mean function and net benefit than J. Compared with D, K improved both means but missed the minimum net benefit, overall progression and subgroup progression requirements. No independent confirmation has begun.

[Recorded protocol](STUDY_E5D_DEVELOPMENT_PROTOCOL_20261212.md) · [Reproduction and data dictionary](../e5d/README.md) · [Original E5c findings](STUDY_E5C_DEVELOPMENT_RESULTS_20261212.md) · [Verification record](e5d/audit.json)

## 1. What changed

E5c improved mean function and net benefit while allocating fewer reassessments to people with comorbidity or lower baseline fitness. E5d asks how much of that imbalance can be corrected and what happens to the same patients' outcomes. The simple treatment rule, patient physiology, acceptance, receipt and service assumptions remain unchanged.

- **D, oldest first**, ranks stale reports by age with missingness priority.
- **J, E5c**, searches 91 rankings for predicted improvement subject to whole-queue constraints on function and progression.
- **A, access control**, preserves the number of first and repeat slots D would allocate within each combination of age band, comorbidity and observed fitness. It chooses one common ranking subject to J's overall constraints.
- **K, E5d**, keeps those same local access rules. Within each cell it requires a positive predicted net gain and no predicted worsening in progression or function. Among feasible choices it requires at least a quarter of the best predicted progression reduction, then maximizes net gain. Otherwise it keeps D's allocation. This buffer is a design assumption. It does not guarantee realized clinical outcomes.

The queue never uses hidden recovery or susceptibility. Each policy reranks its own released history. The slot guarantee is exact against D on that current queue. After the first visit, actual disease, eligibility and prior requests may differ from D's independent trajectory. We therefore assessed realized access too.

## 2. The paired comparison with E5c

Each of 20 independent blocks used 1,000 new usual-care training histories and 10,000 separate assessment patients. All four policies saw the same patients and underlying random draws within each block. Each received 1,667, 1,667 and 1,666 opportunities at months 6, 12 and 18. The budget was 0.5 requests per starting patient. The higher-capacity E5b finding remains separate.

| Base outcome | Oldest first D | E5c J | Access control A | E5d K |
|---|---:|---:|---:|---:|
| At least one request | 41.8825% | 40.7340% | 41.8270% | 41.8640% |
| Advanced disease at month 24 | 8.8375% | 8.8130% | 8.8340% | 8.7975% |
| Mean function, 0–3 | 2.279460 | 2.282765 | 2.283445 | 2.281400 |
| Below baseline at consecutive visits | 32.7165% | 32.8490% | 32.8325% | 32.8435% |
| Net B24 | 0.619196 | 0.621082 | 0.621086 | 0.620577 |

Differences below are paired means with two-sided 95% t intervals across the 20 blocks. A negative advanced-disease difference is favorable. Percentage points are abbreviated pp. The policy comparison uses the rerun J. The historical cohorts were excluded.

| Outcome | K minus J, change from E5c | K minus D, primary comparison |
|---|---:|---:|
| Reached at least once, pp | **+1.1300** [+0.9160, +1.3440] | −0.0185 [−0.1156, +0.0786] |
| Advanced disease, pp | −0.0155 [−0.0391, +0.0081] | **−0.0400** [−0.0807, +0.0007] |
| Mean function | −0.001365 [−0.002208, −0.000522] | **+0.001940** [+0.000988, +0.002892] |
| Raw B24 | −0.000505 [−0.000839, −0.000171] | +0.001381 [+0.000961, +0.001801] |
| Net B24 | **−0.000504** [−0.000838, −0.000170] | **+0.001381** [+0.000961, +0.001801] |
| Consecutive visits below baseline, pp | −0.0055 [−0.0473, +0.0363] | +0.1270 [+0.0745, +0.1795] |

K had 80 fewer advanced outcomes than D and 31 fewer than J across 200,000 paired simulated histories. Neither comparison rules out an increase. Net B24 deducts the same per-attempt, extra-visit and waiting charges as E5c. J again improved net benefit and mean function relative to D while missing the progression requirement. J's net gain was +0.001885 here versus +0.002098 in the original study.

[Policy means](e5d/policies.csv) · [Paired intervals](e5d/contrasts.csv) · [Block-level outcomes](e5d/cohorts.csv)

## 3. Did subgroup protection work?

![Reassessment reach and advanced disease by observed group and hidden slow recovery](e5d/subgroups.png)

All six observed levels passed both access checks. The worst lower bounds versus D were −0.0396 requests per 100 starters and −0.1981 percentage points for being reached, both within the one-per-100 allowances. K matched every required local count. Across 800 flexible base cells, it retained D in 199 and displaced 29,163 of 100,000 slots in total. The age, comorbidity and fitness groups overlap, so their effects cannot be added.

| Group | Reach K − J, pp | Advanced disease K − J, pp | Advanced disease K − D, pp [95% interval] |
|---|---:|---:|---:|
| Age under 50 | −0.423 | +0.0268 | −0.0147 [−0.0673, +0.0379] |
| Age 50+ | +2.400 | −0.0499 | −0.0609 [−0.1127, −0.0092] |
| No comorbidity | −0.956 | +0.0525 | −0.0317 [−0.0807, +0.0174] |
| Comorbidity present | +6.323 | −0.1850 | −0.0612 [−0.1343, +0.0119] |
| Higher fitness | −1.699 | +0.0914 | −0.0284 [−0.0785, +0.0217] |
| Lower fitness | +4.064 | −0.1263 | −0.0520 [−0.1047, +0.0006] |
| Slow recovery, hidden | +3.415 | −0.0879 | +0.0020 [−0.0490, +0.0530] |

Compared with J, lower-fitness and comorbid patients had fewer advanced outcomes on average, while higher-fitness patients and those without comorbidity had more. For example, the K minus J progression interval was −0.2457 to −0.1244 pp for comorbidity and +0.0247 to +0.0803 pp for no comorbidity. This is evidence of a trade-off within the simulator. Access alone cannot explain it.

Compared with D, all six observed point estimates favored K. Only the 50+ interval excluded an increase. Slow recovery remained a blind spot. Its reach was still 1.441 pp below D. The eight observed intersections are also worth inspecting. For younger, lower-fitness patients without comorbidity, the mean advanced difference versus D was +0.0175 pp [−0.0560, +0.0910]. Subgroup intervals are exploratory and unadjusted for multiple comparisons.

[Observed group checks](e5d/observed.csv) · [All subgroup and intersection results](e5d/groups.csv) · [Queue diagnostics](e5d/queues.csv)

## 4. Function over time and the cost of the constraints

| Month | Mean function K − D | Below starting function K − D, pp |
|---|---:|---:|
| 6 | 0 | 0 |
| 12 | −0.001430 | +0.1960 |
| 18 | +0.000120 | +0.1470 |
| 24 | +0.001940 | +0.1085 |

The first reassessment occurs after observing month 6. By month 24 the mean favored K, yet 254 additional simulated patients had spent at least two consecutive visits below their starting function compared with D. That measure counts a decline even if followed by recovery. On paired terminal paths, 1.7400% ended lower and 1.8605% higher than under D. The mean reflects both frequency and magnitude of changes. These counterfactual pairings depend on the simulation's shared draws.

**What the access control tells us.** A met the access checks and retained a net gain close to J's, but its progression difference versus D was −0.0035 pp [−0.0402, +0.0332]. Compared with A, K reduced advanced disease by 0.0365 pp [0.0181, 0.0549] at a cost of 0.000508 net B24 and 0.002045 mean function. K changes both the local outcome constraints and progression buffer together. This comparison cannot separate their contributions.

## 5. Recorded decision

| Base K minus D requirement | Outcome |
|---|---|
| Progression upper bound ≤ 0 | **Miss** with upper +0.000716 pp |
| Function lower bound ≥ 0 | Pass |
| Raw B24 lower bound > 0 | Pass |
| Net B24 lower bound > 0.001 | **Miss** with lower +0.00096083, despite positive differences in all 20 cohorts |
| Ten marginal subgroup mean B24 changes > −0.01 | Pass |
| All six observed progression upper bounds ≤ 0 | **Miss** with one of six passing |
| Both realized access lower bounds within tolerance in all six levels | Pass |

The access checks passed in every service scenario. Overall progression passed only with instantaneous service and with ten sequential windows. Net benefit passed only with no added waiting hazard. No scenario met the full subgroup progression requirement. All six scenarios reused the same cohorts. The [complete screen](e5d/screen.csv) retains every result.

## 6. Next move for the professor

**Keep D as the research reference and postpone confirmation.** Larger cohorts could narrow the intervals. They would not resolve whether the distribution of access and sustained functional decline is acceptable.

1. **Make the primary functional outcome explicit.** Decide whether two consecutive visits below baseline should be a separate constraint alongside terminal mean function. I recommend testing a zero-increase rule for this outcome in development. Agree on a real functional measure and follow-up cadence before assigning clinical meaning.
2. **Calibrate feasibility first.** No linked oncology timeline was available in the workspace. Use the [existing local audit](../e5c/README.md#local-workflow-timing-audit) on one authorized site with known discretionary assessments, repeated function scores, actual deadlines, failures and receipt. Keep later service periods for chronological validation. The synthetic results cannot establish what a clinic can deliver.
3. **If another synthetic study is justified, isolate the mechanism.** Hold the first/repeat access rule fixed. Compare A, K, and one intermediate policy that enforces the same local outcome constraints as K with zero progression buffer. Add a separate trajectory-aware candidate only after specifying how early decline is valued. Use fresh seeds, predeclare which groups must be protected, and continue reporting both sides of every split. Do not use hidden recovery to allocate care or loosen the current criteria after seeing these results.

## 7. Audit trail

The study ran from detached snapshot `ecdc0cee51927623fa4d3f68afb48463512c79ab` using Python 3.9.7 and four workers. All 20 blocks completed without simulation errors. The audit checked 332 input files and seven CSV exports. A separate calculation reproduced all 810 overall and 4,320 subgroup estimates and intervals. All 69 targeted E4 through E5d tests passed, including a fresh E5c D/J replay. E4, E5, E5b and E5c records and tables still match their hashes. All results are synthetic research findings.
