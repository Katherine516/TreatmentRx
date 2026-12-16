# Study E4 · Developer guide

[Development protocol](../docs/STUDY_E4_DEVELOPMENT_PROTOCOL_20261212.md) · [Results and interpretation](../docs/STUDY_E4_DEVELOPMENT_RESULTS_20261212.md) · [Aggregate data](../docs/e4/)

E4 is an opt-in patient-agent and TreatmentRx experiment, outside clinical serving. No real cases are included. E1 and the earlier development code are imported without changes. The experiment uses the repository's Python 3.9 terminal-research extras. Run from the repository root.

## Reproduce

```bash
export PYTHONPATH=src:breast_patient_agent
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m unittest discover -s breast_patient_agent/tests -p 'test_e4*.py'
OUT=artifacts/e4-reproduction
python3 -m e4.run --output "$OUT" --jobs 4
python3 -m e4_analysis.report "$OUT" "$OUT/export"
```

Use an unused directory for a new study. The original launch used the study engine at detached commit `cf109c6` and 10 workers. The analysis and tests are separate from that snapshot. Run the audit in the main checkout with the same input hashes. The original study archive is `artifacts/study-e4-dev-v1`. Completed runs reject reuse. An interrupted launch can be continued with `--resume` against its own sources, environment and seed mapping. The report checks the source hashes, record coverage, patient counts, control identities and class totals before exporting summaries. No assessment data are used to refit a policy.

## Data flow

1. [Simulation](simulation.py) samples common profiles and latent physiology across all arms. Each decision receives a `View` containing visible baseline attributes, dates, predecision reports, previous reconciliations and real receipt to date. Training uses usual-care logs. All evaluations give advice on every two-option visit. Patients can decline intensification in the secondary choice analysis.
2. [State estimation](belief.py) uses the probability of an active state. The observed age of the report is the time from assessment to decision. A report delayed by 30 days can still be accurate. Given a change in a 180-day interval, its chance of preceding the change is 30/180. For a missing report the last reconciled state is used. Entry, advanced disease and timely measurements need no inference. The estimated transition table comes from two completed intervals, independently inside each fit. The known comparator marginalizes over the possible sensitivity strata. The logistic classifier is an additional prediction diagnostic.
3. [Selection](policy.py) fits the existing 11-learner library and loss weights to logged propensities, omitting forced actions from the contrast loss. The filter supplies a soft active indicator to the learned and known-model versions. The simple filtered policy uses a 0.5 threshold. The guard separately estimates terminal advanced disease and function for each order under a simple-advice continuation. It can return the simple action in place of the model's proposal. This fallback still counts as advice.
4. [Evaluation](experiment.py) compares policies on shared draws. State prediction is measured on A's eligible return visits. Regret is the expected B24 lost by a proposed action relative to a hypothetical evaluator that knows true current state and traits, assumes full receipt, and continues optimally. Each arm encounters its own histories. These measures answer a different question from final benefit under actual clinician acceptance. The 256 class totals combine five binary persona attributes and eight hidden trait combinations. Small class samples can make threshold counts unstable.
5. [Analysis](../e4_analysis/report.py) computes paired differences per training block before averaging. An interval spans uncertainty across 20 blocks and includes finite assessment noise. Choice rows use their own mode-specific A reference. Fixed-age runs reuse the mixed-delay training fit. A zero-delay G changes the information available to both the clinician and the agent.

## Timestamp audit for future data

Use locally authorized, pseudonymous exports with one clinically consistent measurement type. Keep all identifying data out of the repository. Use a common relative origin per patient, with fractional days if decisions and releases occur on the same day. Supply one row per report with the first provider-visible release and one row per actual decision. Use a blank available day only if the report never became available during follow-up. Validate missing timestamps separately before interpreting pending reports. Include every decision, including those with no available assessment.

```csv
patient_key,report_key,assessment_day,available_day
p1,r1,0,1
p1,r2,30,33
```

```csv
patient_key,decision_key,decision_day
p1,v1,31
p1,v2,34
```

```bash
python3 -m e4_analysis.timestamps /local/reports.csv /local/decisions.csv
```

At day 31 only r1 is available. At day 34 the latest available assessment is r2. The audit returns counts, age bins, the fraction of decisions without an available report, and medians of age and release lag among selected reports. Multiple decisions can use a single report. A pending newer report can coexist with an available older one. The output is descriptive and never silently changes the experiment.

Before using an empirical distribution, separately check whether a day-of-decision reference assessment exists, when it becomes available, whether emergency findings are always current, and whether delays depend on health status or treatment. E4 assumes the prior decision-day result is reconciled by the next visit. If that assumption fails, a future filter needs to retain uncertainty across multiple intervals.
