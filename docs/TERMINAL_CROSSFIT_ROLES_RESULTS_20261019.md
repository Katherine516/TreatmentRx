# Repeated cross-fitting and persistent-role evaluation

Date: 2026-10-19. Research-only terminal-benefit track; serving is unchanged.
All value differences are fictional simulated B24 units, not measured clinical
benefit or patient harm.

## Implementation completed

The implementation follows the priorities from the preceding stability/precision
screen, in order:

1. **Honest full-patient scoring.** Each of 1,000 patients receives a sequential
   terminal-value score from a policy and nuisance fitted without that patient,
   once in each of two three-fold repeats. Repeats are averaged within patient.
2. **Persistent-role ablation.** A three-member backward majority with stable
   patient-ID/seed role assignment is compared with the original shuffled-role
   majority. Forest/proposal/member seeds are identical across folds and full
   refitting, so the comparison does not introduce fresh algorithmic randomness.
3. **Frozen fresh screen.** Six fold-policy sets, the full-cohort refit, seven
   individual learner baselines, both score recipes and all prespecified
   selectors are evaluated under a separately frozen protocol and seed block.

New research modules:

- `src/treatmentrx/estimation/terminal_crossfit.py`: persistent allocation,
  support checks, nested fitting, repeated patient scoring and selection.
- `src/treatmentrx/feedback/terminal_crossfit.py`: independent stochastic
  references, S-F/R-F decomposition, action/role audits, resumable study and
  reconstruction, failure denominators and simulation-replication sizing.
- `scripts/analyze_terminal_crossfit.py`: derived paired comparisons from
  verified raw records; never used for policy selection.

The only modification to a previous source module is an optional explicit-role
partition argument to `fit_backward_variant`. Its default is unchanged. A
regression test compares default versus explicitly supplied original partitions
and obtains identical fitting audits and actions. Partition validation rejects
duplicate patients, omissions and substituted patient outcomes. No serving
module imports the new research code.

## Reading the diagnostics correctly

S is the observed validation score. F is the value of the actual outer-fold
policies, weighted by validation-fold size and averaged over repeats. R is the
value of the full-cohort refit. We report treatment-policy contrasts against
the corresponding selected-single baseline: S-F is score error, R-F is refit
shift. Averaging endpoint values for F is a mixture of COMPLETE fold policies,
not a policy that randomly switches between them at each visit.

The first-fold/full-cohort comparison holds algorithm seeds fixed and changes
training membership from approximately 666 to 1,000 patients. A positive value
change is not an adverse instability. Negative magnitudes are averaged over all
scheduled successful comparisons, with zero for positive changes. Action-flip
rates use fresh common randomized histories, not each learned policy's own
state distribution.

Persistent allocation removes role migration, but changes role counts and
support as well. It does not isolate migration from every other allocation
effect. Authoritative counts are `role_counts` and the actual per-stage patient
IDs. The inherited scalar `stage_n` is the anchor-block length; it must not be
read as every persistent stage block's size. No rebalancing or seed retries are
allowed after a support failure.

The empirical-SE selection penalty is fixed at one. It is not calibrated
inference: overlapping training sets and adaptive policy selection introduce
dependence beyond the patient-score calculation. One-fold versus all-patient
score errors use different fold-policy targets; an RMSE difference is a matched
procedure comparison, not an isolated estimate of the effect of increasing N.

## Evaluation status

Implementation verification is complete: all 17 new targeted tests passed; the
separate N=600 fixture completed successfully. The full regression passed all
1,441 tests in 80 test-file subprocesses, with source and test hashes unchanged.
The initial serial run was intentionally interrupted to parallelize the suite;
its partial log is retained and is not counted as a completed run.

All **16/16 fresh cohorts completed**, with zero recorded fit failures. All
numerical gates pass and all saved raw audits reconstruct. The largest paired
two-MCSE reference half-width is **0.010054**, below the prespecified 0.03 gate.
This remains a development screen with only two independent cohorts per world.

The primary spline/consensus selector chose **selected-single in all 16 cohorts**:
zero switches and exactly zero observed gain over that baseline. This is not
clinical abstention, proof of safety, or evidence of zero sampling uncertainty.
It does not establish an ensemble benefit.

## 1. Full-patient scoring improved accuracy, not the final selection

Contrast errors are measured against each design's own fold-policy reference.
The same fitted policies are scored by both nuisance recipes.

| Scorer | Scoring design | Shuffled aggregate RMSE | Persistent aggregate RMSE |
| --- | --- | ---: | ---: |
| Legacy | First held-out fold | 0.14030 | 0.08529 |
| Legacy | All patients, one repeat | 0.07520 | 0.03833 |
| Legacy | All patients, two repeats | 0.06212 | 0.03924 |
| Spline | First held-out fold | 0.12412 | 0.08673 |
| Spline | All patients, one repeat | 0.07132 | 0.03420 |
| Spline | All patients, two repeats | 0.06007 | 0.03789 |

For spline scoring, first-fold to repeated full-patient RMSE decreases by
**51.6% / 56.3%** for shuffled / persistent aggregation. Mean empirical contrast
SE decreases from 0.10459 / 0.10843 to 0.05015 / 0.05180. The additional second
repeat is not universally helpful: persistent-policy RMSE rises from 0.03420
to 0.03789 relative to one full-patient repeat, despite its smaller empirical SE.
The prespecified accuracy prediction is therefore only partly supported.

These are matched procedure comparisons, not a proof that increasing scoring
N alone caused the improvement. The fold-policy mixture changes between designs.
Nor does a smaller empirical SE establish calibrated uncertainty.

## 2. Persistent allocation reduced movement, not adverse value changes

The mean fraction of retained patients changing internal roles falls from
**69.54% to 0%**. The first-fold/full-refit comparison keeps algorithm seeds fixed.

| Metric, averaged over 16 cohorts | Shuffled roles | Persistent roles |
| --- | ---: | ---: |
| Absolute policy-value change, approximately 666 to 1,000 training patients | 0.05749 | 0.02998 |
| Signed value change | +0.04171 | +0.01101 |
| Negative-change magnitude, zero for nonnegative changes | 0.00789 | 0.00949 |
| Negative changes | 7/16 | 7/16 |
| Negative changes below minus two rollout MCSE | 7/16 | 6/16 |
| Common-history action flips, average across stages | 11.40% | 7.91% |
| Full-cohort value gain over selected-single | +0.00409 | -0.00978 |

Absolute value changes fall 47.8% and action flips fall 30.6%, but negative-change
magnitude does not improve. Part of the smaller absolute change removes positive
learning gains, rather than adverse refits. The persistent-minus-shuffled mean
full-policy gain is **-0.01387**, with equal-world MCSE **0.01349**. The observed
negative-magnitude difference is +0.00159, with MCSE 0.00811. These small-screen
differences are uncertain; they do not establish population-level deterioration
or improvement. They do reject automatic promotion based on stability alone.

The prediction of fewer action flips is supported in this screen. The prediction
of smaller adverse value-change magnitude is not. Allocation also changes
role counts/support, so this is not a pure causal isolation of migration alone.

## 3. Better estimates still missed useful full-cohort policies

| World, two cohorts each | Shuffled gain over selected-single | Persistent gain | Primary selected gain |
| --- | ---: | ---: | ---: |
| Shared | -0.00184 | +0.00837 | 0 |
| Stage varying | -0.01069 | -0.01947 | 0 |
| Nonlinear | +0.01380 | +0.01321 | 0 |
| Complementary | -0.01243 | -0.06305 | 0 |
| Delayed | -0.05857 | -0.02899 | 0 |
| Near ties | +0.00373 | -0.00528 | 0 |
| Stage specialists | +0.12092 | +0.07002 | 0 |
| Region specialists | -0.02223 | -0.05306 | 0 |

Stage specialists explain why this is not simply a successful conservative rule:

| Cohort / candidate | Fold-mixture gain F | Spline score S | Empirical SE | Full-refit gain R |
| --- | ---: | ---: | ---: | ---: |
| 0 / shuffled | +0.05483 | -0.00575 | 0.05065 | +0.14053 |
| 1 / shuffled | +0.04938 | +0.00287 | 0.04874 | +0.10131 |
| 0 / persistent | +0.06368 | +0.02317 | 0.06432 | +0.03980 |
| 1 / persistent | +0.06679 | +0.05092 | 0.05813 | +0.10025 |

There are **two distinct gaps**. Shuffled score errors are -0.06058 / -0.04651,
while its full-refit contrast increases by +0.08571 / +0.05193. Thus the scores
underestimate the actual fold policies in these two draws, and the smaller
training-fold policies also understate the value achievable after full refitting.
Persistent scoring has opposite-sign repeat gains: the first repeat is negative
in both cohorts, preventing consensus; its averaged gain also fails the one-SE
regularizer. In these spline examples, removing only the consensus condition
would not change the selections. Negative errors in two cohorts do not establish
systematic scorer bias; known randomization and honest scoring remain intact.

Prespecified diagnostic selectors illustrate the tradeoff, not a new winner:

- Legacy one-fold: two switches, mean gain +0.00441; repeated-average:
  one switch, +0.00627; one-repeat and consensus: no switches.
- Spline one-fold: three switches, +0.00521; one-repeat, repeated-average and
  consensus: no switches.
- No diagnostic selector has a negative selected gain in this small screen.
  This does not establish a low loss rate or justify switching the primary rule
  after seeing the results. Earlier completed screens had negative selections.

The primary policy's equal-world mean exceeds each fixed individual learner in
this draw, from +0.00822 versus `q_nonlinear` to +0.60986 versus `q_shared_X`.
Because the primary policy equals selected-single in every cohort, **all of that
advantage belongs to ordinary learner selection, not additional ensembling**.
The saved analysis contains all seven paired comparisons; no simultaneous
superiority claim is made.

## 4. Planning edge case found and fixed after the screen

The frozen primary gains are all zero. The original mechanical normal-precision
helper consequently returned its minimum of two replicates per world at every
requested precision. This is an uninformative degenerate variance estimate,
not a justified confirmation sample size. Multiplying a zero SD by two does
not repair it.

The completed screen, its original sizing output and frozen source are retained
unchanged. A separate **post-screen planning guard** now returns `available=False`
when within-world pilot variation is degenerate, reports the zero observed
primary switches, and supplies no numerical sample size. It changes no learner,
policy, score, penalty, seed or completed evaluation. A new regression test covers
this exact failure mode. Its source, planning check and regression evidence are
stored separately in `artifacts/terminal_crossfit_planning_guard_20261019/`.
The complete current regression then passed **1,442 tests in 80 files**, with
no skips and unchanged source/test hashes during execution. Planning-guard source
SHA-256: `8ee757a885f99e8924899a9a84b68d6e855d6aaf693e4295a07fa90352300f90`.

No larger confirmation has been launched or credibly sized from this pilot.

## Next priorities

1. **Diagnose the missed gains before changing selection thresholds.** On a new
   development protocol, decompose fixed-fold policy score errors by stage and
   disagreement histories. Use exact final-stage conditional values and validated
   conditional-integration controls for each policy's OWN frozen continuation,
   not the optimal-policy Q function. This can distinguish continuation-model
   variance from unavoidable path-weight noise; do not label two negative errors
   as established bias. Keep truth out of training and selection.
2. **Reduce the training-size mismatch as a separate controlled experiment.**
   Compare three versus five outer folds with the same learner/scorer/penalty
   recipes and fresh seeds: training approximately 800 rather than 666 patients
   may make F more informative about R. It is a hypothesis, not a guarantee;
   retain signed changes, support counts, failures and exact fitted-policy
   references. Persistent roles remain an ablation, not a default.
3. **Make evaluation affordable, then freeze the paper-level comparison.**
   Mean task time was 712.9 seconds, of which 265.4 seconds was fitting; post-fit
   reference/audit work dominates. These are load-dependent wall times, not a
   portable benchmark. Profile the actual functions and validate prediction-cache
   equivalence before a larger run. Choose the primary mean-value improvement
   objective and acceptable loss tradeoff before tuning a selector; obtain
   nondegenerate independent pilot variation before sizing confirmation. Retain
   selected-single and all individual baselines. Do not use this completed
   screen to pick a lower penalty and then claim independent validation.

The immediate next move is therefore **stage-resolved score diagnosis plus a
controlled training-size-gap test**, not broad learner expansion or clinical
promotion.

## Frozen integrity record

Source SHA-256:
`628fda19243d40faa6567fe59d0354a3a713884e904f08f48fabf4f022dcfcbd`.
Artifact root: `artifacts/terminal_crossfit_roles_20261019/`.
Protocol: `TERMINAL_CROSSFIT_ROLES_PROTOCOL_20261019.md`.

Before editing, all 2,493 files across the five completed study roots were pinned
by complete inventory and SHA-256. All remain byte-identical. No completed
evaluation is rerun or amended. After this screen closed, all six completed
roots (2,884 files) were pinned before the post-screen planning guard.
The numerical environment is Python 3.9.7 with NumPy 1.26.4, SciPy 1.13.1,
scikit-learn 1.6.1, joblib 1.5.3 and threadpoolctl 3.6.0. Numerical libraries run
single-threaded; cohort and test-file parallelism changes execution only, not
the scientific recipe.

Execution parallelism was increased from four to eight cohort workers after the
full regression completed. The owned coordinator/workers were stopped, the
stale owned lock removed, and only unfinished work resumed. All four saved
cohorts (eight record/audit files) remained byte-identical. The interruption and
hash checks are retained; unfinished attempts are not additional independent
replications. The completed screen includes no failed fits.

Reconstruct the original study with its archived code, not the post-screen
working source (whose planning output intentionally differs):

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONPATH=artifacts/terminal_crossfit_roles_20261019/source/src python3 -m treatmentrx.feedback.terminal_crossfit --root artifacts/terminal_crossfit_roles_20261019 --phase verify
```

The complete study root is now protected by the planning-guard preservation
inventory. Do not rerun the analysis command into that root; its already saved
`analysis.json` contains the derived comparisons.

No clinical deployment, oncology expansion, real-data claim, validated
uncertainty claim or paper-level superiority claim follows from this study.
