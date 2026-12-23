# Stage-resolved score diagnosis and three-versus-five-fold evaluation

Date: 2026-10-20.
Protocol: [TERMINAL_STAGE_FOLD_PROTOCOL_20261020.md](TERMINAL_STAGE_FOLD_PROTOCOL_20261020.md).
Scope: opt-in terminal-outcome research, not clinical serving or confirmation.

## Implementation, in priority order

1. **Stage-score diagnosis.** An optional trace preserves the original spline
   scorer's arithmetic and default return. It records the baseline predicted
   terminal value and four cumulative-path-weighted residual contributions.
   Their sum reconstructs the original score. Reports retain the covariance
   between contributions, stage-specific agreement/disagreement counts and
   matched-path counts. A derived partition also records the first disagreement
   along recorded histories; it is not a policy-intervention subgroup. Agreement
   at a later visit does not imply agreement in prior treatments or continuation.
   Repeated rows are not counted as new independent patients.
   Empirical standard errors remain selection diagnostics,
   not calibrated inference after training and selection.

2. **Own-continuation controls.** Final-stage conditional values are exact.
   Earlier stages integrate stochastic transitions while following each frozen
   policy's actual future decisions, never the optimal-policy Q-function.
   Enumeration and an analytic biomarker-threshold example validate the
   integration implementation. Two independent Monte Carlo batches quantify
   integration error. Eight prespecified histories from the first fold are
   diagnostic probes, not a population-variance study. The probe histories
   differ between fold designs; their RMSEs are not a matched-history causal
   comparison. The report also derives an exact final-stage nuisance
   substitution on **every patient in the first fold**, leaving earlier Q
   estimates and all policy decisions unchanged. Its algebra is independently
   checked against complete DR recomputation to tolerance 1e-12.

3. **Training-size comparison.** Fresh paired cohorts compare two repeated
   three-fold and five-fold evaluations: outer training sizes 666/667 versus
   800, followed by the common N=1,000 refit. The same patient cohort, algorithm
   seeds, learner/scorer recipes and penalties are used. Both full-fit audits
   must agree before reference values are shared. All exact outer policies,
   selected-single and all seven individual baselines are retained. Increasing
   K changes both training size and validation partition geometry; this is a
   practical design comparison, not a pure causal effect of sample size alone.
   Exact fitted objects are retained in memory through evaluation; raw reference
   vectors and fit audits are saved. Models are reproducible from frozen
   source/environment/seeds, but are not serialized as model-object files.

4. **Compute and confirmation planning.** A separate fixture is profiled before
   the screen. An identity-scoped cache reuses reference outputs only for the
   exact same policy and particle tree; outputs are copied and refits are never
   conflated. Planning refuses to proceed without a reviewed primary objective,
   acceptable loss magnitude/frequency and independent nondegenerate pilot
   variation. No threshold tuning, confirmation launch or promotion occurs.

For this terminal-only endpoint the diagnostic identity is

`DR = Q0(H0,d0) + sum_t Wt * [V(t+1) - Qt(Ht,At)]`,

where `V4 = B24` and `Wt` is the cumulative indicator/probability ratio through
stage t. A stage contribution is not itself a bias estimate. The population
score error includes baseline-history sampling, nuisance error and
path-weighted outcome/transition noise. The exact terminal substitution removes
`(W2 - W3) * (Qhat3 - Qtrue3)(H3,d3)` from the score. It changes neither the
policy nor its true value. Oracle augmentation is a feedback diagnostic, not a
deployable replacement for learning the nuisance from data.

## Results: complete, with unresolved diagnostic precision

All **4/4 scheduled cohorts complete**, without fit failures. Whole-policy
reference checks and raw-audit reconstruction pass. The largest paired
two-MCSE reference half-width is **0.00717**, below the frozen 0.03 budget.
There are two independent cohorts in each of `shared` and `stage_specialists`.
This cannot establish an eight-world average or paper-level superiority.

### Five folds are not uniformly better

Here S is the repeated validation contrast, F the independently evaluated
mixture of the exact outer-fold policy contrasts, and R the common full-refit
contrast. All contrasts use the corresponding selected-single baseline.

| World | Candidate | S-F RMSE, K=3 | S-F RMSE, K=5 | Mean absolute R-F, K=3 | Mean absolute R-F, K=5 |
| --- | --- | ---: | ---: | ---: | ---: |
| Shared | Shuffled | 0.07120 | 0.02492 | 0.00600 | 0.00815 |
| Shared | Persistent | 0.01976 | 0.05050 | 0.00622 | 0.00322 |
| Stage specialists | Shuffled | 0.04376 | 0.03509 | 0.08631 | 0.04799 |
| Stage specialists | Persistent | 0.06185 | 0.06379 | 0.07056 | 0.06204 |

Five folds improve shuffled-score RMSE in both worlds, but not persistent-score
RMSE. They reduce three of four mean absolute refit gaps, not all four. Signed
changes, individual fold changes, actual training/action counts and internal
role IDs remain in the raw audits; absolute gaps are not treated as loss rates.

| Cohort | K=3 primary selection | Full-policy gain | K=5 primary selection | Full-policy gain |
| --- | --- | ---: | --- | ---: |
| Shared 0 | Selected-single | 0 | Persistent | -0.01183 |
| Shared 1 | Shuffled | -0.00558 | Selected-single | 0 |
| Stage specialists 0 | Persistent | +0.09594 | Selected-single | 0 |
| Stage specialists 1 | Selected-single | 0 | Selected-single | 0 |

The four-cohort mean selected gain is **+0.02259 with K=3** and **-0.00296
with K=5**. These are exploratory point estimates, not evidence that three folds
are generally superior. The positive K=3 mean is driven by one cohort.
Persistent full-refit policies gain +0.09594 and +0.15483 in the two
stage-specialist cohorts, but the K=5 selector misses both. No default changes.

Three cases explain why smaller refit gaps alone are insufficient:

- **Shared 0, K=5 persistent:** S=+0.06150, F=-0.00910, R=-0.01183.
  The false positive is primarily a +0.07061 score error; R-F is only -0.00273.
- **Stage specialists 0, K=5 persistent:** S=+0.00324, F=+0.02051,
  R=+0.09594. The large beneficial refit change (+0.07543) is not visible in
  validation against the smaller-trained policies.
- **Stage specialists 1, K=5 persistent:** S=+0.01763, F=+0.10618,
  R=+0.15483. Here the -0.08855 score error misses a useful fold policy as
  well as a useful full policy. Both score accuracy and refit alignment matter.

Even the successful K=3 selection in stage-specialist cohort 0 is not proof of
accurate scoring: its persistent S=+0.07324 overstates F=+0.01614, followed by a
beneficial refit to R=+0.09594. Favorable realized value can coexist with an
inaccurate validation score.

### Stage diagnosis: late residual noise matters, but terminal Q alone is not the fix

After averaging repeats within patients, the final-stage residual has the
largest **diagonal empirical variance** in 15 of 16 candidate/design/cohort
contrasts. Covariances are retained; this count is not an attributable fraction
of total variance. Only **45–71 of 1,000 trajectories per repeat/candidate**
match the complete policy path, with final weights 0 or 16. Counting both
repeats does not double the number of independent patients.

The exact final-stage nuisance substitution, applied to every patient in the
diagnostic first fold, gives:

| Descriptive first-fold diagnostic, 16 dependent contrasts | Fitted terminal Q | Exact terminal Q |
| --- | ---: | ---: |
| Score-error RMSE against that fold's own policy value | 0.11242 | 0.10551 |
| Mean empirical score SE | 0.11992 | 0.12056 |

Absolute score error decreases in 11/16 contrasts, but empirical SE decreases
in only 9/16. The modest RMSE reduction is not replicated evidence of a
population improvement: the contrasts share cohorts and policies. Earlier
fitted nuisances remain unchanged in this control. Terminal misspecification
alone does not explain the instability, and more accurate terminal Q is not a
sufficient fix for the whole score.

Five-fold terminal-Q RMSE on first-fold histories averages 0.11841 versus
0.14148 for three folds, but these are different validation histories. Better
terminal prediction therefore does not establish better full-policy selection.

### Earlier-stage controls remain a diagnostic limitation

All **8 design/cohort probes** exceed the 0.05 maximum two-MCSE budget for at
least one early-stage conditional value. Stage-0 maxima range approximately
0.067–0.078. This is an unresolved reference-precision warning, separate from
the passing whole-policy rollout checks.

Pairing cancels some integration noise: the sampled-profile contrast-control
MCSEs range from 0.00020 to 0.02393. However, there are only eight histories per
probe, and some true-Q controls still have very large empirical variability
from path weights. The controls demonstrate the mechanism but cannot reliably
allocate population-wide variance to each nuisance component. Neither two
negative errors nor these sparse probes establish systematic bias.

The next study needs more precise integration and a larger, common history
panel before making a strong early-stage attribution. These oracle controls
were never used to select or tune a policy.

## Profiling and verification

The separate N=600, one-repeat fixture completed successfully in 443.7 seconds
under cProfile. Its instrumentation overhead means this is not a portable
runtime benchmark. Cumulative function times overlap and must not be added:

| Function | Profiled cumulative seconds |
| --- | ---: |
| `fit_crossfit` (both designs) | 352.2 |
| Learner `values` | 272.9 |
| `_rows` feature construction | 198.1 |
| `StageRule.choose` | 186.9 |
| `History.validate` | 165.3 |

This identifies repeated feature construction/validation and prediction as
optimization candidates. It does **not** establish that validation should be
removed. A future bounded feature/prediction cache needs equivalent values,
actions, ties, input rejection and refit isolation before use. The implemented
reference-output cache avoids duplicate evaluations but does not accelerate
distinct fold policies; no broad speedup is claimed.

In the unprofiled development run, mean task wall time is about **1,518 seconds**:
415 seconds fitting both designs and 1,103 seconds in shared/fold references
and stage diagnostics (about 73%). Per task the cache has one hit and 58 misses.
This confirms that the conservative cache is correct but not a major cost
reduction. The host was shared and load varied; these are not portable speed
benchmarks.

All **1,461 regression tests across 81 files pass**, with no skips and unchanged
source/test hashes during the suite. This includes 19 new tests for stage
identities, leakage boundaries, conditional integration, cache isolation and
confirmation requirements. A separate numerical identity check validates the
derived terminal-control analysis.

## Integrity

Artifact root: `artifacts/terminal_stage_fold_20261020/`.
Frozen package source SHA-256:
`3f9bcf079ceb7030808a543ea0391776185b344c94dd623d9e86c04f89cdd3c1`.

Before editing, 3,229 files across seven completed artifact roots were pinned.
The only modification to an existing package module is the optional diagnostic
trace in `estimation/terminal_precision.py`; two new feedback modules implement
the reference and study. Learner fitting, penalties, serving behavior and
completed independent evaluations are not modified.

The closing preservation check confirms all **3,229 historical files remain
byte-identical**. `development/checksums.json` and `analysis.json` retain the
reconstructed outputs; `derived_summary.json` records the aggregate diagnostic
figures above. Derived analysis is separate from the frozen fitting/selection
procedure. The full audit also retains all seven individual baseline outcomes.

## Next priorities and decisions

1. **Keep current defaults.** Do not promote five folds or persistent roles,
   lower the penalty, or treat these four cohorts as confirmation. The evidence
   does not resolve a uniformly better design.
2. **Reduce diagnostic cost with verified feature/prediction reuse.** Profiled
   repeated `_rows`/validation work is a concrete target. Cache only immutable,
   fully validated inputs within an explicitly bounded scope. Verify exact
   predictions, choices/ties, invalid-input rejection and isolation between
   fitted policies before a fresh performance measurement.
3. **Tighten early-stage reference precision and broaden the history panel.**
   Investigate variance reduction using the simulator's known zero-mean
   innovations, with independent analytic checks. Freeze a higher precision
   budget and more common histories across designs; preserve the present
   warning-bearing probes. Separate nuisance error from path-weight noise
   before redesigning the scorer again. Use independent randomized score
   cohorts as diagnostics, not as data secretly available to the N=1,000 learner.
4. **Review the paper objective and acceptable loss tradeoff before selector
   tuning.** Freeze the primary mean B24 gain/comparator and the magnitude and
   frequency of losses that are acceptable for the research comparison.
   The old RA care-goal threshold is not transferable to this synthetic
   continuous biomarker scale.
5. **Then freeze one candidate change and run a broader fresh pilot.** Retain
   selected-single and all individual baselines, explicit failure denominators,
   support checks and separate refit/score errors. Obtain nondegenerate
   independent pilot variation across the prespecified worlds before sizing
   confirmation. This focused development screen does not supply that evidence.

No clinical release, real-data claim, validated confidence coverage or
paper-level superiority claim follows.

## Read-only reproduction

From the repository root, use the archived package if the working source changes:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=artifacts/terminal_stage_fold_20261020/source/src python3 -m treatmentrx.feedback.terminal_stage_fold --root artifacts/terminal_stage_fold_20261020 --phase verify
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=artifacts/terminal_stage_fold_20261020/source/src python3 artifacts/terminal_stage_fold_20261020/analysis_source/scripts/check_terminal_stage_fold_summary.py --root artifacts/terminal_stage_fold_20261020
```

Do not rerun the analysis-writing command into the completed directory.
