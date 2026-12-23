# E5m · Function-based reassessment access

[Protocol](../docs/STUDY_E5M_DEVELOPMENT_PROTOCOL_20261213.md) · [Findings](../docs/STUDY_E5M_DEVELOPMENT_RESULTS_20261213.md) · [Replay decision](../docs/e5m_replay/decision.json) · [Development audit](../docs/e5m/audit.json)

## What the scheduler can see

[Policy](policy.py) uses the existing as-of forecasts, demographic groups, prior requests, report ages and observed function. Baseline function starts at 2 or 3 on a 0–3 synthetic scale. At every decision, band 0 means below the personal starting level, 1 means currently equal to baseline 2, 2 means currently equal to baseline 3 and 3 means above baseline. A patient may switch bands across visits. [Experiment](experiment.py) supplies hidden recovery labels only to post-simulation evaluation.

Local D chooses the oldest eligible reports in each deadline window. Both candidates preserve two sets of D counts, age × comorbidity × fitness × previous request, and function band × previous request. Counts refer to attempts, including failed attempts. B also requires predicted progression reduction ≥ 0 versus D in each band, combining first and repeat requests in the window. A has no such band-specific progression floor. Neither the function bands nor marginal quotas directly protect an unobserved recovery trait.

## Search and fallback

1. Recompute T's original progression buffer and predicted sustained-decline prevention on the current queue. Use a weighted grid of 40 rankings of net B24, progression reduction, terminal function gain and sustained-decline prevention. Sort ties by the common preassigned random number. Within each original cell, initially keep D's band counts. Also construct proposals shifting one seat from one function band to another. The same weights apply across bands for a proposal.
2. Reject changes without strictly positive forecast net gain, original progression protection, nonnegative function and nonnegative sustained-decline prevention. At month 12 require at least T's nonnegative prevention. A cell can always revert to D. B starts from locally protected choices, then uses spare progression protection across the window to improve net gain without breaching any band's total floor.
3. Try disjoint reciprocal one-seat transfers between cells of matching prior status. Try each orientation's highest-net feasible proposal against its reverse. The greedy pass admits only improvements. A can also use B's entire assignment when it has higher net benefit. Check all final assignment counts and forecast inequalities before acting. A fixed queue can be feasible even when the search finds no positive improvement. The search is bounded and has no global optimality guarantee.

## Reproduction

Use the completed snapshot and the original local archives for E5i, E5j, E5k and E5l replay. E5l's input checker verifies historical file hashes and dependency versions. Use unused output paths. The replay, screening decision and development run are separate. The fresh runner reads the locked copy in `breast_patient_agent/docs/e5m_replay`. Changing any locked file invalidates the comparison. Run from the project root.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
R=artifacts/e5m-replay-copy
F=artifacts/e5m-dev-copy
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
python3 -W error::RuntimeWarning -m e5m.feasibility artifacts "$R" --jobs 13
python3 -m e5m_analysis.verify "$R"
cmp "$R/windows.csv" breast_patient_agent/docs/e5m_replay/windows.csv || exit 1
cmp "$R/summary.csv" breast_patient_agent/docs/e5m_replay/summary.csv || exit 1
python3 -W error::RuntimeWarning -m e5m.run artifacts "$F" --jobs 13
python3 -W error::RuntimeWarning -m e5m_analysis.report "$F" artifacts "$F/report"
python3 -m e5m_analysis.verify "$R" --development "$F" "$F/report"
python3 -m e5m_analysis.bounds artifacts/study-e5l-replay-v1 "$R/diagnostic"
python3 -m e5m_analysis.figure "$R" "$F/report" "$F/comparison.png"
```

Reduce workers as needed. The fresh run accepts `--resume` for interrupted runs with matching inputs. New timestamps and checkout IDs change manifest hashes. The figure requires Matplotlib. Raw blocks remain in local artifacts.

## Reading the exports

- [Replay windows](../docs/e5m_replay/windows.csv) have one row per cohort, service, draw, visit, deadline window and rule. The fixed month-6 decision appears once per cohort and service. [Summary](../docs/e5m_replay/summary.csv) aggregates over 40 blocks and one or three unique decision histories per block. `blocks` counts blocks with some positive forecast net gain. `share` divides total predicted net gain relative to local D by H's corresponding total. `rate` counts D slots reassigned to different people divided by all D slots. `inactive` counts unchanged windows. `fallback` counts unchanged flexible demographic cells. `sparse` counts present function × prior groups with zero or full D quota. `ties` counts tied marginal net scores in flexible cell-by-band queues on the unweighted net ranking. `cross` counts seats shifted across function bands within cells, after netting. `margin_moves` counts shifts in the protected function × prior margins. `negative_bands` counts window-band progression forecasts below −1e−10. Positive band values favor the rule relative to local D.
- [Allocation](../docs/e5m/allocation.csv) summarizes the chosen rule on its own incoming queues, counting month 6 once and later visits 20 times per block. [Outcomes](../docs/e5m/outcomes.csv) and [visits](../docs/e5m/visits.csv) are absolute means. [Effects](../docs/e5m/effects.csv) and [visit effects](../docs/e5m/flow_effects.csv) use arm minus reference. See [E5l definitions](../e5l/README.md#how-to-read-the-files). Group gap is slow minus other. Multiply probabilities by 100 for percentages and differences by 10,000 for events per 10,000 group starters. Change in reach in percentage points is 100 times the difference in any-request probabilities.
- [Cohort means](../docs/e5m/cohorts.csv) give one record per block, service, group and policy. First average the 20 paired futures within each block. Intervals use the 20 independent block means. The two services share exogenous draws. [DDD screens](../docs/e5m/screen.csv) and [HHH checks](../docs/e5m/priority.csv) are both required in each service.
- [Exploratory solver](../e5m_analysis/bounds.py) uses the first two blocks from each archived source, first draw only, all three visits and both services. It groups equal forecasts within cell, band and D status. Integer variables count additions and removals. Binary flags enable cell floors when assignments change. The continuous relaxation gives an optimistic bound. The eight-node integer search uses a 1% objective gap and tighter numerical acceptance targets. Only a whole assignment verified against original scores counts as a witness. Unknown or rejected solutions are unresolved. These results cannot reopen the locked gate.
