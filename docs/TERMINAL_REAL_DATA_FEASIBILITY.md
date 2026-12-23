# Real-data feasibility review for the terminal-outcome ensemble

Status: unexecuted review checklist. No real cohort is available. Neither a
simulation success nor this document authorizes prospective or clinical use.

## Decisions before cohort analysis

1. Specify disease, eligibility, time zero, biomarker and units. Define whether
   higher, lower or proximity to a target is desirable; do not inherit fictional
   higher-is-better labels without clinical review.
2. Confirm four treatment decisions and observations near months 0, 6, 12, 18,
   and 24. Define visit windows, switching, adherence and medication/dose codes.
3. Specify the intervention menu and history-dependent feasibility with a clinician.
4. Address actual death, missingness, rescue and competing events. Complete-data
   simulation assumptions are not a policy to exclude incomplete patients.
5. Establish provenance, permitted use, IRB/ethics requirements, de-identification,
   access controls and retention rules. Patient data must not enter Git.

## Required patient-level fields

- Stable pseudonymous patient ID, eligibility and time-zero information.
- Timestamped biomarker measurements and units, including the 24-month value.
- Treatment, dose, route and start/stop times; predecision history and prior actions.
- Baseline/time-varying confounders from a causal diagram, measured before their
  corresponding decisions. Tailoring variables cannot replace adjustment variables.
- Visit processes, missingness reasons, death and follow-up status.
- Known trial assignment probabilities, or an explicit observational identification
  analysis including the limitations of no-unmeasured-confounding assumptions.

## Read-only feasibility outputs

Report unique participants, visit completeness and timing, stage/action counts,
history-conditional overlap, missingness, endpoint distributions and feasibility.
Assess transport to the intended population. Do not discard incomplete patients
simply to force this synthetic data contract to pass.

Prepare patient-disjoint development/evaluation, site or temporal validation where
appropriate, and precision calculations for the actual menu. Prespecify learners,
weight search, comparators and failures. Reassess later-stage support at N=1,000.

## Review boundaries

A biostatistician and clinical investigator must review the endpoint, estimand,
identification, feasibility and analysis plan. Retrospective research, prospective
silent evaluation and clinical recommendation are separate approvals. Human
fallback cannot be valued without observing what humans actually do. Oncology
and demographic calibration require separate protocols. Email sending is on hold.
