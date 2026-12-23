# Study E5d · Subgroup-constrained reassessment

[Development protocol](../docs/STUDY_E5D_DEVELOPMENT_PROTOCOL_20261212.md) · [Findings and next decisions](../docs/STUDY_E5D_DEVELOPMENT_RESULTS_20261212.md) · [Audit](../docs/e5d/audit.json)

The agent allocates synthetic reassessment opportunities. No clinical decision layer or production service was changed. [policy.py](policy.py) takes three observed binary attributes, prior request history and released E5c forecasts. Only [experiment.py](experiment.py) constructs evaluation groups with hidden traits. The unchanged E5 simulation calls its ranking interface under the internal name G. A binary priority mask supplies the exact chosen slots. The recorded study names are D, J, A and K.

## Reproduction

Run from a completed checkout at the project root with the terminal-research package versions in the audit. Use an unused output directory. Keep previous studies in place. The launch snapshot contains the protocol and simulation. Analysis and optional Matplotlib rendering are in the completed checkout.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
OUT=artifacts/study-e5d-replay
python3 -W error::RuntimeWarning -m e5d.run --output "$OUT" --jobs 4
python3 -m e5d_analysis.report "$OUT" "$OUT/report"
python3 -m e5d_analysis.figure "$OUT/report"
```

Only interrupted, compatible simulation runs accept `--resume`. The [auditor](../e5d_analysis/audit.py) checks record and source hashes, seeds, counts, cell quotas, forecast constraints, first-versus-repeat assignments, subgroup denominators, benefit and burden. [Reporting](../e5d_analysis/report.py) uses paired cohort differences. An independent fixture test checks the rerun D and J decisions and results against the corresponding E5c simulation at the same seeds.

## Reading the exports

- [Policies](../docs/e5d/policies.csv) and [cohorts](../docs/e5d/cohorts.csv) use absolute means per starting patient. D is oldest first, J is E5c, A fixes local access with one common ranking, and K adds local outcome constraints and a progression buffer. The letter A is specific to E5d. It is unrelated to the no-request arm in E5.
- [Contrasts](../docs/e5d/contrasts.csv) and [groups](../docs/e5d/groups.csv) subtract the named reference. Probabilities are fractions. Multiply by 100 for percentage points. Group members count histories across cohorts. Means weight each cohort equally. Use the paired interval for a difference. The `positive` column counts positive differences regardless of desirability.
- Group labels `older=1`, `comorbid=1` and `fit=0` mean age 50+, comorbidity present and lower baseline fitness. The three binary digits in `cell=101` give age, comorbidity and fitness in that order. Thus 101 means age 50+, no comorbidity, higher fitness. Hidden susceptibility and recovery do not enter ranking.
- `level_m` denotes mean function at month m, `fall_m` a decrease from the previous visit and `below_m` a value below the person's initial function. `persistent` means at least one pair of consecutive post-baseline visits below starting function, even after later recovery. `worse_D` and `better_D` are matched terminal comparisons against D only.
- [Observed groups](../docs/e5d/observed.csv) provide the six prespecified subgroup levels. [Screen](../docs/e5d/screen.csv) separates the older outcome checks from the full E5d rule. Only base K minus D decides advancement.
- [Queues](../docs/e5d/queues.csv) sum counts over blocks by visit. The fourth cell bit marks any prior request. A flexible cell has both allocated and unallocated eligible members. Fallback retains the local D assignments. Displaced slots compare each policy with D on its own current queue. Predicted gains overlap across visits and should never be added as realized outcomes.

The [site audit](../e5c/README.md#local-workflow-timing-audit) remains the entry point for future authorized timing data. The example is fictional.
