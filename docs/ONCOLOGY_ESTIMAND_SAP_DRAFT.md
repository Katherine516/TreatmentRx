# Breast Cancer Initial Decision Study Draft

This is a review draft for a first oncology treatment-value study, not an
approved clinical protocol. It deliberately starts with one decision point.
The existing RA response scale, treatment arms and minimum-benefit constants
must not be reused. Glioblastoma first needs a separate event-adjudication
protocol described in the companion data-feasibility document.

## Proposed question and unresolved choices

The proposed population is adults with HR-positive/HER2-negative metastatic
breast cancer at one explicitly defined treatment-line transition. This is a
project proposal, not a determination that a particular cohort or treatment is
appropriate. The exact line, eligibility criteria, action catalog and reference
strategy require breast-oncology and biostatistics review before fitting.

| Estimand element | Proposed direction | Required decision before analysis |
| --- | --- | --- |
| Population | One molecular subtype, disease setting and line transition | Inclusion/exclusion, prior therapy and eligibility ascertainment |
| Time zero | Eligibility, covariate freeze and treatment assignment aligned at a landmark | Exact date and any permissible treatment-assignment window |
| Strategies | At least two clinically feasible regimen-and-dose strategies | Named catalog, schedules, reference, deviations and support |
| Outcome | One clinically interpretable longitudinal outcome | OS or PFS definition; progression criteria and death handling |
| Horizon | Fixed before examining comparative effects | Clinically meaningful duration supported by follow-up |
| Summary | Candidate absolute survival difference or RMST difference | Choice, units and outcome direction |
| Intercurrent events | Explicit strategy per event | Switching, discontinuation, rescue, toxicity, death and loss to follow-up |
| Decision threshold | Benefit on the chosen outcome scale | Minimum worthwhile benefit, harm trade-off and familywise error tolerance |

No deployable EstimandContract is constructed while these elements are missing.
A response-prediction study on public neoadjuvant data would be a different
protocol, not an alternative dataset for this causal target.

## Identification and data preparation

Specify a target-trial table before constructing the analytical cohort. Align
eligibility, assignment and follow-up so survival until a later treatment does
not create immortal time. If treatment assignment has a grace period, specify
an appropriate emulation rather than simply assigning future treatment to time
zero. Repeated decisions require patient-clustered analyses and a new sequential
target, not duplication of independent baseline records.

Draft the confounding DAG jointly with clinicians. Record the availability time
of stage, receptor/assay results, prior treatment and resistance, performance
status, organ function and other prespecified prognostic/tailoring variables.
Assess whether important reasons for treatment selection are unobserved. Fit
propensity/censoring nuisance models only on their allowed partitions. Check
support by action, line, site and prespecified profiles. Trimming, clipping and
any change in target population must be prespecified and reported.

Missingness is not zero. Define imputation, missingness indicators and sensitivity
analyses using development data only. Keep death, progression, toxicity and
dropout distinct. Specify whether death is part of a composite endpoint or a
competing event for the chosen target; it cannot be indiscriminately censored.

## Development and model selection

Begin with clinical covariates and an independently checked survival baseline.
Compare candidate nonlinear and treatment-modifier terms under a bounded model
library. Select against the prespecified treatment-value target, not only
observed-outcome prediction error. An observational association, a well-calibrated
risk prediction and a valid treatment contrast are different validation claims.

For later sequential work, compare low-dimensional and partially pooled
continuation corrections using training-only cross-fitted targets. Keep reward
and continuation components traceable; avoid averaging estimates tied to
different continuation policies. Retain failed fits and rare-action failures in
the denominator. No model is declared validated by increasing bootstrap counts.

## Partitions and inference

Partition by patient, with distinct development, calibration, locked final test
and external site/time assessment roles. All images, tissue samples and serial
measurements from a patient remain together. Freeze preprocessing, feature
selection, model selection, thresholds and action rules before final testing.
Record when an inspected test set becomes consumed development evidence.

Reproduce the complete selection-and-decision procedure during uncertainty
evaluation. Define the family of contrasts before analysis and report both
patient-level simultaneous coverage and pointwise diagnostics. Resampling must
preserve patient trajectories and sequential model fitting. Account for
nonregular treatment-switching boundaries; a conditional regression standard
error alone is insufficient.

## Evaluation and prospective sizing

Use distinct development and confirmation seeds. Vary action frequencies,
censoring, nonlinear effects, omitted modifiers, treatment-switching boundaries,
site shifts and event rates. Include negative controls and intentionally
misspecified models. Determine the number of independent simulated datasets
from the desired precision of coverage/error-rate estimates. Determine patient
and event sample sizes separately, after feasibility counts and a benefit target
are available.

Report all-pair coverage, selected-policy contrast coverage, false recommendations,
abstention by reason, regret where synthetic truth exists, effective sample size,
fit failures, calibration and prespecified subgroup results. The full human-agent
policy includes clinician action after abstention; do not impute the model's top
score as that action. Separate full-system value from value conditional on a
research recommendation. A high abstention rate is not itself proof of safety.

## Approval and release boundaries

The professor approves the estimand, identification assumptions, model-selection
target, inference family, error tolerances and sizing protocol. The oncologist
approves eligibility, regimen comparisons, safety rules and clinical meaning of
the benefit threshold. Data governance approves access, linkage, retention and
disclosure. External evaluation precedes any approved prospective silent study;
an advisory system or clinical trial requires additional authorization and
evidence. The current implementation enables none of these releases.
