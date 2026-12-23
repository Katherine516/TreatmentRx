# Study E5q · Month-6 stability and recovery-group pathways

[Original analysis](../docs/STUDY_E5Q_RESULTS_20261215.md) · [Supplement plan](../docs/STUDY_E5Q_EARLY_PLAN_20261215.md) · [Findings](../docs/STUDY_E5Q_EARLY_RESULTS_20261215.md)

This exploratory supplement uses the E5p optimizer and the E5q reconstructed synthetic histories. It makes no change to the original evidence, assessment cohorts, simulation model, clinical registry or serving code.

## Reproduction

From the project root, use the [E5q environment](../e5q/README.md). The original local E5p and E5q raw archives and their exported tables must be present for computation. These large archives are excluded from Git. The export verifier only needs the new CSVs, audit JSON and SciPy. Use an empty destination for report regeneration.

```sh
export PYTHONPATH=src:breast_patient_agent PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e5[pq]*.py'
python3 -W error::RuntimeWarning -m e5q.analysis --out tmp/e5q-reproduction
python3 -W error::RuntimeWarning -u -m e5q_early.run --jobs 14
python3 -W error::RuntimeWarning -m e5q_early.report tmp/e5q-early-reproduction
python3 -m e5q_early.verify tmp/e5q-early-reproduction
```

The run command creates `artifacts/study-e5q-early-v1`. Only run it for an absent archive. Use `--resume` for an interrupted job with unchanged inputs. On a complete archive start with report generation. To verify the published export, run `python3 -m e5q_early.verify breast_patient_agent/docs/e5q_early`.

## Data dictionary

- [counts.csv](../docs/e5q_early/counts.csv) contains totals by cohort, service, quota, future and baseline recovery group. Seed 0 denotes DDD or the identical DCW first action. 191212000 is the original CW fit. 201212000 and 211212000 are independently trained CW objective fits shared across assessment cohorts. Function is the sum of month-12 function levels. Advanced counts cumulative cases by month 12. Complete counts returned reports. Changed counts cases where receipt of a completed result altered the order compared with the existing report on that history. Different counts order disagreements versus original CW at the same quota. Simulated receipt always equals the order.
- [effects.csv](../docs/e5q_early/effects.csv) gives corresponding per-starter paired contrasts. Same_D and same_CW compare to the corresponding same-quota policy. Capacity is shifted minus original at fixed training. Different is an unsigned disagreement rate in the same_CW comparison. Gap is slow minus fast. The simulator runs with no requests after month 6 for this calculation. All outcomes used here occur before the second allocation.
- [windows.csv](../docs/e5q_early/windows.csv) identifies the choosing fit by seed. Its gains and H columns are totals over local oldest first under each scoring fit. Retained counts shared appointments with the original CW. Shared counts the subset of these outside the oldest-first allocation. Moved counts the choosing fit's additions outside oldest first. Upper is an optimistic bound from a continuous relaxation of the choosing objective.
- [activity.csv](../docs/e5q_early/activity.csv) gives aggregate gain divided by aggregate H gain on the same queues. The seed column identifies the choosing fit and score identifies the evaluating fit. Upper share only applies to matching fits and a positive denominator. The diagnostic checks positive gain in at least half the cohorts, at least 1% movement and at least 10% of H's forecast gain. A new fit cannot change the frozen E5p decision.
- [recovery.csv](../docs/e5q_early/recovery.csv) uses the original full E5q trajectories through month 24. Visit fields and first fields correspond to [flows and mechanisms](../e5q/README.md), scaled per 10,000 starters in each group. The first fields partition agents by the **first request difference across schedules**, which may involve a repeat visit. The visit fields allow an agent to contribute at multiple visits. A gap is the within-cohort slow minus fast difference. Rates for the two groups must be weighted by their respective cohort sizes to recover the overall result.
- [audit.json](../docs/e5q_early/audit.json) records provenance and file hashes. All intervals use paired differences with three futures averaged before estimating across cohorts. Services are separate. The primary 36 exclude the four earlier probes. The same patients and training fits appear in multiple comparisons.
