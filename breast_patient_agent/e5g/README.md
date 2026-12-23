# Study E5g · Joint forecast protection and decision timing

[Protocol](../docs/STUDY_E5G_DEVELOPMENT_PROTOCOL_20261212.md) · [Results](../docs/STUDY_E5G_DEVELOPMENT_RESULTS_20261212.md) · [Audit](../docs/e5g/audit.json)

## Running the study

Use the Python and dependency versions recorded in the audit. Keep the original E5f launch, completion manifest and 20 raw blocks under the archived directory. Their checksums include timestamps. A regenerated copy of E5f will have different checksums. Use a completed checkout and unused output directories. Only interrupted runs with the same inputs and predecessor accept `--resume`.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OLD=artifacts/study-e5f-dev-v1
REPLAY=artifacts/e5g-replay-copy
DEV=artifacts/e5g-dev-copy
python3 -W error::RuntimeWarning -m e5g.run --phase replay --archive "$OLD" --output "$REPLAY" --jobs 7
python3 -W error::RuntimeWarning -m e5g.run --phase dev --archive "$REPLAY" --output "$DEV" --jobs 7
python3 -m e5g_analysis.report "$DEV" "$DEV/report" "$OLD" "$REPLAY"
python3 -m e5g_analysis.figure "$DEV/report"
```

The optional figure uses Matplotlib. The [runner](run.py) locks simulation inputs before work starts. The [auditor](../e5g_analysis/audit.py) checks checksums, seeds, policy coverage, pre-switch equality, quotas, outcomes, verification status and replay nesting. The [report](../e5g_analysis/report.py) records CSV hashes and both launch manifests.

## Policies and timing

The [simulation](experiment.py) holds the patient model, observation process and treatment decision rule fixed. The [policy](policy.py) changes reassessment allocation only. D selects the oldest reports. K, T, R and F are the [E5f controls](../e5f/README.md) for E5d, E5e, fallback repair and full early optimization. E uses F only at month 6. L uses F only at month 12. Both use T at other return visits. P requests full joint retention at months 6 and 12 and applies T if the joint search has no verified solution. All decisions use the policy's own visible history.

The [paired contrast table](../docs/e5g/contrasts.csv) subtracts the reference within each training and assessment block. Ten thousand assessment agents per block contribute one difference. Timing uses four arms on the same patients.

| Quantity | Calculation |
|---|---|
| Month 6 without and with later optimization | E − T and F − L |
| Month 12 without and with earlier optimization | L − T and F − E |
| Month 6 main effect | (E − T + F − L) / 2 |
| Month 12 main effect | (L − T + F − E) / 2 |
| Interaction | (F − E) − (L − T) |

The [timing table](../docs/e5g/timing.csv) computes the last three quantities before estimating the paired interval. The main effects add to F − T. The interaction measures how much one switch changes the effect of the other. The [forecast comparison](../docs/e5g/forecast.csv) compares predictions at one common decision queue with realized whole-policy differences. Positive differences in advanced disease and sustained decline indicate worsening. The gap is realized minus predicted. Later decisions and the forecast continuation model can differ, so this gap does not isolate forecast error. Prevention forecasts for K are unavailable.

## Feasibility and fallback

- [Replay](replay.py) rebuilds T's original E5f base queues without changing subsequent history. In [search records](../docs/e5g/searches.csv), `alpha` multiplies K's predicted progression reduction and `beta` multiplies T's predicted sustained-decline prevention. Both gains are relative to local D and floored at zero. The original progression buffer and nonnegative function guard apply at every level. A zero fraction still protects against worsening relative to D.
- [Solver](solver.py) uses the E5f tolerance, grouped scores and bounded integer search. Valid K and T assignments and strictly stronger witnesses are additional candidate solutions. Only patients passing the original checks can be selected. Exact enumeration is attempted after inconclusive searches with at most 5,000 assignments. `enumerated` counts selections tested in the search file and groups enumerated in the summary.
- [Feasibility](../docs/e5g/feasibility.csv) reports all flexible cells and the overlapping subset where both K and T add a strictly positive requirement beyond the original floors. Counts of slots refer to entire groups. Neither slots nor repeated groups count unique individuals. A joint exception is any search without verified positive net gain and all protections. P then retains T, which may itself revert to D. The [queue table](../docs/e5g/queues.csv) counts final fallbacks to D separately. Summed forecast gains are local to a single decision time.
- `zero_net_same_cells` sums zero-retention forecast gains over exactly the cells feasible under the specified retention levels. Subtract `net` to estimate the forecast opportunity cost on these comparable cells. The bounded search and extra witnesses mean these are best verified values found, without an exact optimality claim.

## Outcomes

[Policy means](../docs/e5g/policies.csv) and [block data](../docs/e5g/cohorts.csv) use all starters. [E5f outcome definitions](../e5f/README.md) carry over. The new `repeated` outcome requires a visit below starting function, a later return to baseline or above, and another later visit below baseline. Post-baseline observations occur at 6, 12, 18 and 24 months. A visit count cannot establish uninterrupted duration.

[Observed levels](../docs/e5g/observed.csv), [all groups](../docs/e5g/groups.csv) and [screen](../docs/e5g/screen.csv) use the original thresholds. Marginal groups and intersections overlap. All results are synthetic research outputs. No clinical serving code is involved.
