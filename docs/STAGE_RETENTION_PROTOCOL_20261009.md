# Stage-aware retention and target calibration: prospective development protocol

Written before accessing the fresh results. This implements the next priorities
from `RETENTION_ROBUSTNESS_RESULTS_20261008.md`; it does not amend that study's
predictions or rerun its consumed seeds. Research only; serving, confirmation,
clinical target decisions and the unsent professor email remain unchanged.

## Scientific target and comparison

Retain the independent frozen Q continuation policy, conditional sequential
mean-benefit contrasts, six actions, 15-pair Bonferroni family and strict
lower-bound > 0.02 recommendation rule. Retained benefit ends at dropout;
complete follow-up remains a separate scientific target, not an ensemble
member to blend with retained benefit. Neither target is declared clinically
preferred. Inference is conditional on the separately fitted frozen policy,
not uncertainty about the process that learned that policy.

| Candidate | Retention data and model | Observation weights |
| --- | --- | --- |
| Complete anchor | No retention multiplier | Existing linear-probability weights |
| Full pooled | Main N=800, existing 17-term logistic | Existing weights |
| Stage intercept | Main N=800, 17 terms + stage-1 intercept | Existing weights |
| Stage response | Main N=800, preceding terms + stage-1 centered-response slope | Existing weights |
| Stage weights | Same stage-intercept fit | Its cumulative stage-aware fitted probabilities |
| Auxiliary stage | Independent source N=3,200, stage-intercept model | Existing weights |
| Calibrated auxiliary | Same source + two target-stage intercept corrections, target N=800 | Existing weights |
| Small calibrated auxiliary | Same source + corrections, nested target N=200 | Existing weights |

All main/arm/intercept penalties remain 0.0001; the additional stage-response
deviation penalty is fixed at 0.1. Return probabilities are floored at 0.05
after fitting. Calibration offsets use **unfloored latent source logits**,
not logits of clipped probabilities. Calibration cannot correct an arbitrary
source/target slope difference. No grouped candidate, oracle multiplier,
adaptive penalty choice or assessment-based winner selection is included.

Risk stages are zero-based 0 and 1. Stage-aware prediction requires an explicit
nonterminal stage. Every risk stage requires observed returns and losses and at
least five independent people; the full models additionally retain per-action
independent support requirements. Unknown missingness is rejected. Window identity
`synthetic_ra_three_equally_spaced_decision_windows_v1` is an explicit synthetic
declaration, not evidence that real sources have compatible follow-up windows.
Reasons for leaving, truth fields and future covariates are not predictors.

The weight ablation refits its own reward and transition models. Its cumulative
probability denominator floor remains 0.05 and stabilized weight range 0.1–10.
Other candidates share exactly the same within-draw backbone. A multiplier-only
change must leave terminal estimates identical; the weight ablation need not.

## Fresh development design

Eight independent dataset sets per world, main/policy N=800, independent source
N=3,200, three complete assessment trajectories, B=40, 256 integration nodes,
1,024 audit nodes, 3,200 reference draws. Stages 1 and 2 receive value/interval
assessment; probability probes cover stages 0 and 1 at response 0.3/0.5/0.7/0.9
for every action. Probes are a correlated design grid, not patient observations.
There is no full-horizon stage-0 inference claim.

| World | Base seed | Mechanism |
| --- | ---: | --- |
| Baseline | 204010091 | Original conditional mechanism in source and target |
| Stage shift | 204110091 | Dropout log odds -0.7 at stage 0, +0.7 at stage 1 in both |
| Auxiliary follow-up | 204210091 | Source-only dropout log odds +0.8; target unchanged |

Worlds use separate blocks. Candidates within a world use paired datasets.
Worker spacing is ten; offsets 0/1/2/3 denote policy/main/assessment/source.
All prior blocks through 203910081 and reserved confirmation 203010081 are
protected. No treatment mechanism is inferred from demographic composition.

The small target calibration sample is the first 200 independently generated
main patients. Each bootstrap resamples these 200 and the remaining 600 within
their two fixed strata, then concatenates them for all main fits. Calibration
on 200 uses the same first stratum; calibration on 800 uses the entire draw.
The independent source is patient-resampled separately. Each draw refits source,
calibration, main retention, rewards and transitions. Sharing a fitted source
within a draw does not treat its uncertainty as known. Stratification fixes
the nested sample sizes; comparisons with previous unstratified studies are
not controlled replications.

Any failed draw makes that candidate's intervals unavailable. Failed workers,
point fits and unavailable intervals stay in requested operational denominators.
Successful RMSE/width summaries disclose their denominators. Bootstrap B=40 and
eight independent datasets are a small screen, not a coverage acceptance study.
Report dataset-level MCSE and paired exploratory delete-dataset jackknife SE;
do not treat 24 profiles or 360 action contrasts as independent datasets.

## Predictions frozen before the run

1. In the stage-shift world, stage intercept versus pooled will reduce stage-1
   value RMSE at least 10% and stage-1 probability-probe RMSE at least 15%.
   Score both parts separately; also report coverage, bias and width.
2. In the auxiliary-follow-up world, target N=800 calibration versus raw
   auxiliary will reduce stage-1 value RMSE and stage-1 probe RMSE each at least
   10%. Do not require narrower intervals: target calibration adds uncertainty.
3. In that world, calibration N=200 will have at least 10% wider median stage-1
   intervals than N=800. Report error and coverage even if this prediction fails.
4. In the stage-shift world, stage-aware weights will change stage-1 RMSE by
   less than 10% relative to the stage-intercept multiplier with legacy weights.
   This isolates an observation-weight hypothesis, not a safety claim.
5. In baseline, the additional stage-response term will not reduce RMSE by
   10% or more versus the stage-intercept model. Record a contrary result.
6. Every common terminal bootstrap contrast must be identical for the seven
   legacy-weight candidates; any difference is a software failure. Report the
   separate weight-ablation differences, without applying that identity rule.

Reference budget: 3.5 Monte Carlo SE <= 0.002 for each pair. Integration
refinement budget: maximum contrast change <= 0.001. Report recommendation
counts, below-margin recommendations, reference-band ambiguity and abstention.
Zero observed false recommendations does not establish clinical safety.

## Execution and decision boundary

Run `PYTHONPATH=src python3 scripts/run_stage_retention.py --output-dir <new-dir>`.
Freeze source/protocol before fresh outcomes; store each attempted worker and
raw bootstrap draws with source and protocol SHA-256. Resume matching stores
only; never retry a failure until it becomes a success. Archive outside Git.

Next decisions must follow the observed errors. A favorable screen justifies
larger development validation, not promotion. Whole-horizon inference, sparse
treatment-history support, real-data measurement feasibility and clinical
dropout semantics remain separate requirements. Confirmation is still locked.

## Post-run metadata erratum (no change to scientific predictions)

Review found that the frozen identifier above misleadingly said
`equally_spaced`: the existing RA generator actually varies visit intervals
with disease activity and noise. All fitted and reference targets in this study
are next-decision/stage targets; none uses a fixed calendar-time horizon.
After the frozen runs completed, the current identifier was corrected to
`synthetic_ra_next_decision_variable_intervals_v1`, and the batch now propagates
the protocol's declared identifier. The archived source, original manifests,
draws and hypotheses are retained unchanged. This is a metadata clarification,
not an outcome-driven model change or a duration-aware estimator. Numerical
compatibility is checked on an independent unit fixture; see the results report.
