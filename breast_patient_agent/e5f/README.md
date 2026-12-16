# Study E5f · Early reassessment under fixed constraints

[Protocol](../docs/STUDY_E5F_DEVELOPMENT_PROTOCOL_20261212.md) · [Findings](../docs/STUDY_E5F_DEVELOPMENT_RESULTS_20261212.md) · [Audit](../docs/e5f/audit.json)

The simulation studies the timing of requests for updated information. It shares the E5 patient dynamics, treatment rule and service assumptions. TreatmentRx serving is unchanged. All forecasts and patient outcomes are synthetic.

## Reproduce

Use the Python and package versions from the audit. From the project root, retain the archived E5e directory (launch, completion and all 20 block files). Its original checksums are required because execution timestamps are part of the files. An independent rerun of E5e creates different checksums. The launch snapshot holds the simulation and protocol. The completed checkout adds the analysis and plotting scripts. Use unused output directories. Only interrupted runs with matching inputs and predecessor accept `--resume`.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OLD=artifacts/study-e5e-dev-v1
REPLAY=artifacts/e5f-replay-copy
DEV=artifacts/e5f-dev-copy
python3 -W error::RuntimeWarning -m e5f.run --phase replay --archive "$OLD" --output "$REPLAY" --jobs 4
python3 -W error::RuntimeWarning -m e5f.run --phase dev --archive "$REPLAY" --output "$DEV" --jobs 4
python3 -m e5f_analysis.report "$DEV" "$DEV/report" "$OLD" "$REPLAY"
python3 -m e5f_analysis.figure "$DEV/report"
```

For the separate [post hoc comparison](../docs/e5f/exploratory/tradeoffs.csv), run
`python3 -m e5f_analysis.tradeoffs breast_patient_agent/docs/e5f "$OLD" "$REPLAY"`
only when the exploratory output is absent and the two raw archives match the
published audit. The script compares forecasts on identical queues. It reads
the original E5e audit from the sibling directory.

## Interpreting the exports

- [Replay](replay.py) reconstructs T on the original base histories and checks the saved evaluation and queue records. The search is hypothetical here. [Experiment](experiment.py) then simulates distinct training and assessment histories with paired random draws across arms. D selects the oldest reports, J is E5c, K is E5d and T is E5e. R searches only T fallbacks on its own history. F searches all flexible cells. R and F use T at month 18.
- [Policy](policy.py) retains the quota of D on the current waiting list by age band, comorbidity, fitness and previous request. [Solver](solver.py) aggregates exactly repeated forecast vectors. An LP gives a fractional bound. Every proposed selection must pass the whole-patient checks. A 1% relative gap or a node limit does not guarantee an exact optimum.
- [Searches](../docs/e5f/searches.csv) has one row per searched cell. `ranking` identifies the original grid choice and is blank on grid fallback. `grid_net` and `gain` are summed predicted differences against local D before and after search. `improved` requires a strict gain over the grid. `displaced` counts selected people outside local D. `bound` and `residual` are the fractional upper bound and remaining nonnegative gap. Dropping a constraint is a replay diagnostic restricted to LP failures. Blank entries mean untested or unknown.
- [Feasibility](../docs/e5f/feasibility.csv) groups these rows. The three subsets overlap. Positive fallbacks require a positive progression target. Slot counts cover entire cells. `outcome_feasible` includes a verified grid choice. `integer_blocked` combines reported integer infeasibility and no positive integer gain. `unresolved` has no validated improvement or decisive exclusion. Solver status and final outcome differ when rounding or the incumbent yields a valid assignment. The F rows during replay never change T's subsequent history.
- [Queues](../docs/e5f/queues.csv) gives actual final fallback counts and predicted gains on each arm's own history. The grid flags refer to the original search. `first` counts requests for people without an earlier request. `forgone_floor` counts flexible cells retaining D when the original target was positive.
- [Cohorts](../docs/e5f/cohorts.csv) and [policies](../docs/e5f/policies.csv) use all starters as denominators. `low_visits` counts scheduled visits below baseline and `depth` measures the maximum drop. `early_low` is any drop before month 24. `returned` requires a subsequent observed visit at or above baseline and permits later relapse. Divide by `early_low` only for a descriptive conditional proportion. `both` partitions first advanced disease and first decline into three possible orders, including ties at a visit.
- [Contrasts](../docs/e5f/contrasts.csv), [groups](../docs/e5f/groups.csv), [observed levels](../docs/e5f/observed.csv) and [screen](../docs/e5f/screen.csv) use equally weighted, paired cohorts. Differences subtract the named reference. Multiply rate differences by 10,000 for events per 10,000. The [E5d definitions](../e5d/README.md) and [E5e first-event rules](../e5e/README.md) carry forward. The [auditor](../e5f_analysis/audit.py) validates inputs, records, quotas, guard checks, first events and recovery identities before [reporting](../e5f_analysis/report.py).
