# Development studies after Study E1

[Research findings](../docs/FOLLOWUP_RESULTS_20261212.md) · [Aggregate tables](../docs/followup/) · [Frozen E1 report](../docs/STUDY_E1_CONFIRMATION_RESULTS_20261212.md)

This research-only package is outside the frozen patient and TreatmentRx agent packages. All parameters are fictional. Nothing registers a breast workflow with the service. The four stages are months 0, 6, 12 and 18. The endpoint is measured at month 24.

## Reproduce in a fresh directory

Use the same Python version and pinned terminal-research extras as the archived pilot. The replay verifies source, grid, Python version and fit identities. The optional plotting step can run under another interpreter with matplotlib. From the repository root run

```bash
export PYTHONPATH=src:breast_patient_agent
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m unittest discover -s breast_patient_agent/tests -p test_followup.py
OUT=artifacts/followup-reproduction
python3 -m followup.run --output "$OUT"
python3 breast_patient_agent/followup/figures.py "$OUT/export"
```

The default input is the local archive `artifacts/selection-timing-e1-pilot-v1`. If the cache is absent, supply a compatible development archive with `--pilot`. To create one in a new path, use the [E1 snapshots command](../selection_timing/README.md) with the matching E1 sources. The replay reads only the 20 pilot snapshots and the archived hash list. The E1 confirmation archive is never needed. Keep existing completed experiment folders immutable.

The development runs used the individual module entry points. The wrapper calls the same calculations in sequence and requires a fresh path. Each output contains summary results only. If a block fails, inspect the error and preserve its seed. The report rejects an incomplete set of blocks. Audit an existing run without refitting with

```bash
python3 -m followup.report --input artifacts/followup-v1 --output artifacts/followup-audit
```

## Implementation map

- [timing.py](timing.py) replays E1 using the exact S1 tree. At each visit it propagates each policy's own mass before spending the expected quota. Randomization within a tie is integrated exactly. Infeasible quotas fail explicitly. The fixed rank order is never fitted to endpoints.
- [worlds.py](worlds.py) integrates over hidden traits, true states and measurement errors. Each observed cell contains the current reported disease and function, a recent fall indicator and the previous order or a missing marker. A visible persona is optional. The backward pass computes the expected difference between feasible actions given future simple advice. The forward pass uses simple-advice reach to average contrasts within observable cells **before** choosing a sign. The second forward pass evaluates all four new choices jointly under their own reach. The optional progression check vetoes a change with positive conditional excess probability of an advanced state under the original continuation.
- [cohort.py](cohort.py) samples S1 and S3 from the S1 transition distributions. Each seed generates common baseline, assignment, response, clinician acceptance, patient choice and outcome-noise draws across policies. The streams here differ from E1. The sampled model is checked against exact S1 and S3 values. Only visible histories reach a policy. The clinician fallback reads the same record.
- [stack.py](stack.py) adapts the eleven terminal learner families to agent observations. The narrow treatment interactions use active disease and function. The richer interactions include recent fall, last order, relapse, prior intensified share and optionally the visible persona. The nonlinear version adds products with disease and function. The seven original families and four additions follow the [terminal library order](../../src/treatmentrx/estimation/terminal_headroom.py). The original randomized benchmark has a different feature schema and assignment model. Its validation rules remain unchanged.
- [bridge.py](bridge.py) fits the original four-learner combination and the adapted LS-11 on the same unassisted logs. The native combination gives its greedy action at every two-option visit. No uncertainty gate is applied. The LS-11 comparison uses five patient-level outer folds, three continuation passes, the original inner loss selection and nonnegative weighting routines, and logged probabilities of intensification. It excludes forced visits from contrast fitting and uses zero continuation value after entry into the absorbing state. The held-out assessment trajectories never enter training or penalty selection. All arms share clinician acceptance of 0.90. The noisy endpoint is available for fitting and the evaluator uses noise-free benefit.
- [choice.py](choice.py) separates advice, clinician acceptance, the order and actual receipt. The patient can decline an intensified order and receive standard care. The next transition uses receipt. Only full-receipt usual-care data are permitted for learner training. Choice experiments run separately on S1. No learner is trained on receipt as if the order probabilities were receipt probabilities.
- [report.py](report.py) cross-checks the four E1 reference values per fit, workload residuals, scenario coverage, seeds, weights and order counts. It exports tables and hashes. The audit identifies code at reporting time. This is an exploratory run without a prospective lock.
