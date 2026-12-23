# Study E1 · Reproduction guide

[Protocol](../docs/TREATMENT_SELECTION_AND_TIMING_PLAN_20261212.md) · [Development results](../docs/STUDY_E1_DEVELOPMENT_PILOT_20261212.md)

This package extends the two research agents through adapters. It leaves clinical serving, the patient transition tables and Study D's frozen source set unchanged. The development and confirmation entry points are separate.

## Completed confirmation

[Frozen protocol](../docs/STUDY_E1_CONFIRMATION_PROTOCOL_20261212.md) · [Manifest](../docs/e1_confirmation_manifest.json) · [100-cohort results](../docs/STUDY_E1_CONFIRMATION_RESULTS_20261212.md)

The run used detached Git commit `2a499dc` with the original Python 3.9.7 interpreter and research dependencies. The `confirmation` module checks the lock with `--check`. The single-use `--freeze` mode validates the pilot archive. Launch used `--launch --jobs 12 --output` with an absolute path to a fresh folder. Unresolved failures prevent confirmation. The completed output under `artifacts/selection-timing-e1-confirm-v1` is immutable.

To check the saved results without refitting, run these commands from the main repository root. The first requires SciPy. The second uses matplotlib and the exported audit.

```bash
PYTHONPATH=src:breast_patient_agent python3 -m selection_timing.confirmation_report artifacts/selection-timing-e1-confirm-v1
python3 breast_patient_agent/selection_timing/confirmation_figures.py
```

The [aggregate files](../docs/e1_confirmation/) include the paired results, analysis audit, tables and figures. Post-run reporting scripts live in the main checkout. They are separate from the frozen estimation source.

## Development procedure from the repository root

Use Python 3.9 with the NumPy and SciPy versions in the project's terminal-research extras. The optional figure export needs matplotlib. The completed run lives under `artifacts/selection-timing-e1-pilot-v1`. Use a **new** output directory for reproduction. Avoid altering the original plan, whose hash is part of the study inputs.

```bash
export PYTHONPATH=src:breast_patient_agent
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
OUT=artifacts/selection-timing-e1-reproduction
python3 -m unittest discover -s breast_patient_agent/tests -p test_selection_timing.py
python3 -m selection_timing.snapshots --jobs 8 --output "$OUT"
python3 -m selection_timing.twins --jobs 3 --output "$OUT"
python3 -m selection_timing.runner --output "$OUT"
python3 breast_patient_agent/selection_timing/report.py "$OUT" "$OUT/export"
```

To resume interrupted training or evaluation, use `--resume` on the corresponding command with the same folder. Any failure file requires review. The evaluator refuses a different source manifest, missing fit hashes or a different observation grid. An incomplete verification set leaves the summary unverified. After completing verification, rerun the evaluator with `--resume` to refresh that status. The exporter requires a verified result. Run durations and derived file hashes vary between machines.

## What changed

- [snapshots.py](snapshots.py) trains one native TreatmentRx research agent per cohort, including 100 ordinary trajectory bootstrap draws. Captures a decision snapshot on every distinct two-option S1 model input. Coverage is exhaustive because this agent's cache key includes all features used by its estimators and support rule. Revisit that key if learning features change.
- [policies.py](policies.py) separates the action from the offer probability. Only research interventions can substitute the simple action. A native recommendation card never accompanies a substitution. The clinician records both the probability conditional on the realized offer and the marginal order probability.
- [twins.py](twins.py) extends the patient interaction loop. Clone the same population per policy, feed each actual order through the existing patient agent and recompute the next observation. Separate stream keys cover offers, acceptance, fallback and clinical transitions. Only two example traces per fixture arm are saved. The oracle file holds evaluation truth separately.
- [tree.py](tree.py) reuses the Study D history tree for B24. It integrates all omitted advanced branches forward with the only feasible action to recover month-24 state and expected function declines. The probability of any order change follows shared prefixes of each coupled pair until its first different order.
- [evaluate.py](evaluate.py) computes primary, interaction, control and fixed-history effects. Conditional offer rates are calculated per fit and visit under LG. Controls include original Study D behavior, separately matched simple rates, a fixed quarter rate and equal total workload. A fit's selected weights and penalties are held fixed across policies.
- [runner.py](runner.py) validates inputs, records failures, computes paired uncertainty, revalues at alternative acceptance rates and applies the prespecified sizing formula. [report.py](report.py) exports tables, the plot and an audit with file hashes. Its primary means and required counts are recomputed from arm values using the Python standard library.

## Reading the output

`training.json` and `fit_hashes.json` identify source files, the plan, seeds and native snapshots. `evaluation.json` records evaluation versions. `records/` contains one aggregate file per pilot fit. `checks/` contains the independent patient-loop comparisons. `summary.json` includes the integrity verdict. The repository includes [aggregate outputs only](../docs/e1_pilot/). The first local evaluation used the same 23 fits and was repeated after extending the verifier to secondary outcomes. This is one pilot, not two independent samples.

Rows in `paired.csv` are training fits. `arms.csv` and `subgroups.csv` report population-weighted expected effects. In `visits.csv`, eligible and offer counts are per starting patient. Stage rates are means of within-fit ratios. S-full and the two Study D regression arms use all two-option visits as the rate denominator. A patient's acceptance is fixed at full adherence. The 90% acceptance parameter belongs to the clinician.

No result establishes real treatment efficacy or safety. Confirmation needs a new frozen protocol, disjoint seeds, a separate output directory and an explicit launch decision.
