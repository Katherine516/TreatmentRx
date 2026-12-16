# Study E5c · Better mean function, unresolved progression

**12 December 2026 · Completed synthetic development experiment · Primary screen failed**

**Keep oldest reports first (D) as the research reference at both capacities.** Under a fixed 0.5 requests per starting patient, the new joint policy J improved average function and burden-adjusted benefit. The interval for advanced disease still included an increase. This leaves a reason to investigate J, with no basis for a confirmation launch. The original [E5b outcomes](STUDY_E5B_DEVELOPMENT_RESULTS_20261212.md) stand, including the failure at 1.0. That capacity was not rerun.

[Three decisions for the professor](STUDY_E5B_DECISIONS_20261212.md) · [Development protocol](STUDY_E5C_DEVELOPMENT_PROTOCOL_20261212.md) · [Reproduction and site audit](../e5c/README.md) · [Verification record](e5c/audit.json)

## 1. How the decision changed the agents

The treatment rule stayed fixed. The queue uses released reports, prior reconciled disease states, observed function and previous treatment. J estimates the effect of requesting an assessment now on net benefit, later progression and function through month 24, allowing later reassessment. A person can still lose or regain function after simulated progression. The forecast approximates that period using the learned active-disease function transition under a standard order. This extrapolation and the assumed future oldest-first policy are sources of model error.

J compares 91 rankings on the same visible queue and keeps the largest predicted net gain with no predicted increase in progression or loss of function relative to D. If none improves on D, it uses D. P remains the original E5b policy with its reserve and progression constraint. Every policy received the same number of opportunities per cohort at each return visit (1,667, 1,667 and 1,666). Patient trajectories were replayed with common draws and identical service assumptions. Only the evaluator observed latent traits.

Across 60 base queues J used the D fallback eight times. Its selected patients differed from D on 33,945 of 100,000 slots evaluated on J's histories. This is a local comparison. The two policies' subsequent patient histories can differ. All predicted constraints were met. Realized outcomes determine advancement.

## 2. Primary results against D

Twenty new independent blocks each used 1,000 simulated training histories and 10,000 new assessment histories. The intervals below are paired 95% t intervals across the 20 blocks. D's mean advanced-disease share was 8.7735%, mean function was 2.275325 and net B24 was 0.618529. Lower advanced disease and higher values of the other measures are favorable. Net B24 deducts request, extra-visit and waiting charges from the disease and function composite.

| Difference at month 24 | J minus D, primary | P minus D, secondary | Required bound for J |
|---|---:|---:|---|
| Advanced disease, percentage points | −0.0365 [−0.0783, **+0.0053**] | −0.1060 [−0.1402, −0.0718] | Upper ≤ 0 **missed** |
| Mean function, 0–3 | +0.003875 [+0.002563, +0.005187] | −0.001755 [−0.003055, −0.000455] | Lower ≥ 0 met |
| Raw B24 | +0.002099 [+0.001633, +0.002566] | +0.000825 [+0.000259, +0.001391] | Lower > 0 met |
| Net B24 | +0.002098 [+0.001632, +0.002565] | +0.000825 [+0.000260, +0.001390] | Lower > 0.001 met |
| Worst of ten subgroup mean B24 differences | +0.001304 | −0.000174 | Mean > −0.01 met |

J improved net B24 in all 20 cohorts. Its advanced-disease share was 8.7370%, amounting to 73 fewer advanced outcomes across 200,000 paired simulated patients. Nine cohorts had more advanced outcomes under J. The average may be favorable, but the study cannot rule out an increase. P showed a clearer reduction in progression while missing the new function and net criteria. The policies trade different outcomes against one another.

J's net interval cleared 0, 0.0005 and 0.001. It missed 0.002. Allowing the previous 0.05 function loss would not change J's primary failure. In sensitivity analyses J passed all criteria under instant, slow and high-hazard services. It missed progression under base, no added hazard and ten sequential deadline windows. The last scenario's advanced-disease difference was −0.0305 percentage points [−0.0709, +0.0099]. The scenarios use the same underlying cohorts and cannot be counted as independent replications.

[All paired intervals](e5c/contrasts.csv) · [Decision thresholds](e5c/screen.csv) · [Absolute results](e5c/policies.csv) · [Queue diagnostics](e5c/queues.csv) · [Per-cohort aggregates](e5c/cohorts.csv)

## 3. Who may lose despite the average improvement?

In paired trajectories, 1.901% finished with lower function under J than under D and 2.201% finished higher. The rest were unchanged. Deterioration from each person's own starting function occurred in 36.5695% under J and 36.5030% under D, a difference of +0.0665 percentage points [−0.0278, +0.1608]. Mean preservation does not ensure fewer people deteriorate. The paired trajectories depend on the simulator's common random draws. [Function transition counts](e5c/function_pairs.csv)

J reached 40.99% of starting patients at least once, versus 41.85% under D. Both averaged 3.5 waiting days per starting patient. Under J, 0.0335% of starting patients progressed during a wait versus 0.0360% for D. Several groups received fewer slots despite positive mean B24 differences.

| Group | Requests per person, J − D | Advanced disease, percentage points [exploratory 95% interval] |
|---|---:|---:|
| Comorbidity present | −0.0528 | +0.0986 [−0.0015, +0.1987] |
| Lower fitness | −0.0344 | +0.0618 [+0.0080, +0.1156] |
| Slow recovery | −0.0441 | +0.0858 [+0.0413, +0.1304] |

These intervals were added after inspecting the subgroup means. The groups overlap and there is no multiplicity correction. The comorbidity estimate includes zero. Lower fitness and slow recovery warrant specific follow-up. A difference in access cannot by itself explain a difference in disease outcome. Slow recovery is a hidden simulator trait and must stay out of the queue.

[All group means](e5c/groups.csv) · [Post hoc intervals for all groups](e5c/exploratory/group_intervals.csv)

## 4. Why confirmation stays on hold

If the observed J effects and paired standard deviations held exactly, a noncentral t calculation would require approximately 6 simulated cohorts for raw B24, 11 for function, 15 for net B24 and **95 for progression**. The calculation targets 97.5% power for each of the four interval requirements, giving a conservative joint target of at least 90% under the model. It omits subgroup assurance and uncertainty in the development estimates. At half the observed progression effect the estimate rises to 371 cohorts. P's mean function and net effects are already on the unfavorable side of the new thresholds. More precision around those values would not fix them.

These are conditional simulation diagnostics. They do not specify a clinical sample size or authorize a 95-cohort run. The proposed 0.001 hurdle is an engineering convention. The [planning table](e5c/planning.csv) and [post hoc effect sensitivity](e5c/exploratory/progression_precision.csv) show how dependent the numbers are on the assumed effect.

**Next move.** First verify whether the proposed single-site response review has a real discretionary queue and a shared decision clock. The [workflow audit](../e5c/README.md#local-workflow-timing-audit) was exercised only with fictional data. Independently agree on the function measure, minimum worthwhile benefit and subgroup progression requirements. Before any new experiment, specify a comparison that protects access for observable groups and tests subgroup progression directly. Recalibrate service assumptions on one period and replay a later period. Leave the historical thresholds and results unchanged.

## 5. Reproducibility

The experiment ran from detached snapshot `766f1f298a31663f5f48ed54d8ac7bf7fb8a2703` with Python 3.9.7 and three workers. All 20 blocks finished without simulation errors. The analysis reader was corrected to use the stored order for J windows. No simulation records, criteria or policies were changed after launch. The audit checked 309 inputs, record hashes, equal quotas, predicted constraints, trajectory counts, group totals and net accounting. All 58 targeted tests for E4 through E5c passed with runtime warnings treated as errors. The earlier studies remain separate. No external patient data were used to fit this study.
