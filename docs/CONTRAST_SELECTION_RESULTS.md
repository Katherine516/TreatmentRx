# Dose-contrast selection: completed development results

## Outcome

The contrast-focused selector and simulator-only error decomposition are
implemented and evaluated. **Changing the selection objective alone did not
improve performance in this fresh experiment:** both procedures chose identical
models in every available fit. The more actionable finding is that the fixed
boundary candidate's residual-function error was consistently larger than its
terminal or transition accounting components.

This is a synthetic development result, not evidence of clinical readiness.
No clinical authorization, support floor, or profile-audit gate was relaxed.

[HTML report](../artifacts/contrast_selection_development.html) ·
[Full JSON](../artifacts/contrast_selection_development.json) ·
[Frozen protocol](../artifacts/contrast_selection_development.protocol.json) ·
[Archived source](../artifacts/contrast_selection_development.source.tar.gz) ·
[Implementation and statistical definitions](CONTRAST_SELECTION.md)

Protocol hash:
`085e8f97697c933c0e82b810c8cf1bc7ffdf569bc306c04762109cd3039da041`.

## Study completion and comparison

All 15 paired datasets completed: five scenarios, three replications each,
two procedures per dataset. Each dataset contained 2,400 study patients and
61,440 additional independent profile-audit patients. Each pair shared its
policy, assignment specifications, partitions, and bootstrap/audit seeds.
The two selectors differed only in their development selection objective.

All 24 non-rare initial fits were available, and all **456** requested bootstrap
draws for those fits completed. All six rare-dose initial fits were unavailable
and remained in the failure/coverage denominators. There was no failed-resample
trimming or post-result tuning. Python 3.9.7 and standard-library dependencies
were used.

The following results are **identical for both selectors**:

| Scenario | Selected model in all 3 datasets | Mean stage-0 probe contrast RMSE | Full two-stage family coverage | Local profile passes | Research recommendations before → after audit |
|---|---|---:|---:|---:|---:|
| Baseline | 8-term linear | 0.01549 | 2/3 | 5/9 | 6 → 6 |
| Nonlinear | 8-term linear | 0.01796 | 3/3 | 4/9 | 6 → 6 |
| Delayed harm | 8-term linear | 0.01785 | 3/3 | 4/9 | 9 → 6 |
| Recorded modifier | Boundary continuation | 0.01375 | 3/3 | 6/9 | 11 → 9 |
| Rare high dose | No usable fit | Unavailable | 0/3 | 0/9 | 0 → 0 |

The remaining non-rare profiles had `detected_bias`; all nine rare-dose profile
checks were unsupported. A detected-bias flag means that an interval excludes
zero while failing the equivalence screen; it does not alone prove bias exceeds
the 0.02 margin. Recommendation counts include both stages; the local guard
operates on the first stage only.

Rare-dose terminal nuisance folds contained only **2–4 high-dose patients**,
below the required nine. The failed fits are not assigned a zero RMSE. A larger
audit cannot repair inadequate nuisance-training support or the prespecified
raw-propensity restriction.

No false research recommendation was observed in either procedure. With only
three independent datasets per scenario, zero events still has an upper 95%
Wilson bound of approximately **56.1%**. Correlated probes and paired scenarios
must not be pooled to imply a reassuringly large independent sample size.
Neither coverage nor safety is established.

## What the error decomposition found

The fixed boundary candidate was diagnosed on all 480 final-test histories in
each of the 12 non-rare datasets: **5,760 histories**, with no diagnostic failures.
The three rare-dose diagnostic fits also remained unavailable. These diagnostic
histories are separate from the much larger profile-audit cohorts.

Numbers below average the per-dataset RMS accounting component over the pooled
feasible contrasts in those histories. This descriptive diagnostic weights
each contrast equally; unlike the selection score, it is not a patient-normalized
pair average. These numbers are not the fixed-probe RMSE above, confidence
intervals, or an attribution for a selected ordinary linear regression.

| Scenario | Residual function | Terminal component | Transition component | Interaction | Total contrast error |
|---|---:|---:|---:|---:|---:|
| Baseline | 0.02014 | 0.00431 | 0.00172 | 0.00083 | 0.02064 |
| Nonlinear | 0.02285 | 0.00468 | 0.00230 | 0.00114 | 0.02323 |
| Delayed harm | 0.02057 | 0.00585 | 0.00174 | 0.00079 | 0.02171 |
| Recorded modifier | 0.02060 | 0.00593 | 0.00764 | 0.00096 | 0.02216 |

Signed components add exactly; **RMS components do not add**. The residual
regression can compensate for terminal/transition error, so a large residual
term is not proof that changing it alone will remove that amount of total error.
It includes finite-sample estimation variability, possible misspecification,
and compensation. The decomposition also retains individual profile pairs,
neighborhood summaries, and fitted-policy switching strata in the report.

In baseline, nonlinear, and delayed-harm scenarios, the contrast score's best
mean-loss candidate was already the lean model in every replication. Therefore
removing the one-SE complexity preference would not change those selections.
Population-average contrast risk and accuracy at seven fixed profile contrasts
are also different targets. Do not force a boundary model merely because an
earlier three-dataset probe study favored it.

## Recommended next development sequence

1. **Improve residual estimation before adding more transition complexity.**
   Prespecify an ablation with a lower-dimensional residual, pooled/shrunken
   dose-specific corrections, and a reward-plus-shrunken-correction formulation.
   In the last formulation, separately learn immediate reward and shrink the
   extra continuation correction toward zero; include a small nonlinear reward
   candidate. Without distinct shrinkage or structure, splitting a linear
   regression algebraically is not a genuine new estimator. Shrinkage can add
   bias and must not be described as preserving double robustness automatically.
2. **Separate variance from persistent bias.** Use more independent training
   seeds and a prespecified inference-training-size grid. Compare all candidates
   under honest sequential contrast selection, retain value-risk diagnostics,
   and report both population and fixed-profile errors. Three datasets cannot
   distinguish finite-sample noise from systematic residual misspecification.
3. **Freeze a winner before a new independent audit.** Keep this completed run
   as development evidence. Do not tune on its audit results or reuse its final
   histories as a future untouched confirmation set. If profile weighting is
   introduced, define that target and its weights prospectively using training
   information, not the profiles with the largest observed errors.
4. **Address rare-dose support separately.** Plan better dose representation or
   a prospectively justified eligible population/estimand. Do not reduce the
   support threshold, remove failed doses after seeing outcomes, or use a large
   audit as a substitute for adequate training support.
5. **Then refine audit sizing and confirm.** The previously proposed finer
   15,360–61,440 grid, multiple independent pilot fits, and near-margin biased
   controls remain useful planning work. Large coverage confirmation is still
   premature until residual adequacy and support improve.

The new selector remains available as an opt-in research method; this neutral
comparison does not justify replacing the existing service/default procedure.

## Verification

- Fourteen new focused tests pass, including augmented-score expectations,
  contrast-risk identity, shift invariance, fold separation, no oracle access
  during selection, failure retention, diagnostic algebra, and paired-study
  ordering/identity checks.
- The full regression run executed 905 tests: 904 passed and the only failure
  was the stale documented test count. That entry was corrected to the current
  906-test discovery count (one additional pairing test was added during the
  run). All 21 documentation tests and all 14 new tests then passed on rerun.
  The entire 906-test suite was not rerun after this documentation-only fix.
- Protocol fingerprints, current/archive source hashes, paired policies and
  specifications, partition disjointness, external audit identity hashes,
  bootstrap counts, decomposition identities, finite JSON values, and disabled
  clinical flags were independently checked after completion.
- HTML structure and report contents were checked programmatically; no visual
  browser-rendering verification is claimed. `git diff --check` passed.
