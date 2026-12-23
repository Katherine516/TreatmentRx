# Study E5l · Reassessment by recovery group

[Protocol](../docs/STUDY_E5L_DEVELOPMENT_PROTOCOL_20261213.md) · [Results](../docs/STUDY_E5L_DEVELOPMENT_RESULTS_20261213.md) · [Selected visit](../docs/e5l_replay/selection.json) · [Fresh audit](../docs/e5l/audit.json)

## Reproduce locally

Run from the completed snapshot at the repository root. Use the Python and dependency versions in the audit. The local archives for E5i, E5j and E5k under `artifacts/study-e5{i,j,k}-dev-v1` must contain their original timestamped manifests and blocks. The fresh runner also checks the original `artifacts/study-e5l-replay-v1/completed.json` and the committed replay tables against the saved selection. Use unused output directories. Worker count can be reduced. Pass `--resume` only to an interrupted run with matching inputs. The runner checkpoints every five futures.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
R=artifacts/e5l-replay-copy
F=artifacts/e5l-fresh-copy
python3 -W error::RuntimeWarning -m e5l.run artifacts "$R" --jobs 13
python3 -W error::RuntimeWarning -m e5l_analysis.report "$R" artifacts "$R/report"
python3 -m e5l_analysis.verify "$R" "$R/report"
for table in "$R"/report/*.csv
do
    cmp "$table" "breast_patient_agent/docs/e5l_replay/$(basename "$table")" || exit 1
done
python3 -W error::RuntimeWarning -m e5l.run artifacts "$F" --fresh --jobs 13
python3 -W error::RuntimeWarning -m e5l_analysis.report "$F" artifacts "$F/report"
python3 -m e5l_analysis.verify "$F" "$F/report"
python3 -m e5l_analysis.figure "$R/report" "$F/report" "$F/comparison.png"
python3 -m e5l_analysis.sensitivity artifacts/study-e5k-dev-v1 "$R/sensitivity" --jobs 2
```

Matplotlib is needed only for the figure. New timestamps and commit IDs change manifest hashes. If reconstructing from E5k without the original E5l lock, use an isolated checkout of the pre-replay snapshot, write the replay to `artifacts/study-e5l-replay-v1` and export to `breast_patient_agent/docs/e5l_replay`. Verify, compare the CSVs and freeze that checkout's selection before starting its fresh run. This creates a separate provenance chain. Keep the original evidence intact.

## How to read the files

- [Experiment](experiment.py) wraps the existing queues without changing the patient simulator. D takes the oldest eligible reports first. H uses the existing E5h rule at that visit. J is the E5j midpoint at month 6. The three letters run in chronological order. Only the evaluator joins recovery labels to actions. All schedules share a cohort and future within each service. Rolling uses ten separate windows.
- [Replay](../docs/e5l_replay/audit.json) checks all 12 schedules including the three historical controls. [Fresh](../docs/e5l/audit.json) checks DDD, HHH and the selected substitution. [Audit code](../e5l_analysis/audit.py) checks files, paired draws, shared histories, budgets, downstream accounting and local comparisons. [Independent checks](../e5l_analysis/verify.py) recalculate paired intervals from raw blocks, including a subset of visit measures, the factorial contributions and the selected visit.
- [Effects](../docs/e5l_replay/effects.csv) use arm minus reference. Source `all` combines the 40 replay blocks. The source-specific and fresh rows each use 20 blocks. Group `all` includes every starter. `gap` subtracts the other group's rate from the slow group's rate within the same block and future. [Outcomes](../docs/e5l_replay/outcomes.csv) gives absolute means and [cohorts](../docs/e5l_replay/cohorts.csv) gives block means. Multiply a probability by 100 for percent, a difference by 100 for percentage points, or by 10,000 for an event difference per 10,000 group starters. Requests can repeat.
- [Visit means](../docs/e5l_replay/visits.csv) and [paired differences](../docs/e5l_replay/flow_effects.csv) count events per group starter except conditional probabilities and mean ages in days. `first` sums to reach. `repeat` counts additional requests. Completion, failure and progression during the wait partition requests. `onset` includes waiting events and all other new advanced cases through the following visit. Order and receipt coincide in this simulator. `low` means below baseline and `fell` means below the preceding visit. `local` uses oldest first on that schedule's incoming queue. `incoming` compares those local lists between schedules. The scheduling contrast plus incoming equals the request contrast. Separately, for eligible fraction e and request probability p among eligible agents, Δ(ep) = mean(p)Δe + mean(e)Δp using the two schedules in each draw. These are descriptive identities.
- [Attribution](../docs/e5l_replay/attribution.csv) adds H or J into DDD over six orders. Each visit's contribution has the insertion direction. The three add to the policy difference. Single substitutions in effects.csv instead remove one optimized visit with the others kept in place. Subsequent choices react to changed states and histories.
- [Estimation](../e5l_analysis/effects.py) averages 20 paired differences within block, then uses equal block weights and two-sided unadjusted 95% t intervals. Positive and negative count signed block averages. Within SD is the square root of the mean within-block sample variance. Between SD subtracts within variance divided by 20 from the variance of block means, truncates at zero and takes the square root.
- [Mechanism checks](../docs/e5l/mechanism.csv) compare the selected substitution with HHH. [Policy checks](../docs/e5l/screen.csv) compare each policy with DDD using the existing nine criteria and an additional slow-group progression bound. These are separate decisions.
- [Sensitivity analysis](../e5l_analysis/sensitivity.py) runs independently of selection, with [results](../docs/e5l_sensitivity/summary.csv) and a separate audit. It interpolates each pair of functional transition distributions toward their midpoint at fixed disease probabilities. Scale 1 preserves the original difference and 0 removes it. The single H insertion uses a DDD history up to that visit. `expected_onset` averages the selection change multiplied by the true conditional difference in next-interval progression risk from requesting versus skipping service. This includes delay, completion, accuracy and clinician choice. It uses simulator knowledge solely for evaluation. `low` is the incoming prevalence. `gap_change` subtracts the original scale's signed gap.

## Supplemental function histories

Run `python3 -m e5l_analysis.history "$R" "$R/history" --jobs 3` on the finished replay. The [history audit](../docs/e5l_history/summary.csv) uses HHH incoming histories for the first three batch futures. It compares H with the local oldest-first list. Multiply contributions by 10,000 for events or requests per 10,000 starters of the whole recovery group. The four categories use function at the preceding and current visits relative to baseline. New low means newly below, still low means below at both, back means now at or above after being below, and neither means at or above at both. Residual is expected minus predicted new advanced events from the reassignment over the next interval. Predictions use the existing model's terminal one-step equation at each visit to match the time horizon. This diagnostic differs from the allocator's 24-month forecast at months 6 and 12.

The post hoc [current-level breakdown](../docs/e5l_levels/summary.csv) uses the same sample and simulator equations. Run `python3 -m e5l_analysis.exploratory.function_levels "$R" "$R/history" "$R/levels" --jobs 2`. The code checks that each set of four contributions sums to the earlier history analysis for every block, draw, visit and recovery group. Baseline function starts at level 2 or 3. The mutually exclusive categories are below personal baseline, unchanged at 2, unchanged at 3 and above baseline. Unchanged here means equal to the starting value at the named visit regardless of interim changes.
