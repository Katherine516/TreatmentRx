# E5b · Reassessment with a progression constraint

[Protocol](../docs/STUDY_E5B_DEVELOPMENT_PROTOCOL_20261212.md) · [Results](../docs/STUDY_E5B_DEVELOPMENT_RESULTS_20261212.md) · [Audit](../docs/e5b/audit.json) · [Data feasibility](../docs/E5B_WORKFLOW_DATA_20261212.md)

## Reproduce the development comparison

From the repository root use Python 3.9 and the terminal-research dependencies recorded in the audit. Keep the original E4 and E5 sources and results in place. Choose an unused destination. For an interrupted run only, repeat the run command with `--resume`. Analysis requires the completed manifest. The optional figure needs Matplotlib.

```bash
export PYTHONPATH=src:breast_patient_agent
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OUT=artifacts/study-e5b-reproduction
python3 -m e5b.run --jobs 4 --output "$OUT"
python3 -m e5b_analysis.report "$OUT" "$OUT/report"
python3 -m e5b_analysis.figure "$OUT/report"
```

The detached experiment snapshot contains the simulation and protocol. Use the completed checkout for analysis. Compare the CSV digests with the archived audit. The launch and finish times vary by run. All synthetic comparisons work offline.

## Implementation

- [forecast.py](forecast.py) computes expected net B24 and advanced disease under each current information choice. The backward recursion averages future D selection rates by report age over the S3 observation process. Later decisions in the simulation use each policy's actual current history.
- [queue.py](queue.py) reserves the highest predicted progression reductions and swaps unreserved slots if needed. It supplies a binary priority to the unchanged E5 ranking hook, which fills exactly those slots. Only G uses the original G score. The rolling variant uses consecutive, equally sized groups of iid arrivals on a common clock. All patient scores are row-local. Each allocation sees only its window. There is no borrowing or simulated congestion.
- [experiment.py](experiment.py) pairs the arms using the [E5 patient engine](../e5/patient.py). The treatment rule, acceptance, receipt, physiological transitions and service parameters remain fixed. These adapters have no serving entry point.
- [run.py](run.py) checks input hashes and resumes compatible incomplete runs. [report.py](../e5b_analysis/report.py) verifies records, counts, group sums, service charges and predicted constraints, then exports tables.

## Reading the data

An arm suffix is the cohort budget divided by the initial cohort size. The same patient can receive several reassessments. A has no requests. Policy and visit counts are per starting patient. Contrast and subgroup rows subtract the named reference. Positive advanced disease is unfavorable. The zero-function sensitivity uses a lower bound of zero. Use `clears_all` for the main development decision. The legacy `passes` field excludes the additional net-benefit criterion.

Queue diagnostics sum over blocks and windows by visit. Displacement compares selected slots with D on that policy's current queue. Swaps measure additional replacements after reserving slots. Predicted gains use a common forecast for subsequent visits. Summing them across visits double counts future opportunities, so use realized paired outcomes for study conclusions.
