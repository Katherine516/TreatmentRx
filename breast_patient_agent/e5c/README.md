# E5c · Joint progression and function constraints

[Decision memo](../docs/STUDY_E5B_DECISIONS_20261212.md) · [Protocol](../docs/STUDY_E5C_DEVELOPMENT_PROTOCOL_20261212.md) · [Findings](../docs/STUDY_E5C_DEVELOPMENT_RESULTS_20261212.md)

From the project root, use Python 3.9 with the terminal-research dependencies from the audit. Preserve the historical studies. Use an unused output directory. Only interrupted, compatible simulation runs accept `--resume`.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OUT=artifacts/study-e5c-replay
python3 -m e5c.run --output "$OUT" --jobs 3
python3 -m e5c_analysis.report "$OUT" "$OUT/report"
python3 -m e5c_analysis.exploratory "$OUT" "$OUT/report/exploratory"
python3 -m e5c_analysis.workflow breast_patient_agent/e5c_analysis/example
```

The development snapshot contains the study runner and protocol. Use the completed checkout for analysis. The report checks the input hashes, output records, quotas, conditional fallback, predicted constraints, outcome distributions, subgroup totals and burden accounting. It writes to a new directory. Compare CSV hashes with [the audit](../docs/e5c/audit.json). The optional exploratory step produces separately labeled, unadjusted subgroup intervals and sensitivity to smaller progression effects.

- [Policy](policy.py) searches a fixed set of 91 weighted rankings at each cutoff. It accounts for functional change after progression. The active/standard model for that period is a modeling choice. The E5b disease and net forecasts remain unchanged.
- [Experiment](experiment.py) replays D, P and J through the E5 patient engine. Its ranking hook is named G. The hook receives binary selections made by the chosen queue. Each policy sees only released histories and preassigned ties. Paired trajectories, true disease and latent subgroup attributes are evaluation-only.
- [Report](../e5c_analysis/report.py) compares J and P separately against D. In the contrasts table, the metric named `lower` denotes the fraction with lower terminal function than under D. The column named `lower` gives the lower confidence bound. All group contrasts use D. The planning rows are endpoint-specific diagnostics and do not authorize confirmation.

## Local workflow timing audit

[Example files](../e5c_analysis/example/) contain **fictional rows**. The [audit](../e5c_analysis/workflow.py) takes a directory of three CSVs with exactly the example headers. It prints aggregate diagnostics, never launches a policy or modifies the study. Use only authorized pseudonymous data in an approved environment outside this repository. Review any small counts before sharing. Keep the same relative time origin across patients within the site. Use nonnegative integer minutes. Supply a single resource and assessment type per run.

1. **windows.csv** has a unique service window, allocation cutoff and number of available slots. Include zero-capacity and empty windows.
2. **reports.csv** has one patient and report key per original assessment, collection time and first provider-visible release. Blank visibility remains unavailable. Reconcile duplicate versions at source. Never backdate a correction. This audit considers time only.
3. **decisions.csv** has one row per patient and decision key, assigned window, arrival, latest useful result time, urgency, decision time, optional order and receipt times, and the first repeat attempt. Classify urgency at intake as urgent, mandatory or discretionary. Only the last category enters the capacity analysis. Use none, failed, pending, complete or unknown as the request status. A complete attempt needs request, collection and release times. A failed or pending attempt needs at least the request time. Leave missing counts blank. Record additional visits as a count. Reference agreement is 1 or 0 for an adjudicated result and blank otherwise. Count all attempts and report repeat attempts separately upstream when one decision has multiple requests.

Eligibility for this descriptive check requires arrival by cutoff, deadline and decision after cutoff, and no prior request for the same decision. A known request before cutoff goes into the off-window count. Only reports strictly visible before cutoff contribute to assessment age. A completed repeat counts as timely only if released before both decision and deadline. Counts of orders and confirmed receipts cover all included decisions. Timing medians use the corresponding observed links. Missing receipt is unresolved. Absent counter keys mean zero. Excess demand and unused slots are separate sums across windows assuming every in-window discretionary case could request a slot.

Extract decisions with complete core timestamps and audit exclusions, missing decisions, missing deadlines, duplicate versions and records without a completed visit against a scheduling census separately. The script rejects malformed chronology. It cannot reconstruct missing visits or measure clinical eligibility, causal effects or treatment utility. See [additional outcome and burden requirements](../docs/E5B_WORKFLOW_DATA_20261212.md).
