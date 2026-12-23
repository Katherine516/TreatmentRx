# Study E5i · Reproducing the visit factorial

[Protocol](../docs/STUDY_E5I_DEVELOPMENT_PROTOCOL_20261213.md) · [Results](../docs/STUDY_E5I_DEVELOPMENT_RESULTS_20261213.md) · [Audit and environment](../docs/e5i/audit.json)

Use the completed E5i source snapshot, versions from the audit and original local E5h archive, including both manifests and all 20 block files. The runner checks the original timestamps embedded in file contents via hashes. Use fresh paths for the run and report. Only an interrupted run with matching inputs accepts `--resume`. The figure requires Matplotlib.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OLD=artifacts/study-e5h-dev-v1
DEV=artifacts/e5i-dev-copy
python3 -W error::RuntimeWarning -m e5i.run --archive "$OLD" --output "$DEV" --jobs 7
python3 -W error::RuntimeWarning -m e5i_analysis.report "$DEV" "$DEV/report" "$OLD"
python3 -m e5i_analysis.figure "$DEV/report"
```

[Schedule](policy.py) applies K (E5d) or H (E5h) at each of three visits. [Simulation](experiment.py) pairs all eight schedules and oldest-first D on the same population. [Patient history metrics](progression.py) are evaluator-only. [Audit](../e5i_analysis/audit.py) checks input integrity, matching histories, quotas, subgroup counts, progression accounting and longitudinal outcomes before [export](../e5i_analysis/report.py). The [figure](../e5i_analysis/figure.py) reads two exported CSVs.

## Table guide

- [Policies](../docs/e5i/policies.csv) and [cohorts](../docs/e5i/cohorts.csv) give absolute means. [Contrasts](../docs/e5i/contrasts.csv) subtract the named reference within each block. Use 10,000 times probability differences for events per 10,000. `positive` counts blocks with a difference above 1e−12. [Factorial](../docs/e5i/factorial.csv) averages paired K minus H changes over other decisions. An x denotes an interaction. A minus sign compares visit effects directly.
- Suffixes on trajectory measures denote the **end** of the interval. For example, `requests_12` describes the month-6 decision. Within an interval, `onset` equals `wait_event` + `after_change` + `other_event`. The separate `after_switch` can overlap the latter two. It compares intensity with the previous interval among previously nonadvanced starters outside wait events, using all starters as denominator. See [E5g](../e5g/README.md) for function measures.
- [Queues](../docs/e5i/queues.csv) use the **decision** month and compare selection with local oldest first. A flexible cell has a nonzero quota smaller than its eligible count. A fallback cell retains the same recipients. [Divergence](../docs/e5i/divergence.csv) counts one side of equal-sized request replacements and all differing intensity decisions. [Forecast](../docs/e5i/forecast.csv) compares local predicted advanced-disease differences to observed simulation differences through month 24. Gap equals realized minus predicted.
- [Prior requests](../docs/e5i/prior.csv) stratify each one-visit contrast using earlier decisions shared by the two arms. Counts sum over blocks. Estimates average block-specific rates. [Group contrasts](../docs/e5i/groups.csv), [group visit effects](../docs/e5i/factorial_groups.csv) and [observed levels](../docs/e5i/observed.csv) use [E5d groups](../e5d/README.md). Overlapping groups cannot be summed.
- [Priority](../docs/e5i/priority.csv) checks KHH against HHH. [Screen](../docs/e5i/screen.csv) applies all nine criteria against D. Each row represents one service on the same 20 blocks. This study is restricted to synthetic research.
