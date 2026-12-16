# Study E1 confirmation protocol

Frozen 12 December 2026 before generating any confirmation cohort. Simulation only. This document, the [E1 plan](TREATMENT_SELECTION_AND_TIMING_PLAN_20261212.md), the [pilot audit](e1_pilot/audit.json) and the machine manifest define revision 1. The manifest fixes source and dependency hashes, label-to-seed assignments, estimands, checks and reporting rules. No clinical workflow changes.

## Scope and separation

Run exactly 100 fresh independent usual-care training cohorts of 1,000 S1 patients each. The pilot's 20 fits and three verification fixtures contribute no observations. The protocol sizing formula gave raw counts 1 and 80, with a floor of 100. Target resolution is 0.001 B24, an engineering quantity. Do not re-estimate sample size, inspect interim performance to stop, substitute failed blocks, or select hypotheses by observed direction. The larger sensitivity studies at other training sizes or care settings are separate experiments.

Use the namespace `e1-confirm-v1`, master seed 2026121201 and labels 000 to 099. Check unique derived seeds and separation from the pilot, its twin checks and Study D training cohorts. Evaluation uses the exact S1 population distribution and all reachable histories, with no evaluation sample. Use an independent cohort-resampling seed 2026121202. Retain the native estimator's fixed bootstrap setting (seed 17, 100 ordinary trajectory draws) as in development. This is separate from the 5,000 paired resamples for uncertainty across training cohorts.

## Fixed intervention

Use the unchanged pilot agent, four learners, cross-validation weight grid, ordinary bootstrap, calibration error at most 0.05, support at least 10, induction threshold 0.02, 90% clinician acceptance, usual care fallback, full patient adherence and no within-evaluation refit. Evaluate all arms on each fitted model, recomputing their downstream histories. Keep review and blocked states silent in the six factorial arms. S-full uses every two-option visit, independent of fit support. The simple selector intensifies exactly when disease is active. O is the same-information, perfect-execution upper bound.

- LG and SG use the native decision to speak with learned and simple actions respectively.
- LR and SR offer independently of current state within each eligible visit number at that fit's LG conditional rates. If no visits are eligible, use zero. Preserve no-advice fits.
- LA and SA always speak on shared eligibility. Retain U and S-full. Also report the Study D controls, own-rate SR, quarter-rate controls and separately workload-matched random policies. Report unmatched cases without imputing them. Revalue the six cells at acceptance 0.5, 0.7 and 1.0 with recalibrated rates.
- B24 is terminal function divided by three, multiplied by 1, 0.5 or 0 for controlled, active or advanced disease. Keep advanced branches for secondary outcomes. No real treatment or safety inference.

## Primary analysis

For each fit take the exact population mean difference in B24. Use only the 100 fresh paired differences.

| Primary question | Direction favoring the agent |
|---|---|
| Does learned selection help at the native gate? | LG minus SG > 0 |
| Does native timing help with the learned action? | LG minus LR > 0 |

Report mean, SD, SE, two-sided paired t intervals with 99 degrees of freedom and 97.5% coverage for each (Bonferroni family error 0.05), corresponding two-sided p and adjusted p, positive / tied / negative counts at tolerance 1e−10, and 97.5% percentile bootstrap intervals with paired fit resampling. A lower t bound above zero supports a positive contribution. An upper bound below zero supports a negative contribution. Otherwise report inconclusive, never equivalence. SD below 1e−12 requires structural review. Flag absolute estimates below 0.001 as small. Do not add the two primary differences.

## Mandatory descriptive results

Show the [pilot](STUDY_E1_DEVELOPMENT_PILOT_20261212.md) alongside independent confirmation and differences of estimates without pooling. Include the interaction, selection under random timing and always speaking, timing under simple actions, cost of withholding advice and comparisons against U and S-full. Include ties and gated leader disagreement as summed expected disagreement counts divided by summed offer counts. Report monthly one-visit effects on fixed U histories and conditional speech rates, expected offers and acceptances, coupled order changes, month-24 status and function, and declines.

Report the share of fits below each reference by more than 1e−9 and class weight with expected loss of at least 0.01 against U and S-full. Show mean, 95th percentile, maximum and worst class loss and class weight. Stratify by age, fitness, comorbidity, susceptibility and recovery. Hidden traits are evaluator-only. Retain any downside deterioration and all unfavorable comparisons. S-full remains the practical reference when no advice limit is justified.

## Integrity and decision

Verify the development audit, three independent patient-loop checks and unchanged simulation and decision sources before freeze. Check source identity and configuration at launch and completion. Persist a hashed record per paired block and time each fit. Require all 100 distinct prespecified cohorts, finite values, all 100 bootstrap draws, native snapshots for all 9,920 keys, rate, feasibility, mass, decomposition and benchmark checks from the pilot. Compare class values to the scalar evaluator on indices 0, 49 and 99. Each worker may cache the deterministic exact tree. Atomic checkpointing permits identical-seed resumption of interrupted tasks only. Preserve any failure evidence. Unresolved failures or integrity mismatches prevent confirmatory claims.

If only timing is supported, investigate a simpler gate with the simple action. If selection helps, test portability to a different learner library. If neither helps or disagreement remains rare, preserve S1 and design a separate observation-quality experiment. Do not tune S1 to favor learning. A claim about the practical system also requires comparison to unrestricted advice and an explicit rationale for a workload constraint.
