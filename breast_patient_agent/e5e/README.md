# Study E5e · Reassessment and sustained functional decline

[Buffer protocol](../docs/STUDY_E5E_BUFFER_PROTOCOL_20261212.md) · [Trajectory protocol](../docs/STUDY_E5E_DEVELOPMENT_PROTOCOL_20261212.md) · [Findings](../docs/STUDY_E5E_DEVELOPMENT_RESULTS_20261212.md) · [Audit](../docs/e5e/audit.json)

Both parts are synthetic research experiments. They share patients and random draws. Neither alters the clinical serving code. The [E5d data dictionary](../e5d/README.md) describes the original services, access cells and subgroup labels.

## Reproduce

Use Python 3.9 with the terminal-research versions recorded in the audit. Run from a completed checkout retaining the archived studies. Use an unused output directory. Only interrupted simulation runs with matching inputs accept `--resume`. The original launch snapshot contains simulation and protocol files. The completed snapshot additionally contains the post-run analysis. Plotting requires Matplotlib.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OUT=artifacts/study-e5e-replay
python3 -W error::RuntimeWarning -m e5e.run --output "$OUT" --jobs 4
python3 -W error::RuntimeWarning -m e5e_analysis.report "$OUT" "$OUT/report"
python3 -m e5e_analysis.fallback "$OUT" "$OUT/report"
python3 -m e5e_analysis.figure "$OUT/report"
```

## Policies and event definition

- D is oldest first. J is the E5c whole-queue ranking. A preserves first/repeat access counts with a common ranking across cells. K adds local constraints and a progression buffer. Z is K with the buffer disabled. T is K with an additional forecast, expanded ranking choices and a sustained-decline constraint.
- The [patient evaluation](experiment.py) uses months 6, 12, 18 and 24. The event is a pair of consecutive observations strictly below the person's starting function. A history with levels 3, 2, 1, 3, 3 has its first event at month 12. A history with levels 3, 2, 3, 2, 3 has none. These observations cannot reveal the duration of decline between visits.
- The [forecast](forecast.py) estimates the chance of first meeting the event definition before the horizon. The probability after an observed qualifying pair is one under either request decision, giving zero incremental prevention. A person starting at zero has no room to decline on this scale. The model uses the same D continuation and active/standard approximation after progression as E5c. Disease progression and functional decline remain distinct.
- The [allocator](policy.py) keeps D's current per-cell quota. T tests K's original weight pairs first, followed by two additional sets based on event prevention. The original feasible progression target is checked before accepting a changed allocation. If no candidate clears every local requirement, T keeps D for that cell. This can leave the additional buffer unrealized. Z still requires nonnegative predicted progression reduction.
- The internal G hook passes each queue's binary selections into the unchanged E5 simulator. Neither new policy observes patient truth, future outcomes or another policy's actions.

## Reading the data

The [auditor](../e5e_analysis/audit.py) checks the source lock, saved records, access counts, forecast constraints, subgroup totals and first-event consistency. The [report](../e5e_analysis/report.py) uses paired block differences. Compare CSV digests against the archived audit. The optional plot is generated from the contrast table.

The [exploratory fallback analysis](../e5e_analysis/fallback.py) counts all allocated slots in cells where T retained D despite a positive buffer target. These are opportunities in affected cells. They do not count individual patients whose assignments would have changed. This post hoc check reads the saved queues without altering the primary comparison.

- [Policy outcomes](../docs/e5e/policies.csv) and [block records](../docs/e5e/cohorts.csv) report absolute means. `first_12`, `first_18` and `first_24` are mutually exclusive fractions of all starting patients and sum to `persistent`. They are not conditional incidence rates. `below_24` measures status at the last observation only.
- [Overall differences](../docs/e5e/contrasts.csv), [group differences](../docs/e5e/groups.csv) and [observed levels](../docs/e5e/observed.csv) use arm minus reference. Multiply a probability difference by 100 for percentage points. The column `positive` is the number of positive paired differences irrespective of desirability. The subgroup denominator counts histories across blocks, while the interval weights blocks equally.
- [Decision criteria](../docs/e5e/screen.csv) show successive screens under E5c, E5d and E5e requirements applied to the same current cohorts. Only base T minus D is primary. A subgroup interval does not certify safety for individuals.
- [Queue records](../docs/e5e/queues.csv) aggregate windows within visits. Flexible cells have at least one available slot and one unselected eligible patient. `buffer_changed` compares the zero-buffer and buffered choices on the visible Z or T queues before adding the trajectory requirement. `added_rankings` counts cells won by one of the added rankings. `forgone_floor` counts fallbacks despite a positive target. `prevention` is T's local predicted total reduction relative to D on the same queue. These predictions overlap across visits and are unsuitable for summing into a treatment effect.
