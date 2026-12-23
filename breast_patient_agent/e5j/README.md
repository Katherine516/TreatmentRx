# Study E5j · Reproduction guide

[Protocol](../docs/STUDY_E5J_DEVELOPMENT_PROTOCOL_20261213.md) · [Replay decision](../docs/e5j_replay/decision.json) · [Development audit](../docs/e5j/audit.json) · [Findings](../docs/STUDY_E5J_DEVELOPMENT_RESULTS_20261213.md)

Use a completed E5j checkout, the versions listed in the audit, and the original E5i archive with its timestamped manifests and 20 raw blocks. Use unused output directories. Only interrupted runs with matching inputs can resume. The chart uses Matplotlib.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
OLD=artifacts/study-e5i-dev-v1
DEV=artifacts/e5j-dev-copy
CHECK=artifacts/e5j-replay-copy
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
python3 -W error::RuntimeWarning -m e5j.replay "$OLD" "$CHECK" --jobs 7
diff -r breast_patient_agent/docs/e5j_replay "$CHECK"
python3 -W error::RuntimeWarning -m e5j.run --archive "$OLD" --output "$DEV" --jobs 7
python3 -W error::RuntimeWarning -m e5j_analysis.report "$DEV" "$DEV/report" "$OLD"
python3 -m e5j_analysis.figure "$DEV/report" "$CHECK"
```

[Replay](replay.py) stops before month-6 outcomes. The [runner](run.py) checks the archived replay, its inputs and the decision thresholds. [Policy](policy.py) uses the bounded [E5g solver](../e5g/solver.py) with patient-level verification. [Experiment](experiment.py) recomputes E5h at both later visits. [Audit checks](../e5j_analysis/audit.py) run before [analysis](../e5j_analysis/report.py).

## Reading the exports

- Each [replay row](../docs/e5j_replay/replay.csv) represents one flexible group in one queue at one target fraction. [Replay feasibility](../docs/e5j_replay/feasibility.csv) and [fresh feasibility](../docs/e5j/feasibility.csv) include fallbacks. The numerator of `share` is the total realized **forecast** improvement over H, with denominator the sum of positive local gaps between K and H. These forecasts concern the full remaining horizon. The proportion of reassigned slots is a separate measure.
- [Fresh searches](../docs/e5j/searches.csv) use only the midpoint. `retained` means H already meets the target. `feasible` means a changed assignment passes all checks. Their sum is `met`. The remaining categories retain H without credit. `lp_blocked` means the relaxed linear program excluded a qualifying positive gain. `integer_blocked` means the integer solver or enumeration excluded one. `unresolved` describes a search without a verified answer. Finite search limits preclude a general optimality claim.
- [Queues](../docs/e5j/queues.csv) measure displacement from local D. [Divergence](../docs/e5j/divergence.csv) counts replacement slots and different treatment intensity decisions within pairs. [Forecast](../docs/e5j/forecast.csv) compares local month-6 forecasts for JHH minus HHH with the paired 24-month outcomes. Gap equals realized minus predicted. Event rates are favorable when lower. Function and net scores are favorable when higher.
- [Cohorts](../docs/e5j/cohorts.csv) and [policies](../docs/e5j/policies.csv) contain absolute outcomes. [Contrasts](../docs/e5j/contrasts.csv), [groups](../docs/e5j/groups.csv) and [observed levels](../docs/e5j/observed.csv) subtract the named reference. Multiply probability differences by 10,000 for changes per 10,000 starters. See [E5i](../e5i/README.md) for longitudinal metrics and event timing.
- [Priority](../docs/e5j/priority.csv) compares JHH with HHH. [Screen](../docs/e5j/screen.csv) evaluates every candidate against D under the unchanged criteria. The six scenarios reuse the same cohorts. All results are synthetic.
