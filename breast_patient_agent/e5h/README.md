# Study E5h · Protected optimization at month 12

[Protocol](../docs/STUDY_E5H_DEVELOPMENT_PROTOCOL_20261213.md) · [Study report](../docs/STUDY_E5H_DEVELOPMENT_RESULTS_20261213.md) · [Audit](../docs/e5h/audit.json)

This is a standalone synthetic patient-agent experiment. It changes reassessment decisions and adds an evaluator-only continuation comparison. Clinical serving and the simulated treatment rule remain unchanged.

## Reproduce

Use the Python and library versions in the audit. Start from a completed checkout with the archived E5g launch, completion manifest and 20 raw blocks. Their original timestamps enter file hashes. Use an unused output directory. Only interrupted runs with matching inputs and predecessor accept `--resume`. The optional chart requires Matplotlib.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OLD=artifacts/study-e5g-dev-v1
DEV=artifacts/e5h-dev-copy
python3 -W error::RuntimeWarning -m e5h.run --archive "$OLD" --output "$DEV" --jobs 7
python3 -m e5h_analysis.report "$DEV" "$DEV/report" "$OLD"
python3 -m e5h_analysis.figure "$DEV/report"
```

[Runner](run.py) verifies the predecessor and locked inputs. [Simulation](experiment.py) pairs patients within blocks. [Audit checks](../e5h_analysis/audit.py) verify hashes, quotas, common histories, strata and outcome identities. [Analysis](../e5h_analysis/report.py) exports 12 CSVs and their hashes. The [chart](../e5h_analysis/figure.py) uses the contrast table.

## Reading the exports

D uses oldest reports first and K uses E5d. E, F and H share F's month-6 decision and the exact same history through the month-12 assessment. Only their month-12 rules differ. E applies E5e (T), F applies E5f and H uses the [protected policy](policy.py). Each applies T to its own later waiting list.

- [Searches](../docs/e5h/searches.csv) cover flexible month-12 cells in H. `t_net` and `t_prevention` are T's predicted net gain and sustained-decline prevention relative to local D. `progression` is the original E5d buffer. `prevention` is the required prevention target. `actual_*` in this file refers to forecasts of the selected assignment. A feasible solution can be T itself. `improved` requires a strict net increase. `swaps` counts replacement recipients relative to T.
- [Protection summary](../docs/e5h/protection.csv) partitions cells by whether T's prevention gain exceeds 1e−10. The [queues](../docs/e5h/queues.csv) count displaced slots relative to local D. A grid fallback and a final fallback can differ. The [forecast check](../docs/e5h/forecast.csv) compares the month-12 predicted difference against the realized policy difference. Gap means realized minus predicted.
- [Continuation diagnostic](continuation.py) reruns the same two prior decisions, substituting actual D for T only at month 18. In [continuation estimates](../docs/e5h/continuation.csv), `month18=T-D` is the change in a paired policy contrast between these two follow-ups. Groups use the common request status at month 6. The [allocation table](../docs/e5h/allocation.csv) instead describes any previous request through month 12, which can depend on policy. It separates missing from observed 180-day-old reports. Expected requests apply the age-specific training probabilities to assessed eligible counts without quota normalization. Oldest and actual are quota-constrained D and T counts. Overlap counts people selected by both.
- [Policies](../docs/e5h/policies.csv) and [cohorts](../docs/e5h/cohorts.csv) report absolute means. [Contrasts](../docs/e5h/contrasts.csv), [observed levels](../docs/e5h/observed.csv) and [all groups](../docs/e5h/groups.csv) subtract the named reference within block. Multiply probability changes by 10,000 for event differences per 10,000 starters. [Decision table](../docs/e5h/screen.csv) compares every policy with D. See [E5g definitions](../e5g/README.md) for longitudinal measures and [E5d definitions](../e5d/README.md) for population groups.
