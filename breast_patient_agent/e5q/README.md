# E5q • Why do early differences shrink?

[Reconstruction plan](../docs/STUDY_E5Q_PROTOCOL_20261215.md) · [Additional training check](../docs/STUDY_E5Q_REFIT_PLAN_20261215.md) · [Results](../docs/STUDY_E5Q_RESULTS_20261215.md) · [Original screen](../docs/STUDY_E5P_DEVELOPMENT_PROTOCOL_20261214.md)

This is a retrospective analysis of previously used synthetic cohorts. The historical postoperative exercise is [separate](../docs/postoperative_v1/README.md). The code does not modify TreatmentRx serving or the patient engine.

## Reproduce from the repository root

Requires the local E5p replay archive and E5p analysis tables, plus the same simulation and solver versions. Use Python 3.9.7, NumPy 1.26.4, SciPy 1.13.1 and pandas 2.3.3 for this run. The full replay can take hours. Choose the number of worker processes to fit the machine.

```sh
export PYTHONPATH=src:breast_patient_agent PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m unittest breast_patient_agent.tests.test_e5q breast_patient_agent.tests.test_e5p breast_patient_agent.tests.test_postoperative_v1
python3 -u -m e5q.replay --jobs 14
python3 -m e5q.analysis
python3 -m e5q.refit
python3 -m e5q.response
python3 -m e5q.constraints
python3 -m e5q.report
```

To regenerate the descriptive figure with Matplotlib, run `python3 breast_patient_agent/e5q/figure.py`.

The replay checks the E5p source hashes, paired streams, first requests, service quotas and every archived outcome of the reproduced arms. It uses the same numerical repair for the single matching E5p matrix. It checkpoints under `artifacts/study-e5q-replay-v1/` and rejects changed replay code or protocol on resume. A completed replay is required for full inference. The terminal training diagnostic can start once the relevant equal-capacity paths exist. Regenerate into a new version for any different protocol.

## How to read the output

Tables live in [docs/e5q](../docs/e5q). The main development subset is **remaining** (36 cohorts). **pilot** contains the four solver probes. **all** includes both. A cohort has 10,000 starters and three shared futures. Independent units are source/block pairs. Intervals average the three futures first and use a paired two-sided 95% t interval over cohorts. No multiplicity adjustment or fresh confirmation. Services base (batch) and rolling (ten separate windows) share patients and are reported separately.

- **effects.csv** reports schedule differences per group starter. The transfer moves 100 reassessments from month 12 to 6. Capacity means transfer minus equal within the same priority rule. Incremental subtracts the DDD capacity effect. Interaction subtracts the second subgroup’s capacity effect from the first. DDD uses oldest first. CW uses protected optimization. DCW uses oldest first at month 6 and CW thereafter. "Advanced" is cumulative through month 24. Other times are explicit. Persistent means two consecutive postbaseline visits below starting function. Net subtracts 0.0017 per request and 0.001 per extra visit from B24. Months is six times nonadvanced follow-up snapshots at 6, 12, 18 and 24. Earlier/later are paired discordances among patients advanced under both policies by 24, divided by all group starters. Only-equal and only-transfer likewise use all starters. cohorts.csv retains the cohort means.
- **onsets.csv** cross-tabulates the first advanced visit under equal (from) and transfer (to), including no onset through month 24. Waiting events enter the next scheduled snapshot. These are simulated visit times, with no claim about true event dates.
- **flows.csv** reports totals per 10,000 starters for each visit. Added means a request under transfer only. Displaced means one under equal only. Service details refer to the requesting arm. Patients may appear in several rows. Count minus repeat gives first requests. Usable days sums turnaround for completed requests, including incorrect reports. Updated means the reported disease changed. Order change compares with the requesting arm’s stale report using identical draws. Different receipt compares actual orders across schedules, since receipt always equals order. Fallback counts declined offers. Function change always means transfer minus equal.
- **mechanisms.csv** partitions by first differing request, including patients subsequently reassessed again. Each delta is the signed change in advanced cases per 10,000 by that month. Rows sum to the all-starter change. An early gain means advanced by 12 only under equal. It persists when absent through 24 under transfer. New gains are differences arising after 12. Losses reverse the arms. These are post-assignment descriptions under shared draws. No individual causal mediation effect is identified.
- **windows.csv** sums E5p diagnostics over the 36 cohorts. The first visit is counted once per cohort. A near-zero band includes structural zeros. The forecast upper bound concerns that score only. **forecast.csv** compares month-18 local swaps with the analytically integrated simulator on the same incoming queue, restricted to windows with at least one move. The realized one-step kernel requires no continuation forecast. Other scores evaluate fixed assignments. Counts of windows are descriptive.
- **terminal_refits.csv** reruns the optimization on the month-18 rolling queue from the equal CW policy, first future only. Retained counts common assigned slots, shared additions count the common choices outside oldest-first. Forecast and solver bound use that fit's score. Exact and realized use expected and sampled outcomes under the simulator versus local oldest first. Best feasible and relaxed are retrospective opportunity bounds, repeated across seeds. No latent information enters an actual allocation.
- **order_response.csv** is a separate exact S1 intervention. It varies one order at the same disease state and function level, then uses S-full. Differences are intensified minus standard. Month specifies the initial decision time. Next is six months later. Terminal is month 24. The traits are fixed for evaluation only.
- **screen.csv** reconstructs the E5p activity, value and progression decision for the transfer. **guard_bounds.csv** adds a provisional conservative research screen. A positive adverse bound means deterioration cannot be excluded. Use the upper bound for advanced disease and persistent decline and the negative lower bound for mean function. Check each recovery group versus its own original schedule and original DDD. Original HHH is diagnostic. The provisional zero tolerance was chosen after E5p. It carries no clinical approval and cannot support a safety claim. Review [HHH and OW benchmarks](../docs/STUDY_E5P_DEVELOPMENT_RESULTS_20261215.md) separately.
