# Study E5k · Replaying the future after month 6

[Protocol](../docs/STUDY_E5K_DEVELOPMENT_PROTOCOL_20261213.md) · [Results](../docs/STUDY_E5K_DEVELOPMENT_RESULTS_20261213.md) · [Audit](../docs/e5k/audit.json)

The [experiment](experiment.py) reuses the E5 patient simulator and E5d through E5j scheduling code. The [runner](run.py) checks the two local archives, previous study inputs and exported hashes. Only development data enter this study. No serving path changes.

## Reproduce locally

Start at the repository root using the completed snapshot. Match the audit's Python and package versions. The original timestamped manifests and all 20 raw blocks for each of E5i and E5j must be present under `artifacts/study-e5i-dev-v1` and `artifacts/study-e5j-dev-v1`. Use new output directories. Reduce the worker count if needed. After interruption use `--resume` with the same inputs and output path. Checkpoints are saved every five futures per cohort and service. Completed runs reject overwrites.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
RAW=artifacts/e5k-dev-copy
OUT="$RAW/report"
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
python3 -W error::RuntimeWarning -m e5k.run artifacts "$RAW" --jobs 13
python3 -W error::RuntimeWarning -m e5k_analysis.report "$RAW" "$OUT" artifacts
python3 -W error::RuntimeWarning -m e5k_analysis.verify "$RAW" "$OUT"
python3 -m e5k_analysis.figure "$OUT"
python3 -m e5k_analysis.recovery "$RAW" "$OUT" "$RAW/exploratory"
```

The figure step needs Matplotlib. The [audit](../e5k_analysis/audit.py) verifies hashes, initial states, historical results, streams, outcome ranges and first-event accounting. A [second implementation](../e5k_analysis/verify.py) recomputes estimates from raw JSON using the Python standard library and t critical values. The [post hoc recovery analysis](../e5k_analysis/recovery.py) has a [separate audit](../docs/e5k_exploratory/audit.json). It compares paired effects within each recovery group and computes their difference within block before forming intervals.

## Design and exports

Each of 40 independent blocks contains 1,000 synthetic training histories and 10,000 other simulated starters. Each policy sees the same starting population and paired random draws. E5k resamples the future after the first reassessment list is chosen. The same exogenous draws apply in both service modes. A queue in rolling service comprises ten separate allocation windows. The primary unit for intervals remains the block.

- [Trajectories](../docs/e5k/trajectories.csv) has one **cohort summary** per policy, repetition and service. `source` identifies the development population, whereas `arm` identifies the schedule. Original draws are separate. [Policies](../docs/e5k/policies.csv) averages the new draws and blocks. [Contrasts](../docs/e5k/contrasts.csv) subtracts the named reference within each paired draw. Multiply probability differences by 10,000 for event differences per 10,000. Lower event rates and higher function, raw value and net B24 are favorable.
- [Blocks](../docs/e5k/blocks.csv) contains predictions and repeated differences for each block. `reconstructed` flags an original-draw comparison involving JHH on E5i cases. E5i had no midpoint arm. [Historical](../docs/e5k/historical.csv) excludes these reconstructed comparisons. Its change is repeated mean minus historical result. [Replication](../docs/e5k/replication.csv) compares the E5i cohort set minus the E5j cohort set using independent-set Welch intervals. Its replay bounds describe single-run variability from 20,000 draws of one saved future per block, using separate streams per source. They are descriptive reference ranges.
- [Reliability](../docs/e5k/reliability.csv) uses contrasts with the same H continuation. Predictions are signed differences of aggregate month-6 forecasts on the selected recipient lists. The training model uses an approximate continuation distribution. Realized comparisons include all downstream policy effects. Bias is realized minus predicted. `r` compares forecasts with block means. `same`, `opposite` and `neutral` count matching, opposite and tied directions, respectively. RMSE is root mean squared error in the outcome's original units. `zero_rmse` assumes no policy change. The exploratory `loo_mean_rmse` predicts each block from the mean difference of the other blocks in the same analysis set.
- [Group estimates](../docs/e5k/groups.csv) use ten overlapping baseline levels. Only age, comorbidity and starting fitness enter observed-level checks. [Screens](../docs/e5k/screen.csv) apply the nine previous criteria against D. [Priority](../docs/e5k/priority.csv) compares the full switch and midpoint with HHH using six checks. The same cohorts appear separately by source and combined. Passing a descriptive screen on reused development cohorts does not constitute confirmation.

## Interpreting variability

The [estimators](../e5k_analysis/statistics.py) work on a matrix of signed policy differences, one row per cohort and one column per paired future. First average the 20 columns within each row. The sample SD of these means is `observed_sd`. The mean of row sample variances is W. Thus `within_sd` is √W, `mean_mcse` is √(W/20) for a single cohort average and `pooled_mcse` is √(W/(20 × number of cohorts)) for the combined average conditional on those cohorts. The adjusted `between_sd` is √max(0, observed_sd² − W/20). A zero estimate can reflect limited resolution. The estimated share of single-draw variance due to downstream randomness is W/(W + between_sd²). Neither quantity captures uncertainty in the simulator's assumptions.

In the contrast table, `positive` counts positive block means. `negative`, `ties` and `positive_draws` count paired futures. `mixed_blocks` counts cohorts with both positive and negative differences over their 20 futures. Timing measures follow the [E5i definitions](../e5i/README.md).
