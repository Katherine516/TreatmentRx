# Study E5e · Fewer sustained declines, weaker disease control than E5d

**12 December 2026 · Completed synthetic development study · Primary criteria missed**

**Keep oldest reports first (D) as the research reference.** E5e's trajectory policy T produced fewer sustained declines than E5c and E5d in every new cohort. Compared with E5d, T produced 443 fewer sustained declines and 116 more advanced-disease outcomes among 200,000 paired simulated histories. These outcomes can occur in the same person and have different consequences. They should not be subtracted from one another. The next study should investigate where the current search for feasible allocations fails, especially at the first two return visits. Hold confirmation.

[Buffer protocol](STUDY_E5E_BUFFER_PROTOCOL_20261212.md) · [Trajectory protocol](STUDY_E5E_DEVELOPMENT_PROTOCOL_20261212.md) · [Code and reproduction](../e5e/README.md) · [Audit](e5e/audit.json)

## 1. How to interpret this comparison

Each of 20 new independent blocks used 1,000 usual-care training records and 10,000 separate patient agents. All policies used the same starting patients and underlying random draws in a block. The service budget was 1,667, 1,667 and 1,666 attempts per cohort at months 6, 12 and 18. Each policy therefore made 100,000 requests across 200,000 simulated histories in each scenario. Treatment rules, physiology and receipt assumptions stayed fixed.

We reran [E5c](STUDY_E5C_DEVELOPMENT_RESULTS_20261212.md) and [E5d](STUDY_E5D_DEVELOPMENT_RESULTS_20261212.md) on the new patients. All estimated differences below use these paired runs. The earlier studies retain their own findings, including missed hypotheses. Intervals are unadjusted two-sided 95% t intervals on 20 block differences. The six service scenarios reuse the same blocks.

**Sustained decline** means at least two consecutive follow-ups below the person's baseline function. Each person counts once, even after recovery. This definition captures a pair of observations. It cannot establish continuous impairment between visits. A function score of zero at baseline leaves no possibility of further measured decline.

| Policy | What it changes | Sustained decline | Advanced at month 24 | Mean function | Net B24 | Reached at least once |
|---|---|---:|---:|---:|---:|---:|
| D | Oldest first | 32.7730% | 8.7325% | 2.281090 | 0.619665 | 41.9145% |
| J | E5c whole-queue ranking | 32.8570% | 8.6950% | 2.284465 | 0.621775 | 40.9210% |
| A | Preserves local first and repeat slots | 32.8275% | 8.7080% | 2.284945 | 0.621773 | 41.9585% |
| Z | Adds local constraints with zero buffer | 32.8550% | 8.6840% | 2.283885 | 0.621495 | 41.9595% |
| K | E5d, adds the 25% progression buffer | 32.8790% | 8.6655% | 2.282975 | 0.621336 | 41.9465% |
| T | E5e, adds the trajectory forecast and constraint | **32.6575%** | 8.7235% | 2.282500 | 0.620569 | 41.9925% |

![E5e paired comparison of sustained decline, progression, mean function and net benefit](e5e/comparison.png)

[Absolute means](e5e/policies.csv) · [All paired estimates](e5e/contrasts.csv) · [Cohort records](e5e/cohorts.csv)

## 2. Part 1 · What did the 25% buffer do?

K and Z use the same 91 rankings, access counts, forecasts, local function and progression requirements and tie draws. K additionally requires at least a quarter of the best feasible predicted progression reduction before maximizing net benefit. The buffer changed who was selected in 156 of 800 flexible allocation cells when evaluated on Z's base-service histories. The full trajectories then evolved independently.

| Paired outcome | K minus Z [95% interval] |
|---|---:|
| Advanced disease, percentage points | **−0.0185** [−0.0281, −0.0089] |
| Sustained decline, percentage points | **+0.0240** [+0.0064, +0.0416] |
| Mean function | −0.000910 [−0.001280, −0.000540] |
| Net B24 | −0.000158 [−0.000262, −0.000054] |

Adding the buffer yielded 37 fewer advanced outcomes and 48 more sustained declines. Removing it would give up a reproducible disease-control advantage in this simulation. It would also leave most of the functional problem unresolved. Relative to A, Z changed advanced disease by −0.0240 percentage points [−0.0494, +0.0014] and sustained decline by +0.0275 [−0.0178, +0.0728]. Those differences remain uncertain.

## 3. Part 2 · Did directly forecasting the event help?

T estimates how much a new assessment might reduce the chance of two consecutive low-function visits by month 24. It uses prior observed function, the current report and estimated later reassessment behavior. If a qualifying pair has already occurred, prevention of that event receives no further credit. Recovery thereafter still contributes to mean function and B24. Advanced disease remains absorbing for disease status, while the model approximates subsequent functional changes with the learned active-disease standard-order transition.

Within each age, comorbidity, fitness and prior-request cell, T keeps K's original predicted progression target for any changed allocation and adds two sets of rankings weighted toward preventing sustained decline. A change must improve predicted net benefit without worsening predicted function or sustained decline. If these conditions cannot be met, T uses D's assignments for that cell. Consequently, the T versus K comparison includes the changed ranking options, the additional constraint and the resulting fallbacks.

| Outcome, T minus reference | D, oldest first | J, E5c | K, E5d |
|---|---:|---:|---:|
| Sustained decline, pp | −0.1155 [−0.1614, −0.0696] | −0.1995 [−0.2581, −0.1409] | −0.2215 [−0.2794, −0.1636] |
| Advanced disease, pp | −0.0090 [−0.0312, +0.0132] | +0.0285 [+0.0008, +0.0562] | +0.0580 [+0.0338, +0.0822] |
| Mean function | +0.001410 [+0.000627, +0.002193] | −0.001965 [−0.002823, −0.001107] | −0.000475 [−0.001452, +0.000502] |
| Net B24 | +0.000904 [+0.000607, +0.001201] | −0.001206 [−0.001548, −0.000865] | −0.000767 [−0.001054, −0.000481] |
| Reached at least once, pp | +0.0780 [+0.0339, +0.1221] | +1.0715 [+0.9113, +1.2317] | +0.0460 [−0.0381, +0.1301] |

pp means percentage points. T reduced sustained decline in 18 of 20 blocks versus D and in all 20 versus both J and K. Against Z, T reduced sustained decline by 0.1975 pp and increased advanced disease by 0.0395 pp. J and K both cleared the overall progression and net benefit checks against D on these fresh seeds. Both missed the observed subgroup progression requirement and the new sustained-decline criterion. This does not revise their historical results.

### Timing matters

| First qualifying pair completed | T vs D, difference in count | T vs K, difference in count |
|---|---:|---:|
| Month 12 | −18 | +102 |
| Month 18 | −56 | −300 |
| Month 24 | −157 | −245 |
| **Ever by month 24** | **−231** | **−443** |

The improvement over K accumulated later, following more early events. Fewer first events late can partly reflect who has already experienced one. These counts use all starters as the denominator. They are not conditional risks. At month 24 alone, 36.1610% of T histories were below baseline versus 36.0755% under D, an increase of 0.0855 pp [+0.0184, +0.1526]. Fewer sustained episodes and better mean terminal function therefore coexist with 171 more people below baseline at the last visit.

## 4. Advancement and subgroup checks

| Primary base T minus D criterion | Decision |
|---|---|
| Sustained decline upper bound ≤ 0 | Pass, upper −0.0696 pp |
| Advanced disease upper bound ≤ 0 | **Miss**, upper +0.0132 pp |
| Mean function and raw B24 lower bounds | Pass, +0.000627 and +0.000607 |
| Net B24 lower bound > 0.001 | **Miss**, lower +0.000607. The point estimate also fell short |
| Ten marginal B24 differences > −0.01 | Pass |
| Six observed progression upper bounds ≤ 0 | **Miss**, one of six passed |
| Requests and reach for all six observed levels | Pass, all within the allowed loss of 0.01 per starter |

Only the comorbidity-present group ruled out an increase in progression versus D. The lower-fitness group's progression estimate was +0.0090 pp [−0.0133, +0.0313]. Among patients with latent slow recovery, T reduced sustained decline by 0.1040 pp [−0.1697, −0.0383] but increased progression by 0.0384 pp [+0.0136, +0.0631]. This is a diagnostic signal. Slow recovery and susceptibility were visible only to the evaluator. Subgroup analyses overlap and are exploratory.

Across all six service scenarios T cleared the sustained-decline and access criteria. It missed overall progression, subgroup progression and net benefit in every scenario. Reductions in sustained decline versus D ranged from 0.0770 pp in sequential windows to 0.1185 pp without added waiting hazard. No tested policy passed every E5e criterion.

[Full screen](e5e/screen.csv) · [Observed levels](e5e/observed.csv) · [All groups and intersections](e5e/groups.csv)

## 5. What to investigate next

**Prioritize a feasibility analysis of the early decisions before a larger study.** T retained D in 238 of 800 flexible cells and used an added ranking in 337 cells. The progression target was positive in 676 cells. In 177 of those, the candidate search returned D instead, forgoing the extra progression buffer. The forecast constraints apply locally and are approximate.

A [post hoc breakdown](e5e/exploratory/fallback.csv) found that those 177 cells contained 32,188 of the 100,000 allocated slots. Of these, 20,654 slots were at month 6, 11,457 at month 12 and just 77 at month 18. This counts slots in affected cells, not patients who would necessarily have changed assignments. The pattern suggests where to investigate. It does not establish why progression changed.

1. **Separate search limitations from incompatible goals.** On development queues only, compare the current 273 rankings with a constrained optimization over feasible patient selections within each cell. Hold first and repeat slot counts, the progression target and function constraints fixed. Use a continuous relaxation as a bound and verify integer feasibility on a representative set. Record which conditions prevent an allocation. If more feasible assignments exist, replay the resulting policy on fresh cohorts before claiming improvement.
2. **Check whether the outcome matches patient priorities.** Review the early excess versus K, isolated deterioration at the final visit and the failure to reward recovery after a first event in the prevention score. Consider duration below baseline, severity and recovery as separate outcomes. Agree on acceptable trade-offs before changing the decision rule. The net hurdle is a synthetic benchmark.
3. **Calibrate the workflow before confirmation.** Only fictional queue examples were available. Use the [site timing audit](../e5c/README.md#local-workflow-timing-audit) alongside repeated functional assessments, treatment receipt and recovery data. Keep a later period for validation. More synthetic cohorts alone would not address the lower mean net benefit or the progression excess versus K.

## 6. Verification

The six-policy simulation ran from detached snapshot `2bcefcd5c76f52bcf81740437f47d803863afe46` with Python 3.9.7 and four workers. All 20 blocks completed without simulation errors. The [audit](e5e/audit.json) covers 354 inputs, record checksums, exact quotas, forecast constraints, first-event accounting, access and seven CSV tables. The [queue diagnostics](e5e/queues.csv) retain local decisions separately from realized effects. All 79 targeted E4–E5e tests passed, including exact D, J, A and K replay on an independent fixture. No confirmation or clinical deployment was launched.
