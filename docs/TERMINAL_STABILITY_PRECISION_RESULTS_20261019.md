# Backward stability and value-score precision: implementation and evaluation

Completed on 2026-10-19: eight diagnostic and sixteen independent-screen
cohorts, zero fit failures, all numerical and saved-audit checks passed.
Full regression: **1,424 tests passed**. All 2,176 pinned historical study files
are unchanged.

**Decision:** keep the aggregate and richer score as research candidates, not
new defaults. They improve several component metrics, but the small-menu
selector makes exactly the same decisions with all three scoring recipes.
Its overall value does not improve. This is a partial improvement, not evidence
that TreatmentRx outperforms selected-single.

## Implemented changes

1. **Stabilized backward candidate.** Three independently seeded rich-backward
   fits are combined by majority action at each observed history. Each component
   keeps the original honest training/tuning roles. The aggregate is a complete
   new policy: its own action sequence is scored and rolled out. This stabilizes
   the policy procedure; it does not shrink each component's coefficients or
   guarantee smaller fitting variability.
2. **Regularized fixed-policy value scoring.** Train-only centering/scaling,
   unpenalized response intercept, and ridge penalty 10 are applied either to the
   existing nuisance basis or to a richer zero-knot hinge/interaction basis.
   Both use policy-specific backward continuation regression and sequential DR
   under the known randomization. The old scoring recipe remains an exact
   matched control. No held-out outcomes tune a nuisance or penalty.
3. **Separate, durable evaluation.** Frozen source/protocol/environment, new seed
   namespace, complete role audits, raw score and rollout arrays, worker failure
   records, checksums, numerical gates, and reconstruction of saved results.

Implementation: `src/treatmentrx/estimation/terminal_precision.py` and
`src/treatmentrx/feedback/terminal_precision.py`.
Analysis: `scripts/analyze_terminal_precision.py`.
Protocol: `TERMINAL_STABILITY_PRECISION_PROTOCOL_20261019.md`.

## What this experiment can answer

Each learning dataset contains 1,000 patients. A single honest 667/333 split
compares scores on identical frozen policies; those policies are then refitted
at N=800 (diagnostic only) and N=1,000. Each N has two disjoint banks of three
fitting seeds. Backward outcome-training cores contain 337/400/500 patients and
each stage-tuning block contains 66/80/100 patients, respectively.

The fixed-N seed comparison includes role allocation, proposal search, and
forest randomness. It does not isolate forest randomness alone. The N comparison
includes patient composition and internal role changes as well as sample size.
There are only two seed banks per dataset, not an estimate of the full conditional
fitting distribution. Seed banks and rollout particles are not new patient
datasets.

The small selector compares selected-single, one rich backward fit, and its
three-fit aggregate using a one-empirical-SE penalty. This tests a mechanism,
not the whole previous repeated/consensus seven-procedure selector. It does not
replace that completed evaluation, establish calibrated inference, or authorize
clinical recommendations. A 333-patient score sample can contain few complete
matching treatment paths; their count is not a DR effective sample size.
Its errors should not be compared directly with the previous study's scores
averaged over 1,000 out-of-fold patients: the effective scoring designs differ.
The new comparisons keep the 333 scoring patients and frozen policies identical
across nuisance recipes.

## Results

### Diagnostic phase: completed

Eight of eight datasets completed, zero failures, with all numerical gates and
saved-audit reconstructions passing. The recipes were not changed before the
independent screen.

| Diagnostic metric | Single rich-backward fit | Three-fit aggregate |
| --- | ---: | ---: |
| Mean absolute fixed-N seed change | 0.04976 | 0.03479 |
| Mean absolute 667-to-1,000 value change | 0.03725 | 0.03960 |
| Mean full-N value gain over selected-single | -0.05686 | -0.02644 |

Aggregation reduced seed sensitivity but did not meet the prediction of lower
absolute size-related change. That last result is not entirely adverse: a
stage-specialist aggregate gained 0.1000 with the larger cohort. Signed changes
and negative-change magnitudes are therefore reported as additional explanatory
diagnostics, not substituted post hoc for the prespecified absolute-change
metric.

| Diagnostic contrast-score RMSE | Existing score | Standardized ridge | Richer hinge basis |
| --- | ---: | ---: | ---: |
| Single rich-backward policy | 0.21281 | 0.21057 | 0.19701 |
| Three-fit aggregate | 0.13602 | 0.13529 | 0.13893 |

Richer scoring was not uniformly better. The small-menu selector's mean full-N
gain over selected-single was -0.04236 with the old score and -0.04494 with the
hinge score. Negative gains occurred in 5/8 and 4/8 datasets, respectively;
neither is evidence of an acceptable loss rate. Only one cohort per world is
available here, so within-world replication uncertainty cannot be estimated.

### Independent screen: backward-fit stability

Sixteen independent cohorts, two per world. All value differences are in
synthetic B24 units, not clinical utility or an established MCID.

| Metric | Single rich-backward fit | Three-fit aggregate |
| --- | ---: | ---: |
| Mean absolute fixed-N seed value change | 0.04949 | 0.03042 |
| Mean absolute 667-to-1,000 value change | 0.08987 | 0.03227 |
| Mean signed 667-to-1,000 value change | +0.06398 | +0.00706 |
| Mean negative size-change magnitude, over all 16 cohorts | 0.01294 | 0.01261 |
| Cohorts with negative size change | 4/16 | 8/16 |
| Mean full-N value gain over selected-single | -0.03789 | -0.00055 |

The observed seed-related absolute change falls **38.5%**, and size-related
absolute change falls **64.1%**. The second headline needs qualification: much
of the reduction removes large positive recoveries from poor smaller-cohort
fits. The average magnitude of negative refit changes barely improves, and
negative changes occur more often. Thus this does **not** establish fewer
adverse refits. At N=667 the aggregate already improves value over its single
component by 0.09426 on average; at N=1,000 that advantage is 0.03734.

Paired absolute-change reductions are 0.01906 (within-world-stratified MCSE
0.02087) for seed sensitivity and 0.05759 (0.01505) for the size contrast.
The seed effect is particularly uncertain. The paired full-N aggregation gain
over a single backward fit is +0.03734 (stratified MCSE 0.00834). With only two
cohorts per world these are exploratory Monte Carlo summaries, not calibrated
confidence guarantees or a clinical release criterion. The analysis uses fixed
world weights and within-world replication, rather than treating between-world
heterogeneity as sampling error. Subtracting rollout variance from squared
changes gives the same broad direction; those sensitivity calculations are
saved separately in `analysis.json`.

Policy-value stability is not individual-action stability: this screen does
not establish how often the same patient's treatment would change after a
refit. That remains a separate diagnostic.

### Independent screen: score accuracy versus precision

These are contrasts against the same N=667 selected-single policy, evaluated
on the same 333 excluded patients and against each candidate's own frozen
complete-policy reference.

| Score recipe | Rich-policy contrast RMSE | Aggregate contrast RMSE | Aggregate mean empirical SE |
| --- | ---: | ---: | ---: |
| Existing sequential DR | 0.17277 | 0.12290 | 0.11369 |
| Standardized ridge, existing basis | 0.17168 | 0.12395 | 0.11314 |
| Richer hinge/interaction basis | 0.16256 | 0.09172 | 0.10940 |

The richer basis reduces aggregate contrast RMSE **25.4%** and MAE from
0.10160 to 0.07396. Its mean empirical SE decreases only **3.8%**. Rich-policy
RMSE improves about 5.9%. Ridge/scaling alone does not improve aggregate RMSE.
Thus the main observed improvement is score accuracy, with much smaller gains
in estimated precision; the original prediction of a broad precision repair
is not established.

The diagnostic and independent signed errors differ substantially: for the
single rich-backward candidate, the old score's mean contrast error is +0.17931
in the diagnostic and -0.00800 in the screen. Those small-sample averages must
not be called established systematic bias. For the aggregate, the screen's
mean contrast error improves from -0.08589 to -0.05818, but remains negative.
This study does not test interval coverage or selection-adjusted inference.

Only 14-32 of the 333 held-out trajectories follow the aggregate's entire
four-action path (mean 22.875); all three scorers retain exactly the same path
support. DR uses information from other trajectories through augmentation, so
these counts are **not** its effective sample size. They nevertheless illustrate
the limited direct whole-path evidence and why adding basis terms alone need
not solve selection.

### The selection bottleneck remains

All three score recipes make the **same choice in every independent cohort**:
retain selected-single in 13/16, switch in 3/16. All three switches have negative
full-N value gains, and mean selected gain is **-0.00659**. The larger nuisance
basis does not improve this selector's decisions or realized value.

Two stage-specialist examples explain what is still missing:

| Stage-specialist cohort | True N=667 aggregate gain | Richer-score estimated gain | Empirical SE | Full-N aggregate gain | Choice |
| --- | ---: | ---: | ---: | ---: | --- |
| 0 | +0.15643 | +0.11433 | 0.11986 | +0.15919 | selected-single |
| 1 | +0.03506 | -0.08255 | 0.12916 | +0.08072 | selected-single |

In cohort 0, a useful positive estimate still does not clear the fixed
one-empirical-SE penalty. In cohort 1, the estimated gain has the wrong sign,
and refitting subsequently increases the aggregate's advantage. Lowering the
penalty after inspecting these cases would be test-set tuning, not a validated
fix. The three adverse switches occur in shared cohort 1, stage-varying cohort
1, and nonlinear cohort 1. These are negative **policy-value differences**,
not measured patient harm.

| World, two cohorts each | Rich backward vs selected-single | Aggregate vs selected-single | Selected gain, every score recipe |
| --- | ---: | ---: | ---: |
| Shared | -0.01713 | -0.01590 | -0.00989 |
| Stage varying | -0.10375 | -0.03782 | -0.03754 |
| Nonlinear | -0.00026 | -0.00020 | -0.00530 |
| Complementary | -0.19133 | -0.06389 | 0.00000 |
| Delayed | -0.05889 | -0.00766 | 0.00000 |
| Near ties | -0.00480 | -0.00659 | 0.00000 |
| Stage specialists | +0.05686 | +0.11995 | 0.00000 |
| Region specialists | +0.01620 | +0.00771 | 0.00000 |

Aggregation is promising where backward adaptation has headroom, especially
stage specialists. It still loses in several other worlds, and its equal-world
average is essentially tied with selected-single, not superior. This small-menu,
single-split screen must not be compared directly with the prior repeated/
consensus study's switch rates or described as a regression of the serving agent.
That earlier workflow and its completed results were not changed.

## Next priorities

1. **Use the improved candidates inside honest full-cohort cross-fitting.**
   Add the aggregate and richer fixed-policy score to a separately versioned
   repeated/consensus research selector. Give every one of the 1,000 patients
   one out-of-fold score per repeat; average repeats within patient, not as new
   observations. Refit the entire aggregate inside every training fold and
   evaluate the aggregate itself. Retain selected-single and old scoring as
   matched controls. Do not reduce the penalty because of these screen results.
2. **Isolate remaining refit changes with persistent patient-level roles.**
   Current shuffling changes which old patients occupy the core, anchor and
   stage-tuning blocks when N changes. Test a patient-ID/seed-based fixed role
   assignment against that recipe on new development cohorts, with explicit
   stage/action support checks. Measure signed losses, absolute changes and
   common-history action flips. This is a hypothesis about a source of
   instability, not an established explanation of every remaining error.
3. **Freeze the complete procedure, then size a larger fresh comparison.**
   First verify that better candidate/scorer metrics translate into better
   whole-policy selection. Retain all individual learners and selected-single
   baselines, report per-world gains/losses, and select a paper-level value/regret
   objective before confirmation. Two cohorts per world cannot support a
   superiority claim or a reliable loss-rate bound. Profile and test
   prediction-cache equivalence before expensive larger runs; the incidental
   process sample saved here caught an idle worker and does not identify the
   computational bottleneck. No automatic clinical or oncology promotion.

The next immediate implementation should therefore be **full-patient honest
scoring with the new candidates**, accompanied by the persistent-role ablation,
not another expansion of the learner menu or post hoc threshold adjustment.

## Integrity record

Store: `artifacts/terminal_stability_precision_20261019/`.
Frozen source SHA-256:
`d0d467b6befac218b4afb06161e55438cee3c017a7d0340fc0f1d596ec347069`.
Numerical environment: Python 3.9.7, NumPy 1.26.4, SciPy 1.13.1,
scikit-learn 1.6.1, joblib 1.5.3, threadpoolctl 3.6.0; single-threaded numerical
libraries. The available Python 3.11 environment lacked these optional packages,
so no dependency installation/change was made and the existing pinned 3.9 stack
was used.

The complete inventories of four previous study roots were pinned before edits:
2,176 files. All 162 Python source files from the preceding selection snapshot
are unchanged. The new study consists of eight diagnostic cohorts and sixteen
independent-screen cohorts (one and two per world), each with 16,384 paired
rollout particles. No old independent cohort is reused.

Sixteen new targeted tests passed. The full **1,424-test** regression passed in
2,598.895 seconds; all 79 pinned test files were unchanged during execution.
All 24 score/rollout audits were reconstructed, phase summaries recomputed, and
phase checksums verified. The largest paired two-MCSE reference half-width was
0.01363 in the diagnostic and 0.01206 in the screen, below the prespecified
0.03 gate. All 2,176 protected historical files and their inventories remain
byte-identical. No source or scientific protocol changed between study phases.
The source, protocol, raw audits, test log, source-isolation check and derived
analysis are retained in the new artifact store. Existing serving behavior and
clinical release gates remain unchanged.

## Reproduction

Use the saved source and matching numerical environment. Completed phases are
verified, not rerun:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONPATH=artifacts/terminal_stability_precision_20261019/source/src python3 -m treatmentrx.feedback.terminal_precision --root artifacts/terminal_stability_precision_20261019 --phase verify
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONPATH=artifacts/terminal_stability_precision_20261019/source/src python3 scripts/analyze_terminal_precision.py --root artifacts/terminal_stability_precision_20261019
```

The analysis command updates only this study's derived `analysis.json`; completed
phase records, summaries, checksums, and all historical studies remain unchanged.
