# Retention robustness and stage-zero qualification: prospective development plan

This protocol precedes access to the new development results. No clinical target,
grouping, acceptance threshold or serving model is changed. Confirmation block
203010081 remains untouched. The professor email remains unsent.

## Fixed comparison

Reuse all seven v4 candidates and their fixed penalties, floor, independent
frozen Q policy, conditional value targets, 15-pair Bonferroni intervals and
0.02 minimum-benefit rule. Each main patient bootstrap refits the complete
shared backbone; auxiliary patients are independently resampled. Any failed
draw makes the candidate's intervals unavailable. Keep failed workers in the
requested denominator. No tuning or winner selection uses assessment outcomes.

This is a deliberately small **stress screen**, not a calibration study:
eight independent datasets per world, main/policy N=800, auxiliary N=3,200
(nested N=800), three assessment trajectories, B=40, 256 integration nodes,
1,024 audit nodes, 3,200 reference draws. B=40 differs from v4's B=80, so retain
a new matched baseline; comparisons with v4 are not controlled replications.
The 24 profiles per world are correlated within eight datasets. Report
dataset-level coverage MCSE, available widths and errors, unavailable intervals,
reference precision, recommendations and false-benefit recommendations.

| World | Base seed | Change |
| --- | ---: | --- |
| Baseline | 203410081 | Same population and retention mechanism |
| Group violation | 203510081 | Add arm-specific dropout log-odds deviations multiplied by 1 + 2(response - 0.5) |
| Stage shift | 203610081 | Dropout log odds -0.7 at stage 0, +0.7 at stage 1; estimators still pool stages |
| Auxiliary case mix | 203710081 | Auxiliary DAS28 range 4–9, CRP 15–80, anti-CCP 0.8, prior TNF 0.65; conditional retention unchanged |
| Auxiliary follow-up | 203810081 | Auxiliary-only dropout log odds +0.8; target population unchanged |

Group deviations: continue-current -0.6, methotrexate +0.6, TNF -0.6,
IL-6 +0.6, JAK +0.6, rituximab -0.6. These are fictional sensitivity values,
not disease evidence. Auxiliary follow-up is a changed ascertainment/retention
process, not mere covariate shift. Target references always use the **target**
world, never the auxiliary world's truth. Generator and reference share the
declared mechanism, with independent analytic unit checks of that mechanism.
Changing target retention also changes observed-history selection: resulting
error cannot automatically be attributed only to the multiplier.

Workers are spaced by ten; offsets 0, 1, 2, 3 designate policy, main,
assessment and auxiliary cohorts. Protect all previous reserved/consumed seed
ranges. Worlds use independent blocks; within-world candidate comparisons are
paired, cross-world comparisons are descriptive and not paired experiments.

## Predictions recorded before the runs

1. Group violation will make grouped stage-1 RMSE at least 10% worse than full
   logistic **or** lower operational family coverage by at least ten percentage
   points. A failure to meet this prediction does not validate the grouping.
2. Auxiliary follow-up shift will make large-auxiliary stage-1 value RMSE at
   least 20% worse than main-cohort full logistic, despite narrower intervals.
   Judge the two parts separately. More biased data need not yield more coverage.
3. Case-mix-only transport will be less damaging than changed follow-up:
   large-auxiliary value/probability RMSE ratios against main full logistic will
   be lower in the case-mix world than the follow-up world. This is a cross-world
   descriptive prediction, not a paired test or evidence of real transport.
4. Stage shift will raise the full-logistic probability-probe RMSE by at least
   20% relative to the matched baseline. All fitted candidates pool stages;
   extra patients cannot guarantee removal of omitted-stage bias.
5. Terminal predictions and common bootstrap contrasts must agree across all
   candidates within each world. Any violation is a software failure.

Probability probes remain a fixed response grid, not a sample of real response
distributions. Coverage or zero false recommendations in this screen cannot
clear a release gate. Preserve raw draws and every failed prediction.

## Local support and stage zero (separate numerical diagnostic)

Use two fresh blocks starting 203910081 and 203910091, main/policy N=800 and
two complete assessment trajectories each. Record transition action/prior-TNF
support and terminal endpoint/interior counts. Add finer prespecified terminal
action/prior-TNF/anti-CCP cells; duplicate bootstrap records must not increase
independent counts. Endpoint-only and empty cells are distinct warnings, not
proof that a parametric estimate is impossible or identified.
Refit terminal likelihood at ridges 1e-8, 1e-6 and 1e-4, holding the cohort
and censoring weights fixed; retain terminal contrast sensitivity on the same
assessment histories. This does not establish local support between those histories.

Evaluate complete and full-logistic retained targets without bootstrap. Compare
the existing nested rule at 16/64 nodes per step with a flat joint-path rule
at 256, 1,024 and 4,096 nodes over both future steps. Use two independently
shifted 4,096-node joint rules as an additional resolution diagnostic. Report
every action contrast, policy identity, runtime and maximum change against the
0.001 budget. This estimates **numerical stability of one fitted model**, not
statistical coverage or correctness relative to the data-generating process.
Agreement is not an absolute integration-error bound. Do not change the default
integration path or launch full-horizon confirmation on this diagnostic alone.

## External decisions kept pending

Clinical owners must define what dropout means, the return window and any
defensible grouping. Obtain authorized aggregate feasibility information before
a real-data extract. Do not send an email or select these answers automatically.
Next analysis must follow the observed limitation, not retrospectively change
the target, penalty, grouping or these predictions to improve results.
