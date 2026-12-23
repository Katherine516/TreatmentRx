# Study E5h · Protect the month-12 reassessment decision

13 December 2026 · Synthetic development only · Recorded before launch

[Study E5g](STUDY_E5G_DEVELOPMENT_RESULTS_20261212.md) implicated the month-12 switch from E5e (T) to E5f (F) in excess late declines. Test whether preserving T's predicted prevention at that visit retains a net gain without that excess. No real clinical workflow or confirmatory claims are involved.

## Design

Use 20 independent synthetic blocks. Train only on 1,000 S3 histories at seed 121212000 + 1,000 × block (0–19). Assess 10,000 separate histories per block at the next seed. Share patients and draws across policies. Keep E5g's physiology, treatment decisions, receipt, burden charges, observation schedule and six services, including ten deadline windows in rolling. Each arm receives 1,667 / 1,667 / 1,666 reassessment requests at months 6 / 12 / 18. Compare on these new patients only.

| Arm | Month 6 | Month 12 | Month 18 |
|---|---|---|---|
| D | Oldest reports | Oldest reports | Oldest reports |
| K | E5d | E5d | E5d |
| E | E5f | E5e | E5e |
| F | E5f | E5f | E5e |
| H | E5f | Protected E5f | E5e |

Recompute T on H's own visible window. Within each eligible age, comorbidity, baseline fitness and prior-request cell preserve the local D quota. Require predicted advanced-disease reduction at least the original K buffer, nonnegative mean function gain and sustained-decline prevention at least max(0, T's predicted gain). Retain T unless an independently verified whole-patient assignment strictly improves predicted net B24 over T. Preserve T on ties and inconclusive searches without an improved witness, including its D fallback. Never relax constraints in a replacement. Use E5g's solver and tolerance (1e−10), 16 nodes, 1% relative gap and exhaustive verification for unresolved searches with at most 5,000 assignments. Distinguish positive feasibility, strict improvement, grid retention, D fallbacks and unresolved searches. Record reassigned slots. A local forecast guard does not guarantee realized patient protection.

## Outcomes and decision

Primary qualification comparison is base H − D with all E5g thresholds unchanged. Require upper 95% bounds ≤ 0 for advanced disease and sustained decline, lower bounds ≥ 0 for mean terminal function, > 0 for raw B24 and > 0.001 for net B24. All ten marginal raw B24 mean changes must exceed −0.01. Each of six observed subgroup levels requires advanced upper ≤ 0 and request and reach lower ≥ −0.01. Report hidden attributes and intersections only in evaluation. Hold confirmation on failure. No threshold selection from this experiment.

Mechanism contrasts are H − E (incremental benefit and protection), H − F (price and benefit of the guard) and F − E (replication of the unprotected switch). Report H − K and every policy against D. Seek positive net lower bound and nonpositive sustained-decline upper bound against E, plus fewer sustained declines against F. Report differences and uncertainty without treating an interval containing zero as equivalence. Use two-sided paired t intervals on 20 equally weighted block differences without multiplicity adjustment. Report first sustained decline at 12, 18 and 24 months, test for shifts between visits, and include depth, repeated decline, recovery and progression timing. Death, cure and continuous time below baseline are not inferred.

## Month-18 continuation diagnostic

Require identical month-6 actions and patient states through the month-12 assessment for E, F and H. Compare the common-queue month-12 score differences with realized outcomes. The forecast uses oldest-first request probabilities estimated from training by report age. For each arm, replay its own first two actions and replace T at month 18 with actual oldest-first selection under the same quotas and draws. Verify equal states through month 18 and equal first events through month 18. Compare T versus D assignments, including expected requests from the age model and prior-request status. Report the change in H − E, H − F and F − E when switching the continuation from D to T. Stratify paired outcomes by common month-6 request status. For allocation descriptions alone use prior requests through month 12. This sensitivity analysis does not exactly reproduce the probability model or establish individual calibration. It cannot change the primary rule.
