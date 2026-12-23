# E5p · Priority versus capacity across three reassessment visits

[Protocol](../docs/STUDY_E5P_DEVELOPMENT_PROTOCOL_20261214.md) · [Research report](../docs/STUDY_E5P_DEVELOPMENT_RESULTS_20261215.md) · [Screen](../docs/e5p_replay/screen.csv) · [Audit](../docs/e5p_replay/audit.json)

## Design

The [scheduler](policy.py) invokes E5o's CW ranking and verified combined search at months 6, 12 and 18. DCW uses oldest first at month 6 followed by the same CW machinery. Both policies preserve local oldest-first access by demographic and prior-request cell and separately by function band and prior request. The original forecast limits apply to every changed cell and progression protection applies to each observable function band. A replay of H scores the same incoming queues without determining CW's decisions. Two additional shared forecasts and one independently trained local model of matched size rescore the same assignments. The historical local protection models and the continuation estimates remain frozen. Sensitivity fits never choose assignments.

The [experiment](experiment.py) runs each quota vector with DDD, HHH, CW and DCW on its own evolving histories. A slot corresponds to a request, even if service fails. Greater capacity at a visit can affect treatment receipt, reassessment history, eligibility, subsequent prioritization and the two recovery groups. The hidden propensity labels are used only for evaluating outcomes. The first opportunity for a month-6 request to affect the observed disease state is month 12.

Allocation is deterministic given visible inputs and preassigned tie uniforms. Month 6 occurs before the three redraws diverge. We use one entry per distinct cohort, service and vector for that visit and verify identical first requests across equivalent schedules. The full-path analyses keep all three paired draws. Batch uses one window and rolling has ten separate deadlines.

## Reproduction

Use the project root and the [E5o prerequisites](../e5o/README.md), including its original raw replay blocks and locked output tables. The full experiment uses Python 3.9.7, NumPy 1.26.4 and SciPy 1.13.1. Use unused output paths. The initial run used 14 single-threaded workers, which can be reduced. Use the numerical recovery entry point below to avoid the documented stalled HiGHS root relaxation. Add `--resume` for verified partial checkpoints with identical inputs. Report generation requires all 240 block-family files across 80 cohort-service pairs. The figure requires Matplotlib.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
R=artifacts/study-e5p-copy
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
python3 -W error::RuntimeWarning -m e5p_analysis.replay artifacts "$R" --jobs 14
python3 -m e5p_analysis.report artifacts "$R" "$R/report"
python3 -m e5p_analysis.verify "$R/report"
python3 -m e5p_analysis.figure "$R/report" "$R/figure.png"
python3 -W error::RuntimeWarning -m e5p_analysis.recovery artifacts "$R" "$R/fallback" fallback
python3 -m e5p_analysis.sensitivity "$R" "$R/fallback" "$R/sensitivity"
```

The replay entry point wraps the original E5p worker. For the documented
E5j-02 rolling problem it disables presolve only on an exact matrix hash
match in the earlier-capacity block. The same matrix occurs on two policy
paths. The final two commands compare this retry with retaining the restricted
solution. The report describes the numerical exception and its impact.

For an independent export check without optimization, run `python3 -m e5p_analysis.verify breast_patient_agent/docs/e5p_replay`. Timestamps and solver seconds vary and affect provenance hashes. Compare scientific fields separately. The replay snapshot does not include raw simulation archives.

## Tables

- [Results](../docs/e5p_replay/results.csv) give one record per cohort, service, vector, policy and draw. Slow and other are disjoint fixed baseline groups. Rates use all starters in their group, including those no longer eligible at a later visit. The request column is the mean number of requests per agent. First and repeat counts are proportions at each visit. Any request is distinct reach. Repeated is at least two requests. Persistent denotes two consecutive visits below personal starting function. Advanced is cumulative through month 24. The [OW reference](../docs/e5p_replay/ow.csv) comes from the verified equal E5o replay.
- [Effects](../docs/e5p_replay/effects.csv) give levels and paired contrasts. Priority is DCW minus CW at fixed quotas. Capacity is shifted minus equal with the policy held fixed. Interaction is the change in the priority effect. Incremental subtracts the DDD capacity effect from the protected capacity effect. Matched references use the same quota vector, while equal references always use the original split. Gap is slow minus other. Changes to the gap are differences of signed gaps. Intervals use one equally weighted mean per cohort after pairing the three futures. Pilot refers only to the original four E5m diagnostic cohorts.
- [Windows](../docs/e5p_replay/windows.csv) record each optimized queue. The policy column identifies the full path and the arm field identifies the local CW optimizer. Month 6 is absent for DCW because D fills its slots. Local denotes the historical 1,000-history net model. Corrected denotes the E5o 40,000-history model. Rep1, rep2 and matched are independent training sensitivity fits.
- [Activity](../docs/e5p_replay/activity.csv) uses the ratio of aggregate gains over local D, scoring both CW and H with the same indicated forecast. Historical divides CW's corrected score by H's original score. A nonpositive H total leaves the same-score ratio undefined and fails the screen. Only corrected enters the decision. In the [decision table](../docs/e5p_replay/screen.csv), a blank transfer check denotes the equal schedule. Transfer clearance requires nonpositive upper bounds on excess progression at months 12 and 24 for both groups relative to that policy's equal schedule.
