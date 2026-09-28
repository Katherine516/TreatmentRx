# Dose inference v3: fixed protocol and workflow

## Aim

This protocol implements the next sequence from the [v2 results](UNCERTAINTY_REVISION_V2_RESULTS.md):
retain a measured treatment-effect modifier, choose optional curvature on
development patients, measure how sample size changes usable uncertainty, audit
the overlap screen, then run a locked, larger repeated-simulation assessment.
The clinical recommendation gate remains closed. The fictional modifier is
known before each simulated decision and is not an approved clinical biomarker.

Run all phases in order:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_v3 --workers 4 --output artifacts/uncertainty_v3.html
```

An interrupted run can resume only from its recorded protocol and source hashes:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_v3 --workers 4 --output artifacts/uncertainty_v3.html --resume
```

The program writes `.protocol.json` before generating data and checkpoints its
`.json` results. It refuses overwrite and rejects a resume if any scientific
source file or protocol setting changed. HTML is produced only after the study
finishes. Four processes are numerical workers in one local task.

## Phase 1: development-only complexity selection

Both candidates retain an intercept, six mandatory decision-time variables and
the recorded modifier, with separate coefficients for each treatment and dose at
each stage. The lean model has **8 coefficients**. The expanded model adds four
prespecified curvature/interaction terms and modifier × activity, for **13**.

Three grouped folds within the 300 development patients estimate each basis's
mean squared prediction error for **observed immediate reward**. This is an
observable score; it does not use simulated true effects or patient outcomes in
the inference or final-test partitions. The expanded model is selected only if
its patient-paired loss improvement exceeds one standard error. If a candidate
cannot fit all action/stage cells, its loss is unavailable. If both fail, the
lean reference is retained for reporting and all decisions review.

The selection criterion assesses immediate-outcome prediction, which does not
guarantee that the earlier-stage continuation value is correctly specified.
That limitation is tested by coverage in phases 2 and 4. The selected basis,
out-of-fold losses, failures and inference design conditions are recorded for
every dataset.

## Phase 2: sample-size stress study

The following grid is fixed before any new data are generated:

| Scenario | Total cohort sizes | Independent datasets per size | Whole-patient bootstrap draws |
|---|---|---:|---:|
| Delayed high-dose harm | 600, 2,000, 6,000 | 12 | 49 |
| Older/lower-renal population shift | 600, 2,000, 6,000 | 12 | 49 |
| Recorded modifier affects treatment response | 600, 2,000, 6,000 | 12 | 49 |

All sizes reserve 300 development patients for policy and inference-complexity
selection. Larger cohorts contribute more patients to the 30% inference and 20%
test partitions; unused additional development patients do not enter any fit.
Thus differences mainly reflect larger inference and test samples, rather than
a larger policy-selection sample. Within each dataset the policy is frozen
before conditional effect inference. Across repetitions it is selected anew.

Pilot metrics include all-family coverage, interval availability, false
recommendations, abstention, selected complexity, action/stage counts, and
unpenalized Gram matrix condition diagnostics. A condition diagnostic describes
instability; it is not a new decision threshold. Failed fits and failed
bootstrap resamples remain in the denominator and lead to review. Twelve
datasets and 49 draws yield coarse estimates, so this is a development study.

## Phase 3: overlap audit

The grid crosses total N=600/2,000/6,000 with high-dose prescribing
multipliers 0.02/0.1/1.0, with **50 independently generated cohorts per cell**.
The multiplier changes the assignment odds, never the dose amount or the safety
menu. All cohorts use a separate seed schedule from the stress and locked studies.

The current screen requires fitted propensity ≥0.05, local count ≥5, local
inverse-propensity effective count ≥5 and in-range decision-time covariates.
The prespecified conservative candidate keeps these checks and additionally
requires the **two-sided 95% Wilson lower bound** of the local observed
action frequency to be ≥0.05. It is a conservative neighborhood diagnostic,
not a confidence bound for the exact conditional propensity at a given patient.

Only the audit reads the simulator's true assignment probability. It counts,
per independent dataset, whether **any** truly below-0.05 feasible action was
incorrectly cleared and whether **any** truly supported action was denied.
Failing to fit a propensity counts as denial. Counts pooled over correlated
probes are descriptive only and receive no binomial confidence intervals.
The second event is labeled "non-clearance above the propensity floor" in the
report: an action may correctly fail because of sparse local counts or effective
sample size despite a true propensity above 0.05. It is an opportunity-cost
diagnostic, not necessarily an error.
The locked decision rule uses the already specified conservative screen
regardless of the audit's outcome, so the audit cannot tune that rule.

## Phase 4: locked assessment

With a third independent seed schedule, all **seven** prespecified scenarios run
at **200 independently generated datasets each**, N=600 and **499 whole-patient
bootstrap draws per available dataset**. The development-only complexity rule
and conservative overlap screen are fixed before this phase. The output retains
both experimental simultaneous-band methods. All 14 feasible contrasts across
six fixed patient/stage probes share the selected policy's frozen continuation.

For each method, dataset-level Wilson intervals measure full-family coverage,
any false research recommendation and interval availability. Abstention,
conditional error among issued research recommendations, interval width and
candidate regret are reported separately. A dataset with no usable bands is a
coverage failure and reviews all probes. Scenarios have paired seed schedules;
they are not pooled into a single fictitious binomial sample.

The earlier exploratory thresholds are coverage Monte Carlo lower bound ≥0.90
and family false-recommendation upper bound ≤0.10 in **every** scenario, with
the full 200/499 run. An unsupported rare-dose negative control may fail the
availability/coverage criterion while safely abstaining; the report does not
convert that into approval or remove the difficult action retrospectively.
No result can set `clinical_release` to true.

## Real-data contract after this synthetic work

The next data request needs one record per decision with disease definition,
site, patient and visit identifiers, decision timestamp, medication identity,
formulation/route and exact dose, prior treatment and response, activity, age,
sex, renal function, toxicity, a **named measured modifier** with units and
timestamp, clinically feasible action menu, follow-up outcome and timing, and
switch/rescue/censoring/death indicators. Stage and dose-specific counts, local
representation, missingness, measurement timing and outcome definition must be
auditable before fitting. The observed modified action must have sufficient
support across relevant patient profiles. A field named `modifier` in the
simulation is not an implementable biomarker definition.

The present generator has complete two-stage follow-up and fictional doses.
Censoring, death, rescue strategies, unmeasured modification, external-site
transport and real drug safety require separate protocols and evidence.
