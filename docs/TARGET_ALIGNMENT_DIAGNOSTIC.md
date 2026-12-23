# Stage Specific Target Alignment Diagnostic

This development study investigates why the actual RA serving workflow misses
its nominal simultaneous-coverage target. It is not an oncology model, a new
clinical decision rule, or a confirmatory evaluation. The existing benefit,
multiplicity, safety, and release settings are unchanged.

## Baseline and workflow boundaries

The [baseline manifest](PRIORITY_BASELINE_20261003.json) identifies a recoverable
source archive made before these changes, including existing uncommitted work.
It distinguishes the main RA service, the opt-in dose research StudyBundle, and
the unregistered oncology feasibility drafts. The archived professor email is
preserved; this work does not edit or send it.

## Questions and comparisons

Four instance-local weight interventions run the same six-layer orchestrator on
the same fresh patient bundles: Q-only, dWOLS-only, equal weights, and the current
learned weights. Zero weighting does not refit or recalibrate a member. Thus the
single-member variants isolate aggregation within the existing workflow, not a
fully retuned standalone product. All retain the all-menu pairwise alpha, the
production interval construction, and the actual safety and explanation layers.

Six fixed covariate profiles are separately assessed at all three stages for
all 15 unordered pairs. These probes support per-profile bias and empirical-SD
diagnostics across independent fits. Stage zero is a model-only diagnostic,
not an enabled initial-decision service. They do not claim full ingestion or
clinical safety validation for those fixed profiles.

A fifth fixed-profile comparator freezes the Q continuation surface from one
independently trained anchor cohort. The anchor is the same across outer fits;
regression and censoring nuisance fits still vary. It is conditional evidence:
freezing changes both the pseudo-outcome target and its variability, and partial
pooling couples stages. It is not an additive attribution of continuation error,
a full bootstrap, or a validated alternative estimator. The anchor's sampling
uncertainty requires a later multi-anchor study.

## Reference targets

| Reference | Definition | Important limitation |
| --- | --- | --- |
| Retained mean path | Existing oracle recursion divided by remaining stages; future reward weighted by retention | Mean transitions do not integrate the stochastic process; this is not exact optimal value |
| Complete followup mean path | Same recursion without dropout, divided by remaining stages | Different intercurrent-event target; still a mean-path approximation |
| Immediate blip | Generator's current-visit latent blip difference | Excludes delayed consequences; outcome clipping can make it differ from observed-outcome contrasts |

All references use the full synthetic arm menu. Current safety feasibility is
applied by the serving workflow, but future safety-constrained policy values are
not established. Reference sensitivity must not be used to choose whichever
target gives the most attractive coverage.

The Q model applies censoring weights while its historical oracle discounts
future reward by retention. Whether dropout means missing follow-up or an end
to the utility process is therefore an unresolved scientific choice. This is
not fixed by giving both numbers the same estimand fingerprint. The single-visit
dWOLS fit also cannot be made sequential merely by rescaling Q values.

## Sampling and summaries

Each subprocess independently trains the production models and assesses fresh
patients, with four variants paired within a fit. Training and selection use
the current production split; its selection/calibration reuse is reproduced,
not misrepresented as an untouched final test. No simulator reference enters
training, weights, thresholds, or deployment decisions.

Serving summaries separate stages and fitted continuation-gap strata. The
diagnostic boundary is a top-two gap of at most 0.02 at the next stage, taking
the smallest gap over current actions on simulator mean transitions. It is not
a clinical threshold or a prospective patient subgroup definition.

Report all-pair and selected-leader reference coverage, research recommendation
counts, false minimum-benefit claims against each named reference, failures,
and safety invariants. Overall all-pair coverage counts failed requested patient
assessments as noncoverage within completed fits. Stage and boundary summaries
condition on completed rows. Fit failures remain explicitly reported; no
failure is evidence of safety. Monte Carlo SE for all-pair coverage uses
independent fit-level rates. Leader-family proportions are descriptive pooled
counts, not independent-patient confidence intervals.

Fixed-profile outputs retain every arm pair and independently fitted estimate,
with mean bias, empirical SD, reported SE, width, and coverage by reference.
Do not combine correlated pairs or profiles as independent repetitions, or
substitute varying-patient error spread for fixed-profile sampling SD.

## Execution and preservation

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.target_alignment --replications 20 --patients 20 --cohort-size 400 --base-seed 202612000 --output artifacts/target_alignment_n400.json
```

The command writes the protocol, source hashes, seeds, and reference definitions
before launching workers. It refuses existing result or protocol paths. Keep
failed or interrupted protocols rather than overwriting them; use a new output
name for a new run. Generated artifacts remain local and ignored by Git.

Twenty fits are a development screen, not sufficient confirmation of a 95%
coverage procedure or rare false-recommendation rates. A larger-cohort run is
a bias/variance sensitivity comparison, not a clinical sample-size calculation.

## Decisions after the diagnostic

First resolve the intended continuation and dropout target. Then evaluate
compatible models and uncertainty methods against that target, with honest
selection/calibration partitions. Only after fixing and freezing a procedure
should an independent confirmation protocol be sized. No automatic model winner,
clinical gate change, or threshold relaxation is part of this diagnostic.
