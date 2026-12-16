# E5 · Adaptive reassessment

[Development protocol](../docs/STUDY_E5_DEVELOPMENT_PROTOCOL_20261212.md) · [Results](../docs/STUDY_E5_DEVELOPMENT_RESULTS_20261212.md) · [Audit](../docs/e5/audit.json)

E5 is an isolated research adapter, outside clinical serving. It reuses E4's synthetic population and observable history. The completed [E4 study](../docs/STUDY_E4_DEVELOPMENT_RESULTS_20261212.md) is preserved, including its unsuccessful hypotheses. E5 evaluates information acquisition with a fixed treatment rule.

## Reproduce

Use the repository's Python 3.9 terminal-research dependencies and run from the repository root. Use a fresh output path and the same archived E4 inputs. The optional figure can be rendered separately under a Python environment with matplotlib.

```bash
export PYTHONPATH=src:breast_patient_agent
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OUT=artifacts/study-e5-reproduction
python3 -m e5.run --output "$OUT" --jobs 4
python3 -m e5_analysis.report "$OUT" "$OUT/export"
python3 -m e5_analysis.figure "$OUT/export"
```

The original study output is in `artifacts/study-e5-dev-v1`. To audit without fitting, pass that directory and a new export destination to `e5_analysis.report`. Completed study directories reject reuse. An interrupted job can resume using `--resume` with the same directory and input identity. Record failures remain in the errors folder.

The isolated E5 launch snapshot is `c89a5d1`. The report and developer guide are separate from the run inputs. The E4 completion snapshot is `290a85c`, referenced locally by `codex/study-e4-completed-20261212`. The current checkout contains the study files and audit exports for both studies.

## Implementation map

- [policy.py](policy.py) ranks eligible reports with a random tie-break. E uses the Bayesian variance of active disease. F estimates the probability that a successful result would change the order, accounting for clinician behavior, observation errors and service failures. G fits a small transition model from the first two reconciled training intervals. Expected values integrate both possible current disease states, result errors and failures, extra progression risk, and the usual-care fallback. G's later visits assume timely simple advice, an approximation to the deployed reassessment pathway. The ranker never reads evaluator truth.
- [patient.py](patient.py) supplies paired service draws, eligibility and pre-request observations. The previous order's waiting time changes the effective period in which a new state could have appeared. A failed result leaves the prior report intact unless the disease becomes advanced. The same clinician uniforms are used for the current visit's changed-order diagnostic. Exposure follows the order. The next scheduled state is then sampled using the original E4 physiology.
- [experiment.py](experiment.py) creates 20 independent training and assessment pairs and compares five service scenarios. The random stop control replays each G-stop visit count using its own histories. Each arm competes for a quota across its own batch of patients at the same visit. There is no patient-specific request cap.
- [run.py](run.py) records inputs and validates source and output hashes. [report.py](../e5_analysis/report.py) verifies paired blocks, controls, class totals and service flows before exporting the tables. [figure.py](../e5_analysis/figure.py) reads only the aggregate contrast CSV.

## Reading the tables

- [policies.csv](../docs/e5/policies.csv) contains outcomes and counts per starting patient. For example, G-1.0 means one request per starting patient allocated across three return visits. B means every stale eligible report under the named service. The instant B arm is the free, perfect reference. The field `ideal_share` divides the mean B24 gain by that reference's mean gain. The field `double_cost` is the total score after doubling charges.
- [contrasts.csv](../docs/e5/contrasts.csv) reports the first named arm minus its reference. Positive advanced-disease change is unfavorable. [screen.csv](../docs/e5/screen.csv) includes `passes` for the E4 outcome criteria and `clears_all` for those criteria plus the E5 net-benefit requirement. For the primary comparison check both A and C-1.0.
- [cohorts.csv](../docs/e5/cohorts.csv) gives one aggregate row per service, arm and independent seed. [visits.csv](../docs/e5/visits.csv) gives mean counts per starting patient by visit. The `during_wait` count is separate from both completed and failed requests. [subgroups.csv](../docs/e5/subgroups.csv) uses each service's no-request A as the reference. Each patient contributes to multiple overlapping subgroup summaries.
